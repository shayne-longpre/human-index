"""Publish three-pillar scores and historical evidence from immutable, verified releases."""

import argparse
import gzip
import json
import os
import shutil
import tempfile
from pathlib import Path

from ..catalog import validate_release_manifest
from ..conditions import equinox
from ..conditions.common import dataset, finish, observation
from ..core import artifact_record, write_json
from ..progress.model import MEASURES
from . import historical, recipe, taxonomy

PARENT = Path("apps/web/public/atlas/releases/atlas-mvp-2026-11-28-r22")
RID = "atlas-mvp-2026-11-29-r24"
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


def score_layers(manifest, read, out, panel, legacy):
    panel_file = manifest["progress_pilot"]["data_file"]
    base, _ = read("progress_pilot")
    source = base["sources"][0]
    if source["artifact"] != manifest["artifacts"][panel_file]:
        raise ValueError("Pilot panel identity mismatch")
    for key, node in recipe.nodes(legacy):
        children = recipe.BRANCHES.get(key, ("", []))[1]
        definition = (
            (
                "Arithmetic mean of "
                + ", ".join(recipe.label(c, legacy) for c in children)
                + ". Each child retains equal weight. A point requires complete inputs."
            )
            if children
            else (
                f"{MEASURES[key][0]} in {MEASURES[key][1]}. {MEASURES[key][4]} scale from {MEASURES[key][2]} (0 points) to {MEASURES[key][3]} (100 points), clipped at the anchors."
            )
        )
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
            "id": recipe.VERSION,
            "version": "1.0",
            "parameters": {
                "node": key,
                "panel_file": panel_file,
                "panel_sha256": source["artifact"]["sha256"],
                "children": node["children"],
                "normalization": {k: MEASURES[k] for k in recipe.leaves(key)},
            },
        }
        for year, entities in panel["years"].items():
            for code, entity in entities.items():
                raw = entity["raw"]
                value, lo, hi = recipe.summarize(key, raw)
                locator = f"{panel_file}::years/{year}/{code}/raw"
                attributes = {
                    "missing_weight_bounds": [lo, hi],
                    "region": panel["entities"][code]["region"],
                    "residents": entity["population"],
                    "fixed_cohort": code in panel["cohort"],
                }
                if children:
                    attributes["child_levels"] = {
                        recipe.metric(c): recipe.summarize(c, raw)[0] for c in children
                    }
                else:
                    attributes.update(
                        source_measure=raw.get(key), raw_unit=MEASURES[key][1]
                    )
                input_ids = [
                    f"{panel['files'][k]}::{raw[k]['locator']}"
                    for k in recipe.leaves(key)
                    if k in raw
                ]
                if "violence" in recipe.leaves(key) and "violence" in raw:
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
                            "id": recipe.VERSION,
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
        historical.attach_context(data, key, read)
        ref = finish(data, out)
        ref["available_years"] = sorted(int(y) for y in panel["years"])
        yield ref


def group_hierarchy(tree, refs, legacy):
    old = {d["id"]: d for d in tree["domains"]}
    groups = [
        ("rights", "Human rights & governance", ["rights"]),
        (
            "material",
            recipe.label("material", legacy),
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


def publish(target, legacy=False):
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
                "rights": "government_institutions",
                "economics": "material_conditions",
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
                    "temporal_policy": "exact_only"
                    if domain == "index"
                    else "valid_interval",
                    "support_type": "World Bank territory context"
                    if domain == "index"
                    else "Source-specific study or polity",
                    "display_scale": dict(
                        transform="linear",
                        scale_version=recipe.VERSION,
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
                            "retrieved_on": "2026-11-29",
                        }
                    )
                if s["url"] not in {a["url"] for a in manifest["citations"]}:
                    manifest["citations"].append(
                        {k: s[k] for k in ("label", "url", "license")}
                    )

        for ref in equinox.derive(out, historical.FIELDS):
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
        for ref in score_layers(manifest, read, out, panel, legacy):
            register(ref)
        group_hierarchy(manifest["research_hierarchy"], refs, legacy)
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
        manifest["pillar_index"] = {
            "version": recipe.VERSION,
            "root": recipe.metric(recipe.ROOT),
            "nodes": [n for _, n in recipe.nodes(legacy)],
            "bce": bce,
        }
        if not legacy:
            index = manifest["pillar_index"]
            index["nodes"] = taxonomy.describe(
                list(recipe.nodes()), panel["files"], refs.values()
            )
            index["display_bands"] = taxonomy.BANDS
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
                "id": recipe.VERSION,
                "version": "1.0",
                "input_artifact_ids": ["seshat_equinox_v1_archive"],
                "parameters": {
                    "parent_manifest": artifact_record(PARENT / "manifest.json"),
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
            release_id=LEGACY_RID if legacy else RID, published_on="2026-11-29"
        )
        validate_release_manifest(
            manifest,
            {k for t in manifest["transformations"] for k in t["input_artifact_ids"]},
        )
        write_json(stage / "manifest.json", manifest)
        stage.rename(target)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--edition", choices=("r23", "r24"), default="r24")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    legacy = args.edition == "r23"
    publish(args.output or PARENT.parent / (LEGACY_RID if legacy else RID), legacy)
