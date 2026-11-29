"""Build an immutable population-coverage release from r21 and pinned research inputs."""

import argparse
import gzip
import json
from statistics import median
import shutil
import tempfile
from collections import Counter
from pathlib import Path

from ..core import artifact_record, write_json
from ..catalog import validate_release_manifest
from . import archaeology, contexts, polaris, registers
from .common import BASE, DECISIONS, LOCK, RELEASE, VERSION, Evidence

MEASURES = {
    "domesday_status": "freedom_from_servitude",
    "health_sample_people": "life_expectancy",
    "excavated_caries_people": "oral_health",
    "catal_health_context": "oral_health",
    "clio_life_population": "life_expectancy",
    "registered_deaths_sweden": "registered_mortality",
    "enumerated_enslavement": "freedom_from_servitude",
    "polity_justice_population": "formal_justice_institutions",
    "polaris_population_context": "historical_institutional_features",
    "social_practice_population": "historical_institutional_features",
}
GAPS = {
    "ea": "The population count has a different date or subcase, or the local community-size category cannot be interpreted as a headcount.",
    "caries_teeth": "The denominator is examined teeth. A count of people with caries requires person-level examinations.",
    "caries_people": "The source does not give a usable person denominator for this record.",
    "babylon_law": "The clauses identify protected or liable groups. Membership counts and enforcement rates are unknown.",
    "seshat": "This Polaris record lacks a reviewed same-edition population with the same documented scope.",
    "justice_setting": "The matched court and code profile lacks an unambiguous Polaris population estimate and polity type for this date.",
    "equinox_water": "The infrastructure code does not identify its resident users.",
    "food_provisioning": "Activity shares describe food production. A count of people experiencing hunger requires intake or deprivation evidence.",
    "life_band_inference": "The source supports a lifespan band. A matching resident denominator for this inferred interval has not been established.",
}


