"""Validate and publish the acquired HYDE baseline population, without political allocation.

Acquisition is explicit: download the listed public files through the provider's
ordinary browser access, then record them with --record-acquisition. No source
download occurs during a build, installation, or test.
"""

from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import io
import json
from pathlib import Path

import numpy as np
import rasterio

from .core import write_json
from .population_surface import geographic_bin_areas_km2, sha256


SOURCE_ID = "hyde-3.5-gbc2025-baseline-population"
TRANSFORM_ID = "hyde-aligned-population-bins-v1"
ROOT = "https://geo.public.data.uu.nl/vault-hyde/hyde35_c9_apr2025%5B1749214444%5D/"
ARTIFACTS = {
    "population.nc": "original/gbc2025_7apr_base/NetCDF/population.nc",
    "popc_c.txt": "original/gbc2025_7apr_base/txt/popc_c.txt",
    "popc_r.txt": "original/gbc2025_7apr_base/txt/popc_r.txt",
    "general_files.zip": "original/general_files.zip",
    "readme_HYDE_3.5.txt": "original/readme_HYDE_3.5.txt",
    "License.txt": "License.txt",
    "yoda-metadata%5B1790593895%5D.json": "yoda-metadata%5B1790593895%5D.json",
}


def record_acquisition(raw: Path, lockfile: Path) -> None:
    """Record actual inbound files; never turn directory access into acquisition."""
    metadata = json.loads((raw / "yoda-metadata%5B1790593895%5D.json").read_text())
    if "Creative Commons Attribution 4.0 International Public License" not in json.dumps(metadata):
        raise ValueError("Current provider metadata license differs from the reviewed notice")
    if not (raw / "License.txt").read_text().startswith("Attribution 4.0 International"):
        raise ValueError("Current provider license differs from the reviewed notice")
    lock = {
        "schema_version": "0.1.0", "source_release_id": SOURCE_ID,
        "retrieved_on": "2026-11-27", "access_method": "ordinary_provider_browser_download",
        "license": "CC BY 4.0", "project_authorization": "owner_instruction_2026-11-27",
        "scope": "all baseline population dates; other variables and scenarios remain separate",
        "artifacts": [{"id": "hyde35_" + name.replace(".", "_"), "filename": name,
                       "path": str(raw / name), "url": ROOT + relative,
                       "bytes": (raw / name).stat().st_size, "sha256": sha256(raw / name)}
                      for name, relative in ARTIFACTS.items()],
    }
    if lockfile.exists():
        if json.loads(lockfile.read_text()) != lock:
            raise ValueError("Refusing to replace the pinned HYDE acquisition")
    else:
        write_json(lockfile, lock)


def atlas_year(source_year: int) -> int:
    # HYDE filenames use BC/AD with an explicit nonhistorical "0AD" anchor.
    # Map that anchor to approximately 1 CE, not an asserted year-zero event.
    return source_year + 1 if source_year < 0 else max(1, source_year)


def control_totals(path: Path) -> tuple[list[int], np.ndarray]:
    lines = [line.split() for line in path.read_text().splitlines() if line.strip()]
    years = [int(value) for value in lines[0][1:]]
    if lines[-1][0] != "Total" or len(set(years)) != len(years):
        raise ValueError(f"Invalid HYDE summary {path}")
    values = np.asarray([[float(value) for value in row[1:]] for row in lines[1:]], dtype=np.float64)
    if values.shape[1] != len(years) or not np.all(np.isfinite(values)) or np.any(values < 0):
        raise ValueError(f"Invalid HYDE totals {path}")
    if not np.allclose(values[:-1].sum(axis=0), values[-1], rtol=1e-10, atol=0.01):
        raise ValueError(f"HYDE summary members do not sum to Total: {path}")
    # These acquired tables are in people (their totals match capita rasters),
    # despite the older README describing thousands. Never multiply blindly.
    return years, values[-1]


