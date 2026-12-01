"""Audit public LIS aggregate coverage without republishing its observations."""

import csv
import json
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median

from ..core import artifact_record

LOCK = Path("data/registry/lis-poverty-review-lock.json")


def profile(panel):
    lock = json.loads(LOCK.read_bytes())
    paths = {}
    for name, item in lock["artifacts"].items():
        path = Path(item["path"])
        if artifact_record(path) != {k: item[k] for k in ("bytes", "sha256")}:
            raise ValueError(f"LIS candidate checksum mismatch for {name}")
        paths[name] = path
    meta = json.loads(paths["metadata"].read_bytes())
    if (
        meta["shortName"]
        != "poverty_gap_index__poverty_line_3__welfare_type_dhi__equivalence_scale_per_capita"
        or meta["unit"] != "%"
    ):
        raise ValueError("LIS candidate has a different welfare definition")
    overlaps, differences = Counter(), defaultdict(list)
    missing_latest, keys = [], set()
    latest = max(panel["years"], key=int)
    with paths["data"].open(newline="") as stream:
        reader = csv.DictReader(stream)
        for row in reader:
            code, year = row["Code"], row["Year"]
            percent = float(row["Poverty gap index - $3 a day (after tax)"])
            if (code, year) in keys or not 0 <= percent <= 100:
                raise ValueError("Invalid or duplicate LIS aggregate")
            keys.add((code, year))
            entity = panel["years"].get(year, {}).get(code)
            if entity is None:
                continue
            obs = entity["raw"].get("poverty", {})
            basis = obs.get("basis", "missing")
            overlaps[basis] += 1
            if basis == "survey":
                differences[obs["welfare_type"]].append(
                    abs(percent - 100 * obs["value"])
                )
            elif year == latest and basis == "missing":
                missing_latest.append(code)
    return {
        "source": lock,
        "total_rows": len(keys),
        "panel_overlap": dict(overlaps),
        "last_panel_year": int(latest),
        "missing_with_lis_survey": sorted(missing_latest),
        "matched_survey_difference": {
            k: {"n": len(v), "median_absolute_difference_pp": median(v)}
            for k, v in differences.items()
        },
    }


if __name__ == "__main__":
    from ..acquire_economic_sources import fetch

    for item in json.loads(LOCK.read_bytes())["artifacts"].values():
        path = Path(item["path"])
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            fetch(item["download_url"], path)
        if artifact_record(path)["sha256"] != item["sha256"]:
            raise SystemExit(f"Changed LIS release input: {path}")
