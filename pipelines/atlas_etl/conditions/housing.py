"""Within-site dispersion of residential floor area in the Southwest Asia replication archive."""

import csv
import json
from collections import defaultdict
from pathlib import Path
from statistics import median

from ..acquire_economic_sources import acquire_files
from ..core import artifact_record
from .common import astronomical, dataset, finish, number, observation

LOCK = Path("data/registry/housing-source-lock.json")
SLUG = "housing_area_gini"
SOURCE = "chelazzi_lawrence_housing"
GLOBAL = "gini_project_site_level"
LABEL = "Within-settlement housing inequality"
METHOD = "southwest-asia-residential-area-gini"
DEFINITION = (
    "Gini coefficient of measured residential floor areas within one dated site phase. "
    "Zero means equal areas. Larger values mean greater differences in floor space. "
    "Excavation coverage, building use and household size affect the interpretation."
)


def corrected_gini(areas):
    """DescTools' finite-sample correction, expressed over the ordered floor areas."""
    n = len(areas)
    if n < 5:
        return None
    if min(areas) <= 0:
        raise ValueError("Expected positive measured areas")
    return sum((2 * i - n - 1) * a for i, a in enumerate(sorted(areas), 1)) / (
        (n - 1) * sum(areas)
    )


def add_phase(data, sid, records, source):
    row = records[0][1]
    # The published Section 5 grouping adds these site attributes. A split would
    # make silently aggregating by the site-phase ID scientifically incorrect.
    stable = (
        "Site",
        "SitePhase",
        "SitePeriod",
        "BeginSite",
        "EndSite",
        "Latitude",
        "Longitude",
        "Subarea",
        "TotalArea",
        "TypeOfPolity",
    )
    if not sid or any(r[k] != row[k] for _, r in records for k in stable):
        raise ValueError(f"Inconsistent site-phase identity or dating in {sid}")
    site_area = number(row["TotalArea"])
    references = []
    buildings = []
    areas = []
    for i, r in records:
        area = number(r["TotalAreaHouse"])
        included = (
            site_area is not None and site_area > 0 and area is not None and area > 0
        )
        if included:
            areas.append(area)
        citations = []
        for field in ("Ref1", "Ref2", "citation1", "citation2"):
            ref = r[field].strip()
            if ref in ("", "NA"):
                continue
            if ref not in references:
                references.append(ref)
            ix = references.index(ref)
            if ix not in citations:
                citations.append(ix)
        buildings.append(
            {
                "csv_record": i,
                "structure_id": r["StructureID"],
                "house_id": r["house_id"],
                "type": r["Housetypedesc"],
                "area_m2": area,
                "included": included,
                "reference_indices": citations,
            }
        )
    lo, hi = (astronomical(int(row[k])) for k in ("BeginSite", "EndSite"))
    if hi < lo:
        raise ValueError(f"Reversed site-phase dates in {sid}")
    val = corrected_gini(areas)
    why = (
        "Settlement area is missing or nonpositive."
        if site_area is None or site_area <= 0
        else "Fewer than five eligible buildings in this phase."
        if val is None
        else None
    )
    data["supports"].append(
        {
            "id": sid,
            "label": row["Site"] + " · " + row["SitePhase"],
            "kind": "archaeological_site_phase",
            "point": [round(float(row[k]), 1) for k in ("Longitude", "Latitude")],
            "placement_note": "Approximate study location rounded to 0.1 degree. The sample covers measured buildings in the stated phase.",
        }
    )
    attributes = {
        "site": row["Site"],
        "source_site_phase_id": sid,
        "source_phase": row["SitePhase"],
        "subarea": row["Subarea"],
        "source_site_area_ha": site_area,
        "buildings": buildings,
        "references": references,
        "eligible_buildings": len(areas),
        "median_area_m2": median(areas) if areas else None,
        "source_dates_bce_ce": [int(row["BeginSite"]), int(row["EndSite"])],
        "statement": why
        or "The difference in floor space describes the measured buildings in this phase.",
    }
    data["observations"].append(
        observation(
            f"housing:{sid}",
            sid,
            lo,
            val,
            SOURCE,
            f"dataset.csv :: site_id={sid}",
            end_year_exclusive=hi + 1,
            temporal_basis="period_summary",
            evidence_kind="atlas_calculation",
            attributes=attributes,
            derivation={
                "id": METHOD,
                "version": "1.0",
                "input_ids": [f"dataset.csv#record={i}" for i, _ in records],
                "parameters": {
                    "site_id": sid,
                    "min_buildings": 5,
                    "unbiased": True,
                    "input_sha256": source["artifact"]["sha256"],
                },
                "rationale": "Apply the replication study’s positive area filters and finite-sample Gini within its site-phase grouping. Each input retains its inclusion status.",
            },
        )
    )


