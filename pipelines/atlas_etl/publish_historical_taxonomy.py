"""Publish r18: historical display bands, a research hierarchy and three rights tables."""
from __future__ import annotations

import argparse
import copy
import json
import shutil
import tempfile
from pathlib import Path

from .catalog import validate_release_manifest
from .core import artifact_record, sha256, write_json
from .institutional_evidence import derive

RELEASE_ID = "atlas-mvp-2026-11-28-r18"
BINS = [0, 20, 30, 40, 50, 60, 70, 80, 90, 130]
RIGHTS_TRANSFORM = "vdem-rights-expansion-v1"
# Concise Atlas display paraphrases; original numeric categories are unchanged.
# Full definitions remain in the pinned v16 codebook at the cited printed pages.
RIGHTS_FIELDS = {
    "v2cltort_ord": {
        "domain": "government_institutions", "label": "Protection from state torture",
        "unit": "source category", "kind": "ordinal", "codebook_page": 194,
        "codes": {0: "Systematic torture", 1: "Frequent torture", 2: "Occasional torture", 3: "Isolated torture", 4: "No state torture"},
        "meaning": "Source expert-model ordinal assessment of state torture; labels are concise paraphrases. No individual exposure rate or ancient extrapolation.",
    },
    "v2clacjust_ord": {
        "domain": "government_institutions", "label": "Civil liberties across social classes",
        "unit": "source category", "kind": "ordinal", "codebook_page": 199,
        "codes": {0: "Very large class disparity", 1: "Large class disparity", 2: "Moderate class disparity", 3: "Small class disparity", 4: "Equal civil liberties across classes"},
        "meaning": "Source expert-model ordinal comparison of poorer and richer groups' civil liberties. Equality can coexist with low liberties for everyone; this is not an absolute rights level.",
    },
    "v2mecenefm_ord": {
        "domain": "government_institutions", "label": "Government censorship of print/broadcast media",
        "unit": "source category", "kind": "ordinal", "codebook_page": 226,
        "codes": {0: "Routine direct censorship", 1: "Routine indirect censorship", 2: "Selective direct censorship", 3: "Selective indirect censorship", 4: "Censorship exceptional and usually sanctioned"},
        "meaning": "Source expert-model ordinal media censorship assessment. Source blanks stay unknown; absence of print/broadcast media is not evidence that public expression was free or prohibited.",
    },
}


def rebin_life(source: dict, population: dict) -> dict:
    result = copy.deepcopy(source)
    weights = {(row["code"], row["year"]): row["value"] for row in population["observations"]}
    values = {(row["code"], row["year"]): row["value_years"] for row in source["observations"]}
    for summary in result["summaries"]:
        bins = [{"lower_inclusive": a, "upper_exclusive": b, "population": 0} for a, b in zip(BINS, BINS[1:])]
        for (code, year), value in values.items():
            weight = weights.get((code, year))
            if year != summary["year"] or value is None or weight is None:
                continue
            bucket = next((item for item in bins if item["lower_inclusive"] <= value < item["upper_exclusive"]), None)
            if bucket is None:
                raise ValueError(f"Life expectancy outside display bins: {code}/{year}")
            bucket["population"] += weight
        if sum(item["population"] for item in bins) + summary["unknown_condition_population"] != summary["population"]:
            raise ValueError("Rebinning failed population conservation")
        summary["bins"] = bins
    assert result["observations"] == source["observations"]
    return result


