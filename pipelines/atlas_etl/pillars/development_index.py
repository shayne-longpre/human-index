"""Use established development measures once within their Atlas concepts."""

import gzip
import json
import math
from collections import Counter, defaultdict
from dataclasses import replace
from pathlib import Path
from statistics import correlation, mean

from ..conditions.common import dataset, finish, observation
from ..core import artifact_record, write_json
from . import case_studies, participation, recipe
from . import development_sources as sources

VERSION = "resident-conditions-three-pillars-v6"
FIELDS = {
    "life": "hdr_life",
    "schooling": "hdr_schooling",
    "expected_schooling": "hdr_expected",
    "gni": "hdr_gni",
}
BOUNDS = "development_bounds"
CONCEPTS = {
    **participation.CONCEPTS,
    "resources": "Balances domestic output and national income per resident. Both share the existing resources weight.",
    "learning": "Balances the schooling adults completed with the schooling children entering school can expect.",
    "quality": "Gives health and nutrition, physical safety and learning one third each.",
    "material": "Gives resources per resident, poverty depth and basic services one third each.",
}
PROVIDERS = {
    **participation.PROVIDERS,
    **{
        k: next(label for name, label, _, _ in sources.HDI.values() if name == slug)
        + " (HDR 2026)"
        for k, slug in FIELDS.items()
    },
}
SOURCE_INDICATORS = {
    "ahdi_gdp": "gdp_per_person",
    "hdr_gni": "national_income_ppp",
    "ahdi_life": "life_expectancy",
    "hdr_life": "life_expectancy",
    "hdr_schooling": "schooling_years",
    "hdr_expected": "schooling_expected",
    "ahdi_schooling": "schooling_years",
    "ahdi_liberty": "development_references",
    "ahdi_population": "population_by_area",
    **{
        k: "development_references"
        for k in (
            "ahdi",
            "ahdi_nonincome",
            "ahdi_income_index",
            "ahdi_life_index",
            "ahdi_school_index",
            "hdr_hdi",
            BOUNDS,
        )
    },
}


def plan(old):
    branches = {
        **old.branches,
        "material": (old.branches["material"][0], ["resources", "poverty", "services"]),
        "resources": ("Economic resources per person", ["gdp", "gni"]),
        "quality": (old.branches["quality"][0], ["health", "safety", "learning"]),
        "learning": ("Education", ["schooling", "expected_schooling"]),
    }
    measures = {
        **old.measures,
        "gni": (
            "National income per person",
            "constant 2021 PPP international dollars per person",
            100,
            75000,
            "log",
        ),
        "expected_schooling": (
            "Expected years of schooling",
            "expected years at school-entry age",
            0,
            18,
            "linear",
        ),
    }
    context = {k: list(v) for k, v in old.historical.items()}
    for k, slugs in {
        "progress": [BOUNDS, "ahdi", "hdr_hdi"],
        "material": ["ahdi_gdp"],
        "resources": ["ahdi_gdp", "hdr_gni"],
        "gdp": ["ahdi_gdp"],
        "quality": ["ahdi_life", "ahdi_schooling"],
        "life": ["ahdi_life", "hdr_life"],
        "health": ["ahdi_life"],
        "learning": ["ahdi_schooling"],
        "schooling": ["ahdi_schooling"],
        "rights": ["ahdi_liberty"],
    }.items():
        context.setdefault(k, []).extend(slugs)
    return replace(
        old,
        version=VERSION,
        branches=branches,
        measures=measures,
        historical=context,
        indicators={
            **old.indicators,
            "gni": "national_income_ppp",
            "expected_schooling": "schooling_expected",
        },
    )


def points(value, spec):
    _, _, lo, hi, transform = spec
    if transform == "log":
        if value <= 0:
            raise ValueError("Income must be positive")
        ratio = math.log(value / lo) / math.log(hi / lo)
    elif transform == "linear":
        ratio = (value - lo) / (hi - lo)
    else:
        raise ValueError("Unexpected development measure transform")
    return min(100, max(0, 100 * ratio))


def apply(panel, refs, read, layout):
    for key, slug in FIELDS.items():
        file = refs["condition:" + slug]["data_file"]
        panel["files"][key] = file
        # Replace the entire edition, including missing values. Never carry over an old vintage.
        for entities in panel["years"].values():
            for e in entities.values():
                e["raw"].pop(key, None)
        for r in read(slug)[0]["observations"]:
            entities = panel["years"].get(str(r["start_year"]), {})
            if r["support_id"] not in entities or r["status"] != "known":
                continue
            raw = entities[r["support_id"]]["raw"]
            if key in raw:
                raise ValueError("Duplicate country-year development input")
            raw[key] = {
                "value": r["value"],
                "normalized": points(r["value"], layout.measures[key]),
                "evidence_kind": r["evidence_kind"],
                "locator": r["id"],
                "input_ids": [file + "::" + r["id"]],
            }


