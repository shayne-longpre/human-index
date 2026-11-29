"""Read immutable source releases and build a small panel with resolvable source locators."""

import csv
import gzip
import json
from collections import defaultdict
from pathlib import Path
from statistics import median

from ..core import artifact_record, write_json
from .model import DOMAINS, MEASURES, VERSION, WEIGHTS, YEARS, normalize, summarize

PANEL = Path("data/raw/index-pilot/countrycode/dictionary/codelist_panel_without_cldr.csv")
# These pairs need territorial/control splits beyond a country code.
HOLD = {
    "PSE",
    "PSG",
    "SOM",
    "SML",
    "CYP",
    "ISR",
    "ESH",
    "MAR",
    "SRB",
    "XKX",
    "UKR",
    "RUS",
    "CHN",
    "TWN",
    "SDN",
    "SSD",
}
PARENT = Path("apps/web/public/atlas/releases/atlas-mvp-2026-11-28-r20")


class Inputs:
    def __init__(self):
        self.manifest = json.loads((PARENT / "manifest.json").read_text())
        self.artifacts = {}

    def read(self, path):
        record = artifact_record(PARENT / path)
        if record != self.manifest["artifacts"][path]:
            raise ValueError(f"Unverified source artifact {path}")
        self.artifacts[path] = record
        data = (PARENT / path).read_bytes()
        return json.loads(gzip.decompress(data) if path.endswith(".gzip") else data)


def assemble(inputs):
    m = inputs.manifest
    refs = {r["metric_id"]: r["data_file"] for r in m["condition_evidence"]}
    entities = {e["code"]: e for e in inputs.read("entities.json")["entities"]}
    population = {
        (r["code"], r["year"]): r
        for r in inputs.read("population.json")["observations"]
        if r["year"] in YEARS
    }
    cells = defaultdict(dict)
    files = {}

    def add(key, code, year, value, locator, **extra):
        if code not in entities or year not in YEARS or value is None:
            return
        if key in cells[code, year]:
            raise ValueError(f"Ambiguous {key} {code} {year}")
        cells[code, year][key] = dict(
            value=value, normalized=normalize(key, value), locator=locator, **extra
        )

    for key, path, field in [
        ("life", "core-signals/life-expectancy-historical-bands.json", "value_years"),
        ("electricity", "electricity.json", "value_percent"),
    ]:
        files[key] = path
        for r in inputs.read(path)["observations"]:
            if r["status"] == "known":
                add(key, r["code"], r["year"], r[field], r["original_record_locator"])
    for key, slug in [
        ("stunting", "child_stunting"),
        ("water", "basic_water"),
        ("torture", "v2cltort_ord"),
        ("press", "v2mecenefm_ord"),
        ("conscience", "v2clrelig_ord"),
    ]:
        files[key] = refs["condition:" + slug]
        d = inputs.read(files[key])
        supports = {s["id"]: s.get("source_text_id", s["id"]) for s in d["supports"]}
        for r in d["observations"]:
            code = supports[r["support_id"]]
            if r["status"] != "known" or (slug.startswith("v2") and code in HOLD):
                continue
            add(
                key,
                code,
                r["start_year"],
                r["value"],
                r["original_record_locator"],
                record_id=r["id"],
                evidence_kind=r["evidence_kind"],
                source_bounds=[r.get("lower"), r.get("upper")],
            )
    files["gdp"] = next(
        d["data_file"]
        for d in m["economic_evidence"]["datasets"]
        if d["id"] == "wdi-ny-gdp-pcap-pp-kd"
    )
    for code, year, value, locator in inputs.read(files["gdp"])["observations"]:
        add("gdp", code, year, value, f"source row {locator}")

    matches = defaultdict(set)
    with PANEL.open() as stream:
        for r in csv.DictReader(stream):
            if r["gwn"] and r["iso3c"] and int(r["year"]) in YEARS:
                matches[int(r["gwn"]), int(r["year"])].add(r["iso3c"])
    files["violence"] = "conflict/ucdp-cy-26.1.json"
    decisions = json.loads(Path("data/decisions/progress-territories-v1.json").read_text())
    reviewed = {(p["gwn"], p["ucdp_label"]): p["iso3"] for p in decisions["pairs"]}
    for r in inputs.read(files["violence"])["rows"]:
        year = r["year"]
        codes = matches[r["country_id"], year]
        if 2021 <= year <= 2023 and (r["country_id"], r["country"]) in reviewed:
            codes = {reviewed[r["country_id"], r["country"]]}
        if year not in YEARS or len(codes) != 1:
            continue
        code = next(iter(codes))
        pop = population.get((code, year))
        if code in HOLD or not pop or not pop["value"]:
            continue
        deaths = r["cumulative_total_deaths_in_orgvio_best"]
        if deaths != sum(r[p + "_total_deaths_best"] for p in ("sb", "ns", "os")):
            raise ValueError("Country-year best deaths inconsistent")
        triplet = [r["cumulative_total_deaths_in_orgvio_" + k] for k in ("low", "best", "high")]
        add(
            "violence",
            code,
            year,
            100000 * deaths / pop["value"],
            r["original_record_locator"],
            source_scenarios_per_100k=[100000 * v / pop["value"] for v in triplet],
            deaths=deaths,
            gw_code=r["country_id"],
            population_locator=pop["original_record_locator"],
            source_low_best_high=[
                r["cumulative_total_deaths_in_orgvio_" + k] for k in ("low", "best", "high")
            ],
        )
    return entities, population, cells, files