def publish(base: Path, output: Path, derived: Path, hierarchy_path: Path, candidate_lock: Path) -> dict:
    if output.exists():
        raise ValueError(f"Refusing to overwrite {output}")
    manifest = json.loads((base / "manifest.json").read_text())
    if manifest["release_id"] != "atlas-mvp-2026-11-27-r17":
        raise ValueError("r18 requires reviewed r17")
    for name, record in manifest["artifacts"].items():
        if artifact_record(base / name) != record:
            raise ValueError(f"Inherited artifact changed: {name}")
    catalog = derive(candidate_lock, derived, fields=RIGHTS_FIELDS, transform_id=RIGHTS_TRANSFORM)
    hierarchy = json.loads(hierarchy_path.read_text())
    output.parent.mkdir(parents=True, exist_ok=True)
    stage_parent = Path(tempfile.mkdtemp(prefix=".atlas-taxonomy-", dir=output.parent))
    staged = stage_parent / RELEASE_ID
    try:
        shutil.copytree(base, staged)
        new_files = []
        for item in catalog:
            for field in ("data_file", "download_file"):
                name = item[field]
                shutil.copyfile(derived / Path(name).name, staged / name)
                new_files.append(name)
        metric = next(item for item in manifest["metrics"] if item["id"] == "life_expectancy_at_birth")
        old_file = metric["data_file"]
        new_file = "core-signals/life-expectancy-historical-bands.json"
        write_json(staged / new_file, rebin_life(json.loads((base / old_file).read_text()), json.loads((base / "population.json").read_text())))
        metric["data_file"] = new_file
        metric["display_scale"] = {"transform": "linear", "fixed_domain": [0, 100], "bins": BINS, "scale_version": "life-expectancy-historical-bands-v2"}
        write_json(staged / "research-hierarchy.json", hierarchy)
        new_files.extend([new_file, "research-hierarchy.json"])
        outputs = {name: artifact_record(staged / name) for name in new_files}
        manifest["artifacts"].update(outputs)
        manifest["research_hierarchy"] = hierarchy
        manifest["institutional_evidence"]["datasets"].extend(catalog)
        manifest["institutional_evidence"]["interpretation"] = "Separate source country-year records for institutional form, legal suffrage, religion policy, state torture, class disparities and media censorship. No ancient backfill, population join or Atlas composite score has been calculated."
        source = next(item for item in manifest["source_releases"] if item["id"] == "vdem-country-year-v16")
        source["profile"]["published_variable_count"] = len(manifest["institutional_evidence"]["datasets"])
        manifest["transformations"].append({
            "id": "historical-taxonomy-and-rights-v1", "version": "1.0.0",
            "input_artifact_ids": ["vdem_v16_country_year_rdata", "vdem_v16_codebook", "r17_life_expectancy", "r17_population", "research_hierarchy_v1"],
            "parameters": {"base_manifest_sha256": sha256(base / "manifest.json"),
                "life_expectancy_sha256": sha256(base / old_file), "population_sha256": sha256(base / "population.json"),
                "hierarchy_sha256": sha256(hierarchy_path), "candidate_lock_sha256": sha256(candidate_lock),
                "selected_variables": list(RIGHTS_FIELDS), "life_bins": BINS,
                "policy": "source observations unchanged; source-specific categories retained; no inference or index values published"},
            "validation": {"source_rows_per_variable": 28092, "known_rights_values_added": sum(item["known_value_count"] for item in catalog), "life_population_conserved": True},
            "output_artifacts": outputs,
        })
        manifest["release_id"] = RELEASE_ID
        manifest["published_on"] = "2026-11-28"
        manifest["limitations"].append("The research hierarchy spans historical concepts, not verified coverage for 12000 years. New participation vocabularies are unpopulated; domain index values are not computed. Lower life-expectancy bands do not add ancient observations.")
        ids = {item for transformation in manifest["transformations"] for item in transformation["input_artifact_ids"]}
        validate_release_manifest(manifest, ids)
        write_json(staged / "manifest.json", manifest)
        staged.replace(output)
    finally:
        shutil.rmtree(stage_parent)
    return {"release_id": RELEASE_ID, "rights_variables_added": len(catalog), "known_rights_values_added": sum(item["known_value_count"] for item in catalog)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", type=Path, default=Path("apps/web/public/atlas/releases/atlas-mvp-2026-11-27-r17"))
    parser.add_argument("--output", type=Path, default=Path(f"apps/web/public/atlas/releases/{RELEASE_ID}"))
    parser.add_argument("--derived", type=Path, default=Path("data/derived/rights-r18"))
    parser.add_argument("--hierarchy", type=Path, default=Path("data/registry/research-hierarchy-v1.json"))
    parser.add_argument("--candidate-lock", type=Path, default=Path("data/registry/candidate-source-lock.json"))
    args = parser.parse_args()
    print(json.dumps(publish(args.base, args.output, args.derived, args.hierarchy, args.candidate_lock)))


if __name__ == "__main__":
    main()
