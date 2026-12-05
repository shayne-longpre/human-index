"""Audit what the resident-conditions composite predicts on comparable populations."""

import csv
import io
import json
import zipfile
from collections import Counter, defaultdict
from pathlib import Path
from statistics import correlation, mean

from ..conditions.common import number
from ..core import artifact_record, write_json
from . import case_studies, reviewed_inputs, site_review

METHOD = "resident-conditions-validation-v2"


def sign_check(delta, reference):
    if min(abs(delta), abs(reference)) < 1e-9:
        return "flat"
    return "same" if delta * reference > 0 else "opposite"


def latest_benchmark(root, lock):
    with Path(lock["path"]).open(encoding="latin-1", newline="") as f:
        rows = list(csv.DictReader(f))
    lookup = {r["iso3"]: r for r in rows}
    if len(lookup) != len(rows):
        raise ValueError("Duplicate HDI support")
    levels = []
    trends = {str(n): Counter() for n in [1, 5]}
    for (code, t), r in root.items():
        hdi = lookup.get(code, {})
        v = number(hdi.get(f"hdi_{t}"))
        if r["value"] is None or v is None:
            continue
        if t == 2023:
            levels.append((r["value"], v))
        for n in (1, 5):
            first = root.get((code, t - n))
            earlier = number(hdi.get(f"hdi_{t - n}"))
            if earlier is not None and case_studies.comparable(first, r):
                trends[str(n)][
                    sign_check(r["value"] - first["value"], v - earlier)
                ] += 1
    return {
        "source": lock,
        "level_year": 2023,
        "level_pairs": len(levels),
        "pearson": correlation(*zip(*levels, strict=True)),
        "change_directions": trends,
    }


def food_benchmark(root, locks):
    """Compare nonoverlapping native three-year periods, requiring a matched score in each year."""
    with Path(locks["iso_dictionary"]["path"]).open() as f:
        codes = {int(r["iso3n"]): r["iso3c"] for r in csv.DictReader(f) if r["iso3n"]}
    periods = {"2016-2018": (2016, 2018), "2021-2023": (2021, 2023)}
    matched = {p: {} for p in periods}
    with zipfile.ZipFile(locks["faostat_fs"]["path"]) as z:
        name = "Food_Security_Data_E_All_Data_(Normalized).csv"
        with io.TextIOWrapper(z.open(name), encoding="utf-8-sig") as stream:
            for line, r in enumerate(csv.DictReader(stream), 2):
                period = r["Year"]
                if (
                    period not in periods
                    or r["Item Code"] != "210091"
                    or r["Element Code"] != "6121"
                    or r["Flag"] not in ("A", "E")
                ):
                    continue
                code = codes.get(int(r["Area Code (M49)"].lstrip("'")))
                a, b = periods[period]
                rows = [root.get((code, t)) for t in range(a, b + 1)]
                if any(x is None or x["value"] is None for x in rows) or not r["Value"]:
                    continue
                if code in matched[period] or r["Unit"] != "%":
                    raise ValueError("Duplicate or incommensurate FAOSTAT prevalence")
                matched[period][code] = {
                    "index_mean": mean(x["value"] for x in rows),
                    "food_insecurity_pct": float(r["Value"]),
                    "score_ids": [x["id"] for x in rows],
                    "native_locator": f"{name}:row-{line}",
                    "flag": r["Flag"],
                }
    a, b = periods
    signs = Counter()
    comparisons = {}
    for code in sorted(matched[a].keys() & matched[b].keys()):
        rows = [root[code, t] for p in periods.values() for t in range(p[0], p[1] + 1)]
        if not all(case_studies.comparable(rows[0], r) for r in rows):
            continue
        before, after = matched[a][code], matched[b][code]
        index_change = after["index_mean"] - before["index_mean"]
        hardship_change = after["food_insecurity_pct"] - before["food_insecurity_pct"]
        status = sign_check(index_change, -hardship_change)
        signs[status] += 1
        comparisons[code] = status
    latest = list(matched[b].values())
    return {
        "source": locks["faostat_fs"],
        "iso_dictionary_sha256": locks["iso_dictionary"]["sha256"],
        "periods": matched,
        "level_pairs": len(latest),
        "latest_period": b,
        "pearson": correlation(
            [v["index_mean"] for v in latest],
            [v["food_insecurity_pct"] for v in latest],
        ),
        "comparisons": comparisons,
        "change_directions": signs,
    }


