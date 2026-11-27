import unittest

import numpy as np

from pipelines.atlas_etl.hyde_population import aggregate_aligned, atlas_year
from pipelines.atlas_etl.temporal_estimates import interpolate


class HydeTemporalTests(unittest.TestCase):
    def test_conserves_people_without_converting_missing_cells_to_zero(self):
        pixels = np.array([[2, 3, -9999, -9999], [0, 5, -9999, -9999],
                           [0, 0, 1, 0], [0, 0, -9999, 4]], dtype=np.float32)
        counts, coverage, audit = aggregate_aligned(pixels, -9999, 2)
        self.assertEqual(counts.tolist(), [[10, 0], [0, 5]])
        self.assertEqual(coverage.tolist(), [[4, 0], [4, 3]])
        self.assertEqual(audit["source_total_people"], 15)
        self.assertEqual(audit["known_zero_bin_count"], 1)
        self.assertEqual(audit["no_data_bin_count"], 1)
        self.assertEqual(audit["floating_point_residual_people"], 0)
        with self.assertRaises(ValueError):
            aggregate_aligned(np.array([[-1.0]]), -9999, 1)

    def test_source_calendar_conversion_is_explicit(self):
        self.assertEqual(atlas_year(-10000), -9999)
        self.assertEqual(atlas_year(0), 1)
        self.assertEqual(atlas_year(2025), 2025)

    def test_only_bounded_internal_gaps_with_reproducible_lineage(self):
        rows = [{"code": "AAA", "year": year, "value": value, "status": "known",
                 "original_record_locator": f"row-{year}"} for year, value in [(2000, 10), (2002, 40), (2010, 90)]]
        options = dict(value_field="value", method="log_linear", max_gap=3,
                       source_release_id="test-only", artifact_id="synthetic", artifact_sha256="a" * 64, metric_id="test")
        estimates = interpolate(rows, **options)
        self.assertEqual(len(estimates), 1)
        self.assertAlmostEqual(estimates[0]["value"], 20)
        self.assertEqual(estimates[0]["year"], 2001)
        self.assertEqual(estimates[0]["lineage"]["parameters"]["right_weight"], 0.5)
        self.assertEqual(len(estimates[0]["lineage"]["endpoints"]), 2)
        self.assertEqual(len(rows), 3)
        self.assertEqual(interpolate(rows + [rows[0]], **options), [])
        absent = {"code": "AAA", "year": 2001, "value": None, "status": "not_applicable"}
        self.assertEqual(interpolate(rows + [absent], **options), [])

    def test_support_break_blocks_bridge(self):
        rows = [{"code": "SDN", "year": year, "value": value, "status": "known",
                 "original_record_locator": str(year)} for year, value in [(2010, 10), (2012, 20)]]
        self.assertEqual(interpolate(rows, value_field="value", method="linear", max_gap=3,
                         source_release_id="test", artifact_id="test", artifact_sha256="a" * 64, metric_id="test"), [])