def geographic_bins(inputs):
    frames = {}
    for path in sorted(inputs.manifest["artifacts"]):
        if not path.startswith("population-surfaces/hyde-") or not path.endswith(".json"):
            continue
        name = Path(path).stem.removeprefix("hyde-")
        if not name.lstrip("-").isdigit():
            continue
        d = inputs.read(path)
        masses = defaultdict(float)
        for col, row, count in d["cells"]:
            west, south = (col // 30) * 30 - 180, 60 - (row // 30) * 30
            masses[f"{west},{south}"] += count
        if abs(sum(masses.values()) - sum(c[2] for c in d["cells"])) > 0.0001:
            raise ValueError("Historical regional population conservation failed")
        frames[name] = dict(
            regions=masses, unassigned=0, source_label=d["source_date_label"], file=path
        )
    if len(frames) != 128:
        raise ValueError("Missing model snapshots")
    return frames


def build(out, inputs):
    entities, pop, cells, files = assemble(inputs)
    frames = {}
    for year in YEARS:
        frame = {}
        for code, entity in entities.items():
            p = pop.get((code, year))
            raw = cells[code, year]
            values = {k: r["value"] for k, r in raw.items()}
            # Vary published JME bounds and all three UCDP counts independently.
            # These are scenario extremes. They do not encode a joint probability.
            alternatives = {}
            for k, r in raw.items():
                vals = (
                    [r["value"]]
                    + [v for v in (r.get("source_bounds") or []) if v is not None]
                    + r.get("source_scenarios_per_100k", [])
                )
                alternatives[k] = sorted(vals, key=lambda value: normalize(k, value))
            scores = {}
            for name, weights in WEIGHTS.items():
                result = summarize(values, weights)
                result["source_sensitivity"] = [
                    summarize({k: v[i] for k, v in alternatives.items()}, weights)["score"]
                    for i in (0, -1)
                ]
                scores[name] = result
            frame[code] = dict(population=p["value"] if p else None, raw=raw, scores=scores)
        frames[str(year)] = frame
    cohort = sorted(
        c
        for c in entities
        if all(
            frames[str(y)][c]["scores"]["equal"]["score"] is not None
            and frames[str(y)][c]["population"]
            for y in YEARS
        )
    )
    # Leave-one-year-out interpolation error is descriptive validation only.
    errors = defaultdict(list)
    for code in entities:
        for year in list(YEARS)[1:-1]:
            for k in ("life", "stunting", "gdp", "water", "electricity"):
                v = [cells[code, y].get(k, {}).get("value") for y in (year - 1, year, year + 1)]
                if all(x is not None for x in v):
                    errors[k].append(abs(v[1] - (v[0] + v[2]) / 2))
    # Hold anchors and all other inputs fixed to isolate the contribution of GDP scaling.
    linear_differences = []
    _, _, floor, ceiling, _ = MEASURES["gdp"]
    for frame in frames.values():
        for row in frame.values():
            if row["scores"]["equal"]["score"] is None:
                continue
            raw = row["raw"]["gdp"]
            linear = 100 * min(1, max(0, (raw["value"] - floor) / (ceiling - floor)))
            linear_differences.append(
                (linear - raw["normalized"])
                * WEIGHTS["equal"][1]
                / len(DOMAINS["Material security"])
            )
    regions = geographic_bins(inputs)
    data = dict(
        recipe=VERSION,
        domains=DOMAINS,
        domain_order=list(DOMAINS),
        weights=WEIGHTS,
        measures=MEASURES,
        files=files,
        entities=entities,
        years=frames,
        cohort=cohort,
        geographic_bins=regions,
        inputs=inputs.artifacts,
        concordance=artifact_record(PANEL),
        excluded_supports=sorted(HOLD),
        gdp_scale_sensitivity=dict(
            changed="GDP linear in place of log, equal domain weights, all territory-years with complete evidence",
            territory_years=len(linear_differences),
            median_point_change=median(linear_differences),
            largest_absolute_change=max(abs(v) for v in linear_differences),
        ),
        validation={
            k: dict(withheld=len(a), median_absolute_error=median(a), unit=MEASURES[k][1])
            for k, a in errors.items()
        },
        aggregation="Territory context scores, resident weighted within a fixed 2012–2023 eligible cohort. Original rates retain their own denominators.",
        missing_rule="Every component required for a point. Bounds allow unknown normalized components to vary from 0 to 100. No annual imputation.",
    )
    dest = out / "progress/pilot.json.gzip"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(
        gzip.compress(
            json.dumps(data, separators=(",", ":"), sort_keys=True, allow_nan=False).encode(),
            mtime=0,
        )
    )
    return data


def index_layer(data, out):
    from ..conditions.common import dataset, finish, observation

    file = "progress/pilot.json.gzip"
    source = dict(
        id=VERSION,
        registry_id="atlas_progress_pilot",
        label="Atlas Human Progress pilot v1",
        citation="Atlas of Humanity, human conditions pilot 1.0, release r21.",
        license="Source-specific terms apply to the linked evidence, including V-Dem attribution and share-alike.",
        url="?metric=condition%3Aprogress_pilot&year=2023",
        artifact=artifact_record(out / file),
    )
    layer = dataset(
        "progress_pilot",
        "Human Progress Index · pilot",
        "points / 100",
        "index",
        "Four equally weighted domains summarize conditions surrounding residents. A point estimate requires all nine inputs. Select a territory or region below to inspect its components and population coverage.",
        [source],
        display_domain=[0, 100],
    )
    # Markers are the release's WB territory reference points. Only the panel computes regional summaries.
    water = Inputs().read(data["files"]["water"])
    layer["supports"] = water["supports"]
    for year, frame in data["years"].items():
        for code, row in frame.items():
            summary = row["scores"]["equal"]
            locator = f"{file}::years/{year}/{code}"
            layer["observations"].append(
                observation(
                    f"pilot:{code}:{year}",
                    code,
                    int(year),
                    summary["score"],
                    VERSION,
                    locator,
                    evidence_kind="atlas_inference",
                    attributes=dict(missing_weight_bounds=[summary["lower"], summary["upper"]]),
                    derivation=dict(
                        id=VERSION,
                        version="1.0",
                        input_ids=[
                            f"{data['files'][k]}::{v['locator']}" for k, v in row["raw"].items()
                        ]
                        or [f"population.json::{code}/{year}"],
                        parameters=dict(
                            recipe=VERSION,
                            panel_sha256=source["artifact"]["sha256"],
                            weights="equal",
                        ),
                        rationale="Fixed four-domain recipe; a point requires full component coverage.",
                    ),
                )
            )
    layer["transform"]["parameters"] = dict(
        recipe=VERSION, panel_sha256=source["artifact"]["sha256"]
    )
    return finish(layer, out)
