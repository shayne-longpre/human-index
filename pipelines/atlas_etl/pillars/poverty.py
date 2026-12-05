"""Reconcile survey-year poverty depth and estimate short, internal comparable spells."""

import json
import math
from collections import defaultdict
from pathlib import Path
from statistics import mean, median

from ..core import artifact_record, write_json

LOCK = Path("data/registry/wdi-poverty-gap-lock.json")
WDI_FILE = "pillars/wdi-poverty-gap.json"
METHOD = "comparable-survey-poverty-gap-v1"
MAX_SPAN = 5
DEFINITION = (
    "PIP national household surveys measure the average shortfall below $3 a day at 2021 PPP. "
    "For competing surveys Atlas uses the unique match to the World Bank WDI published percentage. "
    "Between adjacent comparable surveys at most five reporting years apart, Atlas estimates the "
    "gap along a straight line. Outside the two surveys the value stays unknown."
)


def wdi_extract(codes, output):
    lock = json.loads(LOCK.read_bytes())
    path = Path(lock["path"])
    if artifact_record(path) != {k: lock[k] for k in ("sha256", "bytes")}:
        raise ValueError("WDI poverty-gap checksum mismatch")
    meta, rows = json.loads(path.read_bytes())
    if (meta["pages"], meta["total"], meta["sourceid"], meta["lastupdated"]) != (
        1,
        len(rows),
        "2",
        lock["source_update"],
    ):
        raise ValueError("Incomplete or changed WDI response")
    values = {}
    for index, row in enumerate(rows):
        if row["indicator"]["id"] != "SI.POV.GAPS" or row["decimal"] != 1:
            raise ValueError("Unexpected poverty series or published precision")
        code, year, value = row["countryiso3code"], int(row["date"]), row["value"]
        if code in codes and value is not None:
            key = f"{code}:{year}"
            if key in values or not 0 <= value <= 100 or round(value, 1) != value:
                raise ValueError(f"Invalid WDI poverty gap for {key}")
            values[key] = {"percent": value, "api_row": index}
    write_json(output, {"source": lock, "unit": "percent", "observations": values})
    return values, lock


def survey_for_year(candidates, wdi, wdi_id):
    """WDI republishes PIP. Use its rounding precision only when one survey qualifies."""
    if not candidates:
        return None, "No national household survey for this reporting year."
    if any(s is None for s in candidates):
        return None, "A national survey has no published poverty gap."
    if len(candidates) == 1:
        return candidates[0], None
    if wdi:
        matches = [
            s
            for s in candidates
            if abs(s["value"] * 100 - wdi["percent"]) <= 0.05 + 1e-12
        ]
        if len(matches) == 1:
            return {
                **matches[0],
                "wdi_match": wdi_id,
                "wdi_percent": wdi["percent"],
            }, None
    return (
        None,
        "Competing national surveys lack a unique match to the published WDI figure.",
    )


def comparable(a, b):
    return (
        a
        and b
        and a["welfare_type"] == b["welfare_type"]
        and bool(a["comparable_spell"])
        and a["comparable_spell"] == b["comparable_spell"]
    )


def bridge(a, b, year, max_span=MAX_SPAN):
    if not comparable(a, b):
        return None
    start, end = a["year"], b["year"]
    if not start < year < end or end - start > max_span:
        return None
    weight = (year - start) / (end - start)
    return a["value"] + weight * (b["value"] - a["value"])


