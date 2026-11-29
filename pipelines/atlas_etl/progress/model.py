"""Versioned pilot recipe. Components carry equal weight within each named domain."""

import math

VERSION = "human-conditions-pilot-1.0"
YEARS = range(2012, 2024)
DOMAINS = {
    "Survival and nutrition": ["life", "stunting"],
    "Material security": ["gdp", "water", "electricity"],
    "Rights and agency": ["torture", "press", "conscience"],
    "Physical security": ["violence"],
}
WEIGHTS = {"equal": [0.25] * 4, "survival_priority": [0.4, 0.2, 0.2, 0.2]}
# Ordered anchors correspond to scores of zero and one hundred.
MEASURES = {
    "life": ("Life expectancy at birth", "years, period life table", 20, 85, "linear"),
    "stunting": ("Child stunting", "% of children under five", 60, 0, "linear"),
    "gdp": (
        "GDP per person",
        "constant 2021 international dollars per resident",
        100,
        75000,
        "log",
    ),
    "water": ("Basic drinking water", "% of residents", 0, 100, "linear"),
    "electricity": ("Electricity access", "% of residents", 0, 100, "linear"),
    "torture": (
        "Freedom from torture",
        "V-Dem ordinal expert model, political unit",
        0,
        4,
        "linear",
    ),
    "press": (
        "Freedom from media censorship",
        "V-Dem ordinal expert model, political unit",
        0,
        4,
        "linear",
    ),
    "conscience": (
        "Religious freedom",
        "V-Dem ordinal expert model, political unit",
        0,
        4,
        "linear",
    ),
    "violence": (
        "Recorded organized violence",
        "UCDP best recorded deaths per 100,000 residents",
        100,
        0,
        "log1p",
    ),
}


def normalize(key, value):
    _, _, worst, best, kind = MEASURES[key]
    if not math.isfinite(value):
        raise ValueError("Non-finite component")
    transform = {"linear": float, "log": math.log, "log1p": math.log1p}[kind]
    fraction = (transform(value) - transform(worst)) / (transform(best) - transform(worst))
    return 100 * min(1, max(0, fraction))


def summarize(values, weights):
    domains = []
    for keys in DOMAINS.values():
        valid = [normalize(k, values[k]) for k in keys if values.get(k) is not None]
        low = sum(valid) / len(keys)
        known = len(valid) / len(keys)
        domains.append(
            dict(
                score=low if known == 1 else None,
                lower=low,
                upper=low + 100 * (1 - known),
                coverage=known,
            )
        )
    low = sum(w * d["lower"] for w, d in zip(weights, domains, strict=True))
    upper = sum(w * d["upper"] for w, d in zip(weights, domains, strict=True))
    return dict(
        score=low if all(d["score"] is not None for d in domains) else None,
        lower=low,
        upper=upper,
        domains=domains,
    )
