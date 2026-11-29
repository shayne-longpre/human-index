"""Regression checks for released research decisions and statistical denominators."""

import gzip
import json
import unittest
from pathlib import Path

from pipelines.atlas_etl.core import artifact_record
from pipelines.atlas_etl.progress.model import MEASURES, normalize, summarize
from pipelines.atlas_etl.progress.historical import cohort_date

ROOT = Path("apps/web/public/atlas/releases/atlas-mvp-2026-11-28-r21")


class ProgressPilot(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.panel = json.loads(gzip.decompress((ROOT / "progress/pilot.json.gzip").read_bytes()))

    def test_missing_domain_and_direction(self):
        best = {k: v[3] for k, v in MEASURES.items()}
        self.assertEqual(summarize(best, [0.25] * 4)["score"], 100)
        del best["violence"]
        partial = summarize(best, [0.25] * 4)
        self.assertIsNone(partial["score"])
        self.assertEqual((partial["lower"], partial["upper"]), (75, 100))
        self.assertLess(normalize("violence", 10), normalize("violence", 0))

    def test_cohort_exposure_and_sensitivity(self):
        panel = self.panel
        self.assertEqual(len(panel["cohort"]), 130)
        for frame in panel["years"].values():
            for code in panel["cohort"]:
                row = frame[code]
                raw = row["raw"]
                self.assertEqual(len(raw), 9)
                self.assertAlmostEqual(
                    raw["violence"]["value"], raw["violence"]["deaths"] * 100000 / row["population"]
                )
                for summary in row["scores"].values():
                    lo, hi = summary["source_sensitivity"]
                    self.assertLessEqual(lo, summary["score"] + 1e-10)
                    self.assertGreaterEqual(hi, summary["score"] - 1e-10)
        self.assertTrue(set(panel["excluded_supports"]).isdisjoint(panel["cohort"]))

    def test_historical_band_predictions_have_evidence_and_no_observed_values(self):
        load = lambda f: json.loads(gzip.decompress((ROOT / f).read_bytes()))
        actual = load("conditions/r20/clio_life.json.gzip")["observations"]
        occupied = {(r["support_id"], r["start_year"]) for r in actual}
        inferred = load("conditions/r21/life_band_inference.json.gzip")["observations"]
        self.assertEqual(len(inferred), 54)
        for r in inferred:
            self.assertEqual(r["temporal_basis"], "atlas_inferred_interval")
            self.assertIsNone(r["value"])
            self.assertTrue(
                all(
                    (r["support_id"], y) not in occupied
                    for y in range(r["start_year"], r["end_year_exclusive"])
                )
            )
            self.assertGreaterEqual(
                r["attributes"]["matching_blocks"] / r["attributes"]["holdout_blocks"], 0.9
            )
            self.assertEqual(len(r["derivation"]["parameters"]["source_sha256"]), 64)

    def test_geographic_allocation_and_chronology(self):
        self.assertEqual(cohort_date("5th–2nd centuries BC"), (-499, -100))
        frames = self.panel["geographic_bins"]
        self.assertEqual(len(frames), 128)
        for year in ["-9999", "1", "2023"]:
            frame = frames[year]
            raw = json.loads((ROOT / frame["file"]).read_bytes())
            self.assertAlmostEqual(
                sum(frame["regions"].values()), sum(c[2] for c in raw["cells"]), delta=0.0001
            )
        hist = json.loads((ROOT / "progress/history.json").read_bytes())
        ancient = [r for r in hist if r["start"] <= -9999 < r["end"]]
        self.assertTrue(any(r["source"] == "eshed_2004_metadata" for r in ancient))
        self.assertFalse(any(r["metric"] == "condition:ea070" for r in ancient))

    def test_justice_profiles_only_use_matched_polity_periods(self):
        def load(path):
            return json.loads(gzip.decompress((ROOT / path).read_bytes()))["observations"]

        source_rows = {
            r["id"]: r
            for name in ("court", "formal_legal_code")
            for r in load(f"conditions/r20/seshat_{name}.json.gzip")
        }
        pairs = load("conditions/r21/justice_setting.json.gzip")
        self.assertTrue(any(r["start_year"] <= -9999 < r["end_year_exclusive"] for r in pairs))
        for r in pairs:
            parents = [source_rows[i] for i in r["derivation"]["input_ids"]]
            self.assertEqual(len(parents), 2)
            for p in parents:
                self.assertTrue(
                    all(
                        p[k] == r[k]
                        for k in (
                            "support_id",
                            "start_year",
                            "end_year_exclusive",
                            "temporal_basis",
                        )
                    )
                )
                self.assertIn(p["category"], ("A", "P", "IA", "IP"))
                self.assertEqual(p["status"], "known")
            self.assertIsNone(r["value"])

    def test_food_provisioning_retains_primary_bands_and_threshold_ambiguity(self):
        data = json.loads(
            gzip.decompress((ROOT / "conditions/r21/food_provisioning.json.gzip").read_bytes())
        )
        self.assertTrue(any(r["status"] == "uncertain" for r in data["observations"]))
        for row in data["observations"]:
            bands = row["attributes"]["source_bands"]
            self.assertEqual(
                set(row["derivation"]["input_ids"]), {input["row"] for input in bands.values()}
            )
            if row["status"] != "known":
                continue
            self.assertEqual(len(bands), 5)
            if row["category"] == "mixed":
                self.assertTrue(all(input["bounds"][1] < 50 for input in bands.values()))
            else:
                self.assertGreater(bands[row["category"]]["bounds"][0], 50)

    def test_release_integrity(self):
        m = json.loads((ROOT / "manifest.json").read_text())
        for file, rec in m["artifacts"].items():
            self.assertEqual(artifact_record(ROOT / file), rec)
