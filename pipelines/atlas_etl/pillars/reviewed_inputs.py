"""R30 reviewed input decisions. Apply only to exact, already eligible supports."""

import gzip
import json
import math
from dataclasses import replace
from pathlib import Path
from statistics import mean

import pyreadr

from ..core import artifact_record, write_json
from ..progress.model import normalize
from . import expanded, participation, recipe

OSP = "pillars/vdem-original-scale.json.gzip"
DECISIONS = Path("data/decisions/index-territories-r30.json")
CROSSWALK = "pillars/" + DECISIONS.name
FIELDS = {
    "torture": ["v2cltort"],
    "press": ["v2mecenefm"],
    "conscience": ["v2clrelig"],
    **{
        k: [f.removesuffix("_ord") for f in names]
        for k, names in expanded.FIELDS.items()
    },
    **{k: [spec[0].removesuffix("_ord")] for k, spec in participation.FIELDS.items()},
}


def revised_recipe(plan):
    measures = dict(plan.measures)
    for key, fields in FIELDS.items():
        label, _, *scale = measures[key]
        unit = "V-Dem original-scale posterior points"
        if len(fields) == 2:
            unit += ", mean of women's and men's estimates"
        measures[key] = (label, unit, *scale)
    return replace(
        plan, version="resident-conditions-three-pillars-v5", measures=measures
    )


def update_rights(panel, stage, plan):
    locks = json.loads(Path("data/registry/candidate-source-lock.json").read_bytes())[
        "artifacts"
    ]
    source = next(r for r in locks if r["id"] == "vdem_v16_country_year_rdata")
    path = Path(source["path"])
    if artifact_record(path)["sha256"] != source["sha256"]:
        raise ValueError("Changed V-Dem edition")
    frame = pyreadr.read_r(path)["vdem"]
    fields = [f for names in FIELDS.values() for f in names]
    cols = [
        "country_id",
        "country_text_id",
        "year",
        *[
            f + s
            for f in fields
            for s in ("_ord", "_osp", "_osp_codelow", "_osp_codehigh")
        ],
    ]
    selected = frame.loc[frame.year.isin([int(y) for y in panel["years"]]), cols]
    indexed = {}
    for r in selected.to_dict("records"):
        key = str(r["country_text_id"]), int(r["year"])
        if key in indexed:
            raise ValueError(f"Duplicate V-Dem support {key}")
        indexed[key] = r
    extracts = {}
    for year, entities in panel["years"].items():
        for code, entity in entities.items():
            raw = entity["raw"]
            for key, fields in FIELDS.items():
                if key not in raw:
                    continue
                old = raw[key]
                row = indexed[code, int(year)]
                parts = {}
                ordinal = []
                for field in fields:
                    oldpart = old.get("parts", {}).get(field + "_ord", old)
                    original = row[field + "_ord"]
                    if original != oldpart["value"]:
                        raise ValueError(
                            f"Changed ordinal or support {code}/{year}/{field}"
                        )
                    uid = int(row["country_id"])
                    native_id = f"{field}_ord:{uid}:{year}"
                    original_id = oldpart.get("input_id", old.get("record_id", ""))
                    if original_id.split("::")[-1] != native_id:
                        raise ValueError(
                            f"V-Dem unit mismatch {original_id}/{native_id}"
                        )
                    ordinal.append(original)
                    field_id = field + "_osp"
                    locator = f"{field_id}:{uid}:{year}"
                    value = float(row[field_id])
                    if (
                        not math.isfinite(value)
                        or not 0 <= value <= plan.measures[key][3]
                    ):
                        raise ValueError(
                            f"Missing or invalid original-scale estimate {locator}"
                        )
                    bounds = [
                        float(row[field_id + s]) for s in ("_codelow", "_codehigh")
                    ]
                    extracts[locator] = [
                        code,
                        value,
                        original,
                        *[b if math.isfinite(b) else None for b in bounds],
                    ]
                    parts[field_id] = {
                        "value": value,
                        "input_id": OSP + "::" + locator,
                        "ordinal": original,
                        **({"group": oldpart["group"]} if "group" in oldpart else {}),
                    }
                value = mean(p["value"] for p in parts.values())
                raw[key] = {
                    "value": value,
                    "normalized": 100 * value / plan.measures[key][3],
                    "evidence_kind": "source_model",
                    "parts": parts,
                    "ordinal_value": mean(ordinal),
                    "ordinal_normalized": old["normalized"],
                    "locator": f"V-Dem unit {uid}, {year}",
                    "input_ids": [p["input_id"] for p in parts.values()],
                }
    extract = {
        "source_id": source["id"],
        "source_sha256": source["sha256"],
        "source_file": path.name,
        "source_url": source["url"],
        "license": source["license"],
        "codebook": "https://v-dem.net/documents/70/codebook_v16.pdf#page=32",
        "columns": ["source_text_id", "osp", "ord", "osp_codelow", "osp_codehigh"],
        "locator": "V-Dem field:country_id:year; original-scale point and source 70% credible bounds (see codebook).",
        "records": extracts,
    }
    payload = json.dumps(
        extract, allow_nan=False, sort_keys=True, separators=(",", ":")
    ).encode()
    (stage / OSP).write_bytes(gzip.compress(payload, mtime=0))


def apply_geography(panel, read_file, stage):
    decisions = json.loads(DECISIONS.read_bytes())
    write_json(stage / CROSSWALK, decisions)
    pop = {
        (r["code"], r["year"]): r for r in read_file("population.json")["observations"]
    }
    rows = read_file(panel["files"]["violence"])["rows"]
    for d in decisions["decisions"]:
        matches = [
            r
            for r in rows
            if r["country_id"] == d["gw"] and d["first"] <= r["year"] <= d["last"]
        ]
        if sorted(r["year"] for r in matches) != list(range(d["first"], d["last"] + 1)):
            raise ValueError("Expected one source row per reviewed year")
        for r in matches:
            year, code = r["year"], d["iso3"]
            if r["country"] != d["native_label"]:
                raise ValueError("UCDP identity changed")
            e = panel["years"][str(year)][code]
            population = pop[code, year]
            if (
                e["population"] != population["value"]
                or not e["population"]
                or "violence" in e["raw"]
            ):
                raise ValueError(f"Unusable or duplicate support {code}/{year}")
            values = [
                r["cumulative_total_deaths_in_orgvio_" + k]
                for k in ("low", "best", "high")
            ]
            if values[1] != sum(
                r[k + "_total_deaths_best"] for k in ("sb", "ns", "os")
            ):
                raise ValueError("Inconsistent fatality components")
            rates = [100000 * v / e["population"] for v in values]
            loc = r["original_record_locator"]
            e["raw"]["violence"] = {
                "value": rates[1],
                "normalized": normalize("violence", rates[1]),
                "source_scenarios_per_100k": rates,
                "source_low_best_high": values,
                "deaths": values[1],
                "gw_code": d["gw"],
                "locator": loc,
                "population_locator": population["original_record_locator"],
                "input_ids": [
                    panel["files"]["violence"] + "::" + loc,
                    CROSSWALK + "::" + code,
                ],
            }


def ordinal_composite(raw, plan):
    alternatives = {
        key: {**v, "normalized": v.get("ordinal_normalized", v["normalized"])}
        for key, v in raw.items()
    }
    return recipe.summarize("progress", alternatives, plan.branches)[0]
