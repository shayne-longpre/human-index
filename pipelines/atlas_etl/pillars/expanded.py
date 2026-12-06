"""R25 adds four rights facets, observed survey poverty depth and educational attainment."""

import csv
import json
from collections import defaultdict
from pathlib import Path

from ..core import artifact_record
from ..progress.pilot import HOLD
from . import poverty, recipe, taxonomy

PAIRS = {
    "justice": ["v2clacjstw_ord", "v2clacjstm_ord"],
    "servitude": ["v2clslavef_ord", "v2clslavem_ord"],
}
FIELDS = {**PAIRS, "equality": ["v2clacjust_ord"]}
V2 = recipe.Recipe(
    "resident-conditions-three-pillars-v2",
    {
        **recipe.BRANCHES,
        "rights": (
            "Human rights & governance",
            ["integrity", "expression", "justice", "equality", "suffrage"],
        ),
        "integrity": ("Bodily freedom", ["torture", "servitude"]),
        "expression": ("Expression & conscience", ["press", "conscience"]),
        "material": ("Economics & Material Resources", ["gdp", "poverty", "services"]),
        "services": ("Basic services", ["water", "electricity"]),
        "quality": ("Quality of life", ["health", "safety", "schooling"]),
    },
    {
        **recipe.MEASURES,
        "justice": (
            "Access to justice",
            "V-Dem ordinal points, mean of women's and men's series",
            0,
            4,
            "linear",
        ),
        "servitude": (
            "Freedom from forced labor",
            "V-Dem ordinal points, mean of women's and men's series",
            0,
            4,
            "linear",
        ),
        "equality": (
            "Civil liberties across social classes",
            "V-Dem ordinal points",
            0,
            4,
            "linear",
        ),
        "suffrage": (
            "Legal voting eligibility",
            "share of adult citizens legally eligible",
            0,
            1,
            "linear",
        ),
        "poverty": (
            "Poverty depth at $3 a day",
            "fraction of the 2021-PPP poverty line, averaged across the surveyed population",
            1,
            0,
            "linear",
        ),
        "schooling": (
            "Mean years of schooling",
            "years completed by adults aged 25 and older",
            0,
            15,
            "linear",
        ),
    },
    {
        **recipe.INDICATORS,
        "justice": "access_to_justice",
        "servitude": "freedom_from_servitude",
        "equality": "class_civil_liberties",
        "suffrage": "statutory_suffrage",
        "poverty": "poverty_depth",
        "schooling": "schooling_years",
    },
)
CONCEPTS = {
    **taxonomy.CONCEPTS,
    "rights": "Combines bodily freedom, expression and conscience, access to justice, equality across classes and legal voting eligibility. Effective political influence remains a separate evidence gap.",
    "integrity": "Combines protection from state torture with freedom from forced labor.",
    "expression": "Combines freedom from government media censorship and freedom of religious practice.",
    "material": "Combines output per resident, the depth of household poverty and access to basic services.",
    "services": "Gives drinking-water access and electricity access equal weight.",
    "quality": "Combines health and nutrition, safety from organized violence and adult educational attainment.",
}
PROVIDERS = {
    **taxonomy.PROVIDERS,
    "justice": "V-Dem · access to justice, women",
    "servitude": "V-Dem · forced labor, women",
    "equality": "V-Dem · social class equality in civil liberties",
    "suffrage": "V-Dem · statutory suffrage",
    "poverty": "World Bank PIP · national $3/day survey poverty gap",
    "schooling": "UNDP HDRO · mean years of schooling",
}


def extend_panel(
    panel, refs, read, read_file, manifest, wdi=None, plan=V2, rights_fields=FIELDS
):
    """Augment the reviewed WB territory frame. The edition selects its poverty evidence policy."""
    files, years = panel["files"], panel["years"]
    for entities in years.values():
        for entity in entities.values():
            entity.pop("scores", None)  # belongs to the archived four-domain pilot

    def add(key, code, year, value, locator, **attrs):
        entity = years.get(str(year), {}).get(code)
        if entity is None or value is None:
            return
        if key in entity["raw"]:
            raise ValueError(f"Multiple {key} observations for {code} in {year}")
        _, _, zero, hundred, _ = plan.measures[key]
        if not min(zero, hundred) <= value <= max(zero, hundred) and key != "schooling":
            raise ValueError(f"Unexpected source code for {key}: {value}")
        entity["raw"][key] = dict(
            value=value,
            normalized=max(0, min(100, 100 * (value - zero) / (hundred - zero))),
            locator=locator,
            **attrs,
        )

    second_inputs = add_rights(
        panel, refs, read, read_file, manifest, add, rights_fields
    )
    add_poverty(
        panel,
        read_file,
        manifest,
        add,
        wdi,
        audit_long=plan.version
        in (
            "resident-conditions-three-pillars-v5",
            "resident-conditions-three-pillars-v6",
        ),
    )
    files["schooling"] = refs["condition:schooling_years"]["data_file"]
    for r in read("schooling_years")[0]["observations"]:
        if r["status"] == "known":
            add("schooling", r["support_id"], r["start_year"], r["value"], r["id"])
    return second_inputs


