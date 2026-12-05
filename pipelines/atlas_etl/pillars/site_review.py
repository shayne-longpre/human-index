"""Local period evidence from archaeological field studies. No resident score is assigned."""

import json
from pathlib import Path

from ..conditions.common import dataset, finish, observation
from ..core import artifact_record

LOCK = Path("data/registry/index-review-r30-lock.json")
CATALOG = Path("data/decisions/index-case-studies-v2.json")
LAYERS = {
    "archaeological_water": (
        "Archaeological water supply",
        "documented feature",
        "economics",
        "water_infrastructure",
    ),
    "supe_settlement_roles": (
        "Supe Valley settlement hierarchy, inferred minimum",
        "settlement tiers",
        "population",
        "settlement_tiers",
    ),
    "east_smithfield_sample": (
        "East Smithfield plague burial sample",
        "individuals examined",
        "health",
        "life_expectancy",
    ),
}
# Native period ranges are half-open astronomical years. Coordinates place a site reference marker.
RECORDS = [
    (
        "archaeological_water",
        "site-water:indus",
        "Mohenjo-daro",
        [68.14, 27.33],
        -2999,
        -1999,
        "jansen",
        "Chapter 2, pp. 52–56, Water supply (wells)",
        None,
        "present",
        "Brick-lined wells supplied the city. The chapter places the settlement in the third millennium BCE. The individual wells have no annual service dates.",
    ),
    (
        "archaeological_water",
        "site-water:maya",
        "Tikal, Corriental reservoir",
        [-89.62, 17.22],
        -235,
        986,
        "tankersley",
        "Results, Corriental reservoir sediment cores; six calibrated radiocarbon ages",
        None,
        "present",
        "The excavators identify reservoir water storage and filtration. Their approximate 2185–965 calibrated years before 1950 define a study interval.",
    ),
    (
        "supe_settlement_roles",
        "supe:capital-zone",
        "Supe Valley, Caral reference",
        [-77.52, -10.89],
        -2999,
        -1798,
        "shady",
        "Occupation sequence and settlement organization, pp. 12–13, 23–25",
        None,
        None,
        "The excavators distinguish a capital zone from other settlements and identify cities, towns, and villages. Atlas infers at least two functional tiers for the study period. The exact number and the year each formed are unresolved.",
    ),
    (
        "east_smithfield_sample",
        "london:east-smithfield",
        "London, East Smithfield",
        [-0.07, 51.51],
        1349,
        1351,
        "dewitte",
        "Article abstract, East Smithfield cemetery sample",
        337,
        None,
        "The mortality study examined 337 people buried during the epidemic in 1349–1350. This sample has no citywide live-birth or resident exposure denominator.",
    ),
]
LABELS = {"archaeological_water": {"present": "Water infrastructure documented"}}
DRILLDOWNS = {
    "water": ["archaeological_water"],
    "life": ["east_smithfield_sample"],
    "health": ["east_smithfield_sample"],
}


def load_locks():
    locks = json.loads(LOCK.read_bytes())
    for src in locks.values():
        if artifact_record(Path(src["path"])) != {
            k: src[k] for k in ("bytes", "sha256")
        }:
            raise ValueError("Changed source: " + src["id"])
    return locks


def products(out, locks):
    for slug, (label, unit, domain, _) in LAYERS.items():
        rows = [r for r in RECORDS if r[0] == slug]
        sources = []
        for key in dict.fromkeys(r[6] for r in rows):
            s = locks[key]
            sources.append(
                {
                    "id": key,
                    "registry_id": key,
                    "label": s["label"],
                    "citation": s["label"],
                    "license": s["license"],
                    "url": s["download_url"],
                    "retrieved_at": s["retrieved_on"],
                    "artifact": {k: s[k] for k in ("bytes", "sha256")},
                }
            )
        data = dataset(
            slug,
            label,
            unit,
            domain,
            "Local evidence within the publisher’s study period. Each record retains its original unit and source.",
            sources,
        )
        if slug in LABELS:
            data["category_labels"] = LABELS[slug]
        for _, rid, place, point, a, b, source, locator, value, category, note in rows:
            data["supports"].append(
                {
                    "id": rid,
                    "label": place,
                    "kind": "site_sample",
                    "point": point,
                    "placement_note": "Approximate site reference for the study, independent of its spatial extent.",
                }
            )
            data["observations"].append(
                observation(
                    rid,
                    rid,
                    a,
                    value,
                    source,
                    locator,
                    end_year_exclusive=b,
                    temporal_basis="period_summary",
                    category=category,
                    status="known",
                    evidence_kind="source_observation",
                    attributes={"statement": note},
                )
            )
            if slug == "supe_settlement_roles":
                data["observations"][-1].update(
                    lower=2,
                    evidence_kind="atlas_inference",
                    derivation={
                        "id": "documented-settlement-role-minimum",
                        "version": "1",
                        "input_ids": [source + "::" + locator],
                        "parameters": {
                            "source_sha256": locks[source]["sha256"],
                            "required_roles": [
                                "capital zone",
                                "other settled communities",
                            ],
                        },
                        "rationale": note,
                    },
                )
        yield finish(data, out)


def attach_ledger(tree, refs):
    signals = {
        i["id"]: i
        for d in tree["domains"]
        for s in d["subdomains"]
        for i in s["indicators"]
    }
    for slug, (_, _, _, iid) in LAYERS.items():
        ref = refs["condition:" + slug]
        for src in ref["sources"]:
            sid = src["registry_id"]
            signals[iid]["source_ids"].append(sid)
            signals[iid]["products"].append(
                {
                    "source_id": sid,
                    "acquired": True,
                    "metric_ids": [ref["metric_id"]],
                    "dataset_ids": [],
                    "release_ids": [sid],
                    "role": ref["label"] + " · local period evidence",
                }
            )


if __name__ == "__main__":
    from ..acquire_economic_sources import acquire_files

    acquire_files(json.loads(LOCK.read_bytes()).values())
