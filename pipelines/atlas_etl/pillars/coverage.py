"""Supplement missing score inputs with recent-survey-supported PIP levels and JME surveys."""

import csv
import json
from collections import defaultdict
from pathlib import Path

import openpyxl

from ..acquire_economic_sources import acquire_files
from ..conditions.common import pinned
from ..core import artifact_record, write_json

LOCK = Path("data/registry/pip-reference-years-lock.json")
FILE = "pillars/coverage-inputs.json"
MAX_DISTANCE = 3


def enrich(panel, output):
    lock = json.loads(LOCK.read_bytes())
    path = Path(lock["path"])
    if artifact_record(path) != {k: lock[k] for k in ("sha256", "bytes")}:
        raise ValueError("Reference-year poverty edition differs from lock")
    survey_lock = json.loads(Path("data/registry/pip-source-lock.json").read_bytes())
    survey_path = Path(survey_lock["path"])
    if (
        survey_lock["version"] != lock["version"]
        or artifact_record(survey_path)["sha256"] != survey_lock["sha256"]
    ):
        raise ValueError("Survey and model editions must agree")
    waves = defaultdict(list)
    survey_years = set()
    with survey_path.open(newline="") as stream:
        for i, r in enumerate(csv.DictReader(stream), 2):
            c, y = r["country_code"], int(r["reporting_year"])
            survey_years.add((c, y))
            if (
                r["reporting_level"] == r["survey_coverage"] == "national"
                and r["poverty_gap"]
                and r["estimation_type"] == "survey"
            ):
                waves[c, r["welfare_type"]].append((y, i))

    extracts = {}

    def add(entity, key, locator, value, normalized, source_row, **attributes):
        if key in entity["raw"] or locator in extracts:
            raise ValueError("Duplicate coverage input")
        extracts[locator] = source_row
        entity["raw"][key] = dict(
            value=value,
            normalized=normalized,
            locator=locator,
            input_ids=[f"{FILE}::{locator}"],
            **attributes,
        )
        entity.get("issues", {}).pop(key, None)

    with path.open(newline="") as stream:
        for i, r in enumerate(csv.DictReader(stream), 2):
            c, y = r["country_code"], int(r["reporting_year"])
            entity = panel["years"].get(str(y), {}).get(c)
            if entity is None or "poverty" in entity["raw"] or (c, y) in survey_years:
                continue
            if (
                r["reporting_level"] != "national"
                or r["survey_coverage"] != "national"
                or r["estimation_type"] not in ("interpolation", "extrapolation")
                or r["is_interpolated"] != "TRUE"
                or r["poverty_line"] != "3"
                or not r["poverty_gap"]
            ):
                continue
            nearby = [
                (yr, idx)
                for yr, idx in waves[c, r["welfare_type"]]
                if abs(y - yr) <= MAX_DISTANCE
            ]
            if not nearby:
                continue
            value = float(r["poverty_gap"])
            if not 0 <= value <= 1:
                raise ValueError("Invalid poverty gap")
            near_years = sorted({yr for yr, _ in nearby})
            add(
                entity,
                "poverty",
                f"lineups:{i}",
                value,
                100 * (1 - value),
                {
                    "row": i,
                    "source": lock["id"],
                    "fields": r,
                    "proximity_survey_rows": nearby,
                },
                basis="provider",
                welfare_type=r["welfare_type"],
                comparable_spell=None,
                provider_method=r["estimation_type"],
                nearby_surveys=near_years,
            )

    workbook, jme = pinned("jme_2026_survey")
    book = openpyxl.load_workbook(workbook, read_only=True, data_only=True)
    try:
        rows = book["Primary Data"].values
        header = next(rows)
        candidates = defaultdict(list)
        for i, values in enumerate(rows, 2):
            r = dict(zip(header, values))
            if r["Stratifier"] == "Total" and r["Stunting"] not in ("", None):
                candidates[str(r["Year*"]), r["ISO code"]].append((i, r))
        for (year, code), matches in candidates.items():
            entity = panel["years"].get(year, {}).get(code)
            if entity is None or "stunting" in entity["raw"] or len(matches) != 1:
                continue
            i, row = matches[0]
            if row["Stunting Footnote"] or not row["Fieldwork period"]:
                continue
            value = float(row["Stunting"])
            if not 0 <= value <= 100:
                raise ValueError("Invalid prevalence")
            add(
                entity,
                "stunting",
                f"Primary Data!{i}",
                value,
                max(0, 100 * (1 - value / 60)),
                {"source": jme["id"], "row": i, "fields": row},
                evidence_kind="source_observation",
                fieldwork=row["Fieldwork period"],
                survey=row["Source"],
            )
    finally:
        book.close()
    write_json(
        output,
        {
            "sources": [lock, survey_lock, jme],
            "records": extracts,
            "method": "coverage-inputs-v1",
            "max_survey_distance_years": MAX_DISTANCE,
        },
    )
    panel["coverage_inputs"] = {"file": FILE, **artifact_record(output), "source": lock}


if __name__ == "__main__":
    acquire_files([json.loads(LOCK.read_bytes())])


def update_ledger(index, research, source):
    for indicator in ("poverty_depth", "stunting"):
        node = next(n for n in index["nodes"] if n.get("indicator_id") == indicator)
        role = (
            "World Bank PIP reference-year poverty levels with a same-welfare national survey within three years."
            if indicator == "poverty_depth"
            else "JME national survey observations for missing model years. Fieldwork dates accompany each value."
        )
        node["taxonomy"]["inputs"].append({"label": role, "file": FILE})
        signal = next(
            i
            for d in research["domains"]
            for s in d["subdomains"]
            for i in s["indicators"]
            if i["id"] == indicator
        )
        if indicator == "poverty_depth":
            signal["source_ids"].append(source["id"])
            signal["products"].append(
                {
                    "source_id": source["id"],
                    "role": role,
                    "acquired": True,
                    "metric_ids": [],
                    "dataset_ids": [],
                    "release_ids": [source["id"]],
                }
            )
        signal["synthesis"] = signal.get("synthesis", "") + " " + role
