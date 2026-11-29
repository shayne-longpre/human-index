"""Pair two dated Polaris features to describe the documented justice setting."""

from collections import Counter, defaultdict

from ..conditions.common import dataset, finish, observation

FACETS = ("court", "formal_legal_code")
PRESENCE = {"A": "absent", "IA": "absent", "P": "present", "IP": "present"}
LABELS = {
    "present/present": "Court and formal legal code both coded present",
    "present/absent": "Court coded present and formal legal code coded absent",
    "absent/present": "Formal legal code coded present and court coded absent",
    "absent/absent": "Court and formal legal code both coded absent",
}


def derive(inputs, output):
    datasets = {}
    hashes = {}
    by_polity = defaultdict(lambda: defaultdict(list))
    for facet in FACETS:
        path = f"conditions/r20/seshat_{facet}.json.gzip"
        data = inputs.read(path)
        datasets[facet] = data
        hashes[facet] = inputs.artifacts[path]["sha256"]
        for row in data["observations"]:
            by_polity[row["support_id"]][facet].append(row)

    source = datasets["court"]["sources"]
    if source != datasets["formal_legal_code"]["sources"]:
        raise ValueError("The selected Polaris products cite different editions")
    result = dataset(
        "justice_setting",
        "Historical justice institutions · paired evidence",
        "institutional category",
        "rights",
        "Seshat's codes describe courts and formal legal codes within the same polity and date scope. "
        "Individual access, informal dispute resolution and enforcement remain open questions.",
        source,
        category_labels=LABELS,
    )
    supports = {s["id"]: s for s in datasets["court"]["supports"]}
    used = set()
    exclusions = Counter()
    for sid, facets in by_polity.items():
        for court in facets["court"]:
            start, end = court["start_year"], court["end_year_exclusive"]
            candidates = [
                [
                    r
                    for r in facets[name]
                    if start < r["end_year_exclusive"] and r["start_year"] < end
                ]
                for name in FACETS
            ]
            if any(len(matches) != 1 for matches in candidates):
                exclusions["missing or overlapping facet"] += 1
                continue
            code = candidates[1][0]
            pair = (court, code)
            if (start, end, court["temporal_basis"]) != (
                code["start_year"],
                code["end_year_exclusive"],
                code["temporal_basis"],
            ):
                exclusions["different date scopes"] += 1
                continue
            if any(r["status"] != "known" or r["category"] not in PRESENCE for r in pair):
                exclusions["uncertain, disputed, changing or unknown facet"] += 1
                continue
            key = "/".join(PRESENCE[r["category"]] for r in pair)
            result["observations"].append(
                observation(
                    f"paired:{court['id']}:{code['id']}",
                    sid,
                    start,
                    None,
                    court["source_id"],
                    " + ".join(r["original_record_locator"] for r in pair),
                    category=key,
                    status="known",
                    end_year_exclusive=end,
                    temporal_basis=court["temporal_basis"],
                    evidence_kind="atlas_inference",
                    attributes=dict(
                        atlas_category=LABELS[key],
                        source_codes=[r["category"] for r in pair],
                        source_inferred=any(r["category"].startswith("I") for r in pair),
                        date_semantics=court["attributes"]["date_semantics"],
                    ),
                    derivation=dict(
                        id="seshat-justice-setting-v1",
                        version="1.0",
                        input_ids=[r["id"] for r in pair],
                        parameters=dict(source_sha256=hashes, polity=sid, facets=FACETS),
                        rationale="Two distinct source features share a polity identifier and exactly the same dating scope. A period summary retains the source's period-level resolution.",
                    ),
                )
            )
            used.add(sid)
    result["supports"] = [supports[sid] for sid in sorted(used)]
    result["transform"]["parameters"] = dict(
        source_sha256=hashes,
        source_codes=PRESENCE,
        court_rows_withheld=exclusions,
        scope="Only singly supported, co-dated, stable feature pairs. Explicit and source-inferred presence or absence are retained in each component.",
    )
    return finish(result, output)