def add_rights(panel, refs, read, read_file, manifest, add, fields=FIELDS):
    files, years = panel["files"], panel["years"]
    second_inputs = {}
    units = {}
    for key, slugs in fields.items():
        by_unit = defaultdict(dict)
        for index, slug in enumerate(slugs):
            d, _ = read(slug)
            file = refs["condition:" + slug]["data_file"]
            if index:
                second_inputs[key] = {
                    "file": file,
                    "label": PROVIDERS[key].removesuffix("women") + "men",
                }
            else:
                files[key] = file
            codes = {
                s["id"]: s["source_text_id"]
                for s in d["supports"]
                if s.get("source_text_id") in panel["entities"]
                and s["source_text_id"] not in HOLD
            }
            for r in d["observations"]:
                sid, year = r["support_id"], r["start_year"]
                if sid not in codes or str(year) not in years:
                    continue
                unit = sid, year
                if units.setdefault(unit, codes[sid]) != codes[sid]:
                    raise ValueError("Inconsistent V-Dem coding unit")
                if r["status"] == "known":
                    if slug in by_unit[unit]:
                        raise ValueError("Duplicate V-Dem fact")
                    by_unit[unit][slug] = {
                        "value": r["value"],
                        "input_id": f"{file}::{r['id']}",
                        **({"group": ("Women", "Men")[index]} if key in PAIRS else {}),
                    }
        for (sid, year), parts in by_unit.items():
            if len(parts) == len(slugs):
                add(
                    key,
                    units[sid, year],
                    year,
                    sum(p["value"] for p in parts.values()) / len(parts),
                    f"V-Dem unit {sid}, {year}",
                    parts=parts,
                    input_ids=[p["input_id"] for p in parts.values()],
                )
    files["suffrage"] = next(
        m["data_file"] for m in manifest["metrics"] if m["id"] == "statutory_suffrage"
    )
    for r in read_file(files["suffrage"])["observations"]:
        code = units.get((r["code"].removeprefix("VD"), r["year"]))
        if code and r["status"] == "known":
            add("suffrage", code, r["year"], r["value"], r["original_record_locator"])

    return second_inputs


def add_poverty(panel, read_file, manifest, add, wdi=None, audit_long=False):
    files, years = panel["files"], panel["years"]
    files["poverty"] = next(
        d["data_file"]
        for d in manifest["economic_evidence"]["datasets"]
        if d["id"] == "pip-poverty-gap-2021-ppp"
    )
    product = read_file(files["poverty"])
    lock = json.loads(Path("data/registry/pip-source-lock.json").read_bytes())
    path = Path(lock["path"])
    if artifact_record(path)["sha256"] != product["source_artifact_sha256"]:
        raise ValueError("PIP survey metadata checksum mismatch")
    with path.open(newline="") as stream:
        native = {i: r for i, r in enumerate(csv.DictReader(stream), 2)}
    if wdi is not None:
        panel["poverty_validation"] = poverty.apply(
            panel, add, native, product, wdi, audit_long=audit_long
        )
        return
    surveys = defaultdict(list)
    for s in product["source_supports"]:
        surveys[s["country_code"], s["reporting_year"]].append(s["code"])
    values = {r[0]: r for r in product["observations"]}
    for (code, year), ids in surveys.items():
        entity = years.get(str(year), {}).get(code)
        if entity is None:
            continue
        if len(ids) > 1:
            entity.setdefault("issues", {})["poverty"] = (
                "Multiple national surveys for this reporting year"
            )
            continue
        row = values.get(ids[0])
        if row:
            _, _, value, i = row
            src = native[i]
            if (
                src["country_code"] != code
                or src["reporting_year"] != str(year)
                or float(src["poverty_gap"]) != value
            ):
                raise ValueError("Mismatched PIP survey identity or value")
            add(
                "poverty",
                code,
                year,
                value,
                f"PIP:{i}",
                survey=src["survey_acronym"],
                survey_year=src["survey_year"],
                welfare_type=src["welfare_type"],
                comparable_spell=src["comparable_spell"],
            )


def update_ledger(tree, refs):
    quality = next(d for d in tree["domains"] if d["id"] == "quality")
    area = {"id": "learning", "label": "Education & learning", "indicators": []}
    for slug in ("schooling_years", "adult_literacy"):
        ref = refs["condition:" + slug]
        sid = ref["sources"][0]["registry_id"]
        area["indicators"].append(
            {
                "id": slug,
                "label": ref["label"],
                "metric_id": ref["metric_id"],
                "source_ids": [sid],
                "synthesis": ref["definition"],
                "products": [
                    {
                        "source_id": sid,
                        "metric_ids": [ref["metric_id"]],
                        "dataset_ids": [],
                        "release_ids": [],
                        "acquired": True,
                        "role": ref["definition"],
                    }
                ],
            }
        )
    quality["subdomains"].append(area)
    lookup = {
        i["id"]: i
        for d in tree["domains"]
        for s in d["subdomains"]
        for i in s["indicators"]
    }
    for key, iid in V2.indicators.items():
        lookup[iid]["synthesis"] = refs[recipe.metric(key)]["definition"]
    tree["index_design"]["requirements"][0] = (
        "Each pillar gets one third. Rights has five equally weighted facets, material resources has three, and quality of life has three. Each branch splits its weight equally."
    )
