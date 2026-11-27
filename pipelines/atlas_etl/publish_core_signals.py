"""Compose the reviewed core signals and HYDE into a new immutable release."""

from __future__ import annotations

import argparse
import csv
import json
import shutil
import tempfile
from pathlib import Path

from .catalog import validate_release_manifest
from .core import artifact_record, write_json
from .hyde_population import SOURCE_ID as HYDE_ID
from .population_surface import sha256
from .temporal_estimates import interpolate


RELEASE_ID = "atlas-mvp-2026-11-27-r17"
BASE_ID = "atlas-mvp-2026-10-24-r16"
CORE_SPECS = (
    ("poverty_headcount_3usd", "Poverty at $3/day", "economics/wdi-si-pov-dday.json", "SI.POV.DDAY", "percent of population",
     "World Bank poverty headcount at the $3/day 2021-PPP international poverty line, as published for each economy and reporting year.", ["material_conditions"], [0, 100]),
    ("welfare_gini", "Welfare inequality (Gini)", "economics/wdi-si-pov-gini.json", "SI.POV.GINI", "Gini points (0–100)",
     "World Bank survey welfare Gini. Income and consumption surveys have different concepts; values are retained without averaging or Atlas interpolation.", ["material_conditions"], [0, 100]),
    ("statutory_suffrage", "Legal voting eligibility", "institutions/vdem16-v2x_suffr.json", "v2x_suffr", "fraction of statutory adults (0–1)",
     "V-Dem legal suffrage among adult citizens as defined by statute. This is not turnout, de-facto voting access, or a share of all residents.", ["government_institutions"], [0, 1]),
    ("religion_policy", "Government repression of religious organizations", "institutions/vdem16-v2csrlgrep_ord.json", "v2csrlgrep_ord", "V-Dem ordinal category",
     "Source-authored expert coding of government repression of religious organizations. Categories are not population shares, affiliations or an Atlas ranking.", ["religion_policy"], [0, 4]),
)


