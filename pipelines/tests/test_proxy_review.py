"""Release checks for the r30 resident-conditions proxy, including its known limits."""

import gzip
import json
import math
import unittest
from collections import Counter
from functools import lru_cache
from pathlib import Path
from statistics import correlation, mean

from pipelines.atlas_etl.core import artifact_record
from pipelines.atlas_etl.pillars import (
    case_studies,
    participation,
    proxy_review,
    reviewed_inputs,
    site_review,
)

RELEASE = Path("apps/web/public/atlas/releases/atlas-mvp-2026-12-05-r30")
PREVIOUS = RELEASE.parent / "atlas-mvp-2026-12-05-r29"


def compressed(path):
    with gzip.open(path) as stream:
        return json.load(stream)


class ProxyReviewTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = json.loads((RELEASE / "manifest.json").read_bytes())
        cls.report = json.loads((RELEASE / case_studies.REPORT).read_bytes())
        cls.panel = compressed(RELEASE / "pillars/score-inputs.json.gzip")
        cls.older = compressed(PREVIOUS / "pillars/score-inputs.json.gzip")
        cls.layers = {
            r["metric_id"]: r["data_file"] for r in cls.manifest["condition_evidence"]
        }
        cls.root = {
            (r["support_id"], r["start_year"]): r
            for r in cls.layer("index_progress")["observations"]
            if not r["attributes"].get("historical_pillar")
        }

    @classmethod
    @lru_cache(maxsize=3)
    def layer(cls, name):
        f = cls.layers["condition:" + name]
        assert artifact_record(RELEASE / f) == cls.manifest["artifacts"][f]
        return compressed(RELEASE / f)

    def test_all_rights_inputs_replay_from_source_values(self):
        src = compressed(RELEASE / reviewed_inputs.OSP)["records"]
        for year, territories in self.panel["years"].items():
            for code, ent in territories.items():
                old = self.older["years"][year][code]["raw"]
                raw = ent["raw"]
                self.assertEqual(
                    raw.keys() - old.keys(),
                    {"violence"} if code in {"VNM", "YEM"} else set(),
                )
                for key, fields in reviewed_inputs.FIELDS.items():
                    if key not in old:
                        continue
                    v = raw[key]
                    rows = [
                        src[v["parts"][f + "_osp"]["input_id"].split("::")[-1]]
                        for f in fields
                    ]
                    self.assertTrue(all(r[0] == code for r in rows))
                    self.assertAlmostEqual(v["value"], mean(r[1] for r in rows))
                    self.assertAlmostEqual(v["ordinal_value"], mean(r[2] for r in rows))
                    self.assertAlmostEqual(v["ordinal_value"], old[key]["value"])
                    self.assertAlmostEqual(
                        v["normalized"],
                        100 * v["value"] / participation.PLAN.measures[key][3],
                    )
                r = self.root[code, int(year)]
                if r["value"] is not None:
                    alts = r["attributes"]["alternative_levels"]
                    self.assertAlmostEqual(
                        alts["ordinal"],
                        reviewed_inputs.ordinal_composite(raw, participation.PLAN),
                    )
                    self.assertAlmostEqual(
                        alts["geometric"],
                        math.prod(r["attributes"]["child_levels"].values()) ** (1 / 3),
                    )
                else:
                    self.assertNotIn("alternative_levels", r["attributes"])

    def test_replay_all_cases_and_preserve_limits(self):
        decl = json.loads(site_review.CATALOG.read_bytes())
        cases = {r["id"]: r for r in self.report["cases"]}
        self.assertEqual(len(cases), 30)
        self.assertEqual(
            self.report["case_catalog"], artifact_record(site_review.CATALOG)
        )
        for c in decl:
            with self.subTest(c["id"]):
                metric = c["metric"]
                result = case_studies.case_result(
                    c,
                    self.layer(metric),
                    self.root,
                    self.manifest["artifacts"][self.layers["condition:" + metric]][
                        "sha256"
                    ],
                )
                for key in ("status", "records", "sha256"):
                    self.assertEqual(result[key], cases[c["id"]][key])
        us = cases["usa"]
        self.assertLess(us["composite_change"], 0)
        self.assertGreater(us["alternative_changes"]["ordinal"], 0)
        self.assertEqual(cases["indus"]["status"], "Period overlap only")
        self.assertEqual(cases["caral"]["records"][0]["bounds"], [2, None])
        self.assertEqual(cases["london"]["supporting"]["records"][0]["value"], 337)
        self.assertEqual(cases["london"]["status"], "Insufficient evidence")
        self.assertIsNone(cases["ukr"]["composite_change"])
        self.assertEqual(
            [r["value"] for r in cases["ukr"]["source_counts"]["records"]],
            [208, 100604],
        )
        self.assertEqual(cases["yem"]["status"], "Insufficient evidence")
        self.assertEqual(cases["idn"]["status"], "Opposite")
        link = cases["catal"]["regional_context"]
        self.assertEqual(link["overlap"], [-6699, -6600])
        self.assertFalse(link["population_transfer"])
        for ref in link["records"]:
            record = next(
                r
                for r in self.layer(ref["metric"])["observations"]
                if r["id"] == ref["id"]
            )
            self.assertEqual(record["support_id"], link["regional_support"])
            self.assertEqual(record["value"], ref["value"])
            self.assertEqual(
                self.manifest["artifacts"][self.layers["condition:" + ref["metric"]]][
                    "sha256"
                ],
                ref["sha256"],
            )
        for key, slugs in site_review.DRILLDOWNS.items():
            observed = {
                r["attributes"].get("native_metric")
                for r in self.layer("index_" + key)["observations"]
            }
            for slug in slugs:
                self.assertIn("condition:" + slug, observed)
        root_layer = self.layer("index_progress")
        supe = next(
            r
            for r in root_layer["observations"]
            if r["attributes"].get("native_id") == "supe:capital-zone"
        )
        self.assertIn("At least 2 settlement tiers", supe["category"])

    def test_benchmarks_preserve_nonoverlapping_periods_and_territorial_universe(self):
        review = self.report["proxy_review"]
        food = review["food_security"]
        latest = food["periods"][food["latest_period"]]
        self.assertEqual(len(latest), food["level_pairs"])
        self.assertAlmostEqual(
            correlation(
                [r["index_mean"] for r in latest.values()],
                [r["food_insecurity_pct"] for r in latest.values()],
            ),
            food["pearson"],
        )
        for period, records in food["periods"].items():
            lo, hi = map(int, period.split("-"))
            for c, r in records.items():
                rows = [self.root[c, t] for t in range(lo, hi + 1)]
                self.assertEqual(r["score_ids"], [x["id"] for x in rows])
                self.assertAlmostEqual(r["index_mean"], mean(x["value"] for x in rows))
        self.assertEqual(
            Counter(food["comparisons"].values()), food["change_directions"]
        )
        self.assertEqual(food["change_directions"], {"same": 11, "opposite": 13})
        self.assertEqual(review["reference_hdi"]["level_pairs"], 90)
        self.assertEqual(
            sum(review["reference_hdi"]["change_directions"]["1"].values()),
            sum(self.report["annual_changes"].values()),
        )
        for group in review["poverty_span_check"]["results"].values():
            self.assertFalse(group["qualifies"])
            self.assertEqual(group["n"], len(group["holdouts"]))
        self.assertEqual(
            sum(r["only_gap"] for r in review["remaining_2023"]),
            sum(
                len(r["attributes"]["missing_inputs"]) == 1
                for (c, t), r in self.root.items()
                if t == 2023
            ),
        )

    def test_historical_overlap_requires_identical_support_and_common_dates(self):
        def row(pillar, support, start, stop, status="known"):
            return {
                "attributes": {"historical_pillar": pillar},
                "support_id": support,
                "start_year": start,
                "end_year_exclusive": stop,
                "status": status,
            }

        observations = [
            row("quality", "a", -8, -4),
            row("quality", "a", -7, -4),
            row("rights", "a", -4, -1),
            row("material", "a", -5, -2),
            row("quality", "b", -3, -2),
            row("quality", "a", -4, -1, "uncoded"),
        ]
        result = proxy_review.historical_overlap(observations)
        self.assertEqual(result["maximum_simultaneous_pillars"], {1: 1, 2: 1, 3: 0})
        observations.append(row("quality", "a", -3, -2))
        self.assertEqual(
            proxy_review.historical_overlap(observations)[
                "maximum_simultaneous_pillars"
            ][3],
            1,
        )
        released = self.report["proxy_review"]["historical_overlap"]
        reconstructed = proxy_review.historical_overlap(
            self.layer("index_progress")["observations"]
        )
        self.assertEqual(json.loads(json.dumps(reconstructed)), released)
