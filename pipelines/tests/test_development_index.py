"""Check the development inputs on the released map, independently of source downloads."""

import gzip
import json
import math
import unittest
from functools import lru_cache
from pathlib import Path

from pipelines.atlas_etl.core import artifact_record
from pipelines.atlas_etl.pillars import development_sources

RELEASE = Path("apps/web/public/atlas/releases/atlas-mvp-2026-12-06-r31")


class DevelopmentIndexTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = json.loads((RELEASE / "manifest.json").read_bytes())
        cls.audit = json.loads((RELEASE / "pillars/validation.json").read_bytes())[
            "development_indices"
        ]
        cls.files = {
            r["metric_id"].split(":")[1]: r["data_file"]
            for r in cls.manifest["condition_evidence"]
        }

    @classmethod
    @lru_cache(maxsize=4)
    def layer(cls, key):
        path = cls.files[key]
        assert artifact_record(RELEASE / path) == cls.manifest["artifacts"][path]
        with gzip.open(RELEASE / path) as f:
            return json.load(f)

    def test_four_inputs_share_concept_weights_and_replay_the_modern_panel(self):
        nodes = {n["metric_id"]: n for n in self.manifest["pillar_index"]["nodes"]}
        weights = {}

        def visit(mid, weight):
            children = nodes[mid]["children"]
            if not children:
                self.assertNotIn(mid, weights)
                weights[mid] = weight
            for child in children:
                visit(child, weight / len(children))

        visit("condition:index_progress", 1)
        self.assertEqual(len(weights), 19)
        pairs = {
            "life": "hdr_life",
            "gni": "hdr_gni",
            "schooling": "hdr_schooling",
            "expected_schooling": "hdr_expected",
        }
        with gzip.open(RELEASE / "pillars/score-inputs.json.gzip") as stream:
            panel = json.load(stream)
        for key, slug in pairs.items():
            self.assertAlmostEqual(weights["condition:index_" + key], 1 / 18)
            by_id = {r["id"]: r for r in self.layer(slug)["observations"]}
            for year, countries in panel["years"].items():
                for code, entity in countries.items():
                    native = by_id.get(f"{slug}:{code}:{year}")
                    if native is None or native["value"] is None:
                        self.assertNotIn(key, entity["raw"])
                        continue
                    scored = entity["raw"][key]
                    self.assertEqual(scored["value"], native["value"])
                    self.assertEqual(
                        scored["input_ids"], [self.files[slug] + "::" + native["id"]]
                    )
        for row in self.layer("index_progress")["observations"]:
            if row["attributes"].get("historical_pillar") or row["value"] is None:
                continue
            raw = panel["years"][str(row["start_year"])][row["support_id"]]["raw"]
            expected = sum(
                weight * raw[mid.removeprefix("condition:index_")]["normalized"]
                for mid, weight in weights.items()
            )
            self.assertAlmostEqual(expected, row["value"])

    def test_native_tables_and_country_only_historical_bounds(self):
        for slug, *_ in development_sources.AHDI.values():
            data = self.layer(slug)
            rows = data["observations"]
            self.assertEqual(len({r["id"] for r in rows}), 177 * 24)
            self.assertEqual(sum(r["value"] is not None for r in rows), 3757)
            self.assertTrue(
                data["transform"]["parameters"]["publisher_region_definitions"]
            )
            self.assertTrue(
                all(
                    s["point"] is None
                    for s in data["supports"]
                    if s["id"].startswith("ahdi-region-")
                )
            )
        rows = self.layer("development_bounds")["observations"]
        self.assertEqual(len(rows), 6553)
        self.assertFalse(
            any(r["support_id"].startswith(("ahdi-region-", "ZZ")) for r in rows)
        )
        for r in rows:
            y = r["start_year"]
            self.assertTrue(1870 <= y < 2012)
            keys = r["attributes"]["known_signals"]
            if y < 1990:
                self.assertEqual(keys, ["life"])
                self.assertTrue(r["support_id"].startswith("ahdi-country-"))
            self.assertIsNone(r["value"])
            self.assertEqual(r["end_year_exclusive"], y + 1)
            self.assertAlmostEqual(r["upper"] - r["lower"], 100 * (1 - len(keys) / 18))
            self.assertEqual(len(keys), len(r["derivation"]["input_ids"]))
        place = next(
            r for r in rows if r["id"] == "development_bounds:ahdi-country-4:1870"
        )
        life = next(
            r
            for r in self.layer("ahdi_life")["observations"]
            if r["id"] == "ahdi_life:ahdi-country-4:1870"
        )
        self.assertAlmostEqual(place["lower"], 100 * (life["value"] - 20) / 65 / 18)
        mapped = next(
            r
            for r in self.layer("index_progress")["observations"]
            if r["attributes"].get("native_id") == place["id"]
        )
        self.assertEqual(
            mapped["attributes"]["native_bounds"], [place["lower"], place["upper"]]
        )

    def test_published_benchmarks_and_discrepancy_stay_traceable(self):
        self.assertEqual(self.audit["hdi_replayed"], 6365)
        self.assertEqual(self.audit["ahdi_checked"], 3757)
        self.assertEqual(set(self.audit["overlap"]), {"2015", "2020"})
        for comparison in self.audit["overlap"].values():
            self.assertEqual(len({r["iso3"] for r in comparison["records"]}), 99)
        (exception,) = self.audit["ahdi_exceptions"]
        self.assertEqual(
            (exception["label"], exception["year"], exception["locator"]),
            ("Argentina", 1965, "Table 8 AHDI!N4"),
        )

        def value(slug):
            return next(
                r["value"]
                for r in self.layer(slug)["observations"]
                if r["support_id"] == exception["support"] and r["start_year"] == 1965
            )

        self.assertEqual(value("ahdi"), exception["published"])
        replay = (
            math.prod(
                value(s)
                for s in (
                    "ahdi_income_index",
                    "ahdi_liberty",
                    "ahdi_life_index",
                    "ahdi_school_index",
                )
            )
            ** 0.25
        )
        self.assertAlmostEqual(replay, exception["recomputed"])
        self.assertGreater(abs(replay - value("ahdi")), 0.019)