def derive(out):
    lock = json.loads(LOCK.read_text())
    files = lock["files"]
    for item in files.values():
        if artifact_record(Path(item["path"])) != {
            k: item[k] for k in ("bytes", "sha256")
        }:
            raise ValueError(f"Changed housing input: {item['path']}")
    src = {
        "id": SOURCE,
        "registry_id": SOURCE,
        "label": "Chelazzi & Lawrence · Southwest Asia housing",
        "url": "https://doi.org/" + lock["record"],
        "license": lock["license"],
        "terms_url": lock["terms_url"],
        "retrieved_at": lock["retrieved_on"],
        "citation": "Chelazzi & Lawrence (2026), The emergence of urban scaling in Ancient Southwest Asia. Zenodo 21196798, dataset.csv and main analysis §5. GINI Project contributors and individual excavation sources are identified with the sample.",
        "artifact": {k: files["buildings"][k] for k in ("bytes", "sha256")},
    }
    data = dataset(
        SLUG,
        LABEL,
        "floor-area Gini (0–1)",
        "economics",
        DEFINITION,
        [src],
        display_domain=[0, 1],
    )
    data["transform"] = {
        "id": METHOD,
        "version": "1.0",
        "parameters": {
            "source_lock": artifact_record(LOCK),
            "inputs": files,
            "min_buildings": 5,
            "source_filter": "positive TotalArea and TotalAreaHouse",
            "location_precision_degrees": 0.1,
            "dating": "BeginSite and EndSite, inclusive signed BCE/CE boundaries",
            "intervals": "Point calculation only. No bootstrap confidence intervals published by Atlas.",
        },
    }
    groups = defaultdict(list)
    with Path(files["buildings"]["path"]).open(encoding="latin-1", newline="") as f:
        for record_number, row in enumerate(csv.DictReader(f), 2):
            groups[row["site_id"]].append((record_number, row))
    for sid, records in groups.items():
        add_phase(data, sid, records, src)
    return finish(data, out)


def add_ledger(tree):
    section = next(
        s
        for d in tree["domains"]
        if d["id"] == "material"
        for s in d["subdomains"]
        if s["id"] == "distribution"
    )
    section["indicators"].append(
        {
            "id": SLUG,
            "label": LABEL,
            "metric_id": "condition:" + SLUG,
            "source_ids": [SOURCE, GLOBAL],
            "synthesis": DEFINITION,
            "gap_note": "A site-phase sample measures housing dispersion. Household income, land ownership and population-wide inequality require other evidence.",
            "products": [
                {
                    "source_id": SOURCE,
                    "metric_ids": ["condition:" + SLUG],
                    "release_ids": [],
                    "dataset_ids": [],
                    "acquired": True,
                    "role": "Measured building areas, references, site-phase dates and the sample-corrected Gini for Southwest Asia.",
                },
                {
                    "source_id": GLOBAL,
                    "metric_ids": [],
                    "release_ids": [],
                    "dataset_ids": [],
                    "acquired": False,
                    "role": "Global SiteGiniLevel table of dated residential samples. Includes some of the same Southwest Asian evidence.",
                    "issue": "tDAR requires a free account to download SiteGiniLevel.csv. Verify reuse terms and reconcile overlapping site phases with the regional sample.",
                },
            ],
        }
    )


if __name__ == "__main__":
    acquire_files(json.loads(LOCK.read_text())["files"].values())
