"""A fixed tree over the release's reviewed territorial panel."""

from dataclasses import dataclass, field

from ..progress.model import MEASURES

VERSION = "resident-conditions-three-pillars-v1"
ROOT = "progress"
BRANCHES = {
    ROOT: ("Human Progress", ["rights", "material", "quality"]),
    "rights": ("Human rights & governance", ["torture", "press", "conscience"]),
    "material": (
        "Economics & Material Resources",
        ["gdp", "water", "electricity"],
    ),
    "quality": ("Quality of life", ["health", "safety"]),
    "health": ("Health & nutrition", ["life", "stunting"]),
    "safety": ("Physical safety", ["violence"]),
}
INDICATORS = {
    "life": "life_expectancy",
    "stunting": "stunting",
    "gdp": "gdp_per_person",
    "water": "water",
    "electricity": "electricity",
    "torture": "freedom_from_torture",
    "press": "media_censorship",
    "conscience": "religious_freedom",
    "violence": "organized_violence_country_year",
}
HISTORICAL = {
    "justice": ["equinox_lawyers", "justice_setting"],
    "servitude": ["manumission_tablet", "ea070"],
    "integrity": ["manumission_tablet", "ea070"],
    "equality": ["equinox_hereditary", "babylon_law"],
    "suffrage": ["assembly_decree"],
    "rights": [
        "assembly_decree",
        "manumission_tablet",
        "equinox_hereditary",
        "equinox_lawyers",
        "oversight_profile",
        "justice_setting",
        "babylon_law",
        "ea070",
    ],
    "material": ["provisioning_profile", "equinox_water", "food_provisioning"],
    "water": ["equinox_water"],
    "quality": [
        "ancient_life_band",
        "caries_people",
        "dietary_nitrogen",
        "registered_deaths_sweden",
    ],
    "health": [
        "ancient_life_band",
        "caries_people",
        "dietary_nitrogen",
        "registered_deaths_sweden",
    ],
    "life": ["ancient_life_band", "life_band_inference"],
    "stunting": ["skeletal_stature", "dietary_carbon"],
}


def metric(key):
    return f"condition:index_{key}"


@dataclass(frozen=True)
class Recipe:
    version: str
    branches: dict
    measures: dict
    indicators: dict
    historical: dict = field(default_factory=lambda: HISTORICAL)

    def label(self, key, legacy=False):
        if legacy and key == "material":
            return "Material living standards & infrastructure"
        if key in self.branches:
            return self.branches[key][0]
        return self.measures[key][0]

    def nodes(self, legacy=False):
        for key in [*self.branches, *self.measures]:
            node = {
                "metric_id": metric(key),
                "label": self.label(key, legacy),
                "children": [metric(k) for k in self.branches.get(key, ("", []))[1]],
                "historical_metrics": [
                    "condition:" + slug for slug in self.historical.get(key, [])
                ],
            }
            if key in self.indicators:
                node["indicator_id"] = self.indicators[key]
            yield key, node


ORIGINAL = Recipe(VERSION, BRANCHES, MEASURES, INDICATORS)


def summarize(key, raw, branches=BRANCHES):
    if key not in branches:
        value = raw.get(key, {}).get("normalized")
        return (value, value, value) if value is not None else (None, 0, 100)
    parts = [summarize(child, raw, branches) for child in branches[key][1]]
    lo, hi = (sum(v[i] for v in parts) / len(parts) for i in (1, 2))
    return lo if all(v[0] is not None for v in parts) else None, lo, hi


def leaves(key, branches=BRANCHES):
    if key not in branches:
        return [key]
    return [k for child in branches[key][1] for k in leaves(child, branches)]
