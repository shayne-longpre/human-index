import unittest

from pipelines.atlas_etl.pillars.poverty import bridge, survey_for_year


def survey(year, value, welfare="income", spell="2018 - 2024"):
    return {
        "year": year,
        "value": value,
        "welfare_type": welfare,
        "comparable_spell": spell,
    }


class PovertyBridgeTest(unittest.TestCase):
    def test_unique_rounded_wdi_match_uses_original_precision(self):
        a, b = survey(2022, 0.0111), survey(2022, 0.0138)
        matched, issue = survey_for_year([a, b], {"percent": 1.1}, "wdi:example")
        self.assertIsNone(issue)
        self.assertEqual(matched["value"], 0.0111)
        self.assertEqual(matched["wdi_match"], "wdi:example")
        for candidates in ([a, survey(2022, 0.0114)], [a, None], []):
            self.assertIsNone(
                survey_for_year(candidates, {"percent": 1.1}, "wdi:example")[0]
            )
        self.assertIsNone(survey_for_year([a, b], None, "wdi:example")[0])
        self.assertIsNone(survey_for_year([], {"percent": 0}, "wdi:example")[0])

    def test_bridges_require_two_comparable_waves_within_five_years(self):
        a, b = survey(2018, 0), survey(2023, 0.05)
        self.assertAlmostEqual(bridge(a, b, 2020), 0.02)
        for invalid in (
            None,
            survey(2024, 0.1),
            survey(2020, 0.1, "consumption"),
            survey(2020, 0.1, spell=""),
        ):
            self.assertIsNone(bridge(a, invalid, 2019))
        for year in (2017, 2018, 2023, 2024):
            self.assertIsNone(bridge(a, b, year))
