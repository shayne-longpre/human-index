"""Publish three-pillar scores and historical evidence from immutable, verified releases."""

import argparse
import gzip
import json
import math
import os
import shutil
import tempfile
from dataclasses import replace
from pathlib import Path

from ..catalog import validate_release_manifest
from ..conditions import equinox, housing, institutions
from ..conditions.common import dataset, finish, observation
from ..core import artifact_record, write_json
from ..progress.historical import ethnography
from . import (
    coverage,
    development_index,
    development_sources,
    education,
    expanded,
    historical,
    participation,
    poverty,
    poverty_review,
    recipe,
    reviewed_inputs,
    robustness,
    site_review,
    taxonomy,
)

PARENT = Path("apps/web/public/atlas/releases/atlas-mvp-2026-11-28-r22")
RID = "atlas-mvp-2026-11-29-r25"
POVERTY_RID = "atlas-mvp-2026-11-30-r26"
PREVIOUS_RID = "atlas-mvp-2026-11-29-r24"
LEGACY_RID = "atlas-mvp-2026-11-29-r23"
MAPPING = {
    "equinox_hereditary": ["group_legal_status"],
    "equinox_lawyers": ["formal_justice_institutions"],
    "equinox_irrigation": ["water_infrastructure"],
    "equinox_storage": ["communal_food_storage"],
    "oversight_profile": ["historical_institutional_features"],
    "provisioning_profile": ["communal_food_storage"],
    "ancient_life_band": ["life_expectancy"],
    "manumission_tablet": ["freedom_from_servitude"],
    "assembly_decree": ["participatory_body", "participatory_power"],
}


CIVIC_RID = "atlas-mvp-2026-12-01-r27"
HOUSING_RID = "atlas-mvp-2026-12-01-r28"
LATEST_RID = "atlas-mvp-2026-12-05-r29"
EDITIONS = {
    "r23": LEGACY_RID,
    "r24": PREVIOUS_RID,
    "r25": RID,
    "r26": POVERTY_RID,
    "r27": CIVIC_RID,
    "r28": HOUSING_RID,
    "r29": LATEST_RID,
    "r30": "atlas-mvp-2026-12-05-r30",
    "r31": "atlas-mvp-2026-12-06-r31",
}


