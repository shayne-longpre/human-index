import re
from pathlib import Path

from ..conditions.common import dataset, finish, observation
from ..core import artifact_record
from ..progress.historical import Tables
from .common import DECISIONS, derived, support


def build(evidence, out):
    life = evidence.condition("historical_life")
    dental = evidence.condition("caries_people")
    sources = {s["id"]: s for s in life["sources"] + dental["sources"]}
    sample = dataset(
        "health_sample_people",
        "People examined in archaeological health studies",
        "examined people",
        "health",
        "Counts describe the examined people pooled over each study period. Burial practices, preservation and selection limit geographic generalization.",
        [
            s
            for id, s in sources.items()
            if id in {"eshed_2004_metadata", "lbk-table2", "bertilsson-table2"}
        ],
    )
    placed = {}
    teeth = evidence.condition("caries_teeth")

    def cohort(r):
        if r["source_id"] == "lbk-table2":
            return (r["source_id"], r["attributes"]["site_code"], r["attributes"]["group"])
        return (r["source_id"], r["id"].rsplit(":", 1)[0])

    tooth_cohorts = {cohort(r): r for r in teeth["observations"] if r["status"] == "known"}
    for data in (life, dental):
        supports = {s["id"]: s for s in data["supports"]}
        for r in data["observations"]:
            tooth = tooth_cohorts.get(cohort(r)) if data is dental else None
            if (r["status"] != "known" and not tooth) or r["temporal_basis"] != "period_summary":
                continue
            attrs = r["attributes"]
            size = attrs.get("sample_skeletons") or attrs.get("sample_size")
            if counts := attrs.get("numerator_denominator"):
                size = counts.split("/")[1]
            if not re.fullmatch(r"[\d,]+", str(size)):
                continue
            n = int(str(size).replace(",", ""))
            sid = r["support_id"]
            placed[sid] = supports[sid]
            links = [data["metric_id"] + "|" + r["id"]] if r["status"] == "known" else []
            measures = []
            if data is life:
                measures.append(f"Estimated life expectancy at birth {r['value']} years.")
            elif r["value"] is not None:
                measures.append(f"Caries in {r['value']:g}% of examined people.")
            if tooth:
                if (r["start_year"], r["end_year_exclusive"]) != (
                    tooth["start_year"],
                    tooth["end_year_exclusive"],
                ):
                    raise ValueError("Dental cohorts have different dates")
                links.append(teeth["metric_id"] + "|" + tooth["id"])
                measures.append(
                    f"The same study examined teeth in this cohort and found caries in {tooth['value']:g}% of examined teeth."
                )
            sample["observations"].append(
                observation(
                    "sample:" + r["id"],
                    sid,
                    r["start_year"],
                    n,
                    r["source_id"],
                    r["original_record_locator"],
                    end_year_exclusive=r["end_year_exclusive"],
                    temporal_basis="period_summary",
                    evidence_kind="source_observation",
                    attributes=dict(
                        statement=" ".join(measures),
                        frame="examined people across the period",
                        linked=links,
                        method="Study sample size. A regional resident denominator and sampling weights are unavailable.",
                    ),
                )
            )
    sample["supports"] = list(placed.values())
    sample["transform"]["parameters"] = {
        "source_artifacts": {s["id"]: s["artifact"] for s in sample["sources"]}
    }
    prim = sources["lbk-table2"]
    raw = Path("data/raw/index-pilot/neolithic.html")
    if artifact_record(raw) != prim["artifact"]:
        raise ValueError("Changed dental study")
    tables = Tables()
    tables.feed(raw.read_text())
    t1, t2 = tables.tables[:2]
    caries = dataset(
        "excavated_caries_people",
        "Caries among excavated people · estimated count",
        "people with caries",
        "health",
        "Expected cases among all excavated individuals in Table 1. Each site's adult and subadult rates from Table 2 are applied only to unassessable members of the same stratum.",
        [prim],
    )
    for rownum, (r1, r2) in enumerate(zip(t1[1:4], t2[2:5], strict=True), 2):
        site = r1[0]
        if site != r2[0]:
            raise ValueError("Site mismatch")
        observed = assessed = 0
        expected = 0.0
        strata = []
        links = []
        for idx, g in enumerate(("adults", "subadults")):
            group = int(r1[2 + idx])
            affected, examined = map(int, r2[1 + idx * 2].split("/"))
            if not 0 <= affected <= examined <= group or examined != int(r1[5 + idx]):
                raise ValueError("Incompatible excavated sample")
            observed += affected
            assessed += examined
            expected += group * affected / examined
            strata.append(dict(group=g, excavated=group, assessed=examined, affected=affected))
            links.append(f"condition:caries_people|lbk:{rownum}:{1 + idx * 2}:people")
        total = int(r1[1])
        unknown = total - assessed
        if sum(s["excavated"] for s in strata) != total:
            raise ValueError("Age groups do not cover frame")
        s = placed[links[0].split("|")[1]]
        caries["supports"].append({**s, "id": site, "label": s["label"].rsplit(" · ", 1)[0]})
        caries["observations"].append(
            derived(
                "caries:" + site,
                site,
                -5449,
                -4773,
                round(expected, 3),
                prim["id"],
                ["Nicklisch Table 1::" + site, "Nicklisch Table 2::" + site],
                dict(strata=strata, source_sha256=prim["artifact"]["sha256"]),
                "Unassessed people may differ in health or preservation. The point estimate assumes the assessed rate within each site's age group. The bounds let every unassessed person be unaffected or affected.",
                basis="period_summary",
                lower=observed,
                upper=observed + unknown,
                attributes=dict(
                    frame="excavated people",
                    frame_size=total,
                    assessed=assessed,
                    observed_cases=observed,
                    unknown=unknown,
                    strata=strata,
                    linked=links,
                    statement=f"{observed} observed cases among {assessed} examined, {total} excavated. The endpoints allow any outcome among the {unknown} unassessed.",
                ),
            )
        )
    case = evidence.decisions["catal"]
    meta = artifact_record(DECISIONS)
    refs = [
        dict(
            id=k,
            registry_id=k,
            label=label,
            url=case[url],
            citation=case[loc],
            license="Atlas transcription of published numerical facts. See the cited publication.",
            artifact=meta,
        )
        for k, label, url, loc in (
            (
                "kuijt_marciniak_2024",
                "Kuijt & Marciniak · settlement occupation",
                "average_source",
                "average_locator",
            ),
            ("larsen_2019", "Larsen et al. · Çatalhöyük health", "health_source", "health_locator"),
        )
    ]
    village = dataset(
        "catal_health_context",
        "Çatalhöyük · population in the health study setting",
        "modeled residents",
        "health",
        "Estimated residents in a typical year of the Middle phase at the same settlement studied for oral health. Prevalence among living residents is unknown.",
        refs,
    )
    village["supports"] = [
        support(
            "catal-east",
            case["site"],
            case["point"],
            "UNESCO reference location for the inscribed site. " + case["placement_source"],
        )
    ]
    village["observations"] = [
        derived(
            "catal:middle",
            "catal-east",
            1 - case["start_bce"],
            2 - case["end_bce"],
            None,
            refs[0]["id"],
            [r["citation"] for r in refs],
            dict(reviewed_facts_sha256=meta["sha256"]),
            case["basis"],
            basis="period_summary",
            lower=case["average_residents"][0],
            upper=case["average_residents"][1],
            attributes=dict(
                frame="typical-year settlement residents",
                supporting_source_ids=[refs[1]["id"]],
                statement=case["health_finding"],
                alternative=f"Earlier peak estimate {case['older_peak_residents'][0]:,}–{case['older_peak_residents'][1]:,} residents. Peak and typical occupancy describe different quantities.",
                method=case["basis"],
                linked=[],
            ),
        )
    ]
    return [finish(data, out) for data in (sample, caries, village)]