def publish(target):
    if target.exists():
        raise FileExistsError(target)
    evidence = Evidence()
    manifest = evidence.manifest
    for rec in evidence.lock["artifacts"]:
        if artifact_record(Path(rec["path"])) != {k: rec[k] for k in ("bytes", "sha256")}:
            raise ValueError(f"Changed acquired input {rec['id']}")
    with tempfile.TemporaryDirectory(dir=target.parent) as scratch:
        temp = Path(scratch)
        stage = temp / "stage"
        out = temp / "derive"
        for path, record in manifest["artifacts"].items():
            if artifact_record(BASE / path) != record:
                raise ValueError(f"Changed parent artifact {path}")
        shutil.copytree(BASE, stage)
        products = archaeology.build(evidence, out) + [
            registers.us_census(evidence, out),
            registers.sweden(evidence, out),
            registers.domesday(evidence, out),
            contexts.territorial_life(evidence, out),
            contexts.states(evidence, out),
            polaris.build(evidence, out),
            contexts.societies(evidence, out),
        ]
        rows = []
        added = {}
        tree = manifest["research_hierarchy"]
        survival = next(
            s
            for d in tree["domains"]
            for s in d["subdomains"]
            if any(i["id"] == "life_expectancy" for i in s["indicators"])
        )
        survival["indicators"].append(
            dict(
                id="registered_mortality",
                label="Registered all-cause mortality",
                source_ids=[],
                products=[],
                synthesis="Annual registered deaths and resident population can give a crude mortality rate when the exposure denominator is available.",
                gap_note="Historical registration completeness and age composition vary by place and year.",
            )
        )
        leaves = {
            i["id"]: i for d in tree["domains"] for s in d["subdomains"] for i in s["indicators"]
        }
        source_ids = {s["id"] for s in manifest["source_releases"]}
        cited = {s["url"] for s in manifest["citations"]}
        for ref in products:
            mid = ref["metric_id"]
            slug = mid.split(":")[1]
            d = json.loads(gzip.decompress((out / Path(ref["data_file"]).name).read_bytes()))
            supports = {s["id"]: s for s in d["supports"]}
            for r in d["observations"]:
                if r["status"] != "known":
                    continue
                s = supports[r["support_id"]]
                a = r["attributes"]
                rows.append(
                    dict(
                        metric=mid,
                        id=r["id"],
                        place=s["label"],
                        point=s["point"],
                        start=r["start_year"],
                        end=r["end_year_exclusive"],
                        basis=r["temporal_basis"],
                        frame=a["frame"],
                        unit=ref["unit"]
                        if slug not in ("social_practice_population", "polaris_population_context")
                        else "people in " + a["frame"],
                        interpolated=a.get("temporal_population_estimate", False)
                        or a.get("temporal_health_estimate", False),
                        value=r["value"],
                        low=r.get("lower"),
                        high=r.get("upper"),
                        statement=a["statement"],
                        method=a.get("method")
                        or (r.get("derivation") or {}).get("rationale")
                        or d["definition"],
                        alternative=a.get("alternative"),
                        links=a.get("linked", []),
                        source_id=r["source_id"],
                        locator=r["original_record_locator"],
                        level=a.get("level"),
                    )
                )
            for field in ("data_file", "download_file"):
                filename = Path(ref[field]).name
                path = "conditions/r22/" + filename
                (stage / path).parent.mkdir(exist_ok=True)
                shutil.copyfile(out / filename, stage / path)
                ref[field] = path
                added[path] = artifact_record(stage / path)
            ref.pop("artifacts")
            manifest["condition_evidence"].append(ref)
            model = next(m for m in manifest["metrics"] if m["id"] == "condition:clio_life")
            registry_ids = sorted({s["registry_id"] for s in ref["sources"]})
            manifest["metrics"].append(
                {
                    **model,
                    "id": mid,
                    "indicator": mid,
                    "label": ref["label"],
                    "unit": ref["unit"],
                    "definition": ref["definition"],
                    "source_release_ids": registry_ids,
                    "taxonomy_ids": ["health_and_survival"]
                    if ref["domain"] == "health"
                    else ["government_institutions"],
                    "population_universe_id": None,
                    "aggregation_kind": "context_fact",
                    "temporal_policy": "valid_interval",
                    "support_type": "Source-specific population frame",
                    "data_file": ref["data_file"],
                    "download_file": ref["download_file"],
                    "category_labels": None,
                    "available_years": ref["available_years"],
                    "display_scale": {
                        "transform": "linear",
                        "fixed_domain": ref["display_domain"],
                        "scale_version": VERSION,
                    },
                    "safe_summary": ref["definition"],
                    "prohibited_interpretations": [
                        "No sums across overlapping populations, years, or indicators",
                        "No population-wide individual prevalence from a site sample",
                    ],
                }
            )
            for s in ref["sources"]:
                leaf_id = MEASURES[slug]
                if slug == "health_sample_people" and s["id"] != "eshed_2004_metadata":
                    leaf_id = "oral_health"
                leaf = leaves[leaf_id]
                sid = s["registry_id"]
                if sid not in source_ids:
                    manifest["source_releases"].append(
                        dict(
                            id=sid,
                            publisher=s["label"],
                            license=s["license"],
                            retrieved_on="2026-11-28",
                        )
                    )
                    source_ids.add(sid)
                if s["url"] not in cited:
                    manifest["citations"].append({k: s[k] for k in ("url", "license", "label")})
                    cited.add(s["url"])
                product = next((x for x in leaf["products"] if x["source_id"] == sid), None)
                if product is None:
                    product = dict(
                        source_id=sid,
                        metric_ids=[],
                        release_ids=[],
                        dataset_ids=[],
                        acquired=True,
                        role=ref["definition"],
                    )
                    leaf["products"].append(product)
                    leaf["source_ids"].append(sid)
                if mid not in product["metric_ids"]:
                    product["metric_ids"].append(mid)
        hist = evidence.read("progress/history.json")
        linked = {k for r in rows for k in r["links"]}
        audit = Counter()
        uncovered = {}
        for h in hist:
            key = h["metric"] + "|" + h["id"]
            slug = h["metric"].split(":")[1]
            if key in linked:
                audit["with scoped population evidence"] += 1
            else:
                audit["without a compatible denominator"] += 1
                uncovered[h["metric"]] = next(
                    (v for k, v in GAPS.items() if slug.startswith(k)),
                    "No reviewed population frame matches this observation.",
                )
        # Swedish official stocks offer a separately published comparator for reconstructed counts.
        scb = json.loads(gzip.decompress((out / "registered_deaths_sweden.json.gzip").read_bytes()))
        stocks = {r["start_year"]: r["attributes"]["frame_size"] for r in scb["observations"]}
        life = json.loads(gzip.decompress((out / "clio_life_population.json.gzip").read_bytes()))
        diffs = {
            r["start_year"]: abs(r["value"] / stocks[r["start_year"]] - 1)
            for r in life["observations"]
            if r["support_id"] == "clio-2012:752"
            and r["attributes"]["temporal_population_estimate"]
            and r["start_year"] in stocks
        }
        validation = dict(
            comparison="Clio Sweden interpolated residents versus SCB year-end stocks. Different within-year reference dates and possibly related upstream sources.",
            years=len(diffs),
            first=min(diffs),
            last=max(diffs),
            median_relative_difference=median(diffs.values()),
            max_relative_difference=max(diffs.values()),
        )
        assets = {
            "progress/representation.json.gzip": dict(
                version=VERSION,
                rows=rows,
                unmatched_reasons=uncovered,
                history_audit=audit,
                validation=validation,
            )
        }
        for path, content in assets.items():
            (stage / path).write_bytes(
                gzip.compress(
                    json.dumps(
                        content,
                        ensure_ascii=False,
                        separators=(",", ":"),
                        sort_keys=True,
                        allow_nan=False,
                    ).encode(),
                    mtime=0,
                )
            )
            added[path] = artifact_record(stage / path)
        for p, filename in [
            (LOCK, "representation-source-lock.json"),
            (DECISIONS, "representation-decisions.json"),
        ]:
            path = "progress/" + filename
            shutil.copyfile(p, stage / path)
            added[path] = artifact_record(stage / path)
        tree["index_design"]["requirements"].append(
            "Historical coverage distinguishes examined people, enumerated outcomes, and the population of a documented setting. Each case links its assumptions and source records."
        )
        # Publish the evolved hierarchy at its own path, keeping every r21 artifact immutable.
        write_json(stage / "progress/hierarchy-r22.json", tree)
        added["progress/hierarchy-r22.json"] = artifact_record(stage / "progress/hierarchy-r22.json")
        manifest["progress_pilot"]["representation_file"] = "progress/representation.json.gzip"
        manifest["progress_pilot"]["representation_summary"] = dict(
            records=len(rows),
            historical_with_frame=audit["with scoped population evidence"],
            historical_total=len(hist),
        )
        manifest.update(release_id=RELEASE, published_on="2026-11-28")
        manifest["artifacts"].update(added)
        manifest["transformations"].append(
            dict(
                id=VERSION,
                version="1.0",
                input_artifact_ids=[r["id"] for r in evidence.lock["artifacts"]],
                parameters=dict(
                    parent_manifest=artifact_record(BASE / "manifest.json"),
                    release_inputs=evidence.inputs,
                    reviewed_cases=artifact_record(DECISIONS),
                    source_lock=artifact_record(LOCK),
                ),
                output_artifacts=added,
            )
        )
        validate_release_manifest(
            manifest, {k for t in manifest["transformations"] for k in t["input_artifact_ids"]}
        )
        write_json(stage / "manifest.json", manifest)
        stage.rename(target)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=BASE.parent / RELEASE)
    publish(parser.parse_args().output)
