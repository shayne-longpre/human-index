from bisect import bisect_left
from collections import Counter, defaultdict
from math import log, exp
from statistics import median
import json, gzip
from pathlib import Path

from ..conditions.common import dataset, finish
from ..conditions import equinox
from ..progress.historical import EA, csv_rows
from ..core import artifact_record
from .common import derived


def territorial_life(evidence, out):
    life = evidence.condition("clio_life")
    count = evidence.condition("clio_population")
    conflicts = defaultdict(dict)
    for k in ("internal", "international"):
        for r in evidence.condition("clio_" + k + "_conflict")["observations"]:
            if r["status"] == "known" and r["category"] == "0":
                conflicts[r["support_id"], r["start_year"]][k] = r["id"]
    totals = defaultdict(dict)
    for r in count["observations"]:
        if r["status"] == "known" and r["value"] > 0:
            totals[r["support_id"]][r["start_year"]] = r
    data = dataset(
        "clio_life_population",
        "Residents in historical life-expectancy estimates",
        "estimated residents",
        "health",
        "The population and lifespan series share Clio's 2012 territorial boundaries. Population describes the setting of a period life table. Some resident counts interpolate between nearby Clio benchmarks.",
        life["sources"] + count["sources"],
    )
    checks = {}
    used = set()
    audit = Counter()
    for sid, series in totals.items():
        errors = []
        for year, record in series.items():
            if year - 10 in series and year + 10 in series:
                estimate = (series[year - 10]["value"] * series[year + 10]["value"]) ** 0.5
                errors.append(abs(estimate / record["value"] - 1))
        checks[sid] = dict(
            tested=len(errors),
            within_five_percent=sum(e <= 0.05 for e in errors),
            median_relative_error=median(errors) if errors else None,
        )
    lifespan = [
        (r, r["start_year"], life["metric_id"])
        for r in life["observations"]
        if r["status"] == "known"
    ]
    bands = evidence.condition("life_band_inference")
    lifespan.extend(
        (r, y, bands["metric_id"])
        for r in bands["observations"]
        if r["status"] == "known"
        for y in range(r["start_year"], r["end_year_exclusive"])
    )
    for r, year, life_metric in lifespan:
        sid = r["support_id"]
        inferred_band = life_metric == bands["metric_id"]
        series = totals[sid]
        inputs = [r["id"]]
        params = dict(
            boundary_vintage=2012, source_artifacts=[s["artifact"] for s in data["sources"]]
        )
        alternative = None
        if year in series:
            estimate = series[year]["value"]
            inputs.append(series[year]["id"])
            method = "Exact population benchmark"
        else:
            dates = sorted(series)
            i = bisect_left(dates, year)
            if not 0 < i < len(dates) or dates[i] - dates[i - 1] > 10:
                audit["outside compatible population brackets"] += 1
                continue
            a, b = dates[i - 1 : i + 1]
            check = checks[sid]
            if check["tested"] < 3 or check["within_five_percent"] / check["tested"] < 0.8:
                audit["insufficient local holdout agreement"] += 1
                continue
            if not all(len(conflicts[sid, y]) == 2 for y in range(a, b + 1)):
                audit["conflict or unverified stability in bracket"] += 1
                continue
            fraction = (year - a) / (b - a)
            v0 = series[a]["value"]
            v1 = series[b]["value"]
            estimate = exp((1 - fraction) * log(v0) + fraction * log(v1))
            alternative = round(1000 * ((1 - fraction) * v0 + fraction * v1))
            inputs.extend(
                [series[a]["id"], series[b]["id"]]
                + [rid for y in range(a, b + 1) for rid in conflicts[sid, y].values()]
            )
            params.update(
                endpoints=[a, b], source_counts_thousands=[v0, v1], fraction=fraction, holdout=check
            )
            method = "Interpolated population between two benchmarks"
        used.add(sid)
        audit[method] += 1
        data["observations"].append(
            derived(
                "resident:" + r["id"] + (f":{year}" if inferred_band else ""),
                sid,
                year,
                year + 1,
                round(estimate * 1000),
                count["sources"][0]["id"],
                inputs,
                params,
                "The two series use the same territorial identifier and year. Interpolated counts assume constant proportional growth over at most ten years, clear conflict codes and agreement in withheld local benchmarks."
                if alternative is not None
                else "Clio population in thousands multiplied by 1,000 on the matching territory and year.",
                attributes=dict(
                    frame="territorial residents",
                    supporting_source_ids=[life["sources"][0]["id"]],
                    temporal_population_estimate=alternative is not None,
                    temporal_health_estimate=inferred_band,
                    statement=f"Estimated life expectancy band · {r['category']}. The original gap rule and both observed endpoints are linked."
                    if inferred_band
                    else f"Life expectancy estimate {r['value']:g} years at birth on the same territorial support.",
                    method=method
                    + (
                        ". Constant proportional growth between nearby population benchmarks, screened using local holdouts and both conflict series."
                        if alternative is not None
                        else ". Source population in thousands multiplied by 1,000."
                    ),
                    alternative=f"Linear growth gives {alternative:,} residents."
                    if alternative is not None
                    else None,
                    linked=[life_metric + "|" + r["id"]],
                ),
            )
        )
    data["supports"] = [s for s in life["supports"] if s["id"] in used]
    data["transform"]["parameters"] = dict(
        holdout_by_support=checks,
        audit=audit,
        error_rule="At least three held-out decadal midpoints and at least 80% within 5% on the same territory. Interior inference spans at most ten years.",
    )
    return finish(data, out)