def score_layers(
    manifest,
    read,
    out,
    panel,
    legacy,
    plan,
    panel_file,
    source,
    counts,
    overview,
    civic,
):
    base, _ = read("progress_pilot")
    if source["artifact"] != manifest["artifacts"][panel_file]:
        raise ValueError("Score panel identity mismatch")
    revised = reviewed_inputs.OSP in panel.get("inputs", {})
    for key, node in plan.nodes(legacy):
        children = plan.branches.get(key, ("", []))[1]
        leaves = recipe.leaves(key, plan.branches)
        modern = "poverty" in plan.measures
        if modern:
            cohort = {
                code
                for code in panel["entities"]
                if all(
                    all(k in year[code]["raw"] for k in leaves)
                    and (year[code]["population"] or 0) > 0
                    for year in panel["years"].values()
                )
            }
            counts[key] = {"fixed_cohort": len(cohort), "known": 0, "total": 0}
        else:
            cohort = set(panel["cohort"])
        definition = (
            (
                "Arithmetic mean of "
                + ", ".join(plan.label(c, legacy) for c in children)
                + ". Each child retains equal weight. A point requires complete inputs."
            )
            if children
            else (
                f"{plan.measures[key][0]} in {plan.measures[key][1]}. {plan.measures[key][4]} scale from {plan.measures[key][2]} (0 points) to {plan.measures[key][3]} (100 points), clipped at the anchors."
            )
        )
        if modern and key in expanded.PAIRS:
            definition += (
                " Both sex-specific estimates are required and contribute equally."
                if revised
                else " Both sex-specific codes are required and contribute equally."
            )
        if revised and key in reviewed_inputs.FIELDS:
            definition += " The scored input is V-Dem’s continuous original-scale posterior prediction. Ordinal categories and each field’s source bounds remain available."
        poverty_node = "poverty_policy" in panel and "poverty" in leaves
        if poverty_node:
            survey_cohort = {
                c
                for c in cohort
                if all(
                    y[c]["raw"]["poverty"]["basis"] == "survey"
                    for y in panel["years"].values()
                )
            }
            latest = max(map(int, panel["years"]))
            counts[key].update(
                survey=0,
                interpolated=0,
                latest_year=latest,
                latest_survey=0,
                latest_interpolated=0,
            )
            if "coverage_inputs" in panel:
                # A region's change mean must use the same comparable survey spell in every panel year.
                change_cohort = set()
                for code in cohort:
                    waves = [y[code]["raw"]["poverty"] for y in panel["years"].values()]
                    basis = {(w["welfare_type"], w["comparable_spell"]) for w in waves}
                    if (
                        len(basis) == 1
                        and all(next(iter(basis)))
                        and all(w["basis"] != "provider" for w in waves)
                    ):
                        change_cohort.add(code)
                counts[key].update(provider=0, latest_provider=0)
            if key == "poverty":
                definition += " " + (
                    poverty.DEFINITION.removesuffix(
                        " Outside the two surveys the value stays unknown."
                    )
                    if "coverage_inputs" in panel
                    else poverty.DEFINITION
                )
                if "coverage_inputs" in panel:
                    definition += " For remaining gaps, Atlas can show the World Bank reference-year model as a level when a national survey of the same welfare type is within three years."
        elif modern and key == "poverty":
            definition += " Uses a single national survey in its reporting year. Competing surveys remain unresolved."
        data = dataset(
            "index_" + key,
            node["label"],
            "index points",
            "index",
            definition,
            [source],
            display_domain=[0, 100],
        )
        data["supports"] = base["supports"]
        data["transform"] = {
            "id": plan.version,
            "version": "1.0",
            "parameters": {
                "node": key,
                "panel_file": panel_file,
                "panel_sha256": source["artifact"]["sha256"],
                "children": node["children"],
                "normalization": {k: plan.measures[k] for k in leaves},
            },
        }
        for year, entities in panel["years"].items():
            for code, entity in entities.items():
                raw = entity["raw"]
                value, lo, hi = recipe.summarize(key, raw, plan.branches)
                locator = f"{panel_file}::years/{year}/{code}/raw"
                attributes = {
                    "missing_weight_bounds": [lo, hi],
                    "region": panel["entities"][code]["region"],
                    "residents": entity["population"],
                    "fixed_cohort": code in cohort,
                }
                if (
                    key == "progress"
                    and "coverage_inputs" in panel
                    and value is not None
                ):
                    attributes["omission_levels"] = robustness.omission_levels(
                        plan, raw
                    )
                    if reviewed_inputs.OSP in panel.get("inputs", {}):
                        attributes["alternative_levels"] = {
                            "ordinal": reviewed_inputs.ordinal_composite(raw, plan),
                            "geometric": math.prod(
                                recipe.summarize(c, raw, plan.branches)[0]
                                for c in children
                            )
                            ** (1 / 3),
                        }
                if children:
                    attributes["child_levels"] = {
                        recipe.metric(c): recipe.summarize(c, raw, plan.branches)[0]
                        for c in children
                    }
                else:
                    attributes.update(
                        source_measure=raw.get(key), raw_unit=plan.measures[key][1]
                    )
                input_ids = [
                    input_id
                    for k in leaves
                    if k in raw
                    for input_id in raw[k].get(
                        "input_ids", [f"{panel['files'][k]}::{raw[k]['locator']}"]
                    )
                ]
                if modern:
                    counts[key]["total"] += 1
                    counts[key]["known"] += int(value is not None)
                    attributes["missing_inputs"] = [
                        plan.label(k) for k in leaves if k not in raw
                    ]
                    if "poverty" in leaves:
                        attributes["poverty_child"] = next(
                            (
                                recipe.metric(c)
                                for c in children
                                if "poverty" in recipe.leaves(c, plan.branches)
                            ),
                            None,
                        )
                        if "poverty" in raw:
                            survey = raw["poverty"]
                            attributes["poverty_basis"] = [
                                survey["welfare_type"],
                                survey["comparable_spell"],
                            ]
                        elif entity.get("issues", {}).get("poverty"):
                            attributes["poverty_issue"] = entity["issues"]["poverty"]
                if poverty_node:
                    attributes["survey_only_cohort"] = code in survey_cohort
                    if "coverage_inputs" in panel:
                        attributes["change_cohort"] = code in change_cohort
                    if survey_input := raw.get("poverty"):
                        basis = survey_input["basis"]
                        attributes["poverty_method"] = basis
                        if value is not None:
                            counts[key][basis] += 1
                            if int(year) == latest:
                                counts[key]["latest_" + basis] += 1
                        if basis == "provider":
                            attributes["provider_method"] = survey_input[
                                "provider_method"
                            ]
                            attributes["nearby_surveys"] = survey_input[
                                "nearby_surveys"
                            ]
                        if basis == "interpolated":
                            attributes["poverty_years"] = [
                                r["year"] for r in survey_input["endpoints"]
                            ]
                        if basis in ("interpolated", "provider"):
                            observed = {k: v for k, v in raw.items() if k != "poverty"}
                            attributes["survey_only_bounds"] = list(
                                recipe.summarize(key, observed, plan.branches)[1:]
                            )
                        elif "wdi_match" in survey_input:
                            attributes["poverty_wdi_match"] = True
                if "violence" in leaves and "violence" in raw:
                    input_ids.append(
                        "population.json::" + raw["violence"]["population_locator"]
                    )
                data["observations"].append(
                    observation(
                        f"index:{key}:{code}:{year}",
                        code,
                        int(year),
                        value,
                        source["id"],
                        locator,
                        attributes=attributes,
                        evidence_kind="atlas_inference",
                        derivation={
                            "id": plan.version,
                            "version": "1.0",
                            "input_ids": input_ids or [locator],
                            "parameters": {
                                "node": key,
                                "panel_sha256": source["artifact"]["sha256"],
                            },
                            "rationale": definition,
                        },
                    )
                )
        historical.attach_context(
            data,
            key,
            read,
            overview,
            civic,
            site_review.DRILLDOWNS if revised else None,
        )
        ref = finish(data, out)
        ref["available_years"] = sorted(int(y) for y in panel["years"])
        yield ref