def bounds(out, refs, read, layout):
    # AHDI schooling ages 15+, GDP in 1990 GK dollars and its liberal-democracy index are distinct constructs.
    # The source editions have disjoint windows here. Both remain available at all native dates separately.
    files, providers, supports = {}, {}, {}
    groups = defaultdict(dict)
    for key, slug, start, stop in [
        ("life", "ahdi_life", 1870, 1990),
        *((k, s, 1990, 2012) for k, s in FIELDS.items()),
    ]:
        layer, sha = read(slug)
        file = refs["condition:" + slug]["data_file"]
        files[file] = sha
        providers.update({s["id"]: s for s in layer["sources"]})
        known_supports = {s["id"]: s for s in layer["supports"]}
        for r in layer["observations"]:
            sid, y = r["support_id"], r["start_year"]
            if (
                not start <= y < stop
                or r["value"] is None
                or sid.startswith(("ahdi-region-", "ZZ"))
            ):
                continue
            supports[sid] = known_supports[sid]
            groups[sid, y][key] = {
                "normalized": points(r["value"], layout.measures[key]),
                "id": file + "::" + r["id"],
                "source": r["source_id"],
            }
    explanation = "Range permitted by the Atlas formula when all other signals retain their weight and may take 0–100 points. Before 1990 only AHDI life expectancy has matching units and population concept. From 1990 the available UNDP components enter on their own source territory. Bounds are logical limits, not confidence intervals."
    d = dataset(
        BOUNDS,
        "Historical Human Progress · possible range",
        "possible Atlas index points",
        "index",
        explanation,
        list(providers.values()),
        display_domain=[0, 100],
    )
    d["supports"] = list(supports.values())
    d["transform"] = {
        "id": "development-component-bounds",
        "version": "1",
        "parameters": {"recipe": layout.version, "input_sha256": files},
    }
    for (sid, y), raw in groups.items():
        _, low, high = recipe.summarize("progress", raw, layout.branches)
        ids = [v["id"] for v in raw.values()]
        d["observations"].append(
            observation(
                f"{BOUNDS}:{sid}:{y}",
                sid,
                y,
                None,
                next(iter(raw.values()))["source"],
                ids[0],
                status="known",
                lower=low,
                upper=high,
                evidence_kind="atlas_calculation",
                derivation={
                    "id": "development-component-bounds",
                    "version": "1",
                    "input_ids": ids,
                    "parameters": {
                        "recipe": layout.version,
                        "source_artifacts": {
                            f: files[f] for f in {i.split("::")[0] for i in ids}
                        },
                    },
                    "rationale": explanation,
                },
                attributes={
                    "known_signals": list(raw),
                    "constrained_weight": 1 - (high - low) / 100,
                    "method": explanation,
                },
            )
        )
    return finish(d, out)


def ledger(tree, refs):
    domains = {d["id"]: d for d in tree["domains"]}
    areas = {s["id"]: s for d in domains.values() for s in d["subdomains"]}
    areas["learning"]["indicators"].append(
        {
            "id": "schooling_expected",
            "label": "Expected years of schooling",
            "source_ids": [],
            "products": [],
        }
    )
    resources_area = next(
        s
        for s in domains["material"]["subdomains"]
        if any(i["id"] == "gdp_per_person" for i in s["indicators"])
    )
    resources_area["indicators"].append(
        {
            "id": "national_income_ppp",
            "label": "National income per person",
            "source_ids": [],
            "products": [],
        }
    )
    domains["context"]["subdomains"].append(
        {
            "id": "development_benchmarks",
            "label": "Development indices and historical bounds",
            "indicators": [
                {
                    "id": "development_references",
                    "label": "Published indices and Atlas comparison ranges",
                    "source_ids": [],
                    "products": [],
                }
            ],
        }
    )
    lookup = {
        i["id"]: i
        for d in domains.values()
        for s in d["subdomains"]
        for i in s["indicators"]
    }
    for slug, iid in SOURCE_INDICATORS.items():
        r = refs["condition:" + slug]
        i = lookup[iid]
        i.setdefault("metric_id", r["metric_id"])
        i.setdefault("synthesis", r["definition"])
        for s in r["sources"]:
            sid = s["registry_id"]
            if sid not in i["source_ids"]:
                i["source_ids"].append(sid)
            p = next((p for p in i["products"] if p["source_id"] == sid), None)
            if p is None:
                p = {
                    "source_id": sid,
                    "acquired": True,
                    "metric_ids": [],
                    "dataset_ids": [],
                    "release_ids": [sid],
                    "role": s["label"],
                }
                i["products"].append(p)
            p["metric_ids"].append(r["metric_id"])


