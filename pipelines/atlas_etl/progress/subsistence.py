"""Derive a food-provisioning category from five source-coded dependence bands."""

import re
from collections import defaultdict

from ..conditions.common import astronomical, dataset, finish, observation

ACTIVITIES = {
    "EA001": "Gathering",
    "EA002": "Hunting",
    "EA003": "Fishing",
    "EA004": "Animal husbandry",
    "EA005": "Agriculture",
}


def derive(rows, supports, source, output):
    groups = defaultdict(dict)
    undated = []
    for row in rows:
        var = row["Var_ID"]
        if var not in ACTIVITIES:
            continue
        if not row["year"]:
            undated.append(row["ID"])
            continue
        key = (row["Soc_ID"], row["year"], row["sub_case"])
        if var in groups[key]:
            raise ValueError(f"Repeated subsistence activity in {key}")
        groups[key][var] = row
    labels = {key: name + " above half" for key, name in ACTIVITIES.items()}
    labels.update(
        mixed="Several activities, each below half",
        ambiguous="Reported bands cross the majority threshold",
    )
    data = dataset(
        "food_provisioning",
        "Main source of subsistence",
        "documented dependence band",
        "economics",
        "Five Ethnographic Atlas variables describe how the sampled community obtained subsistence. "
        "The majority category requires a reported lower bound above 50%. Food quantity, household access and nutritional adequacy require additional evidence.",
        [source],
        category_labels=labels,
    )
    used = set()
    for (sid, year, subcase), facets in groups.items():
        evidence = {}
        for key, row in facets.items():
            bounds = re.fullmatch(r"(\d+)-(\d+)%", row["Value"])
            if not bounds and not row["Code_ID"].endswith("-NA"):
                raise ValueError(f"Unexpected source category {row['Code_ID']}")
            evidence[key] = {
                "row": row["ID"],
                "source_code": row["Code_ID"],
                "source_value": row["Value"],
                "bounds": list(map(int, bounds.groups())) if bounds else None,
                "references": row["Source"],
                "source_coded_data": row["source_coded_data"],
            }
        bands = {key: r["bounds"] for key, r in evidence.items() if r["bounds"] is not None}
        category = None
        status = "unknown"
        if len(bands) == len(ACTIVITIES):
            majority = [key for key, (low, _) in bands.items() if low > 50]
            if len(majority) > 1:
                status = "disputed"
            elif majority or max(hi for _, hi in bands.values()) < 50:
                category = majority[0] if majority else "mixed"
                status = "known"
            else:
                category, status = "ambiguous", "uncertain"
        ids = [e["row"] for e in evidence.values()]
        used.add(sid)
        data["observations"].append(
            observation(
                "food:" + ids[0],
                sid,
                astronomical(int(year)),
                None,
                source["id"],
                "cldf/data.csv::IDs=" + ",".join(ids),
                category=category,
                status=status,
                evidence_kind="atlas_inference",
                attributes=dict(subcase=subcase, source_year=year, source_bands=evidence),
                derivation=dict(
                    id="ea-food-provisioning-v1",
                    version="1.0",
                    input_ids=ids,
                    parameters=dict(
                        source_sha256=source["artifact"]["sha256"], majority_threshold=50
                    ),
                    rationale="All five activity bands must refer to one dated subcase. A band spanning 50 percent leaves the majority unresolved.",
                ),
            )
        )
    data["supports"] = [supports[s] for s in sorted(used)]
    data["transform"]["parameters"] = dict(
        activities=ACTIVITIES, undated_ids=undated, source=source["artifact"]
    )
    return finish(data, output)
