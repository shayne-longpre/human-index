import gzip
import json
import unittest

from pipelines.atlas_etl.pillars.recipe import summarize
from pipelines.atlas_etl.pillars.release import PARENT, RID


class ThreePillars(unittest.TestCase):
    def test_missing_quality_measure_keeps_its_twelfth_of_root_weight(self):
        keys = (
            "life",
            "stunting",
            "violence",
            "gdp",
            "water",
            "electricity",
            "torture",
            "press",
            "conscience",
        )
        row = {k: {"normalized": 60} for k in keys if k != "stunting"}
        value, lower, upper = summarize("progress", row)
        self.assertIsNone(value)
        self.assertAlmostEqual(lower, 55)
        self.assertAlmostEqual(upper - lower, 100 / 12)
        self.assertEqual(summarize("material", row), (60, 60, 60))

    def test_coarse_positive_categories_preserve_the_other_feature(self):
        for slug in ("oversight_profile", "provisioning_profile"):
            data = self.load(slug)
            for r in data["observations"]:
                states = list(
                    zip(
                        r["attributes"]["source_status"],
                        r["attributes"]["source_codes"],
                    )
                )
                known = [
                    c
                    for s, c in states
                    if s == "known"
                    and c
                    in ("present", "inferred present", "absent", "inferred absent")
                ]
                if r["category"].startswith("at_least"):
                    self.assertEqual(len(known), 1)
                    self.assertIn(known[0], ("present", "inferred present"))
                elif r["category"] == "neither":
                    self.assertEqual(len(known), 2)
                    self.assertTrue(all(c.endswith("absent") for c in known))
                self.assertTrue(r["derivation"]["parameters"]["input_files"])
            self.assertTrue(
                any(r["category"].startswith("at_least") for r in data["observations"])
            )

    def test_source_range_and_document_dates_survive_category_assignment(self):
        life = self.load("ancient_life_band")
        row = next(r for r in life["observations"] if "loisy" in r["id"])
        self.assertEqual(row["attributes"]["source_range_years"], [25, 28])
        self.assertIsNone(row["value"])
        self.assertEqual(row["category"], "20 to under 30 years")
        witness = self.load("manumission_tablet")["observations"][0]
        self.assertEqual(
            (witness["start_year"], witness["end_year_exclusive"]), (-1726, -1725)
        )
        self.assertEqual(witness["temporal_basis"], "approximate_date")
        self.assertIn("Samsu-iluna.23.09.06", witness["original_record_locator"])

    def load(self, slug):
        with gzip.open(PARENT.parent / RID / "pillars" / f"{slug}.json.gzip") as stream:
            return json.load(stream)