def audit(stage, read, crosswalk, refs, layout):
    path = stage / case_studies.REPORT
    report = json.loads(path.read_bytes())

    def known(slug):
        return {
            (r["support_id"], r["start_year"]): r["value"]
            for r in read(slug)[0]["observations"]
            if r["value"] is not None and not r["attributes"].get("historical_pillar")
        }

    leaves = {k: known(v) for k, v in FIELDS.items()}
    hdi = known("hdr_hdi")
    replay = Counter()
    for (c, y), v in hdi.items():
        if len(c) != 3:
            continue
        normalized = {
            k: points(series[c, y], layout.measures[k]) / 100
            for k, series in leaves.items()
        }
        expected = (
            normalized["life"]
            * normalized["gni"]
            * mean([normalized["schooling"], normalized["expected_schooling"]])
        ) ** (1 / 3)
        if abs(expected - v) > 0.0005:
            raise ValueError(
                f"HDI does not replay within published precision: {c}, {y}"
            )
        replay[y] += 1
    root = known("index_progress")
    ahdi = known("ahdi")
    hist_life = known("ahdi_life")
    mapping = {
        f"ahdi-country-{n}": c
        for n, _, c in crosswalk["records"]
        if c not in crosswalk["exclude_from_overlap"]
    }
    # Replicate the author's index from native component indices, including all regional aggregates.
    components = [
        known(s)
        for s in (
            "ahdi_liberty",
            "ahdi_income_index",
            "ahdi_life_index",
            "ahdi_school_index",
        )
    ]
    published_layer = read("ahdi")[0]
    labels = {s["id"]: s["label"] for s in published_layer["supports"]}
    locators = {
        (r["support_id"], r["start_year"]): r["original_record_locator"]
        for r in published_layer["observations"]
    }
    exceptions = []
    for (sid, y), published in ahdi.items():
        computed = math.prod(vals[sid, y] for vals in components) ** 0.25
        if abs(computed - published) > 1e-8:
            exceptions.append(
                {
                    "support": sid,
                    "year": y,
                    "published": published,
                    "recomputed": computed,
                    "label": labels[sid],
                    "locator": locators[sid, y],
                }
            )
    comparisons = {}
    for y in (2015, 2020):
        rows = []
        for sid, c in mapping.items():
            if (sid, y) in ahdi and (c, y) in root and (c, y) in hdi:
                rows.append(
                    {
                        "iso3": c,
                        "source_support": sid,
                        "atlas": root[c, y],
                        "hdi": hdi[c, y],
                        "ahdi": ahdi[sid, y],
                        "life_difference_years": hist_life[sid, y]
                        - leaves["life"][c, y],
                    }
                )
        comparisons[y] = {
            "pairs": len(rows),
            "atlas_ahdi_r": correlation(
                [r["atlas"] for r in rows], [r["ahdi"] for r in rows]
            ),
            "hdi_ahdi_r": correlation(
                [r["hdi"] for r in rows], [r["ahdi"] for r in rows]
            ),
            "mean_abs_life_difference": mean(
                abs(r["life_difference_years"]) for r in rows
            ),
            "records": rows,
        }
    previous = Path("apps/web/public/atlas/releases/atlas-mvp-2026-12-05-r30")
    prior_manifest = json.loads((previous / "manifest.json").read_bytes())
    parent_file = next(
        r["data_file"]
        for r in prior_manifest["condition_evidence"]
        if r["metric_id"] == "condition:index_progress"
    )
    identity = artifact_record(previous / parent_file)
    if identity != prior_manifest["artifacts"][parent_file]:
        raise ValueError("Changed baseline release")
    with gzip.open(previous / parent_file) as f:
        old = {
            (r["support_id"], r["start_year"]): r["value"]
            for r in json.load(f)["observations"]
            if r["value"] is not None and not r["attributes"].get("historical_pillar")
        }
    diffs = [v - old[k] for k, v in root.items() if k in old and k[1] == 2023]
    report["development_indices"] = {
        "recipe": layout.version,
        "signal_count": len(layout.measures),
        "hdi_replayed_by_year": replay,
        "hdi_replayed": sum(replay.values()),
        "ahdi_checked": len(ahdi),
        "ahdi_exceptions": exceptions,
        "r30_comparison": {
            "year": 2023,
            "territories": len(diffs),
            "mean_absolute_change": mean(map(abs, diffs)),
            "minimum_change": min(diffs),
            "maximum_change": max(diffs),
            "release": prior_manifest["release_id"],
            "file": parent_file,
            **identity,
        },
        "overlap": comparisons,
        "matches": artifact_record(sources.CROSSWALK),
        "source_artifacts": {
            s: {"file": refs["condition:" + s]["data_file"], "sha256": read(s)[1]}
            for s in [
                *FIELDS.values(),
                "ahdi",
                "ahdi_life",
                "ahdi_liberty",
                "ahdi_income_index",
                "ahdi_life_index",
                "ahdi_school_index",
                "hdr_hdi",
                "index_progress",
                BOUNDS,
            ]
        },
    }
    write_json(path, report)
