"""Broad historical categories retain source scope and never enter the territorial score."""

import json
from collections import defaultdict
from pathlib import Path

from ..conditions.common import dataset, finish, observation
from ..core import artifact_record
from ..progress.life_bands import EDGES, band
from ..progress.model import YEARS
from .recipe import HISTORICAL

FIELDS = {
    "elite status is hereditary": (
        "equinox_hereditary",
        "Inheritance of elite status",
        "rights",
        "source code",
        "Seshat codes whether elite status was hereditary. Other forms of inequality and individual mobility require separate evidence.",
    ),
    "Professional Lawyers": (
        "equinox_lawyers",
        "Professional legal advocates",
        "rights",
        "source code",
        "Presence or absence of specialist lawyers in the source polity. Affordability and effective remedies remain unknown.",
    ),
    "irrigation systems": (
        "equinox_irrigation",
        "Irrigation infrastructure",
        "economics",
        "source code",
        "Documented irrigation systems within the polity and period. Household access and food intake are separate outcomes.",
    ),
    "food storage sites": (
        "equinox_storage",
        "Food storage sites · Equinox",
        "economics",
        "source code",
        "Source-coded storage sites. This indicates provisioning infrastructure at the documented scale.",
    ),
}
PRESENCE = {
    "present": True,
    "inferred present": True,
    "absent": False,
    "inferred absent": False,
}
ANNOTATIONS = [
    Path("data/decisions/athens-assembly-409-bce.json"),
    Path("data/decisions/nippur-manumission.json"),
]


def paired(read, out, slug, label, domain, facets, names):
    inputs = [read(k) for k in facets]
    result = dataset(
        slug,
        label,
        "institutional setting",
        domain,
        f"Paired historical evidence for {names[0]} and {names[1]} on the same polity and source date. "
        "A period code describes the sampled setting. Household experiences and annual transitions are unknown.",
        inputs[0][0]["sources"],
        category_labels={
            "both": f"Both {names[0]} and {names[1]}",
            "first": f"Only {names[0]} coded present",
            "second": f"Only {names[1]} coded present",
            "neither": "Both features coded absent",
            "at_least_first": f"{names[0].capitalize()} coded present · {names[1]} unresolved",
            "at_least_second": f"{names[1].capitalize()} coded present · {names[0]} unresolved",
        },
    )
    tables = []
    for data, _ in inputs:
        groups = defaultdict(list)
        for r in data["observations"]:
            if r["start_year"] < YEARS.start:
                groups[r["support_id"]].append(r)
        tables.append(groups)
    supports = {s["id"]: s for data, _ in inputs for s in data["supports"]}
    used = set()

    def scope(row):
        return row["start_year"], row["end_year_exclusive"], row["temporal_basis"]

    keys = {
        (True, True): "both",
        (True, False): "first",
        (False, True): "second",
        (False, False): "neither",
        (True, None): "at_least_first",
        (None, True): "at_least_second",
    }
    for sid in sorted(tables[0].keys() | tables[1].keys()):
        spans = {scope(r) for table in tables for r in table[sid]}
        for span in sorted(spans):
            overlaps = [
                [
                    r
                    for r in t[sid]
                    if r["start_year"] < span[1] and r["end_year_exclusive"] > span[0]
                ]
                for t in tables
            ]
            if any(
                len(group) > 1 or (group and scope(group[0]) != span)
                for group in overlaps
            ):
                continue
            # An unknown facet permits a one-sided positive claim. It cannot support a negative one.
            components = [group[0] if group else None for group in overlaps]
            states = tuple(
                PRESENCE.get(r["category"]) if r and r["status"] == "known" else None
                for r in components
            )
            key = keys.get(states)
            if not key:
                continue
            inputs_here = [r for r in components if r]
            used.add(sid)
            result["observations"].append(
                observation(
                    slug + ":" + ":".join(r["id"] for r in inputs_here),
                    sid,
                    span[0],
                    None,
                    inputs_here[0]["source_id"],
                    " + ".join(r["original_record_locator"] for r in inputs_here),
                    end_year_exclusive=span[1],
                    temporal_basis=span[2],
                    evidence_kind="atlas_inference",
                    category=key,
                    status="known",
                    attributes={
                        "source_codes": [
                            r["category"] if r else None for r in components
                        ],
                        "source_status": [
                            r["status"] if r else "no record" for r in components
                        ],
                        "source_inferred": any(
                            "inferred" in (r["category"] or "") for r in inputs_here
                        ),
                        "method": result["definition"],
                    },
                    derivation={
                        "id": slug,
                        "version": "1.0",
                        "input_ids": [r["id"] for r in inputs_here],
                        "parameters": {
                            "input_files": {k: h for k, (_, h) in zip(facets, inputs)}
                        },
                        "rationale": "Stable codes must share one support and date scope. A single positive code establishes only that feature when the other is unresolved.",
                    },
                )
            )
    result["supports"] = [supports[s] for s in used]
    return finish(result, out)


