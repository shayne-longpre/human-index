"""Evaluate declared case expectations and external comparators against released records."""

import csv
import json
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path
from statistics import correlation

from ..core import artifact_record, write_json
from . import education

CATALOG = Path("data/decisions/index-case-studies-v1.json")
REPORT = "pillars/validation.json"
SMALL = 0.5


def directions(first, last, expected):
    delta = last - first
    if abs(delta) < 1e-9:
        return "Flat"
    return "Consistent" if (delta > 0) == (expected == "up") else "Opposite"


def comparable(first, last):
    if first is None or last is None or first["value"] is None or last["value"] is None:
        return False
    a, b = first["attributes"], last["attributes"]
    if "provider" in (a.get("poverty_method"), b.get("poverty_method")):
        return False
    x, y = a.get("poverty_basis"), b.get("poverty_basis")
    return x is None and y is None or bool(x and all(x) and x == y)


def limits(row):
    if row["value"] is not None:
        return row["value"], row["value"]
    return row.get("lower"), row.get("upper")


def local_matches(case, data):
    west, south, east, north = case["scope"]["bounds"]
    supports = {
        s["id"]
        for s in data["supports"]
        if s["kind"] in case["scope"]["kinds"]
        and s["point"]
        and west <= s["point"][0] <= east
        and south <= s["point"][1] <= north
    }
    rows = [r for r in data["observations"] if r["support_id"] in supports]
    if case["op"] in ("up", "down"):
        endpoints = [
            [
                r
                for r in rows
                if r["start_year"] == t and r["end_year_exclusive"] == t + 1
            ]
            for t in (case["from"], case["to"])
        ]
        return (
            [e[0] for e in endpoints]
            if all(len(e) == 1 for e in endpoints)
            and endpoints[0][0]["support_id"] == endpoints[1][0]["support_id"]
            else []
        )
    matches = [
        r
        for r in rows
        if r["start_year"] <= case["from"] <= case["to"] < r["end_year_exclusive"]
    ]
    return matches if len(matches) == 1 else []


def endpoint(row):
    return {
        "id": row["id"],
        "value": row["value"],
        "category": row.get("category"),
        "bounds": [row.get("lower"), row.get("upper")],
        "source": row["source_id"],
        "locator": row["original_record_locator"],
        "start": row["start_year"],
        "end": row["end_year_exclusive"] - 1,
    }


