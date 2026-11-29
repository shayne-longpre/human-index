"""Match resident estimates to institutional evidence within the public Polaris workbook."""

from collections import Counter, defaultdict

import openpyxl

from ..conditions.common import astronomical, dataset, finish, pinned
from .common import derived

FIELDS = ("court", "formal_legal_code", "human_sacrifice", "food_storage_site")
FRAMES = {
    "unitary state": "documented polity",
    "confederated state": "documented polity",
    "loose": "documented polity",
    "nominal": "documented polity",
    "quasi-polity": "typical polity in the source region",
    "none": "typical polity in the source region",
}


def inputs(book, sheet, variable, bounds, audit):
    result = defaultdict(list)
    invalid = set()
    header, *rows = book[sheet].values
    for n, raw in enumerate(rows, 2):
        row = dict(zip(header, raw))
        if row["variable_name"] != variable:
            continue
        sid = row["polity_id"]
        pn, polity = bounds[sid]
        a, b = row["year_from"], row["year_to"]
        period = a is None and b is None
        if period:
            a, b = polity["start_year"], polity["end_year"]
        if not a or not b or a > b:
            invalid.add(sid)
            audit[variable + " unresolved dates"] += 1
            continue
        result[sid].append(
            dict(
                start=astronomical(a),
                end=astronomical(b) + 1,
                period=period,
                row=row,
                locator=f"Polaris2026.xlsx::{sheet}::row-{n}",
                polity_locator=f"Polaris2026.xlsx::Polities::row-{pn}",
            )
        )
    # A competing row of unknown date could apply anywhere in this source polity.
    for sid in invalid:
        result.pop(sid, None)
    return result


def build(evidence, out):
    path, _ = pinned("polaris_data")
    _, codebook = pinned("seshat_codebook")
    audit = Counter()
    book = openpyxl.load_workbook(path, read_only=True, data_only=True)
    try:
        header, *rows = book["Polities"].values
        bounds = {r[1]: (n, dict(zip(header, r))) for n, r in enumerate(rows, 2)}
        population = inputs(book, "Social complexity", "polity_population", bounds, audit)
        centralization = inputs(book, "General", "polity_degree_of_centralization", bounds, audit)
    finally:
        book.close()

    datasets = [evidence.condition("seshat_" + f) for f in FIELDS]
    profiles = evidence.condition("justice_setting")
    by_inputs = {
        tuple(sorted(r["derivation"]["input_ids"])): r
        for r in profiles["observations"]
        if r["status"] == "known"
    }
    d = dataset(
        "polaris_population_context",
        "People in documented Seshat settings · Polaris",
        "estimated residents in the source setting",
        "rights",
        "Polaris gives population and institutional features for the same source unit. For a quasi-polity, the population describes a typical local polity. A population estimate gives the scale of the setting; counts of people personally affected require separate evidence.",
        datasets[0]["sources"],
    )
    by_polity = defaultdict(lambda: defaultdict(list))
    supports = {}
    for data in datasets:
        supports.update({s["id"]: s for s in data["supports"]})
        for r in data["observations"]:
            by_polity[r["support_id"]][data["metric_id"]].append(r)

    for sid in sorted(population.keys() & centralization.keys() & by_polity.keys()):
        pops, kinds, facets = population[sid], centralization[sid], by_polity[sid]
        limits = {v[k] for v in pops + kinds for k in ("start", "end")}
        limits.update(
            r[k]
            for rows in facets.values()
            for r in rows
            for k in ("start_year", "end_year_exclusive")
        )
        dates = sorted(limits)
        for a, b in zip(dates, dates[1:]):
            p = [r for r in pops if r["start"] <= a and b <= r["end"]]
            if len(p) != 1:
                continue
            pop = p[0]
            row = pop["row"]
            lo, hi = row["value_from"], row["value_to"]
            if (
                row["is_disputed"]
                or row["is_uncertain"]
                or not all(type(v) is int for v in (lo, hi))
                or not 0 < lo <= hi
            ):
                audit["unresolved population slice"] += 1
                continue
            types = [r for r in kinds if r["start"] <= a and b <= r["end"]]
            frames = {FRAMES.get(r["row"]["value_from"]) for r in types}
            if (
                len(frames) != 1
                or None in frames
                or any(
                    r["row"]["is_disputed"]
                    or r["row"]["is_uncertain"]
                    or r["row"]["value_to"] not in (None, r["row"]["value_from"])
                    for r in types
                )
            ):
                audit["unresolved population frame slice"] += 1
                continue
            frame = frames.pop()
            statements, links, locators, dates_used, ids = [], [], [], {}, {}
            for data in datasets:
                mid = data["metric_id"]
                facts = [
                    r for r in facets[mid] if r["start_year"] <= a and b <= r["end_year_exclusive"]
                ]
                if len(facts) != 1:
                    continue
                r = facts[0]
                if (
                    r["status"] != "known"
                    or r["category"] not in ("P", "A", "IP", "IA")
                    or r["attributes"]["value_to"] not in (None, r["category"])
                ):
                    continue
                statements.append(data["label"] + " · " + data["category_labels"][r["category"]])
                links.append(mid + "|" + r["id"])
                locators.append(r["original_record_locator"])
                dates_used[r["id"]] = [r["start_year"], r["end_year_exclusive"], r["temporal_basis"]]
                ids[mid] = r["id"]
            if not links:
                continue
            pair = tuple(
                sorted(
                    ids[mid]
                    for mid in ("condition:seshat_court", "condition:seshat_formal_legal_code")
                    if mid in ids
                )
            )
            if profile := by_inputs.get(pair):
                links.append(profiles["metric_id"] + "|" + profile["id"])
            raw_inputs = [pop, *types]
            for entry in raw_inputs:
                dates_used[entry["locator"]] = [
                    entry["start"],
                    entry["end"],
                    "period_summary" if entry["period"] else "source_valid_interval",
                ]
                locators.append(entry["locator"])
                if entry["period"]:
                    locators.append(entry["polity_locator"])
            method = (
                "Seshat codes the size of a typical polity within this region. Its number of polities and total regional population are unknown."
                if frame.startswith("typical")
                else "Seshat estimates the resident population of this named polity. Institutional features describe the setting. Exposure and access can differ among its residents."
            )
            method += " The matching Polaris identifiers and date windows are recorded. Equinox offers a separate edition for some settings."
            attrs = dict(
                frame=frame,
                statement=". ".join(statements) + ".",
                method=method,
                linked=links,
                date_scopes=dates_used,
            )
            d["observations"].append(
                derived(
                    f"polaris:{sid}:{a}",
                    sid,
                    a,
                    b,
                    lo if lo == hi else None,
                    "polaris_data",
                    sorted(set(locators)),
                    dict(
                        source_sha256=d["sources"][0]["artifact"]["sha256"],
                        codebook_sha256=codebook["sha256"],
                        population_from=lo,
                        population_to=hi,
                    ),
                    method,
                    basis="period_summary"
                    if any(v[2] == "period_summary" for v in dates_used.values())
                    else "source_valid_interval",
                    lower=lo if lo != hi else None,
                    upper=hi if lo != hi else None,
                    attributes=attrs,
                )
            )
            audit[frame] += 1
    used = {r["support_id"] for r in d["observations"]}
    d["supports"] = [supports[sid] for sid in sorted(used)]
    d["transform"]["parameters"] = dict(
        audit=audit,
        source_centralization=FRAMES,
        codebook=codebook["url"],
        codebook_sha256=codebook["sha256"],
    )
    return finish(d, out)