def life_bands(read, out):
    data, fingerprint = read("historical_life")
    rows = [
        r
        for r in data["observations"]
        if r["start_year"] <= 0
        and r["status"] == "known"
        and (
            r["value"] is not None
            or (
                r.get("lower") is not None
                and r.get("upper") is not None
                and band(r["lower"]) == band(r["upper"])
            )
        )
    ]
    result = dataset(
        "ancient_life_band",
        "Life expectancy in BCE study populations",
        "years at birth",
        "health",
        "Published life-table reconstructions grouped into age bands. Each estimate describes the source study population and its demographic assumptions.",
        [s for s in data["sources"] if s["id"] in {r["source_id"] for r in rows}],
        category_labels={band(v): band(v) for v in EDGES[:-1]},
    )
    result["supports"] = [
        s for s in data["supports"] if s["id"] in {r["support_id"] for r in rows}
    ]
    for r in rows:
        result["observations"].append(
            {
                **r,
                "id": "band:" + r["id"],
                "value": None,
                "category": band(r["value"] if r["value"] is not None else r["lower"]),
                "evidence_kind": "atlas_inference",
                "attributes": {
                    **r["attributes"],
                    "source_value_years": r["value"],
                    "source_range_years": [r.get("lower"), r.get("upper")],
                    "method": r["attributes"].get(
                        "assumption", "Source study population and period retained."
                    ),
                },
                "derivation": {
                    "id": "source-life-band",
                    "version": "1.0",
                    "input_ids": [r["id"]],
                    "parameters": {"edges": EDGES, "source_sha256": fingerprint},
                    "rationale": "The point or both endpoints of the reported range occupy one band. Preserve the source date and bounds.",
                },
            }
        )
    return finish(result, out)


def witness(path, out):
    a = json.loads(path.read_text())
    src = {
        "id": a["id"],
        "registry_id": a["registry_id"],
        "label": a["publisher"],
        "citation": a["edition"],
        "license": a["terms"],
        "url": a["url"],
        "artifact": artifact_record(path),
    }
    d = dataset(
        a["slug"],
        a["label"],
        a["unit"],
        "rights",
        a["statement"],
        [src],
        category_labels={"documented": a["category"]},
    )
    d["supports"] = [
        {
            "id": a["support"],
            "label": a["place"],
            "kind": "historical_place",
            "point": a["point"],
            "placement_note": a["placement"],
        }
    ]
    d["observations"] = [
        observation(
            a["observation"],
            a["support"],
            a["start_year"],
            None,
            a["id"],
            a["locator"],
            end_year_exclusive=a["end_year_exclusive"],
            temporal_basis=a["basis"],
            category="documented",
            status="known",
            evidence_kind="atlas_inference",
            attributes={
                k: a[k]
                for k in (
                    "statement",
                    "method",
                    "date_label",
                    "chronology_url",
                    "chronology_citation",
                )
                if k in a
            },
            derivation={
                "id": "dated-document-witness",
                "version": "1.0",
                "input_ids": [a["locator"]],
                "parameters": {"annotation_sha256": src["artifact"]["sha256"]},
                "rationale": a["method"],
            },
        )
    ]
    return finish(d, out)


