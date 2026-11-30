"""A fixed tree over the release's reviewed territorial panel."""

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


def label(key, legacy=False):
    if legacy and key == "material":
        return "Material living standards & infrastructure"
    return BRANCHES[key][0] if key in BRANCHES else MEASURES[key][0]


def nodes(legacy=False):
    for key in [*BRANCHES, *MEASURES]:
        children = BRANCHES[key][1] if key in BRANCHES else []
        node = {
            "metric_id": metric(key),
            "label": label(key, legacy),
            "children": [metric(k) for k in children],
            "historical_metrics": [
                "condition:" + slug for slug in HISTORICAL.get(key, [])
            ],
        }
        if key in INDICATORS:
            node["indicator_id"] = INDICATORS[key]
        yield key, node


def summarize(key, raw):
    if key not in BRANCHES:
        value = raw.get(key, {}).get("normalized")
        return (value, value, value) if value is not None else (None, 0, 100)
    parts = [summarize(child, raw) for child in BRANCHES[key][1]]
    lo, hi = (sum(v[i] for v in parts) / len(parts) for i in (1, 2))
    return lo if all(v[0] is not None for v in parts) else None, lo, hi


def leaves(key):
    if key not in BRANCHES:
        return [key]
    return [k for child in BRANCHES[key][1] for k in leaves(child)]