def group_hierarchy(tree, refs, legacy):
    old = {d["id"]: d for d in tree["domains"]}
    groups = [
        ("rights", "Human rights & governance", ["rights"]),
        (
            "material",
            recipe.ORIGINAL.label("material", legacy),
            ["economics", "basic_services"],
        ),
        ("quality", "Quality of life", ["health", "conflict"]),
        (
            "context",
            "Map & population context",
            ["population", "geography", "religious_context"],
        ),
    ]
    tree["domains"] = [
        {
            "id": k,
            "label": label,
            "role": "context" if k == "context" else "index_candidate",
            "subdomains": [s for member in members for s in old[member]["subdomains"]],
        }
        for k, label, members in groups
    ]
    tree["version"] = "5.0.0"
    tree["index_design"] = {
        "status": "pilot",
        "note": "Three equally weighted pillars describe territorial conditions for residents in 2012–2023. The wider research tree includes descriptive evidence and future measures.",
        "requirements": [
            "Quality of life weights health and physical safety equally. Each branch divides its weight equally among its children.",
            "Each input has fixed anchors. Missing inputs retain their weight and withhold the point estimate.",
            "Change compares the same metric and territory at two exact years. Historical categories retain the spatial and temporal support of their sources.",
        ],
    }
    indicators = {
        i["id"]: i
        for d in tree["domains"]
        for s in d["subdomains"]
        for i in s["indicators"]
    }
    for key, iid in recipe.INDICATORS.items():
        i = indicators[iid]
        i["synthesis"] = refs[recipe.metric(key)]["definition"]
    for slug, ids in MAPPING.items():
        ref = refs["condition:" + slug]
        for iid in ids:
            i = indicators[iid]
            for src in ref["sources"]:
                sid = src["registry_id"]
                if sid not in i["source_ids"]:
                    i["source_ids"].append(sid)
                prod = next((x for x in i["products"] if x["source_id"] == sid), None)
                if not prod:
                    prod = {
                        "source_id": sid,
                        "metric_ids": [],
                        "dataset_ids": [],
                        "release_ids": [],
                        "role": ref["definition"],
                    }
                    i["products"].append(prod)
                prod["metric_ids"].append(ref["metric_id"])