def publish_core_metric(base: Path, staged: Path, manifest: dict, spec: tuple, decisions: dict) -> dict:
    metric_id, label, source_file, indicator, unit, definition, taxonomies, domain = spec
    data = json.loads((base / source_file).read_text())
    base_entities = {item["code"]: item for item in json.loads((base / "entities.json").read_text())["entities"]}
    institutional = source_file.startswith("institutions/")
    supports = {item["code"]: item for item in data["source_supports"]}
    values = {(code, year): (value, row) for code, year, value, row, *_ in data["observations"]}
    if len(values) != len(data["observations"]):
        raise ValueError(f"Core metric has unresolved duplicate support/years: {metric_id}")
    source_rows = data["source_rows"] if institutional else [(code, year, row) for code, year, _, row in data["observations"]]
    entities = []
    for code, support in supports.items():
        entities.append({"code": f"VD{code}" if institutional else code, "name": support["name"],
            "region": "V-Dem source coding unit" if institutional else support["region"] or "Source territory",
            "income_group": "Not joined", "support_type": data["support_type"], "map_status": "unplaced"})
    observations = []
    policy = decisions["vdem"]
    for code, year, row in source_rows:
        value = values.get((code, year), (None, row))[0]
        if value is not None and not domain[0] <= value <= domain[1]:
            raise ValueError(f"Core metric value outside domain: {metric_id}/{code}/{year}")
        display_code = supports[code]["source_text_id"] if institutional else code
        placed = display_code in base_entities and base_entities[display_code]["map_status"] == "placed"
        if institutional:
            placed = placed and policy["start_year"] <= year <= policy["end_year"] and display_code not in policy["excluded_text_ids"]
        locator = f"vdem.RData::vdem[{row}]::{indicator}" if institutional else f"World Bank API response data array:row-{row}::{indicator}::{code}/{year}"
        observations.append({"code": f"VD{code}" if institutional else code, "year": year, "value": value,
            "status": "known" if value is not None else "unknown", "original_record_locator": locator,
            "display_code": display_code if placed else None, "placement_decision_id": decisions["id"]})
    dataset = {"kind": "core_signal", "schema_version": "0.1.0", "metric_id": metric_id,
        "source_release_id": data["source_release_id"], "source_artifact_id": data["source_artifact_id"],
        "source_artifact_sha256": data["source_artifact_sha256"], "source_dataset_file": source_file,
        "source_dataset_sha256": manifest["artifacts"][source_file]["sha256"],
        "placement_policy": decisions, "entities": entities, "observations": observations}
    relative = f"core-signals/{metric_id}"
    write_json(staged / f"{relative}.json", dataset)
    with (staged / f"{relative}.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(["source_release_id", "source_artifact_sha256", "metric_id", "support_id", "year", "value", "status", "evidence_state", "original_record_locator", "display_code", "placement_decision_id"])
        for item in observations:
            writer.writerow([data["source_release_id"], data["source_artifact_sha256"], metric_id, item["code"], item["year"], item["value"], item["status"], "source_value", item["original_record_locator"], item["display_code"], item["placement_decision_id"]])
    metric = {"id": metric_id, "label": label, "taxonomy_ids": taxonomies,
        "source_release_ids": [data["source_release_id"]], "indicator": indicator,
        "aggregation_kind": "context_fact", "unit": unit, "definition": definition,
        "available_years": sorted({item["year"] for item in observations if item["value"] is not None}),
        "temporal_policy": "exact_only", "data_file": f"{relative}.json", "download_file": f"{relative}.csv",
        "population_universe_id": None, "support_type": data["support_type"],
        "display_scale": {"transform": "categorical" if metric_id == "religion_policy" else "linear", "fixed_domain": domain, "scale_version": f"{metric_id}-v1"},
        "safe_summary": "Exact source values on their own statistical supports; modern reference outlines are display context. No global average or population allocation.",
        "prohibited_interpretations": ["individual experience", "a composite advancement score", "exact historical jurisdiction footprints"]}
    if metric_id == "religion_policy":
        metric["category_labels"] = data["category_labels"]
    manifest["metrics"].append(metric)
    return {"metric_id": metric_id, "label": label, "source_value_count": sum(item["value"] is not None for item in observations),
        "interpolated_value_count": 0, "mapped_value_count": sum(item["value"] is not None and item["display_code"] is not None for item in observations),
        "support_count": len(entities), "start_year": metric["available_years"][0], "end_year": metric["available_years"][-1],
        "status": "integrated", "coverage_note": "All source coding units retained; modern display placement begins in 2012 with explicit exclusions." if institutional
        else "Survey gaps remain unknown; no interpolation without welfare-concept and comparability evidence."}


def publish_estimates(base: Path, staged: Path, manifest: dict, source_lock: dict) -> list[dict]:
    configs = [
        ("access_to_electricity", "value_percent", "world_bank_electricity", "linear", 3),
        ("life_expectancy_at_birth", "value_years", "world_bank_life_expectancy", "linear", 3),
        ("gdp_per_capita_constant_2015_usd", "value_constant_2015_usd", "world_bank_gdp_per_capita_constant_2015_usd", "log_linear", 3),
    ]
    sources = {item["id"]: item for item in source_lock["sources"]}
    report = []
    for metric_id, field, artifact_id, method, max_gap in configs:
        metric = next(item for item in manifest["metrics"] if item["id"] == metric_id)
        data = json.loads((base / metric["data_file"]).read_text())
        estimates = interpolate(data["observations"], value_field=field, method=method, max_gap=max_gap,
            source_release_id=metric["source_release_ids"][0], artifact_id=artifact_id,
            artifact_sha256=sources[artifact_id]["sha256"], metric_id=metric_id)
        path = f"core-signals/{metric_id}-estimates.json"
        write_json(staged / path, {"schema_version": "0.1.0", "metric_id": metric_id,
            "source_dataset_file": metric["data_file"], "source_dataset_sha256": manifest["artifacts"][metric["data_file"]]["sha256"],
            "estimates": estimates})
        metric["estimates_file"] = path
        metric["interpolation_policy"] = {"method": method, "max_gap_years": max_gap,
            "note": "Optional Atlas estimates only between same-release/source-series endpoints at most three years apart; no extrapolation or bridges across recorded territorial breaks. Shocks may be missed; no confidence interval is inferred."}
        known = sum(row["status"] == "known" for row in data["observations"])
        report.append({"metric_id": metric_id, "label": metric["label"], "source_value_count": known,
            "interpolated_value_count": len(estimates), "start_year": min(data["years"]), "end_year": max(data["years"]),
            "support_count": len({row["code"] for row in data["observations"]}), "status": "integrated",
            "coverage_note": "Remaining gaps have no compatible bracketing values within the three-year maximum; estimates can be switched off and exported with endpoint lineage."})
    return report


def publish(base: Path, output: Path, hyde: Path, hyde_lock: Path, source_lock: Path, decision_file: Path) -> dict:
    if output.exists():
        raise ValueError(f"Refusing to overwrite immutable release {output}")
    manifest = json.loads((base / "manifest.json").read_text())
    if manifest["release_id"] != BASE_ID:
        raise ValueError("Core publication requires reviewed r16")
    # Verify every inherited artifact before composing a new release.
    for name, record in manifest["artifacts"].items():
        path = base / name
        if path.stat().st_size != record["bytes"] or sha256(path) != record["sha256"]:
            raise ValueError(f"Base artifact changed: {name}")
    catalog = json.loads((hyde / "catalog.json").read_text())
    lock = json.loads(hyde_lock.read_text())
    if catalog["source_lock_sha256"] != sha256(hyde_lock) or not catalog["compatible_native_masks"] or len(catalog["snapshots"]) != 128:
        raise ValueError("HYDE derivation does not match its acquisition")
    stage_parent = Path(tempfile.mkdtemp(prefix=".atlas-core-stage-", dir=output.parent))
    staged = stage_parent / RELEASE_ID
    try:
        shutil.copytree(base, staged)
        new_files = []
        for snapshot in catalog["snapshots"]:
            for key in ("data_file", "download_file"):
                relative = snapshot[key]
                shutil.copyfile(hyde / Path(relative).name, staged / relative)
                new_files.append(relative)
        for filename in ("catalog.json", "source-metadata.json"):
            relative = f"population-surfaces/hyde-{filename}"
            shutil.copyfile(hyde / filename, staged / relative)
            new_files.append(relative)
        for filename in ("License.txt", "readme_HYDE_3.5.txt", "yoda-metadata%5B1790593895%5D.json"):
            item = next(item for item in lock["artifacts"] if item["filename"] == filename)
            public_name = "provider-metadata.json" if filename.startswith("yoda-metadata") else filename
            relative = f"population-surfaces/hyde-{public_name}"
            shutil.copyfile(item["path"], staged / relative)
            new_files.append(relative)
        manifest["source_releases"].append({"id": HYDE_ID, "publisher": "Utrecht University / PBL; Klein Goldewijk and Beusen",
            "retrieved_on": lock["retrieved_on"], "license": "CC BY 4.0 (current provider notices; embedded older text retained)",
            "profile": {"snapshots": 128, "coverage": "10000 BCE–2025 CE", "scenario": "baseline",
                "max_absolute_mass_residual_people": catalog["max_absolute_mass_residual_people"],
                "max_absolute_control_residual_people": catalog["max_absolute_control_residual_people"]}})
        surfaces = manifest["population_surfaces"]
        surfaces["snapshots"].extend(catalog["snapshots"])
        surfaces["default_source_release_id"] = HYDE_ID
        surfaces["selection_policy"] = "source_snapshots_with_explicit_bounded_interpolation"
        surfaces["interpolation"] = {"source_release_id": HYDE_ID, "method": "linear_counts", "max_gap_years": 1000}
        surfaces["interpretation"] = "Source modeled counts in one-degree bins, preserving totals and masks. Optional HYDE-only interpolation blends counts between adjacent baseline snapshots; it never joins or allocates population to historical polities. Other grid releases remain exact-date alternatives."
        manifest["citations"].append({"label": "HYDE 3.5 Global Carbon Budget 2025 baseline distribution; current metadata and preserved NetCDF version notes", "url": "https://geo.public.data.uu.nl/vault-hyde/hyde35_c9_apr2025%5B1749214444%5D/", "license": "CC BY 4.0"})
        families = manifest["taxonomies"][0]["families"]
        for family_id, label in (("government_institutions", "Government institutions"), ("religion_policy", "Religion policy")):
            if not any(item["id"] == family_id for item in families):
                families.append({"id": family_id, "label": label})
        (staged / "core-signals").mkdir()
        decisions = json.loads(decision_file.read_text())
        write_json(staged / "core-signals/display-crosswalk.json", decisions)
        report = [publish_core_metric(base, staged, manifest, spec, decisions) for spec in CORE_SPECS]
        report.extend(publish_estimates(base, staged, manifest, json.loads(source_lock.read_text())))
        population = json.loads((base / "population.json").read_text())
        report.insert(0, {"metric_id": "population_total", "label": "Population by area", "status": "integrated",
            "source_value_count": sum(row["status"] == "known" for row in population["observations"]),
            "grid_snapshots": 128, "interpolation_years_available": 2025 - (-9999) + 1 - 128,
            "grid_cell_values": sum(item["covered_bin_count"] for item in catalog["snapshots"]),
            "start_year": -9999, "end_year": 2025,
            "coverage_note": "All baseline HYDE dates included. Source-model uncertainty remains; no statistical confidence bounds or polity population allocations are inferred."})
        new_files.extend(str(path.relative_to(staged)) for path in sorted((staged / "core-signals").iterdir()))
        outputs = {relative: artifact_record(staged / relative) for relative in new_files}
        manifest["artifacts"].update(outputs)
        core_inputs = [json.loads((base / spec[2]).read_text()) for spec in CORE_SPECS]
        scalar_input_ids = ["world_bank_electricity", "world_bank_life_expectancy", "world_bank_gdp_per_capita_constant_2015_usd"]
        raw_sources = {item["id"]: item for item in json.loads(source_lock.read_text())["sources"]}
        input_hashes = {item["id"]: item["sha256"] for item in lock["artifacts"]}
        input_hashes.update({item["source_artifact_id"]: item["source_artifact_sha256"] for item in core_inputs})
        input_hashes.update({key: raw_sources[key]["sha256"] for key in scalar_input_ids})
        manifest["transformations"].append({"id": "core-signals-and-hyde-v1", "version": "1.0.0",
            "input_artifact_ids": sorted(input_hashes),
            "parameters": {"hyde_lock_sha256": sha256(hyde_lock), "display_decision_sha256": sha256(decision_file),
                "base_manifest_sha256": sha256(base / "manifest.json"), "core_inputs": [item[2] for item in CORE_SPECS],
                "input_artifact_sha256": input_hashes,
                "interpolation": "Same-series, bounded internal gaps with endpoint lineage; no categorical interpolation, extrapolation or cross-release blending"},
            "validation": {"hyde_snapshots": 128, "compatible_masks": True,
                "maximum_population_residual": catalog["max_absolute_mass_residual_people"],
                "signals": report}, "output_artifacts": outputs})
        manifest["core_signals"] = {"objective": "Eight core signals usable in Atlas with source lineage, tables and exports",
            "signals": report, "implementation_remaining": 0,
            "evidence_gaps": ["Survey poverty and inequality gaps without comparable endpoints stay unknown.",
                "Pre-2012 institutional coding units and known support mismatches remain table-only.",
                "Ancient local economic and institutional values cannot be manufactured from global estimates.",
                "HYDE lower/upper scenarios and land-use variables are outside this baseline-population slice.",
                "Historical political overlaps are context; population is not allocated to overlapping empires."]}
        manifest["release_id"] = RELEASE_ID
        manifest["published_on"] = "2026-11-27"
        manifest["limitations"] = [note for note in manifest["limitations"]
            if not note.startswith("The UCDP GED event archive remains acquired but unpublished")]
        manifest["limitations"] = [note.replace("this release does not merge them into a score or interpolate missing dates",
            "this release does not merge them into a score; explicitly enabled, bounded estimates are separate from source observations")
            for note in manifest["limitations"]]
        clarified_limits = {
            "Pre-1960 historical population is a global estimate or source-disagreement range and is not spatially allocated.":
                "The Census historical population compilation supplies world-only estimates and source-disagreement ranges. Separately, HYDE supplies modeled population grids from 10000 BCE; Atlas never spatially allocates the Census totals.",
            "GHSL starts in 1975; this release does not spatialize earlier global population estimates. WorldPop is a separate source, not a replacement or splice.":
                "GHSL starts in 1975; HYDE separately supplies earlier modeled population grids. Neither is rebased to historical world totals. WorldPop remains a separate candidate, not a replacement or splice.",
        }
        manifest["limitations"] = [clarified_limits.get(note, note) for note in manifest["limitations"]]
        manifest["limitations"].extend(manifest["core_signals"]["evidence_gaps"])
        manifest["limitations"].append("HYDE's source 0AD anchor is displayed as approximately 1 CE. Control-table unit and embedded-version discrepancies are recorded in population-surfaces/hyde-source-metadata.json.")
        ids = {item["id"] for item in json.loads(source_lock.read_text())["sources"]}
        ids.update(item for transform in manifest["transformations"] for item in transform["input_artifact_ids"])
        validate_release_manifest(manifest, ids)
        write_json(staged / "manifest.json", manifest)
        staged.replace(output)
        return manifest["core_signals"]
    finally:
        shutil.rmtree(stage_parent)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", type=Path, default=Path(f"apps/web/public/atlas/releases/{BASE_ID}"))
    parser.add_argument("--output", type=Path, default=Path(f"apps/web/public/atlas/releases/{RELEASE_ID}"))
    parser.add_argument("--hyde", type=Path, default=Path("data/derived/hyde-population"))
    parser.add_argument("--hyde-lock", type=Path, default=Path("data/registry/hyde-population-lock.json"))
    parser.add_argument("--source-lock", type=Path, default=Path("data/registry/source-lock.json"))
    parser.add_argument("--decisions", type=Path, default=Path("data/decisions/core-signal-geography-v1.json"))
    args = parser.parse_args()
    print(json.dumps(publish(args.base, args.output, args.hyde, args.hyde_lock, args.source_lock, args.decisions)))


if __name__ == "__main__":
    main()
