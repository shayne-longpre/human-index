"""Synthetic boundary fixtures, never published as historical observations."""
import copy
import json
import tempfile
import unittest
from pathlib import Path

from pipelines.atlas_etl.institutional_evidence import extract
from pipelines.atlas_etl.publish_historical_taxonomy import RIGHTS_FIELDS, RIGHTS_TRANSFORM, rebin_life
from pipelines.tests.test_institutional_evidence import frame


class HistoricalTaxonomyTests(unittest.TestCase):
    def test_low_band_boundaries_conserve_weights_and_leave_source_immutable(self):
        source = {"observations": [
            {"code": code, "year": 1, "value_years": value}
            for code, value in [("A", 19.9), ("B", 20), ("C", 30), ("D", None)]
        ], "summaries": [{"year": 1, "population": 100, "unknown_condition_population": 40, "bins": []}]}
        population = {"observations": [
            {"code": code, "year": 1, "value": value}
            for code, value in [("A", 10), ("B", 20), ("C", 30), ("D", 40)]
        ]}
        before = copy.deepcopy(source)
        result = rebin_life(source, population)
        self.assertEqual(source, before)
        self.assertEqual([b["population"] for b in result["summaries"][0]["bins"]], [10, 20, 30, 0, 0, 0, 0, 0, 0])
        self.assertEqual(result["summaries"][0]["unknown_condition_population"], 40)
        source["observations"][0]["value_years"] = -1
        with self.assertRaisesRegex(ValueError, "outside display bins"):
            rebin_life(source, population)

    def test_selected_rights_fields_need_no_unrelated_variables(self):
        data = frame().drop(columns=["v2x_suffr", "v2lgbicam", "v2clrelig_ord", "v2csrlgrep_ord"])
        data["v2cltort_ord"] = [0, None]
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            catalog = extract(data, output, "a" * 64, fields={"v2cltort_ord": RIGHTS_FIELDS["v2cltort_ord"]}, transform_id=RIGHTS_TRANSFORM)
            self.assertEqual(len(catalog), 1)
            result = json.loads((output / "vdem16-v2cltort_ord.json").read_text())
            self.assertEqual(result["observations"], [["1", 1800, 0.0, 1]])
            self.assertEqual(len(result["source_rows"]), 2)
            self.assertEqual(result["category_labels"]["0"], "Systematic torture")