def supporting(metric, dataset, digest, ids):
    by_id = {r["id"]: r for r in dataset["observations"]}
    return {
        "metric": metric,
        "unit": dataset["unit"],
        "sha256": digest,
        "records": [case_studies.endpoint(by_id[i]) for i in ids],
    }


def historical_overlap(observations, first=-9999, last=1500):
    """Count simultaneous evidence on an identical native support, using half-open years."""
    changes = defaultdict(lambda: defaultdict(Counter))
    anchors = {
        y: Counter()
        for y in (-9999, -4999, -2999, -999, 1, 1000, 1500)
        if first <= y <= last
    }
    for r in observations:
        pillar = r["attributes"].get("historical_pillar")
        if not pillar or r["status"] != "known":
            continue
        start = max(first, r["start_year"])
        stop = min(last + 1, r["end_year_exclusive"])
        if start < stop:
            events = changes[r["support_id"]]
            events[start][pillar] += 1
            events[stop][pillar] -= 1
    maximum = Counter()
    for events in changes.values():
        active = Counter()
        best = 0
        for year in sorted(events.keys() | anchors.keys()):
            active.update(events.get(year, {}))
            count = sum(v > 0 for v in active.values())
            best = max(best, count)
            if year in anchors and count:
                anchors[year][count] += 1
        maximum[best] += 1
    return {
        "first": first,
        "last": last,
        "supports": len(changes),
        "maximum_simultaneous_pillars": {i: maximum[i] for i in (1, 2, 3)},
        "anchor_years": {
            year: {i: counts[i] for i in (1, 2, 3)} for year, counts in anchors.items()
        },
        "rule": "Known contextual records in the released composite overview, identical source-qualified support ID and overlapping native dates. Counts describe coverage of topics. Periods can be broad and the evidence can describe different aspects of life.",
    }


def attach_regional_context(case, read):
    link = case["regional_context"]
    local, _ = read(case["metric"])
    (site,) = (r for r in local["observations"] if r["id"] in case["ids"])
    if site["support_id"] != link["site_support"] or site["status"] != "known":
        raise ValueError("The reviewed site no longer matches the local evidence")
    start = max(site["start_year"], case["from"])
    stop = min(site["end_year_exclusive"], case["to"] + 1)
    for ref in link["records"]:
        layer, sha = read(ref["metric"])
        (row,) = (r for r in layer["observations"] if r["id"] == ref["id"])
        if row["support_id"] != link["regional_support"] or row["status"] != "known":
            raise ValueError("Changed regional evidence in " + ref["id"])
        ref.update(
            case_studies.endpoint(row),
            label=layer["label"],
            unit=layer["unit"],
            sha256=sha,
        )
        start, stop = (
            max(start, row["start_year"]),
            min(stop, row["end_year_exclusive"]),
        )
    if start >= stop:
        raise ValueError("Site and region have no shared period")
    link.update(
        overlap=[start, stop - 1],
        method="dated-site-within-region-v1",
        population_transfer=False,
        site_sha256=case["sha256"],
    )