def states(evidence, out):
    pop = evidence.condition("equinox_population")
    fields = {
        "Courts": ("eq_coverage_court", "Courts", "rights", "source code", "Equinox court coding."),
        "Formal legal code": (
            "eq_coverage_code",
            "Formal legal code",
            "rights",
            "source code",
            "Equinox formal code.",
        ),
    }
    facets = {}
    for ref in equinox.derive(out, fields):
        data = json.loads(gzip.decompress((out / Path(ref["data_file"]).name).read_bytes()))
        if data["quarantined_records"]:
            raise ValueError("Unreviewed judicial source rows")
        facets[data["label"]] = data["observations"]
    data = dataset(
        "polity_justice_population",
        "Residents in documented justice settings",
        "estimated polity residents",
        "rights",
        "Equinox identifies the same named polity for the population and institutional evidence. Population is the scale of the political setting. Access by social group and prevalence of treatment remain unknown.",
        pop["sources"],
    )
    used = set()
    audit = Counter()
    for sid in evidence.decisions["named_polities"]:
        pops = [r for r in pop["observations"] if r["support_id"] == sid]
        by_facet = {k: [r for r in rows if r["support_id"] == sid] for k, rows in facets.items()}
        all_rows = pops + [r for rows in by_facet.values() for r in rows]
        if not pops:
            continue
        limits = sorted({y for r in all_rows for y in (r["start_year"], r["end_year_exclusive"])})
        for a, b in zip(limits, limits[1:]):
            active = lambda rows: [
                r for r in rows if r["start_year"] <= a and b <= r["end_year_exclusive"]
            ]
            matching = active(pops)
            if len(matching) != 1:
                audit["overlapping or missing population"] += 1
                continue
            p = matching[0]
            if (
                p["status"] != "known"
                or p["attributes"]["polity_metadata"]["Dupl"] != "n"
                or all(p.get(k) is None for k in ("value", "lower", "upper"))
            ):
                audit["population unresolved or duplicate"] += 1
                continue
            selected = {}
            for facet, rows in by_facet.items():
                facts = active(rows)
                if (
                    len(facts) == 1
                    and facts[0]["status"] == "known"
                    and facts[0]["category"]
                    in ("present", "absent", "inferred present", "inferred absent")
                ):
                    selected[facet] = facts[0]
            if not selected:
                audit["no compatible institutional coding"] += 1
                continue
            used.add(sid)
            facts = [p, *selected.values()]
            statement = " · ".join(f"{k}: {v['category']}" for k, v in selected.items())
            scopes = {
                r["id"]: [r["start_year"], r["end_year_exclusive"], r["temporal_basis"]]
                for r in facts
            }
            data["observations"].append(
                derived(
                    f"justice:{sid}:{a}",
                    sid,
                    a,
                    b,
                    p["value"],
                    p["source_id"],
                    [r["original_record_locator"] for r in facts],
                    dict(
                        polity=sid,
                        source_scopes=scopes,
                        source_sha256=pop["sources"][0]["artifact"]["sha256"],
                    ),
                    "Unique nonduplicate polity within one edition. Population and institutional date windows overlap. Period summaries describe the polity period without annualizing its institutions or counting individuals with legal access.",
                    basis="period_summary"
                    if any(r["temporal_basis"] == "period_summary" for r in facts)
                    else "source_valid_interval",
                    lower=p.get("lower"),
                    upper=p.get("upper"),
                    attributes=dict(
                        frame="polity residents",
                        statement=statement,
                        region=p["attributes"]["polity_metadata"]["World Region"],
                        linked=["condition:equinox_population|" + p["id"]],
                        method="Population and institutions share an Equinox polity ID. Source range endpoints are alternative counts.",
                        date_scopes=scopes,
                    ),
                )
            )
    data["supports"] = [s for s in pop["supports"] if s["id"] in used]
    data["transform"]["parameters"] = dict(
        selected=evidence.decisions["named_polities"], academic_edition="Equinox v1", audit=audit
    )
    return finish(data, out)


