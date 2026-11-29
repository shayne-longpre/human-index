"""Bounded, within-series inference with held-out blocks matching the candidate gap."""

from collections import defaultdict
from .pilot import Inputs
from ..conditions.common import dataset, finish, observation

EDGES = (0, 20, 30, 40, 50, 60, 70, 80, 90, 130)
VERSION = "clio-short-gap-bands-v1"


def band(value):
    return next(
        f"{low} to under {high} years" for low, high in zip(EDGES, EDGES[1:]) if low <= value < high
    )


def derive(inputs: Inputs, out):
    path = "conditions/r20/clio_life.json.gzip"
    life = inputs.read(path)
    conflict = defaultdict(dict)
    for kind in ("internal", "international"):
        for row in inputs.read(f"conditions/r20/clio_{kind}_conflict.json.gzip")["observations"]:
            conflict[row["support_id"], row["start_year"]][kind] = (row["category"], row["id"])
    rows = defaultdict(dict)
    for row in life["observations"]:
        if row["status"] == "known":
            rows[row["support_id"]][row["start_year"]] = row

    def compatible(sid, a, b):
        return (
            a // 100 == b // 100
            and all(
                sum(code == "0" for code, _ in conflict[sid, y].values()) == 2
                for y in range(a, b + 1)
            )
            and band(rows[sid][a]["value"]) == band(rows[sid][b]["value"])
        )

    # Predict entire held-out blocks. Each group evaluates the same century and gap width.
    checks = defaultdict(lambda: [0, 0])
    for sid, series in rows.items():
        for a in series:
            for span in range(2, 6):
                b = a + span
                if all(y in series for y in range(a + 1, b + 1)) and compatible(sid, a, b):
                    result = checks[a // 100, span]
                    result[0] += 1
                    result[1] += all(
                        band(series[y]["value"]) == band(series[a]["value"])
                        for y in range(a + 1, b)
                    )
    data = dataset(
        "life_band_inference",
        "Life expectancy · estimated historical band",
        "years at birth",
        "health",
        "A missing short interval in Clio's fixed 2012 territory series. Both endpoints share a band and both conflict series explicitly code no occurrence. Analogous withheld blocks in that century must meet the published agreement threshold. Sudden unrecorded shocks remain possible.",
        life["sources"],
        category_labels={band(v): band(v) for v in EDGES[:-1]},
    )
    supports = {s["id"]: s for s in life["supports"]}
    used = set()
    for sid, series in rows.items():
        years = sorted(series)
        for a, b in zip(years, years[1:]):
            if not 2 <= b - a <= 5 or not compatible(sid, a, b):
                continue
            total, agree = checks[a // 100, b - a]
            if total < 30 or agree / total < 0.9:
                continue
            cat = band(series[a]["value"])
            used.add(sid)
            data["observations"].append(
                observation(
                    f"gap:{sid}:{a}:{b}",
                    sid,
                    a + 1,
                    None,
                    life["sources"][0]["id"],
                    f"{series[a]['original_record_locator']} + {series[b]['original_record_locator']}",
                    end_year_exclusive=b,
                    temporal_basis="atlas_inferred_interval",
                    status="known",
                    category=cat,
                    evidence_kind="atlas_inference",
                    attributes=dict(
                        atlas_category=cat,
                        date_label=f"Inferred gap {a + 1}–{b - 1} CE",
                        holdout_blocks=total,
                        matching_blocks=agree,
                    ),
                    derivation=dict(
                        id=VERSION,
                        version="1.0",
                        input_ids=[series[a]["id"], series[b]["id"]]
                        + [
                            conflict[sid, y][k][1]
                            for k in ("internal", "international")
                            for y in range(a, b + 1)
                        ],
                        parameters=dict(
                            endpoint_years=[a, b],
                            endpoint_values=[series[a]["value"], series[b]["value"]],
                            source_sha256=inputs.artifacts[path]["sha256"],
                        ),
                        rationale="Same-band brackets on identical statistical support. Both conflict products code zero throughout. The category is an estimate with empirical holdout error.",
                    ),
                )
            )
    data["supports"] = [supports[s] for s in sorted(used)]
    data["transform"]["parameters"] = dict(
        edges=EDGES,
        max_missing_years=4,
        min_blocks=30,
        min_agreement=0.9,
        heldout_blocks={
            f"{century * 100}/{span - 1} missing years": dict(tested=n, matched=k)
            for (century, span), (n, k) in sorted(checks.items())
        },
        inputs={p: r for p, r in inputs.artifacts.items() if "clio_" in p},
    )
    return finish(data, out)