def publish(target, edition="r31"):
    revision = int(edition.removeprefix("r"))
    legacy = revision == 23
    extended = revision >= 25
    survey_bridges = revision >= 26
    civic = revision >= 27
    with_housing = revision >= 28
    validate_index = revision >= 29
    revised = revision >= 30
    development = revision >= 31
    date = EDITIONS[edition][10:20]

    plan = expanded.V2 if extended else recipe.ORIGINAL
    if survey_bridges:
        plan = replace(plan, version="resident-conditions-three-pillars-v3")
    if civic:
        plan = participation.PLAN
    overview = participation.OVERVIEW if civic else historical.OVERVIEW
    if with_housing:
        overview = {**overview, "material": [*overview["material"], housing.SLUG]}
        plan = replace(
            plan,
            historical={
                **plan.historical,
                **{
                    k: [housing.SLUG, *plan.historical[k]]
                    for k in ("progress", "material")
                },
            },
        )
    if revised:
        plan = reviewed_inputs.revised_recipe(plan)
        additions = {
            "material": ["archaeological_water", "supe_settlement_roles"],
            "quality": ["east_smithfield_sample"],
        }
        overview = {k: [*v, *additions.get(k, [])] for k, v in overview.items()}
        history = {k: list(v) for k, v in plan.historical.items()}
        for branch, slugs in additions.items():
            history[branch].extend(slugs)
            history["progress"].extend(slugs)
        for key, slugs in site_review.DRILLDOWNS.items():
            history[key].extend(slugs)
        plan = replace(plan, historical=history)
    if development:
        plan = development_index.plan(plan)
        overview = {**overview, "progress_bounds": [development_index.BOUNDS]}
    if target.exists():
        raise FileExistsError(target)
    manifest = json.loads((PARENT / "manifest.json").read_text())
    for f, record in manifest["artifacts"].items():
        if artifact_record(PARENT / f) != record:
            raise ValueError(f"Changed parent artifact {f}")
    refs = {r["metric_id"]: r for r in manifest["condition_evidence"]}
    with tempfile.TemporaryDirectory(dir=target.parent) as temp:
        scratch = Path(temp)
        stage = scratch / "release"
        stage.mkdir()
        # Shared files are immutable. The production packager materializes and verifies each pinned byte.
        for p in PARENT.iterdir():
            if p.name != "manifest.json":
                (stage / p.name).symlink_to(os.path.relpath(p, target))
        out = scratch / "products"
        new = stage / "pillars"
        new.mkdir()

        def read_file(file):
            path = (stage if file.startswith("pillars/") else PARENT) / file
            raw = path.read_bytes()
            return json.loads(gzip.decompress(raw) if file.endswith(".gzip") else raw)

        def read(slug):
            r = refs["condition:" + slug]
            path = (stage if r["data_file"].startswith("pillars/") else PARENT) / r[
                "data_file"
            ]
            return json.loads(gzip.decompress(path.read_bytes())), manifest[
                "artifacts"
            ][r["data_file"]]["sha256"]

        def register(r):
            for field in ("data_file", "download_file"):
                name = Path(r[field]).name
                shutil.copyfile(out / name, new / name)
                r[field] = "pillars/" + name
                manifest["artifacts"][r[field]] = artifact_record(new / name)
            r.pop("artifacts")
            mid = r["metric_id"]
            refs[mid] = r
            manifest["condition_evidence"].append(r)
            template = next(
                m for m in manifest["metrics"] if m["id"] == "condition:progress_pilot"
            )
            domain = r["domain"]
            family = {
                "health": "health_and_survival",
                "population": "population_and_settlement",
                "rights": "government_institutions",
                "economics": "material_conditions",
                "education": "education_and_learning",
            }
            manifest["metrics"].append(
                {
                    **template,
                    **{
                        k: r[k]
                        for k in (
                            "label",
                            "unit",
                            "definition",
                            "category_labels",
                            "available_years",
                            "data_file",
                            "download_file",
                        )
                    },
                    "id": mid,
                    "indicator": mid,
                    "safe_summary": r["definition"],
                    "source_release_ids": sorted(
                        {s["registry_id"] for s in r["sources"]}
                    ),
                    "taxonomy_ids": template["taxonomy_ids"]
                    if domain == "index"
                    else [family[domain]],
                    "temporal_policy": "explicit_model"
                    if survey_bridges
                    and mid
                    in {recipe.metric(k) for k in ("progress", "material", "poverty")}
                    else "exact_only"
                    if domain in ("index", "education")
                    or mid.removeprefix("condition:") in participation.VDEM
                    else "valid_interval",
                    "support_type": "World Bank territory context"
                    if domain == "index"
                    else "V-Dem country-year coding unit"
                    if mid.removeprefix("condition:") in participation.VDEM
                    else "Published statistical territory"
                    if domain == "education"
                    else "Source-specific study or polity",
                    "display_scale": dict(
                        transform="linear",
                        scale_version=plan.version,
                        **(
                            {"fixed_domain": r["display_domain"]}
                            if r["display_domain"]
                            else {}
                        ),
                    ),
                }
            )
            for s in r["sources"]:
                if s["registry_id"] not in {
                    a["id"] for a in manifest["source_releases"]
                }:
                    manifest["source_releases"].append(
                        {
                            "id": s["registry_id"],
                            "publisher": s["label"],
                            "license": s["license"],
                            "retrieved_on": date
                            if s["registry_id"]
                            in (
                                "atlas_three_pillars_v3",
                                "atlas_three_pillars_v4",
                                "atlas_three_pillars_r29",
                                "atlas_three_pillars_r30",
                            )
                            else s.get("retrieved_at", "2026-11-29")
                            if revised or s["registry_id"] == housing.SOURCE
                            else "2026-11-29",
                        }
                    )
                if s["url"] not in {a["url"] for a in manifest["citations"]}:
                    manifest["citations"].append(
                        {k: s[k] for k in ("label", "url", "license")}
                    )

        if with_housing:
            register(housing.derive(out))
        if civic:
            for ref in ethnography(out, settlement_only=True):
                register(ref)
            for ref in institutions.vdem(out, participation.VDEM):
                register(ref)
        for ref in equinox.derive(
            out,
            {**historical.FIELDS, **participation.EARLY}
            if civic
            else historical.FIELDS,
        ):
            register(ref)
        for annotation in historical.ANNOTATIONS:
            register(historical.witness(annotation, out))
        register(historical.life_bands(read, out))
        register(
            historical.paired(
                read,
                out,
                "oversight_profile",
                "Checks on the chief executive",
                "rights",
                ["equinox_executive_government", "equinox_executive_external"],
                ["government constraints", "outside constraints"],
            )
        )
        register(
            historical.paired(
                read,
                out,
                "provisioning_profile",
                "Irrigation and food storage",
                "economics",
                ["equinox_irrigation", "equinox_storage"],
                ["irrigation", "food storage"],
            )
        )
        panel = json.loads(
            gzip.decompress(
                (PARENT / manifest["progress_pilot"]["data_file"]).read_bytes()
            )
        )
        panel_file = manifest["progress_pilot"]["data_file"]
        source = read("progress_pilot")[0]["sources"][0]
        second_inputs = {}
        counts = {}
        if revised:
            locks = site_review.load_locks()
            for sid in ("hdro_2026", "faostat_fs", "iso_dictionary"):
                src = locks[sid]
                manifest["source_releases"].append(
                    {
                        "id": sid,
                        "publisher": src["label"],
                        "license": src["license"],
                        "retrieved_on": src["retrieved_on"],
                    }
                )
                manifest["citations"].append(
                    {
                        "label": src["label"],
                        "url": src["download_url"],
                        "license": src["license"],
                    }
                )
            for ref in site_review.products(out, locks):
                register(ref)
        if extended:
            manifest["taxonomies"][0]["families"].append(
                {"id": "education_and_learning", "label": "Education & learning"}
            )
            supports = {s["id"]: s for s in read("basic_water")[0]["supports"]}
            if development:
                development_locks = json.loads(development_sources.LOCK.read_bytes())
                crosswalk = json.loads(development_sources.CROSSWALK.read_bytes())
                for ref in development_sources.undp_products(
                    out, locks["hdro_2026"], supports
                ):
                    register(ref)
                for ref in development_sources.ahdi_products(
                    out, development_locks, supports, crosswalk
                ):
                    register(ref)
                register(development_index.bounds(out, refs, read, plan))
                write_json(new / development_sources.CROSSWALK.name, crosswalk)
                for ref in refs.values():
                    if (
                        ref["metric_id"].removeprefix("condition:")
                        in development_index.SOURCE_INDICATORS
                    ):
                        metric = next(
                            m
                            for m in manifest["metrics"]
                            if m["id"] == ref["metric_id"]
                        )
                        metric.update(
                            temporal_policy="exact_only",
                            support_type="Publisher's statistical series and native geography",
                        )
            for ref in education.publish(out, supports):
                register(ref)
            panel = {k: panel[k] for k in ("years", "entities", "files")}
            wdi = None
            if survey_bridges:
                wdi, lock = poverty.wdi_extract(
                    panel["entities"], stage / poverty.WDI_FILE
                )
                manifest["artifacts"][poverty.WDI_FILE] = artifact_record(
                    stage / poverty.WDI_FILE
                )
                manifest["source_releases"].append(
                    {
                        k: lock[k]
                        for k in (
                            "id",
                            "publisher",
                            "license",
                            "retrieved_on",
                            "source_update",
                        )
                    }
                )
                manifest["citations"].append(
                    {
                        "label": "WDI · national poverty gap at $3/day (2021 PPP)",
                        "url": lock["url"],
                        "license": lock["license"],
                    }
                )
                panel["poverty_policy"] = {
                    "id": poverty.METHOD,
                    "max_span_years": poverty.MAX_SPAN,
                    "wdi": lock,
                    "wdi_extract": manifest["artifacts"][poverty.WDI_FILE],
                }
            second_inputs = expanded.extend_panel(
                panel,
                refs,
                read,
                read_file,
                manifest,
                wdi,
                plan,
                {
                    **expanded.FIELDS,
                    **{k: [v[0]] for k, v in participation.FIELDS.items()},
                }
                if civic
                else expanded.FIELDS,
            )
            if validate_index:
                coverage.enrich(panel, stage / coverage.FILE)
                manifest["artifacts"][coverage.FILE] = artifact_record(
                    stage / coverage.FILE
                )
            if revised:
                reviewed_inputs.update_rights(panel, stage, plan)
                reviewed_inputs.apply_geography(panel, read_file, stage)
                for f in (reviewed_inputs.OSP, reviewed_inputs.CROSSWALK):
                    manifest["artifacts"][f] = artifact_record(stage / f)
            if development:
                development_index.apply(panel, refs, read, plan)
            panel["inputs"] = {
                f: manifest["artifacts"][f]
                for f in sorted(
                    set(panel["files"].values())
                    | {p["file"] for p in second_inputs.values()}
                    | {"population.json", panel_file}
                    | ({coverage.FILE} if validate_index else set())
                    | (
                        {reviewed_inputs.OSP, reviewed_inputs.CROSSWALK}
                        if revised
                        else set()
                    )
                )
            }
            panel["recipe"] = plan.version
            panel["paired_inputs"] = second_inputs
            panel["survey_metadata"] = json.loads(
                Path("data/registry/pip-source-lock.json").read_text()
            )["sha256"]
            panel_file = "pillars/score-inputs.json.gzip"
            write_json(out / "score-inputs.json", panel)
            (stage / panel_file).write_bytes(
                gzip.compress((out / "score-inputs.json").read_bytes(), mtime=0)
            )
            manifest["artifacts"][panel_file] = artifact_record(stage / panel_file)
            source = {
                **source,
                "id": plan.version,
                "registry_id": "atlas_three_pillars_v2",
                "label": "Atlas resident conditions, expanded inputs",
                "citation": "Atlas r25. See the pinned score input panel for all source observations and transformations.",
                "url": "?metric=condition:index_progress&year=2023&release=" + RID,
                "artifact": manifest["artifacts"][panel_file],
            }
            if survey_bridges:
                source.update(
                    registry_id="atlas_three_pillars_v3",
                    citation="Atlas r26. Survey observations and interpolated poverty gaps are identified in the pinned score panel.",
                    url="?metric=condition:index_progress&year=2023&release="
                    + POVERTY_RID,
                )
            if civic:
                source.update(
                    registry_id="atlas_three_pillars_v4",
                    citation="Atlas r27. Civic participation and consultation use the V-Dem v16 ordinal series. See the pinned panel and codebook.",
                    url="?metric=condition:index_progress&year=2023&release="
                    + CIVIC_RID,
                )
        if validate_index:
            source.update(
                registry_id="atlas_three_pillars_r29",
                label="Atlas resident conditions · r29",
                citation="Atlas r29. Score panel with dated survey and reference-year level inputs.",
                url="?metric=condition:index_progress&year=2023&release=" + LATEST_RID,
            )
            if revised:
                source.update(
                    id=plan.version,
                    registry_id="atlas_three_pillars_r30",
                    label="Atlas resident conditions · r30",
                    citation="Atlas r30. V-Dem v16 original-scale estimates, paired original categories and reviewed UCDP support.",
                    url="?metric=condition:index_progress&year=2023&release="
                    + EDITIONS[edition],
                )
            if development:
                source.update(
                    registry_id="atlas_three_pillars_r31",
                    label="Atlas resident conditions · r31",
                    citation="Atlas r31. Four native UNDP components within fixed concept weights. Historical inputs and logical bounds are published separately.",
                )
            model_source = panel["coverage_inputs"]["source"]
            manifest["source_releases"].append(
                {
                    "id": model_source["id"],
                    "publisher": "World Bank PIP",
                    "license": model_source["license"],
                    "retrieved_on": model_source["retrieved_on"],
                }
            )
            manifest["citations"].append(
                {
                    "label": "World Bank PIP reference-year estimates",
                    "url": model_source["download_url"],
                    "license": model_source["license"],
                }
            )
        for ref in score_layers(
            manifest,
            read,
            out,
            panel,
            legacy,
            plan,
            panel_file,
            source,
            counts,
            overview,
            civic,
        ):
            register(ref)
        group_hierarchy(manifest["research_hierarchy"], refs, legacy)
        if extended:
            expanded.update_ledger(manifest["research_hierarchy"], refs)
        if civic:
            participation.add_ledger(manifest["research_hierarchy"], refs)
        if with_housing:
            housing.add_ledger(manifest["research_hierarchy"])
        bce = {}
        for mid, r in refs.items():
            if r["coverage"]["start_year"] > 0 or r.get("year_files"):
                continue
            rows = [
                v
                for v in read(mid.split(":")[1])[0]["observations"]
                if v["start_year"] <= 0 and v["status"] == "known"
            ]
            if not rows:
                continue
            bce[mid] = {
                "records": len(rows),
                "supports": len({v["support_id"] for v in rows}),
                "inferred": sum(
                    v["evidence_kind"] in ("atlas_inference", "source_inference")
                    for v in rows
                ),
                "example_year": max(-9999, min(v["start_year"] for v in rows))
                if any(v["start_year"] <= -9999 < v["end_year_exclusive"] for v in rows)
                else min(v["start_year"] for v in rows),
            }
            calculated = sum(v["evidence_kind"] == "atlas_calculation" for v in rows)
            if calculated:
                bce[mid]["calculated"] = calculated
        manifest["pillar_index"] = {
            "version": plan.version,
            "root": recipe.metric(recipe.ROOT),
            "nodes": [n for _, n in plan.nodes(legacy)],
            "bce": bce,
        }
        if not legacy:
            index = manifest["pillar_index"]
            index["nodes"] = taxonomy.describe(
                list(plan.nodes()),
                panel["files"],
                refs.values(),
                plan,
                second_inputs,
                counts,
                development_index.CONCEPTS
                if development
                else participation.CONCEPTS
                if civic
                else expanded.CONCEPTS
                if extended
                else taxonomy.CONCEPTS,
                development_index.PROVIDERS
                if development
                else participation.PROVIDERS
                if civic
                else expanded.PROVIDERS
                if extended
                else taxonomy.PROVIDERS,
            )
            index["display_bands"] = taxonomy.BANDS
            if survey_bridges:
                review = poverty_review.profile(panel)
                write_json(new / "poverty-source-review.json", review)
                poverty.update_ledger(
                    index, manifest["research_hierarchy"], lock, review
                )
        if validate_index:
            from . import case_studies

            if revised:
                site_review.attach_ledger(manifest["research_hierarchy"], refs)
                manifest["research_hierarchy"]["index_design"]["requirements"][0] = (
                    "Quality of life weights health and nutrition, physical safety, and schooling equally."
                )
                for node in index["nodes"]:
                    key = node["metric_id"].removeprefix("condition:index_")
                    if key in reviewed_inputs.FIELDS:
                        node["taxonomy"].update(
                            estimate_scale="original_scale_posterior"
                        )
                        node["taxonomy"]["inputs"].append(
                            {
                                "label": "V-Dem original-scale estimates, ordinal codes and source bounds",
                                "file": reviewed_inputs.OSP,
                            }
                        )
            if development:
                development_index.ledger(manifest["research_hierarchy"], refs)
            case_studies.publish(
                read,
                stage,
                manifest,
                site_review.CATALOG if revised else case_studies.CATALOG,
            )
            if revised:
                from . import proxy_review

                proxy_review.augment(read, read_file, stage, manifest, locks, panel)
            if development:
                development_index.audit(stage, read, crosswalk, refs, plan)
            coverage.update_ledger(index, manifest["research_hierarchy"], model_source)
        write_json(
            new / "hierarchy.json",
            {
                "research": manifest["research_hierarchy"],
                "index": manifest["pillar_index"],
            },
        )
        for annotation in historical.ANNOTATIONS:
            shutil.copyfile(annotation, new / annotation.name)
        added = {"pillars/" + f.name: artifact_record(f) for f in new.iterdir()}
        manifest["artifacts"].update(added)
        manifest["transformations"].append(
            {
                "id": plan.version,
                "version": "1.0",
                "input_artifact_ids": ["seshat_equinox_v1_archive"]
                + (
                    [
                        "vdem_v16_country_year_rdata",
                        "vdem_v16_codebook",
                        "dplace-ea-v3.3",
                    ]
                    if civic
                    else []
                )
                + (list(locks) if revised else [])
                + ([v["id"] for v in development_locks.values()] if development else [])
                + ([housing.SOURCE] if with_housing else [])
                + ([model_source["id"], "jme_2026_survey"] if validate_index else [])
                + ([lock["id"]] if survey_bridges else [])
                + (
                    ["undp_hdro", "unesco_uis_literacy", "pip_20260922_surveys_3usd"]
                    if extended
                    else []
                ),
                "parameters": {
                    "parent_manifest": artifact_record(PARENT / "manifest.json"),
                    **(
                        {
                            "development_locks": development_locks,
                            "hdro_source": locks["hdro_2026"],
                            "ahdi_territories": artifact_record(
                                development_sources.CROSSWALK
                            ),
                        }
                        if development
                        else {}
                    ),
                    **(
                        {"housing_source_lock": json.loads(housing.LOCK.read_text())}
                        if with_housing
                        else {}
                    ),
                    **(
                        {
                            "poverty_policy": panel["poverty_policy"],
                            "holdout_validation": panel["poverty_validation"],
                        }
                        if survey_bridges
                        else {}
                    ),
                    **(
                        {
                            "score_panel": manifest["artifacts"][panel_file],
                            "education_locks": json.loads(education.LOCK.read_text()),
                            "source_inputs": panel["inputs"],
                        }
                        if extended
                        else {}
                    ),
                    "panel": manifest["artifacts"][
                        manifest["progress_pilot"]["data_file"]
                    ],
                    "document_annotations": {
                        a.name: artifact_record(a) for a in historical.ANNOTATIONS
                    },
                },
                "output_artifacts": added,
            }
        )
        manifest.update(
            release_id=EDITIONS[edition],
            published_on=date,
        )
        validate_release_manifest(
            manifest,
            {k for t in manifest["transformations"] for k in t["input_artifact_ids"]},
        )
        write_json(stage / "manifest.json", manifest)
        stage.rename(target)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--edition", choices=EDITIONS, default="r31")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    publish(args.output or PARENT.parent / EDITIONS[args.edition], args.edition)