def societies(evidence, out):
    traits = {slug: evidence.condition(slug) for slug in ("ea070", "ea066", "ea072", "ea074")}
    data = dataset(
        "social_practice_population",
        "Population context for documented social practices",
        "people in the documented group or settlement",
        "rights",
        "An exact focal-year whole-group estimate takes priority. Community size bands and minimum town sizes describe smaller units. The number of people personally affected remains unknown.",
        traits["ea070"]["sources"],
    )
    native = EA / "cldf/data.csv"
    if artifact_record(native) != data["sources"][0]["artifact"]:
        raise ValueError("Changed Ethnographic Atlas")
    populations = {
        (r["Soc_ID"], r["year"], r["sub_case"], r["Var_ID"]): r
        for r in csv_rows(native)
        if r["Var_ID"] in ("EA031", "EA202")
    }
    provisioning = defaultdict(list)
    for r in evidence.condition("food_provisioning")["observations"]:
        if r["status"] == "known":
            provisioning[
                r["support_id"], r["attributes"]["source_year"], r["attributes"]["subcase"]
            ].append("condition:food_provisioning|" + r["id"])
    grouped = defaultdict(list)
    supports = {}
    for slug, d in traits.items():
        supports.update({s["id"]: s for s in d["supports"]})
        for r in d["observations"]:
            if r["status"] == "known":
                grouped[
                    r["support_id"], r["attributes"]["source_year"], r["attributes"]["subcase"]
                ].append((slug, r, d))
    codebook = EA / "cldf/codes.csv"
    if artifact_record(codebook) != traits["ea070"]["transform"]["parameters"]["inputs"]["codes.csv"]:
        raise ValueError("Changed settlement codebook")
    definitions = {r["ID"]: r["Description"] for r in csv_rows(codebook) if r["Var_ID"] == "EA031"}
    bands = {
        "1": (1, 49),
        "2": (50, 99),
        "3": (100, 199),
        "4": (200, 399),
        "5": (400, 1000),
        "6": (1001, 5000),
        "7": (5001, 50000),
        "8": (50001, None),
    }
    used = set()
    audit = Counter()
    for (sid, y, subcase), facts in grouped.items():
        whole = populations.get((sid, y, subcase, "EA202"))
        local = populations.get((sid, y, subcase, "EA031"))
        v = lo = hi = None
        if (
            whole
            and not subcase
            and whole["Value"].isdigit()
            and int(whole["Value"]) > 0
            and whole["Comment"] in ("", "See EA-Summary")
        ):
            anchor = whole
            v = int(anchor["Value"])
            frame = "whole source group"
            method = "Group size requires matching source society and exact year, an unrestricted subcase and an unqualified count."
        elif local and local["Code_ID"].split("-")[-1] in bands and not local["Comment"]:
            anchor = local
            tier = anchor["Code_ID"].split("-")[-1]
            lo, hi = bands[tier]
            frame = (
                "at least one documented town or city"
                if tier in ("7", "8")
                else "typical local community"
            )
            method = (
                definitions[anchor["Code_ID"]]
                + ". The code applies to this subcase and focal year. The number of settlements and the total group population are unknown."
            )
        else:
            audit["no compatible scoped denominator"] += 1
            continue
        used.add(sid)
        audit[frame] += 1
        year = facts[0][1]["start_year"]
        links = ["condition:" + slug + "|" + r["id"] for slug, r, d in facts]
        links.extend(provisioning[sid, y, subcase])
        data["observations"].append(
            derived(
                "social:" + anchor["ID"],
                sid,
                year,
                year + 1,
                v,
                data["sources"][0]["id"],
                ["cldf/data.csv::ID=" + a for a in [anchor["ID"]] + [r["id"] for _, r, _ in facts]],
                dict(
                    anchor=anchor["Var_ID"],
                    subcase=subcase,
                    source_sha256=data["sources"][0]["artifact"]["sha256"],
                ),
                method,
                lower=lo,
                upper=hi,
                attributes=dict(
                    frame=frame,
                    linked=links,
                    method=method,
                    source_population_record=anchor,
                    statement=" · ".join(
                        d["label"] + " — " + d["category_labels"][r["category"]] for _, r, d in facts
                    ),
                ),
            )
        )
    data["supports"] = [supports[sid] for sid in sorted(used)]
    data["transform"]["parameters"] = {
        "audit": audit,
        "bands": bands,
        "codebook_sha256": artifact_record(codebook)["sha256"],
    }
    return finish(data, out)
