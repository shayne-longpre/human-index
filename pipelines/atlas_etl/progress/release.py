"""Publish the r21 pilot, historical evidence and historical regional allocation as one immutable release."""

import argparse
import gzip
import json
import shutil
import tempfile
from pathlib import Path
from ..core import artifact_record, write_json, sha256
from ..catalog import validate_release_manifest
from . import historical, justice, life_bands
from .model import DOMAINS
from ..conditions import equinox
from .pilot import Inputs, PARENT, PANEL, VERSION, build, index_layer

RID = "atlas-mvp-2026-11-28-r21"
MAP = {
    "condition:food_provisioning": "subsistence_organization",
    "condition:justice_setting": "formal_justice_institutions",
    "condition:babylon_law": "group_legal_status",
    "condition:life_band_inference": "life_expectancy",
    "condition:equinox_water": "water_infrastructure",
    "condition:ea070": "freedom_from_servitude",
    "condition:ea066": "historical_institutional_features",
    "condition:ea072": "historical_institutional_features",
    "condition:ea074": "group_legal_status",
    "condition:caries_people": "oral_health",
    "condition:caries_teeth": "oral_health",
}


def publish(target):
    if target.exists():
        raise FileExistsError(target)
    inputs = Inputs()
    m = inputs.manifest
    for name, rec in m["artifacts"].items():
        if artifact_record(PARENT / name) != rec:
            raise ValueError(f"Changed parent file {name}")
    with tempfile.TemporaryDirectory(dir=target.parent) as temp:
        stage = Path(temp) / "release"
        shutil.copytree(PARENT, stage)
        out = Path(temp) / "derived"
        products = historical.ethnography(out) + historical.dental(out) + historical.legal_text(out)
        products += equinox.derive(
            out,
            {
                "drinking water supply systems": (
                    "equinox_water",
                    "Drinking-water infrastructure · Equinox",
                    "basic_services",
                    "source code",
                    "Source-coded polity water infrastructure, including inferred presence and absence. Resident access and water safety require independent evidence.",
                )
            },
        )
        products.append(justice.derive(inputs, out))
        products.append(life_bands.derive(inputs, out))
        panel = build(out, inputs)
        products.append(index_layer(panel, out))
        hist = []
        for c in products[:-1]:
            d = json.loads(gzip.decompress((out / Path(c["data_file"]).name).read_bytes()))
            supports = {s["id"]: s for s in d["supports"]}
            for r in d["observations"]:
                if r["status"] != "known":
                    continue
                s = supports[r["support_id"]]
                hist.append(
                    dict(
                        metric=c["metric_id"],
                        id=r["id"],
                        label=s["label"],
                        point=s["point"],
                        start=r["start_year"],
                        end=r["end_year_exclusive"],
                        category=r["attributes"].get("atlas_category")
                        or d["category_labels"][r["category"]],
                        basis=r["evidence_kind"],
                        date=r["attributes"].get("date_label"),
                        source=r["source_id"],
                        locator=r["original_record_locator"],
                    )
                )
        # Include already released deep-time mortality reconstructions with their own cited model assumptions.
        life_ref = next(
            c for c in m["condition_evidence"] if c["metric_id"] == "condition:historical_life"
        )
        life = inputs.read(life_ref["data_file"])
        for r in life["observations"]:
            if r["temporal_basis"] != "period_summary" or r["status"] != "known":
                continue
            s = next(s for s in life["supports"] if s["id"] == r["support_id"])
            v = r["value"]
            category = (
                f"{v:g} years at birth"
                if v is not None
                else f"{r.get('lower')}–{r.get('upper')} years at birth"
            )
            hist.append(
                dict(
                    metric=life_ref["metric_id"],
                    id=r["id"],
                    label=s["label"],
                    point=s["point"],
                    start=r["start_year"],
                    end=r["end_year_exclusive"],
                    category=category,
                    basis=r["evidence_kind"],
                    date=r["attributes"].get("source_date_label"),
                    source=r["source_id"],
                    locator=r["original_record_locator"],
                )
            )
        for slug in (
            "seshat_human_sacrifice",
            "seshat_court",
            "seshat_formal_legal_code",
            "seshat_food_storage_site",
        ):
            ref = next(c for c in m["condition_evidence"] if c["metric_id"] == "condition:" + slug)
            facts = inputs.read(ref["data_file"])
            by_id = {s["id"]: s for s in facts["supports"]}
            for r in facts["observations"]:
                if r["status"] != "known":
                    continue
                s = by_id[r["support_id"]]
                hist.append(
                    dict(
                        metric=ref["metric_id"],
                        id=r["id"],
                        label=s["label"],
                        point=s["point"],
                        start=r["start_year"],
                        end=r["end_year_exclusive"],
                        category=facts["category_labels"][r["category"]],
                        date=r["attributes"].get("date_label"),
                        basis=r["evidence_kind"],
                        source=r["source_id"],
                        locator=r["original_record_locator"],
                    )
                )
        write_json(out / "progress/history.json", hist)
        shutil.copytree(out / "progress", stage / "progress")
        shutil.copyfile(
            "data/decisions/progress-territories-v1.json", stage / "progress/territories.json"
        )
        shutil.copyfile(
            historical.EA / "cldf/sources.bib", stage / "progress/ethnographic-references.bib"
        )
        shutil.copyfile(
            "data/registry/progress-source-lock.json", stage / "progress/source-lock.json"
        )
        lock = json.loads((stage / "progress/source-lock.json").read_text())
        for a in lock["artifacts"]:
            if artifact_record(Path(a["path"])) != {k: a[k] for k in ("bytes", "sha256")}:
                raise ValueError(f"Changed pinned input: {a['path']}")
        shutil.copyfile(historical.SITES, stage / "progress/archaeological-sites.json")
        added = {
            str(p.relative_to(stage)): artifact_record(p) for p in (stage / "progress").iterdir()
        }
        subdomains = {
            s["id"]: s for d in m["research_hierarchy"]["domains"] for s in d["subdomains"]
        }
        for parent_measure, slug, title in [
            ("disease_burden", "oral_health", "Dental caries in archaeological samples"),
            ("water", "water_infrastructure", "Historical drinking-water infrastructure"),
        ]:
            group = next(
                s
                for s in subdomains.values()
                if any(i["id"] == parent_measure for i in s["indicators"])
            )
            group["indicators"].append(
                dict(
                    id=slug,
                    label=title,
                    products=[],
                    source_ids=[],
                    synthesis="Compare dated evidence within the documented sample or polity.",
                )
            )
        leaves = {
            i["id"]: i
            for d in m["research_hierarchy"]["domains"]
            for s in d["subdomains"]
            for i in s["indicators"]
        }
        sources = {s["id"] for s in m["source_releases"]}
        for c in products:
            mid = c["metric_id"]
            for field in ["data_file", "download_file"]:
                filename = Path(c[field]).name
                path = f"conditions/r21/{filename}"
                (stage / path).parent.mkdir(exist_ok=True)
                shutil.copyfile(out / filename, stage / path)
                added[path] = artifact_record(stage / path)
                c[field] = path
            c.pop("artifacts")
            m["condition_evidence"].append(c)
            template = dict(next(x for x in m["metrics"] if x["id"] == "condition:child_stunting"))
            m["metrics"].append(
                {
                    **template,
                    "id": mid,
                    "indicator": mid,
                    "label": c["label"],
                    "unit": c["unit"],
                    "definition": c["definition"],
                    "available_years": c["available_years"],
                    "taxonomy_ids": {
                        "rights": ["government_institutions"],
                        "health": ["health_and_survival"],
                        "basic_services": ["infrastructure_access"],
                        "economics": ["economic_activity"],
                        "index": [
                            "health_and_survival",
                            "material_conditions",
                            "government_institutions",
                        ],
                    }[c["domain"]],
                    "temporal_policy": "exact_only"
                    if mid
                    in {
                        "condition:progress_pilot",
                        "condition:food_provisioning",
                        "condition:ea066",
                        "condition:ea070",
                        "condition:ea072",
                        "condition:ea074",
                    }
                    else "explicit_model"
                    if mid == "condition:life_band_inference"
                    else "valid_interval",
                    "data_file": c["data_file"],
                    "download_file": c["download_file"],
                    "category_labels": c["category_labels"],
                    "support_type": "Source-specific dated samples"
                    if c["domain"] != "index"
                    else "World Bank territory context",
                    "source_release_ids": [s["registry_id"] for s in c["sources"]],
                    "safe_summary": c["definition"],
                    "display_scale": {
                        "transform": "categorical" if c["category_labels"] else "linear",
                        "scale_version": "pilot-v1",
                        **({"fixed_domain": [0, 100]} if not c["category_labels"] else {}),
                    },
                }
            )
            for s in c["sources"]:
                sid = s["registry_id"]
                if sid not in sources:
                    m["source_releases"].append(
                        dict(
                            id=sid,
                            publisher=s["label"],
                            license=s["license"],
                            retrieved_on="2026-11-28",
                        )
                    )
                    sources.add(sid)
                    m["citations"].append({k: s[k] for k in ("label", "license", "url")})
                if mid not in MAP:
                    continue
                leaf = leaves[MAP[mid]]
                product = next((p for p in leaf["products"] if p["source_id"] == sid), None)
                if not product:
                    product = dict(
                        source_id=sid,
                        metric_ids=[],
                        release_ids=[],
                        dataset_ids=[],
                        role=s["label"],
                        acquired=True,
                    )
                    leaf["products"].append(product)
                    leaf["source_ids"].append(sid)
                product["metric_ids"].append(mid)
                product["issue"] = (
                    "Dated sample evidence. Inspect source codes, study scope and the group examined."
                )
                leaf["gap_note"] = (
                    "These selected observations apply to the documented facet and sampled populations."
                )
        tree = m["research_hierarchy"]
        tree.update(id="human-conditions-hierarchy-v4", version="4.0.0")
        tree["index_design"].update(
            status="pilot",
            note="Pilot v1 combines nine modern measures in four domains. All components are required for a territory point. Earlier evidence can be explored by dated sample and model grid.",
        )
        tree["index_design"]["requirements"] = [
            "A territory-year needs all nine inputs for a point. Missing components retain their weight and determine the possible score range.",
            "Each of the four domains has a 25% baseline weight. The alternative gives survival and nutrition 40% and each other domain 20%.",
            "The trend follows the same eligible territories from 2012 through 2023. Annual resident counts weight their territorial scores.",
            "Historical samples retain their own date, population and method. Documented features and sampled health outcomes can be explored individually.",
        ]
        leaves["oral_health"]["vocabulary_id"] = "caries_sample_percent"
        tree["vocabularies"].append(
            dict(
                id="caries_sample_percent",
                label="Share of the examined sample with caries",
                codes=[
                    dict(id=k, label=v)
                    for k, v in [
                        ("zero", "0%"),
                        ("low", "Above 0 to under 10%"),
                        ("moderate", "10 to under 25%"),
                        ("high", "25 to under 50%"),
                        ("majority", "50% or more"),
                    ]
                ],
            )
        )
        pilot_leaves = {
            "life": "life_expectancy",
            "stunting": "stunting",
            "gdp": "gdp_per_person",
            "water": "water",
            "electricity": "electricity",
            "torture": "freedom_from_torture",
            "press": "media_censorship",
            "conscience": "religious_freedom",
            "violence": "organized_violence_country_year",
        }
        for domain, keys in DOMAINS.items():
            for key in keys:
                label, unit, worst, best, scale = panel["measures"][key]
                leaves[pilot_leaves[key]]["synthesis"] = (
                    f"The modern pilot uses {label} ({unit}) in {domain}. "
                    f"On the {scale} scale, {worst:,} maps to 0 points and {best:,} to 100. "
                    + (
                        "This series carries the full domain weight. "
                        if len(keys) == 1
                        else f"This series carries 1/{len(keys)} of the domain weight. "
                    )
                    + "Other products on this row provide context."
                )
        write_json(stage / "progress/hierarchy.json", tree)
        added["progress/hierarchy.json"] = artifact_record(stage / "progress/hierarchy.json")
        m.update(
            release_id=RID,
            published_on="2026-11-28",
            progress_pilot={
                "data_file": "progress/pilot.json.gzip",
                "history_file": "progress/history.json",
                "version": VERSION,
            },
        )
        m["transformations"].append(
            dict(
                id=VERSION,
                version="1.0",
                input_artifact_ids=["ucdp_organized_violence_cy_26_1_zip", "world_bank_population"],
                parameters=dict(
                    parent_manifest_sha256=sha256(PARENT / "manifest.json"),
                    input_files=inputs.artifacts,
                    external_inputs=lock,
                    concordance=artifact_record(PANEL),
                    recipe=panel["measures"],
                    weights=panel["weights"],
                    cohort=panel["cohort"],
                ),
                output_artifacts=added,
            )
        )
        m["artifacts"].update(added)
        validate_release_manifest(
            m, {k for t in m["transformations"] for k in t["input_artifact_ids"]}
        )
        write_json(stage / "manifest.json", m)
        stage.rename(target)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=PARENT.parent / RID)
    publish(parser.parse_args().output)