def case_result(case, data, root, sha):
    a, b = case["from"], case["to"]
    result = {
        **case,
        "sha256": sha,
        "unit": data["unit"],
        "status": "Insufficient evidence",
        "records": [],
    }
    if case["era"] == "Modern":
        code = case["code"]
        rows = {
            r["start_year"]: r for r in data["observations"] if r["support_id"] == code
        }
        first, last = rows.get(a), rows.get(b)
        result["records"] = [endpoint(r) for r in (first, last) if r]
        if comparable(first, last):
            result["status"] = directions(first["value"], last["value"], case["op"])
        x, y = root[code, a], root[code, b]
        result["composite_change"] = (
            y["value"] - x["value"] if comparable(x, y) else None
        )
        result["composite_ids"] = [x["id"], y["id"]]
        if comparable(x, y):
            result["pillar_contributions"] = {
                k: (v - x["attributes"]["child_levels"][k]) / 3
                for k, v in y["attributes"]["child_levels"].items()
            }
        if (
            first
            and last
            and all(r["attributes"].get("source_measure") for r in (first, last))
        ):
            result["source_values"] = [
                r["attributes"]["source_measure"]["value"] for r in (first, last)
            ]
            result["source_unit"] = last["attributes"]["raw_unit"]
        result["reason"] = (
            "Comparable points at both endpoints."
            if comparable(first, last)
            else case.get("gap_note", "One or both endpoints lack a comparable score.")
        )
        return result
    records = {r["id"]: r for r in data["observations"]}
    rows = (
        local_matches(case, data)
        if "scope" in case
        else [records[i] for i in case["ids"]]
    )
    if not rows:
        result["reason"] = (
            "No reviewed match to this site and period in the released measure."
        )
        return result
    if len(rows) == 2:
        dated = all(
            r["start_year"] <= t < r["end_year_exclusive"] for r, t in zip(rows, (a, b))
        )
    else:
        dated = rows[0]["start_year"] <= a <= b < rows[0]["end_year_exclusive"]
    if case.get("period_witness") and len(rows) == 1 and case["op"] == "category":
        r = rows[0]
        if (
            r["temporal_basis"] == "period_summary"
            and not dated
            and r["start_year"] <= b
            and a < r["end_year_exclusive"]
        ):
            result.update(
                status="Period overlap only",
                records=[endpoint(r)],
                reason=r["attributes"]["statement"]
                + " The published period overlaps the test window. Its dating cannot establish the feature throughout that narrower window.",
            )
            return result
    if not dated:
        raise ValueError(f"Incorrect case date: {case['id']}")
    result["records"] = [endpoint(r) for r in rows]
    if any(r["status"] != "known" for r in rows):
        result["reason"] = (
            "The reviewed source record has an unresolved evidence state."
        )
        return result
    r, op, target = rows[0], case["op"], case.get("target")
    if op in ("up", "down"):
        lo, hi = limits(r)
        end_lo, end_hi = limits(rows[1])
        if None not in (lo, hi, end_lo, end_hi) and (
            end_lo > hi or end_hi < lo or lo == hi == end_lo == end_hi
        ):
            result["status"] = directions(lo, end_lo, op)
    elif op == "above":
        low = r["value"] if r["value"] is not None else r.get("lower")
        high = r["value"] if r["value"] is not None else r.get("upper")
        if low is not None and low > target:
            result["status"] = "Consistent"
        elif high is not None and high <= target:
            result["status"] = "Opposite"
    elif op == "category":
        if r.get("category") is not None:
            result["status"] = "Consistent" if r["category"] == target else "Opposite"
    elif op == "statement":
        if target.casefold() in r["attributes"]["statement"].casefold():
            result["status"] = "Consistent"
    else:
        raise ValueError(op)
    result["reason"] = (
        r["attributes"].get("statement")
        or "Compared on the original dated support and in the source unit."
    )
    return result


def external_checks(root, mortality, cases):
    source = json.loads(education.LOCK.read_bytes())["schooling"]
    path = Path(source["path"])
    if artifact_record(path)["sha256"] != source["sha256"]:
        raise ValueError("Changed HDI edition")
    with path.open(encoding="latin-1", newline="") as f:
        hdi = {r["iso3"]: r for r in csv.DictReader(f)}
    mort = {
        (r["support_id"], r["start_year"]): r["value"]
        for r in mortality["observations"]
        if r["status"] == "known"
    }
    pairs = defaultdict(list)
    summary = defaultdict(Counter)
    disagreements = []
    for (c, year), r in sorted(root.items()):
        text = hdi.get(c, {}).get(f"hdi_{year}", "")
        vals = {
            "HDI": float(text) if text and text.strip() not in ("..", "") else None,
            "Child mortality": mort.get((c, year)),
        }
        prev = root.get((c, year - 1))
        for name, value in vals.items():
            if value is None or r["value"] is None:
                continue
            if year == 2023:
                pairs[name].append((r["value"], value))
            if not comparable(prev, r):
                continue
            old = (
                hdi.get(c, {}).get(f"hdi_{year - 1}")
                if name == "HDI"
                else mort.get((c, year - 1))
            )
            if old in (None, "", ".."):
                continue
            change = r["value"] - prev["value"]
            other = (value - float(old)) * (-1 if name == "Child mortality" else 1)
            status = (
                "flat"
                if min(abs(change), abs(other)) < 1e-9
                else "same"
                if change * other > 0
                else "opposite"
            )
            summary[name][status] += 1
            if status == "opposite":
                contributions = {
                    k: (v - prev["attributes"]["child_levels"][k]) / 3
                    for k, v in r["attributes"]["child_levels"].items()
                }
                disagreements.append(
                    {
                        "benchmark": name,
                        "code": c,
                        "year": year,
                        "index_change": change,
                        "comparator_change": value - float(old),
                        "pillar_contributions": contributions,
                    }
                )
    case_comparisons = {}
    for c in cases:
        if c.get("composite_change") is None:
            continue
        row = hdi.get(c["code"], {})
        values = [row.get(f"hdi_{c[key]}") for key in ("from", "to")]
        if any(x in ("", "..", None) for x in values):
            continue
        first, last = map(float, values)
        change = c["composite_change"]
        sign = (
            "Flat"
            if abs(last - first) < 1e-9 or abs(change) < 1e-9
            else directions(0, change, "up" if last > first else "down")
        )
        case_comparisons[c["id"]] = {
            "hdi_levels": [first, last],
            "status": sign,
            "iso3": c["code"],
            "years": [c["from"], c["to"]],
        }
    return {
        "hdi_input": source,
        "case_comparisons": case_comparisons,
        "levels": {
            name: {"pairs": len(v), "pearson": correlation(*zip(*v))}
            for name, v in pairs.items()
        },
        "annual_change_signs": summary,
        "disagreements": disagreements,
    }


