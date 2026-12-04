"""Replay the published case catalog against released evidence without raw-source downloads."""

import gzip
import json
import unittest
from collections import Counter
from functools import lru_cache
from pathlib import Path

from pipelines.atlas_etl.core import artifact_record
from pipelines.atlas_etl.pillars.case_studies import (
    CATALOG,
    REPORT,
    case_result,
    comparable,
    directions,
)

RELEASE = Path("apps/web/public/atlas/releases/atlas-mvp-2026-12-05-r29")


class IndexValidationTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = json.loads((RELEASE / "manifest.json").read_bytes())
        cls.report = json.loads((RELEASE / REPORT).read_bytes())
        cls.catalog = json.loads(CATALOG.read_bytes())
        cls.files = {
            r["metric_id"]: r["data_file"] for r in cls.manifest["condition_evidence"]
        }
        dataset, _ = cls.read("index_progress")
        cls.root = {
            (r["support_id"], r["start_year"]): r
            for r in dataset["observations"]
            if not r["attributes"].get("historical_pillar")
        }

    @classmethod
    @lru_cache(maxsize=3)
    def read(cls, metric):
        name = cls.files["condition:" + metric]
        path = RELEASE / name
        lock = cls.manifest["artifacts"][name]
        if artifact_record(path) != lock:
            raise ValueError("Changed evidence file " + name)
        return json.loads(gzip.decompress(path.read_bytes())), lock["sha256"]

    def test_replay_fifteen_cases_per_era(self):
        self.assertEqual(
            Counter(c["era"] for c in self.catalog), {"Modern": 15, "Historical": 15}
        )
        self.assertEqual(self.report["case_catalog"], artifact_record(CATALOG))
        self.assertEqual(
            self.manifest["artifacts"][REPORT], artifact_record(RELEASE / REPORT)
        )
        published = {r["id"]: r for r in self.report["cases"]}
        self.assertEqual(set(published), {c["id"] for c in self.catalog})
        self.assertEqual(published["idn"]["status"], "Opposite")
        self.assertEqual(published["slv"]["status"], "Flat")
        for c in self.catalog:
            with self.subTest(c["id"]):
                dataset, digest = self.read(c["metric"])
                result = case_result(c, dataset, self.root, digest)
                self.assertEqual(result, published[c["id"]])
                self.assertTrue(c["url"].startswith("https://"))
                for record in result["records"]:
                    self.assertTrue(record["locator"])
                if "pillar_contributions" in result:
                    self.assertAlmostEqual(
                        sum(result["pillar_contributions"].values()),
                        result["composite_change"],
                    )
                if result["era"] == "Historical":
                    self.assertNotIn("composite_change", result)

    def test_case_can_disagree_be_flat_or_be_unassessable(self):
        self.assertEqual(directions(23, 19, "up"), "Opposite")
        self.assertEqual(directions(5, 5, "up"), "Flat")
        c = next(c for c in self.catalog if c["id"] == "cahokia")
        dataset, digest = self.read(c["metric"])
        self.assertEqual(
            case_result(dict(c, op="down"), dataset, self.root, digest)["status"],
            "Opposite",
        )
        with self.assertRaisesRegex(ValueError, "Incorrect case date"):
            case_result(dict(c, to=2023), dataset, self.root, digest)
        # The Indus expectation cannot borrow water infrastructure from another site.
        c = next(c for c in self.catalog if c["id"] == "indus")
        dataset, digest = self.read(c["metric"])
        self.assertEqual(case_result(c, dataset, self.root, digest)["records"], [])
        self.assertEqual(
            case_result(c, dataset, self.root, digest)["status"],
            "Insufficient evidence",
        )

    def test_estimates_expand_levels_and_preserve_changes_and_population_universe(self):
        sources = json.loads((RELEASE / "pillars/coverage-inputs.json").read_bytes())
        self.assertEqual(sources["max_survey_distance_years"], 3)
        poverty = [
            r for r in sources["records"].values() if "proximity_survey_rows" in r
        ]
        self.assertEqual(len(poverty), 575)
        for entry in poverty:
            r = entry["fields"]
            self.assertEqual(
                (r["reporting_level"], r["survey_coverage"]), ("national", "national")
            )
            self.assertIn(r["estimation_type"], ("interpolation", "extrapolation"))
            self.assertTrue(
                all(
                    0 < abs(int(r["reporting_year"]) - yr) <= 3
                    for yr, _ in entry["proximity_survey_rows"]
                )
            )
        jme = [
            r["fields"]
            for r in sources["records"].values()
            if "proximity_survey_rows" not in r
        ]
        self.assertEqual(
            [(r["ISO code"], r["Stunting"], r["Stratifier"]) for r in jme],
            [("NIC", "17.3", "Total")],
        )
        latest = [r for (code, year), r in self.root.items() if year == 2023]
        basis = Counter(
            r["attributes"]["poverty_method"] for r in latest if r["value"] is not None
        )
        self.assertEqual(basis, {"survey": 42, "interpolated": 3, "provider": 44})
        cohort = {r["support_id"] for r in latest if r["attributes"]["change_cohort"]}
        self.assertEqual(len(cohort), 23)
        for (code, year), r in self.root.items():
            if code in cohort:
                self.assertTrue(r["attributes"]["change_cohort"])
                self.assertTrue(comparable(r, self.root[code, 2023]))
        regional = [r for r in self.report["coverage"] if r["year"] == 2023]
        self.assertEqual(sum(r["territories"] for r in regional), len(latest))
        self.assertEqual(
            sum(r.get("covered", 0) for r in regional),
            sum(r["attributes"]["residents"] for r in latest if r["value"] is not None),
        )
        self.assertEqual(
            sum(r["residents"] for r in regional),
            sum(r["attributes"]["residents"] or 0 for r in latest),
        )
        for r in latest:
            if r["attributes"].get("poverty_method") == "provider":
                self.assertFalse(comparable(self.root[r["support_id"], 2022], r))

    def test_matched_benchmarks_and_sensitivity_include_disagreements(self):
        report = self.report
        self.assertEqual(report["threshold_points"], 0.5)
        self.assertEqual(sum(report["annual_changes"].values()), 635)
        self.assertEqual(len(report["annual_changes"]), 4)
        self.assertAlmostEqual(
            report["benchmarks"]["levels"]["HDI"]["pearson"], 0.91649, 4
        )
        self.assertLess(
            report["benchmarks"]["levels"]["Child mortality"]["pearson"], -0.79
        )
        counts = Counter(r["benchmark"] for r in report["benchmarks"]["disagreements"])
        matched = {
            c["id"]: c for c in report["cases"] if c.get("composite_change") is not None
        }
        self.assertEqual(set(report["benchmarks"]["case_comparisons"]), set(matched))
        for key, result in report["benchmarks"]["case_comparisons"].items():
            c = matched[key]
            self.assertEqual(result["years"], [c["from"], c["to"]])
            a, b = result["hdi_levels"]
            actual = (
                "Flat"
                if a == b or c["composite_change"] == 0
                else directions(0, c["composite_change"], "up" if b > a else "down")
            )
            self.assertEqual(result["status"], actual)
        for name, signs in report["benchmarks"]["annual_change_signs"].items():
            self.assertEqual(sum(signs.values()), 635)
            self.assertEqual(signs["opposite"], counts[name])
        for r in report["benchmarks"]["disagreements"]:
            self.assertAlmostEqual(
                r["index_change"], sum(r["pillar_contributions"].values())
            )
        for r in self.root.values():
            if r["value"] is not None:
                self.assertEqual(len(r["attributes"]["omission_levels"]), 17)