def aggregate_aligned(values: np.ndarray, nodata: float, factor: int = 12) -> tuple[np.ndarray, np.ndarray, dict]:
    """Sum aligned pixels, retaining zero, NODATA, and a conservation audit."""
    height, width = values.shape
    if height % factor or width % factor or not np.all(np.isfinite(values)):
        raise ValueError("Nonfinite or unaligned population grid")
    valid = values != nodata
    if np.any(values[valid] < 0):
        raise ValueError("Negative population outside NODATA")
    counts = np.where(valid, values, 0).astype(np.float64).reshape(height // factor, factor, width // factor, factor).sum(axis=(1, 3))
    coverage = valid.reshape(height // factor, factor, width // factor, factor).sum(axis=(1, 3))
    source_total = float(values[valid].sum(dtype=np.float64))
    binned_total = float(counts.sum(dtype=np.float64))
    residual = source_total - binned_total
    if abs(residual) > max(0.001, source_total * 1e-12):
        raise ValueError("HYDE population conservation failed")
    return counts, coverage, {
        "source_positive_pixels": int(np.count_nonzero(values[valid])),
        "source_valid_pixels": int(valid.sum()), "source_total_people": source_total,
        "published_bin_total_people": binned_total, "floating_point_residual_people": residual,
        "unassigned_outside_grid_people": 0, "unassigned_outside_grid_pixels": 0,
        "covered_bin_count": int(np.count_nonzero(coverage)),
        "known_zero_bin_count": int(np.count_nonzero((coverage > 0) & (counts == 0))),
        "no_data_bin_count": int(np.count_nonzero(coverage == 0)),
        "native_valid_mask_sha256": hashlib.sha256(np.packbits(valid).tobytes()).hexdigest(),
    }


def derive(lockfile: Path, output: Path) -> dict:
    lock = json.loads(lockfile.read_text())
    files = {item["filename"]: item for item in lock["artifacts"]}
    for item in files.values():
        path = Path(item["path"])
        if path.stat().st_size != item["bytes"] or sha256(path) != item["sha256"]:
            raise ValueError(f"HYDE source changed: {path}")
    years, totals = control_totals(Path(files["popc_c.txt"]["path"]))
    region_years, region_totals = control_totals(Path(files["popc_r.txt"]["path"]))
    if years != region_years or not np.allclose(totals, region_totals, rtol=1e-10, atol=0.01):
        raise ValueError("HYDE country and regional summaries disagree")
    source = files["population.nc"]
    areas = geographic_bin_areas_km2()
    output.mkdir(parents=True, exist_ok=True)
    snapshots = []
    audits = []
    with rasterio.open(source["path"]) as raster:
        tags = raster.tags()
        if (raster.width, raster.height, raster.count, raster.nodata) != (4320, 2160, 128, -9999):
            raise ValueError("HYDE baseline raster shape, mask or dates changed")
        if tags.get("population#units") != "capita" or tags.get("time#calendar") != "365_day":
            raise ValueError("Unexpected HYDE population units or calendar")
        if not np.allclose(tuple(raster.transform)[:6], (1/12, 0, -180, 0, -1/12, 90), rtol=0, atol=0.0001):
            raise ValueError("HYDE pixel centres are not aligned to the declared geographic grid")
        decoded = [int(raster.tags(band)["NETCDF_DIM_time"]) / 365 + 1 for band in raster.indexes]
        if decoded != years or years[0] != -10000 or years[-1] != 2025:
            raise ValueError("HYDE NetCDF dates and both text tables disagree")
        write_json(output / "source-metadata.json", {
            "source_release_id": SOURCE_ID, "netcdf_tags": tags,
            "netcdf_transform": list(raster.transform), "source_year_labels": years,
            "metadata_discrepancies": [
                "Provider distribution and README say 3.5; embedded NetCDF version says HYDE3.4. Artifact hash and run identify the dataset; no version text is rewritten.",
                "Current provider notices specify CC BY 4.0; embedded NetCDF text says CC BY 3.0. Both notices are preserved.",
                "Acquired text control totals are people, confirmed against the capita raster; the older README describes thousands.",
                "Source 0AD is an approximate era-boundary anchor, mapped to approximately 1 CE; BCE labels otherwise convert to astronomical years.",
                "NetCDF declares longitude/latitude but no CRS datum. WGS84 is the explicit display-area convention, not an inferred native datum.",
            ],
        })
        for index, source_year in enumerate(years):
            band = index + 1
            counts, coverage, audit = aggregate_aligned(raster.read(band), raster.nodata)
            if abs(audit["source_total_people"] - totals[index]) > max(0.01, totals[index] * 1e-7):
                raise ValueError(f"HYDE float32 raster disagrees with control totals: {source_year}")
            year = atlas_year(source_year)
            cells = [[int(col), int(row), float(counts[row, col])]
                     for row, col in np.argwhere(coverage > 0)]
            stem = f"hyde-{year}"
            payload = {
                "schema_version": "0.1.0", "source_release_id": SOURCE_ID, "source_year": year,
                "source_date_label": f"{abs(source_year)} {'BCE' if source_year < 0 else 'CE'}",
                "date_precision": "approximate_era_boundary" if source_year == 0 else "source_model_snapshot",
                "statistical_support": "HYDE_native_population_cells_summed_in_aligned_12_by_12_blocks",
                "display_geometry": "1_degree_bin_centres_not_footprints", "cell_area_km2_by_row": areas,
                "source_artifact": {"filename": "population.nc", "archive_member": f"population[time={index},:,:]",
                    "bytes": source["bytes"], "sha256": source["sha256"], "crs": "geographic_longitude_latitude_datum_unspecified",
                    "width": raster.width, "height": raster.height, "nodata": raster.nodata},
                "transformation": {"id": TRANSFORM_ID, "version": "1.0.0", "grid_degrees": 1,
                    "area_method": "WGS84_ellipsoid_geodesic_1_degree_bin_area", "temporal_policy": "exact_source_year_only",
                    "political_allocation": "none", "scenario": "baseline", "source_band": band,
                    "source_year_as_written": source_year, "native_cell_locator": "population[time=source_band-1, GDAL_north_up_row=12*bin_row+i, column=12*bin_col+j]; i,j=0..11; nodata excluded",
                    "coordinate_normalization": "snap declared 5-minute centres to aligned blocks; max edge discrepancy <0.0001 degree",
                    "control_total_people": float(totals[index]),
                    "control_total_residual_people": audit["source_total_people"] - float(totals[index]),
                    **audit}, "cells": cells,
            }
            write_json(output / f"{stem}.json", payload)
            with (output / f"{stem}.csv.gz").open("wb") as raw:
                with gzip.GzipFile(filename="", fileobj=raw, mode="wb", mtime=0) as compressed:
                    with io.TextIOWrapper(compressed, encoding="utf-8", newline="") as stream:
                        writer = csv.writer(stream, lineterminator="\n")
                        writer.writerow(["source_release_id", "atlas_year", "source_year_as_written", "source_band", "bin_column", "bin_row", "population_people", "bin_area_km2", "evidence_state", "source_sha256", "transformation"])
                        for col, row, people in cells:
                            writer.writerow([SOURCE_ID, year, source_year, band, col, row, people, areas[row], "source_modeled_estimate", source["sha256"], TRANSFORM_ID])
            snapshots.append({"source_release_id": SOURCE_ID, "year": year, "evidence_state": "modeled_estimate",
                "data_file": f"population-surfaces/{stem}.json", "download_file": f"population-surfaces/{stem}.csv.gz",
                "source_artifact_id": source["id"], "source_artifact_sha256": source["sha256"],
                **{key: audit[key] for key in ("source_total_people", "published_bin_total_people", "unassigned_outside_grid_people", "covered_bin_count")}})
            audits.append({"source_year": source_year, "atlas_year": year, **payload["transformation"]})
    mask_hashes = {item["native_valid_mask_sha256"] for item in audits}
    if len(mask_hashes) != 1:
        raise ValueError("HYDE native coverage changes between snapshots; interpolation needs a new review")
    general = Path(files["general_files.zip"]["path"]).resolve()
    with rasterio.open(f"zip://{general}!general_files/landlake.asc") as mask_raster:
        if mask_raster.shape != (2160, 4320) or mask_raster.nodata != -9999:
            raise ValueError("HYDE companion land/lake mask changed")
        landlake = mask_raster.read(1)
        if set(np.unique(landlake)) != {-9999, 0, 1}:
            raise ValueError("HYDE companion mask has unknown categories")
        land_hash = hashlib.sha256(np.packbits(landlake == 1).tobytes()).hexdigest()
        if mask_hashes != {land_hash}:
            raise ValueError("HYDE population coverage does not match the companion land mask")
    report = {"source_release_id": SOURCE_ID, "snapshots": snapshots, "audits": audits,
              "source_lock_sha256": sha256(lockfile), "compatible_native_masks": True,
              "max_absolute_mass_residual_people": max(abs(item["floating_point_residual_people"]) for item in audits),
              "max_absolute_control_residual_people": max(abs(item["control_total_residual_people"]) for item in audits)}
    write_json(output / "catalog.json", report)
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record-acquisition", action="store_true")
    parser.add_argument("--raw", type=Path, default=Path("data/raw/hyde/3.5/2026-11-27"))
    parser.add_argument("--lock", type=Path, default=Path("data/registry/hyde-population-lock.json"))
    parser.add_argument("--output", type=Path, default=Path("data/derived/hyde-population"))
    args = parser.parse_args()
    if args.record_acquisition:
        record_acquisition(args.raw, args.lock)
    else:
        report = derive(args.lock, args.output)
        print(json.dumps({"snapshots": len(report["snapshots"]),
                          "mass_residual_people": report["max_absolute_mass_residual_people"],
                          "control_residual_people": report["max_absolute_control_residual_people"]}))


if __name__ == "__main__":
    main()