def publish(read, stage, manifest, catalog_path=CATALOG):
    catalog = json.loads(catalog_path.read_bytes())
    if (
        Counter(c["era"] for c in catalog) != {"Modern": 15, "Historical": 15}
        or len({c["id"] for c in catalog}) != 30
    ):
        raise ValueError("Expected 30 distinct reviewed case studies")
    root_data, root_sha = read("index_progress")
    root = {
        (r["support_id"], r["start_year"]): r
        for r in root_data["observations"]
        if not r["attributes"].get("historical_pillar")
    }
    cached = lru_cache(maxsize=4)(read)
    results = []
    for case in catalog:
        data, sha = cached(case["metric"])
        results.append(case_result(case, data, root, sha))
    mortality, mortality_sha = read("child_mortality")
    external = external_checks(root, mortality, results)
    external.update(
        mortality_sha256=mortality_sha,
        mortality_file=next(
            r["data_file"]
            for r in manifest["condition_evidence"]
            if r["metric_id"] == "condition:child_mortality"
        ),
    )
    population = defaultdict(Counter)
    sensitivity = Counter()
    for (code, y), r in root.items():
        region = r["attributes"]["region"].strip()
        group = population[str(y), region]
        residents = r["attributes"]["residents"] or 0
        group.update(territories=1, residents=residents)
        if r["value"] is not None:
            group.update(complete=1, covered=residents)
            if r["attributes"].get("poverty_method") == "provider":
                group.update(provider=1, provider_residents=residents)
        p = root.get((code, y - 1))
        if not comparable(p, r):
            continue
        delta = r["value"] - p["value"]
        changes = [delta]
        for k, v in r["attributes"]["child_levels"].items():
            changes.append(
                0.75 * delta + 0.25 * (v - p["attributes"]["child_levels"][k])
            )
        for k, v in r["attributes"]["omission_levels"].items():
            changes.append(v - p["attributes"]["omission_levels"][k])
        for key, level in r["attributes"].get("alternative_levels", {}).items():
            changes.append(level - p["attributes"]["alternative_levels"][key])
        low, high = min(changes), max(changes)
        label = (
            "Clear gain"
            if low >= SMALL
            else "Clear loss"
            if high <= -SMALL
            else "Small under all tests"
            if max(abs(low), abs(high)) < SMALL
            else "Sensitive"
        )
        sensitivity[label] += 1
    report = {
        "version": "index-validation-v1",
        "case_catalog": artifact_record(catalog_path),
        "score_sha256": root_sha,
        "threshold_points": SMALL,
        "annual_changes": sensitivity,
        "cases": results,
        "benchmarks": external,
        "coverage": [
            dict(year=int(y), region=r, **v) for (y, r), v in sorted(population.items())
        ],
    }
    write_json(stage / REPORT, report)
    manifest["pillar_index"]["validation_file"] = REPORT