def augment(read, read_file, stage, manifest, locks, panel):
    path = stage / case_studies.REPORT
    report = json.loads(path.read_bytes())
    root_data, sha = read("index_progress")
    root = {
        (r["support_id"], r["start_year"]): r
        for r in root_data["observations"]
        if not r["attributes"].get("historical_pillar")
    }
    annual = Counter()
    for (code, t), r in root.items():
        first = root.get((code, t - 1))
        if not case_studies.comparable(first, r):
            continue
        delta = r["value"] - first["value"]
        for name, level in r["attributes"]["alternative_levels"].items():
            annual[
                name
                + "_"
                + sign_check(
                    delta, level - first["attributes"]["alternative_levels"][name]
                )
            ] += 1
    review = {
        "method": METHOD,
        "root_sha256": sha,
        "reference_hdi": latest_benchmark(root, locks["hdro_2026"]),
        "food_security": food_benchmark(root, locks),
        "alternative_directions": annual,
        "territorial_decisions": artifact_record(reviewed_inputs.DECISIONS),
        "native_evidence_lock": artifact_record(site_review.LOCK),
        "historical_overlap": historical_overlap(root_data["observations"]),
        "poverty_span_check": {
            "min_observations": 30,
            "min_territories": 10,
            "max_mae_pp": 1,
            "max_p90_pp": 3,
            "years_apart": [6, 8],
            "results": panel["poverty_validation"]["longer_spans"],
        },
    }
    # Coverage by missing input and as the sole remaining input. Preserve overlapping reasons.
    missing = Counter()
    alone = Counter()
    pop = Counter()
    for (code, t), r in root.items():
        if t == 2023:
            reasons = r["attributes"]["missing_inputs"]
            missing.update(reasons)
            if len(reasons) == 1:
                alone.update(reasons)
                pop[reasons[0]] += r["attributes"]["residents"] or 0
    review["remaining_2023"] = [
        {
            "signal": k,
            "missing": n,
            "only_gap": alone[k],
            "residents_if_resolved": pop[k],
        }
        for k, n in missing.most_common()
    ]
    for c in report["cases"]:
        if "regional_context" in c:
            attach_regional_context(c, read)
        if c.get("composite_change") is not None:
            first = root[c["code"], c["from"]]
            last = root[c["code"], c["to"]]
            c["alternative_changes"] = {
                k: v - first["attributes"]["alternative_levels"][k]
                for k, v in last["attributes"]["alternative_levels"].items()
            }
        if c["id"] == "london":
            metric, rid = "east_smithfield_sample", "london:east-smithfield"
            data, digest = read(metric)
            c["supporting"] = supporting(metric, data, digest, [rid])
            c["reason"] = data["observations"][0]["attributes"]["statement"]
        if c["id"] == "ukr":
            f = "conflict/ucdp-cy-26.1.json"
            rows = [
                r
                for r in read_file(f)["rows"]
                if r["country_id"] == 369 and r["year"] in (c["from"], c["to"])
            ]
            rows.sort(key=lambda r: r["year"])
            if [r["year"] for r in rows] != [c["from"], c["to"]] or any(
                r["country"] != "Ukraine" for r in rows
            ):
                raise ValueError("Ambiguous Ukrainian conflict records")
            c["source_counts"] = {
                "artifact": f,
                **manifest["artifacts"][f],
                "unit": "UCDP best recorded organized-violence deaths",
                "records": [
                    {
                        "year": r["year"],
                        "value": r["cumulative_total_deaths_in_orgvio_best"],
                        "locator": r["original_record_locator"],
                    }
                    for r in rows
                ],
            }
            c["reason"] = (
                "UCDP documents a sharp rise in recorded deaths. Coverage of the resident denominator during occupation and displacement remains unresolved."
            )
        if c["id"] == "yem":
            c["reason"] = (
                "Constant-PPP GDP per resident is missing at both endpoints and comparable poverty depth is missing in 2019. The component ranges retain those weights."
            )
            layer, _ = read("index_material")
            c["endpoint_ranges"] = [
                r["attributes"]["missing_weight_bounds"]
                for r in sorted(
                    (
                        r
                        for r in layer["observations"]
                        if r["support_id"] == "YEM"
                        and r["start_year"] in (c["from"], c["to"])
                    ),
                    key=lambda r: r["start_year"],
                )
            ]
        if c["id"] == "idn":
            c["reason"] = (
                "The national headcount measures how many people fall below a national line. The Atlas gap measures the average shortfall from the international $3 line across all surveyed residents. The two can move in different directions."
            )
    report["proxy_review"] = review
    report["version"] = METHOD
    write_json(path, report)
