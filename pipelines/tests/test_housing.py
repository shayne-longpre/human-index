import gzip
import json
import unittest
from pathlib import Path
from statistics import median

from pipelines.atlas_etl.conditions import housing
from pipelines.atlas_etl.core import artifact_record

BASE = Path("apps/web/public/atlas/releases")
RELEASE = BASE / "atlas-mvp-2026-12-01-r28"
PARENT = BASE / "atlas-mvp-2026-12-01-r27"


def product(slug, release=RELEASE):
    with gzip.open(release / "pillars" / f"{slug}.json.gzip") as f:
        return json.load(f)


class HousingEvidenceTests(unittest.TestCase):
    def test_building_membership_and_independent_pairwise_gini(self):
        data = product(housing.SLUG)
        manifest = json.loads((RELEASE / "manifest.json").read_text())
        ref = next(
            r
            for r in manifest["condition_evidence"]
            if r["metric_id"] == data["metric_id"]
        )
        for key in ("data_file", "download_file"):
            self.assertEqual(
                artifact_record(RELEASE / ref[key]), manifest["artifacts"][ref[key]]
            )
        checksum = data["sources"][0]["artifact"]["sha256"]
        self.assertEqual(data["coverage"]["inferred_values"], 0)
        records, included, scored = [], [], []
        for row in data["observations"]:
            a = row["attributes"]
            buildings = a["buildings"]
            areas = [b["area_m2"] for b in buildings if b["included"]]
            records.extend(b["csv_record"] for b in buildings)
            included.extend(areas)
            self.assertEqual(
                row["derivation"]["input_ids"],
                [f"dataset.csv#record={b['csv_record']}" for b in buildings],
            )
            self.assertEqual(row["derivation"]["parameters"]["input_sha256"], checksum)
            self.assertEqual(row["temporal_basis"], "period_summary")
            self.assertEqual(row["evidence_kind"], "atlas_calculation")
            self.assertEqual(
                [row["start_year"], row["end_year_exclusive"]],
                [a["source_dates_bce_ce"][0] + 1, a["source_dates_bce_ce"][1] + 2],
            )
            for b in buildings:
                for i in b["reference_indices"]:
                    self.assertTrue(a["references"][i])
            self.assertEqual(len(areas), a["eligible_buildings"])
            if len(areas) < 5:
                self.assertIsNone(row["value"])
                self.assertEqual(row["status"], "unknown")
                continue
            expected = sum(abs(x - y) for x in areas for y in areas) / (
                2 * (len(areas) - 1) * sum(areas)
            )
            self.assertAlmostEqual(row["value"], expected, places=12)
            self.assertEqual(a["median_area_m2"], median(areas))
            scored.extend(areas)
        self.assertEqual(sorted(records), list(range(2, 1890)))
        self.assertEqual(
            (len(included), len(scored), ref["coverage"]["known_values"]),
            (1852, 1828, 101),
        )
        self.assertEqual(housing.corrected_gini([5] * 5), 0)

    def test_placement_overview_and_modern_score_contract(self):
        data = product(housing.SLUG)
        for support in data["supports"]:
            self.assertEqual(support["point"], [round(x, 1) for x in support["point"]])
        for slug in ("index_progress", "index_material"):
            new = product(slug)["observations"]
            old = product(slug, PARENT)["observations"]
            self.assertEqual(
                [r for r in new if r["start_year"] >= 2012],
                [r for r in old if r["start_year"] >= 2012],
            )
            context = [
                r
                for r in new
                if r["attributes"].get("native_metric") == data["metric_id"]
            ]
            self.assertEqual(
                {r["attributes"]["native_id"] for r in context},
                {r["id"] for r in data["observations"]},
            )
            self.assertTrue(all(r["value"] is None for r in context))