def apply(panel, add, native, pip, wdi, audit_long=False):
    file = panel["files"]["poverty"]
    native_values = {record[0]: record[2] for record in pip["observations"]}
    waves = defaultdict(lambda: defaultdict(list))
    for i, r in native.items():
        code, year = r["country_code"], int(r["reporting_year"])
        if code not in panel["entities"]:
            continue
        group = waves[code][year]  # Even a subnational-only wave interrupts a bridge.
        if r["reporting_level"] != "national" or r["survey_coverage"] != "national":
            continue
        locator = f"PIP:{i}"
        value = float(r["poverty_gap"]) if r["poverty_gap"] else None
        if (
            value != native_values.get(locator)
            or r["is_interpolated"] != "FALSE"
            or r["estimation_type"] != "survey"
            or r["poverty_line"] != "3"
            or r["welfare_type"] not in {"income", "consumption"}
        ):
            raise ValueError(f"Incompatible PIP record {locator}")
        group.append(
            None
            if value is None
            else {
                "value": value,
                "year": year,
                "locator": locator,
                "survey": r["survey_acronym"],
                "survey_year": r["survey_year"],
                "welfare_type": r["welfare_type"],
                "comparable_spell": r["comparable_spell"],
            }
        )
    for key in wdi:
        code, year = key.split(":")
        waves[code].setdefault(int(year), [])

    def input_ids(row):
        ids = [f"{file}::{row['locator']}"]
        if "wdi_match" in row:
            ids.append(row["wdi_match"])
        return ids

    long_tests = defaultdict(list)
    errors = []
    errors_by_span = defaultdict(list)
    validation_territories = set()
    for code in panel["entities"]:
        chosen, issues = {}, {}
        for y, candidates in waves[code].items():
            k = f"{code}:{y}"
            chosen[y], issues[y] = survey_for_year(
                candidates, wdi.get(k), f"{WDI_FILE}::{k}"
            )
        dates = sorted(chosen)
        for a, y, b in zip(dates, dates[1:], dates[2:]):
            actual = chosen[y]
            if (
                audit_long
                and str(y) in panel["years"]
                and MAX_SPAN < b - a <= 8
                and comparable(chosen[a], actual)
            ):
                candidate = bridge(chosen[a], chosen[b], y, max_span=8)
                if candidate is not None:
                    long_tests[actual["welfare_type"]].append(
                        {
                            "code": code,
                            "year": y,
                            "start": a,
                            "end": b,
                            "error_pp": 100 * abs(candidate - actual["value"]),
                        }
                    )
            prediction = bridge(chosen[a], chosen[b], y)
            if (
                str(y) in panel["years"]
                and prediction is not None
                and comparable(chosen[a], actual)
            ):
                error = 100 * abs(prediction - actual["value"])
                errors.append(error)
                errors_by_span[b - a].append(error)
                validation_territories.add(code)
        for year_key, entities in panel["years"].items():
            y = int(year_key)
            if y in chosen:
                s = chosen[y]
                if s:
                    attrs = {
                        k: v
                        for k, v in s.items()
                        if k not in {"value", "locator", "year"}
                    }
                    add(
                        "poverty",
                        code,
                        y,
                        s["value"],
                        s["locator"],
                        **attrs,
                        basis="survey",
                        input_ids=input_ids(s),
                    )
                    continue
                issue = issues[y]
            else:
                a = chosen.get(max((t for t in dates if t < y), default=None))
                b = chosen.get(min((t for t in dates if t > y), default=None))
                value = bridge(a, b, y)
                if value is not None:
                    add(
                        "poverty",
                        code,
                        y,
                        value,
                        f"{METHOD}:{code}:{y}",
                        basis="interpolated",
                        welfare_type=a["welfare_type"],
                        comparable_spell=a["comparable_spell"],
                        endpoints=[a, b],
                        upper_weight=(y - a["year"]) / (b["year"] - a["year"]),
                        method=METHOD,
                        input_ids=input_ids(a) + input_ids(b),
                    )
                    continue
                issue = "No pair of adjacent comparable national surveys within five reporting years."
            entities[code].setdefault("issues", {})["poverty"] = issue

    # Leave out one entire territory-year, including its WDI value. Keep the target's
    # definition only for evaluating like against like. The error unit is percentage points.
    errors.sort()
    return {
        **({"longer_spans": review_long_spans(long_tests)} if audit_long else {}),
        "held_out_years": len(errors),
        "territories": len(validation_territories),
        "mean_absolute_error_pp": mean(errors),
        "median_absolute_error_pp": median(errors),
        "by_span": {
            span: {"n": len(group), "mae_pp": mean(group)}
            for span, group in errors_by_span.items()
        },
        "p90_absolute_error_pp": errors[math.ceil(0.9 * len(errors)) - 1],
    }


def review_long_spans(tests):
    # One pp of error in the poverty gap contributes 1/9 point to the root; 3 pp contribute 1/3.
    out = {}
    for welfare in ("income", "consumption"):
        rows = tests[welfare]
        errors = sorted(r["error_pp"] for r in rows)
        territories = len({r["code"] for r in rows})
        mae = mean(errors) if errors else None
        p90 = errors[math.ceil(0.9 * len(errors)) - 1] if errors else None
        out[welfare] = {
            "n": len(rows),
            "territories": territories,
            "mae_pp": mae,
            "p90_pp": p90,
            "qualifies": len(rows) >= 30
            and territories >= 10
            and mae <= 1
            and p90 <= 3,
            "holdouts": rows,
        }
    return out


def update_ledger(index, research, lock, review):
    node = next(n for n in index["nodes"] if n.get("indicator_id") == "poverty_depth")
    node["taxonomy"]["inputs"].append(
        {
            "file": WDI_FILE,
            "label": "World Bank WDI · survey selection cross-check",
        }
    )
    indicator = next(
        i
        for d in research["domains"]
        for group in d["subdomains"]
        for i in group["indicators"]
        if i["id"] == "poverty_depth"
    )
    indicator["source_ids"].append("world_bank_economics")
    indicator["products"].append(
        {
            "source_id": "world_bank_economics",
            "dataset_ids": [],
            "metric_ids": [],
            "release_ids": [lock["id"]],
            "acquired": True,
            "role": "Published PIP percentage in WDI identifies a survey only where one candidate matches the reported precision.",
        }
    )
    indicator["source_ids"].append(review["source"]["id"])
    indicator["products"].append(
        {
            "source_id": review["source"]["id"],
            "dataset_ids": [],
            "metric_ids": [],
            "release_ids": [],
            "acquired": True,
            "role": "Per-capita after-tax income at $3/day in 2021 PPP, published as survey-year aggregates.",
            "issue": "Confirm Atlas redistribution rights and review survey coverage and lower-tail income coding. Candidate 2023 observations cover Mali, South Africa and the United Kingdom.",
        }
    )


if __name__ == "__main__":
    from ..acquire_economic_sources import fetch

    lock = json.loads(LOCK.read_bytes())
    path = Path(lock["path"])
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        fetch(lock["download_url"], path)
    if artifact_record(path)["sha256"] != lock["sha256"]:
        raise SystemExit("WDI snapshot differs from the pinned response")