# Only direct categories and published study reconstructions enter the overview.
# High-volume isotope and stature samples keep their own units and viewing windows.
OVERVIEW = {
    "rights": [
        "assembly_decree",
        "manumission_tablet",
        "equinox_hereditary",
        "equinox_lawyers",
        "oversight_profile",
        "justice_setting",
        "babylon_law",
        "ea070",
    ],
    "material": ["provisioning_profile", "equinox_water", "food_provisioning"],
    "quality": [
        "ancient_life_band",
        "life_band_inference",
        "registered_deaths_sweden",
        "caries_people",
    ],
}


def attach_context(
    data, key, read, overview=OVERVIEW, participation_context=False, drilldowns=None
):
    if key == "progress":
        groups = overview
    elif key in overview:
        groups = {key: overview[key]}
    elif key == "health":
        groups = {"quality": OVERVIEW["quality"]}
    elif key == "life":
        groups = {"quality": ["ancient_life_band", "life_band_inference"]}
    elif key == "water":
        groups = {"material": ["equinox_water"]}
    elif key in ("justice", "servitude", "integrity", "equality", "suffrage"):
        groups = {"rights": HISTORICAL[key]}
    elif participation_context and key in ("effective_voice", "participation"):
        groups = {
            "rights": ["assembly_decree", "ea072"]
            if key == "participation"
            else ["assembly_decree"]
        }
    else:
        return
    supports = {s["id"]: s for s in data["supports"]}
    sources = {s["id"]: s for s in data["sources"]}
    for pillar, slugs in groups.items():
        for slug in [*slugs, *(drilldowns or {}).get(key, [])]:
            native, sha = read(slug)
            native_supports = {s["id"]: s for s in native["supports"]}
            native_sources = {s["id"]: s for s in native["sources"]}
            for r in native["observations"]:
                if r["start_year"] >= YEARS.start:
                    continue
                sid = r["support_id"]
                support = f"{r['source_id']}::{sid}"
                supports[support] = {**native_supports[sid], "id": support}
                sources[r["source_id"]] = native_sources[r["source_id"]]
                category = (native.get("category_labels") or {}).get(
                    r.get("category"), r.get("category")
                )
                if category is None and r["value"] is not None:
                    category = f"{r['value']:g} {native['unit']}"
                if (
                    participation_context
                    and category is None
                    and r.get("lower") is not None
                    and r.get("upper") is not None
                ):
                    category = f"{r['lower']:g}–{r['upper']:g} {native['unit']}"
                if drilldowns is not None and category is None:
                    if r.get("lower") is not None:
                        category = f"At least {r['lower']:g} {native['unit']}"
                    elif r.get("upper") is not None:
                        category = f"At most {r['upper']:g} {native['unit']}"
                readable = f"{native['label']} · {category or r['status']}"
                data["observations"].append(
                    {
                        **r,
                        "id": f"context:{slug}:{r['id']}",
                        "support_id": support,
                        "category": readable,
                        "value": None,
                        "lower": None,
                        "upper": None,
                        "attributes": {
                            **r["attributes"],
                            "historical_pillar": pillar,
                            "native_metric": native["metric_id"],
                            "native_id": r["id"],
                            "native_sha256": sha,
                            "native_support": sid,
                            "native_value": r["value"],
                            "native_bounds": [r.get("lower"), r.get("upper")],
                            "statement": r["attributes"].get("statement", readable),
                            "method": r["attributes"].get(
                                "method",
                                r["attributes"].get("assumption", native["definition"]),
                            ),
                        },
                    }
                )
    data["supports"] = list(supports.values())
    data["sources"] = list(sources.values())
