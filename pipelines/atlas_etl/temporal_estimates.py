"""Small, bounded scalar interpolation with inspectable endpoint lineage."""

from __future__ import annotations

import math
from collections import defaultdict


VERSION = "1.0.0"
# Conservative breaks in territorial identity. Exact source observations remain
# available on both sides; Atlas does not construct a bridge across these dates.
SUPPORT_BREAKS = {
    "BGD": [1971], "PAK": [1971], "DEU": [1990], "YEM": [1990],
    "RUS": [1991], "UKR": [1991], "BLR": [1991], "ARM": [1991],
    "AZE": [1991], "GEO": [1991], "KAZ": [1991], "KGZ": [1991],
    "TJK": [1991], "TKM": [1991], "UZB": [1991], "MDA": [1991],
    "EST": [1991], "LVA": [1991], "LTU": [1991], "ETH": [1993],
    "ERI": [1993], "CZE": [1993], "SVK": [1993], "SRB": [1992, 2006, 2008],
    "MNE": [2006], "XKX": [2008], "SDN": [2011], "SSD": [2011], "TLS": [2002],
}


def interpolate(rows: list[dict], *, value_field: str, method: str, max_gap: int,
                source_release_id: str, artifact_id: str, artifact_sha256: str,
                metric_id: str) -> list[dict]:
    """Generate only internal absent/unknown years in one pinned source series.

    Caller supplies a reviewed metric and support contract. This is not a generic
    permission to impute categories, incomparable surveys or explicit absences.
    Duplicate years stop that series; source observations are never modified.
    """
    if method not in {"linear", "log_linear"} or not 2 <= max_gap <= 5:
        raise ValueError("Unreviewed interpolation policy")
    by_code: dict[str, list[dict]] = defaultdict(list)
    for row in rows:
        by_code[row["code"]].append(row)
    output = []
    for code, series in sorted(by_code.items()):
        source_years = {row["year"]: row for row in series}
        if len(source_years) != len(series):
            continue
        known = sorted((row for row in series if row["status"] == "known" and row[value_field] is not None), key=lambda row: row["year"])
        for left, right in zip(known, known[1:]):
            gap = right["year"] - left["year"]
            if gap <= 1 or gap > max_gap or any(left["year"] < split <= right["year"] for split in SUPPORT_BREAKS.get(code, [])):
                continue
            a, b = left[value_field], right[value_field]
            if not all(math.isfinite(value) for value in (a, b)) or (method == "log_linear" and min(a, b) <= 0):
                continue
            if any(source_years.get(year, {}).get("status", "unknown") != "unknown" for year in range(left["year"] + 1, right["year"])):
                continue
            endpoints = [{"id": f"{source_release_id}:{metric_id}:{code}:{row['year']}",
                          "year": row["year"], "value": row[value_field],
                          "original_record_locator": row["original_record_locator"]} for row in (left, right)]
            for year in range(left["year"] + 1, right["year"]):
                weight = (year - left["year"]) / gap
                value = a * (1 - weight) + b * weight if method == "linear" else math.exp(math.log(a) * (1 - weight) + math.log(b) * weight)
                output.append({"code": code, "year": year, "value": value,
                    "lineage": {"method": method, "version": VERSION, "source_release_id": source_release_id,
                        "source_artifact_id": artifact_id, "source_artifact_sha256": artifact_sha256,
                        "endpoints": endpoints, "parameters": {"right_weight": weight, "max_gap_years": max_gap,
                            "support_id": code, "metric_id": metric_id, "extrapolation": False},
                        "assumption": "Smooth change between nearby compatible source endpoints; intervening shocks are not reconstructed; no confidence bounds inferred."}})
    return output
