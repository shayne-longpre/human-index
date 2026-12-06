"""Source-native HDI and AHDI editions. Years, aggregates and published units stay intact."""

import csv
import json
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.utils import get_column_letter

from ..acquire_economic_sources import acquire_files
from ..conditions.common import dataset, finish, number, observation
from ..core import artifact_record

LOCK = Path("data/registry/development-indices-lock.json")
CROSSWALK = Path("data/decisions/ahdi-territories-v1.json")
UNDP = "https://hdr.undp.org/data-center/documentation-and-downloads"
# Source fields, public slugs, labels, native units and Atlas research domains.
HDI = {
    "le": ("hdr_life", "Life expectancy at birth · UNDP", "years", "health"),
    "mys": (
        "hdr_schooling",
        "Adult schooling · UNDP",
        "years completed, ages 25+",
        "education",
    ),
    "eys": (
        "hdr_expected",
        "Expected schooling · UNDP",
        "expected years at school-entry age",
        "education",
    ),
    "gnipc": (
        "hdr_gni",
        "National income per person · UNDP",
        "2021 PPP international dollars per person",
        "economics",
    ),
    "hdi": ("hdr_hdi", "Human Development Index · UNDP", "UNDP index (0–1)", "index"),
}
AHDI = {
    "Y1990": (
        "ahdi_gdp",
        "Historical GDP per person",
        "1990 Geary–Khamis dollars per person",
        "economics",
    ),
    "LEB": ("ahdi_life", "Historical life expectancy at birth", "years", "health"),
    "SCHL": (
        "ahdi_schooling",
        "Historical schooling, ages 15+",
        "years completed, ages 15+",
        "education",
    ),
    "LDI": (
        "ahdi_liberty",
        "Liberal democracy · AHDI input",
        "source index (0–1)",
        "rights",
    ),
    "UNDPY": (
        "ahdi_income_index",
        "Adjusted income index · AHDI",
        "source index (0–1)",
        "economics",
    ),
    "KLEB": (
        "ahdi_life_index",
        "Life expectancy index · AHDI",
        "source index (0–1)",
        "health",
    ),
    "KSCHL": (
        "ahdi_school_index",
        "Schooling index · AHDI",
        "source index (0–1)",
        "education",
    ),
    "AHDI": (
        "ahdi",
        "Augmented Human Development Index",
        "source index (0–1)",
        "index",
    ),
    "AHDI*": ("ahdi_nonincome", "AHDI excluding income", "source index (0–1)", "index"),
    "N": ("ahdi_population", "Population in AHDI", "million residents", "population"),
}


def source(lock):
    digest = artifact_record(Path(lock["path"]))
    if digest != {k: lock[k] for k in digest}:
        raise ValueError("Changed development source: " + lock["id"])
    return {
        **{k: lock[k] for k in ("id", "label", "license", "download_url")},
        "registry_id": lock["id"],
        "citation": lock.get("citation", lock["label"]),
        "url": lock.get("url", UNDP),
        "retrieved_at": lock["retrieved_on"],
        "artifact": digest,
    }


def support(sid, label, marker=None):
    return {
        "id": sid,
        "label": label,
        "kind": "reference_location",
        "point": marker and marker.get("point"),
        "placement_note": "Modern reference marker only. The source defines this series and its footprint. Regional aggregates are table-only.",
    }


def undp_products(out, lock, markers):
    src = source(lock)
    with Path(lock["path"]).open(encoding="cp1252", newline="") as stream:
        rows = list(csv.DictReader(stream))
    units = {}
    for r in rows:
        c = r["iso3"]
        if not c or c in units:
            raise ValueError("Invalid HDRO unit")
        units[c] = support(c, r["country"], markers.get(c))
    for field, (slug, label, unit, domain) in HDI.items():
        data = dataset(
            slug,
            label,
            unit,
            domain,
            "UNDP HDR 2026 country and group estimates on their published dates. Group means retain the publisher’s universe.",
            [src],
        )
        data["supports"] = list(units.values())
        for i, r in enumerate(rows, 2):
            code = r["iso3"]
            for year in range(1990, 2026):
                key = f"{field}_{year}"
                data["observations"].append(
                    observation(
                        f"{slug}:{code}:{year}",
                        code,
                        year,
                        number(r[key]),
                        src["id"],
                        f"CSV row {i}, {key}",
                        attributes={"source_field": key, "source_iso3": code},
                    )
                )
        yield finish(data, out)


def ahdi_cell(field, sid, year, value, source_id, sheet, col, row):
    locator = f"{sheet}!{get_column_letter(col)}{row}"
    if value is not None and not isinstance(value, (int, float)):
        raise ValueError(f"Unexpected AHDI value {locator}")
    return observation(
        f"{AHDI[field][0]}:{sid}:{year}",
        sid,
        year,
        value,
        source_id,
        locator,
        attributes={"source_field": field},
    )


def ahdi_products(out, locks, markers, crosswalk):
    workbooks = {
        k: load_workbook(v["path"], data_only=True, read_only=True)
        for k, v in locks.items()
    }
    sources = {k: source(v) for k, v in locks.items()}
    rows = {n: (label, iso) for n, label, iso in crosswalk["records"]}
    if len(rows) != len(crosswalk["records"]) or len(
        {c for _, c in rows.values()}
    ) != len(rows):
        raise ValueError("Duplicate AHDI unit mapping")
    try:
        membership = list(workbooks["regions"]["Regional_Composition"].values)
        region_definitions = {
            str(col[2]).strip(): [v for v in col[3:] if v is not None]
            for col in zip(*membership, strict=True)
            if col[2] is not None
        }
        for index, (field, (slug, label, unit, domain)) in enumerate(AHDI.items(), 1):
            data = dataset(
                slug,
                label,
                unit,
                domain,
                "Prados de la Escosura’s published benchmark years. Country estimates and overlapping regional aggregates retain separate supports. Each observation identifies its workbook and cell.",
                list(sources.values()),
            )
            data["transform"]["parameters"] = {
                "country_crosswalk": artifact_record(CROSSWALK),
                "regional_composition_sheet": "Regional_Composition",
                "publisher_region_definitions": region_definitions,
            }
            ws = workbooks["countries"].worksheets[index]
            values = list(ws.values)
            years = values[1][1:]
            if (
                values[1][0] != field
                or not all(isinstance(y, int) for y in years)
                or tuple(sorted(set(years))) != years
            ):
                raise ValueError("Changed AHDI country table")

            for n, r in enumerate(values[2:], 3):
                if n not in rows:
                    if any(v is not None for v in r[1:]):
                        raise ValueError("Unmapped AHDI country row")
                    continue
                expected, code = rows[n]
                if r[0].strip() != expected:
                    raise ValueError(f"Country unit changed in {ws.title} row {n}")
                sid = f"ahdi-country-{n}"
                data["supports"].append(support(sid, expected, markers.get(code)))
                for col, (y, val) in enumerate(zip(years, r[1:], strict=True), 2):
                    data["observations"].append(
                        ahdi_cell(
                            field,
                            sid,
                            y,
                            val,
                            sources["countries"]["id"],
                            ws.title,
                            col,
                            n,
                        )
                    )
            ws = workbooks["regions"].worksheets[index + 1]
            values = list(ws.values)
            if values[0][0] != field or [
                r[1] for r in values[3:] if r[1] is not None
            ] != list(years):
                raise ValueError("Changed AHDI regional table")
            for col, region in enumerate(values[2][2:], 3):
                if not region:
                    if any(r[col - 1] is not None for r in values[3:]):
                        raise ValueError("Unlabeled regional observations")
                    continue
                sid = f"ahdi-region-{col}"
                data["supports"].append(
                    support(sid, "Regional series · " + region.strip())
                )
                for n, r in enumerate(values[3:], 4):
                    if r[1] is not None:
                        data["observations"].append(
                            ahdi_cell(
                                field,
                                sid,
                                r[1],
                                r[col - 1],
                                sources["regions"]["id"],
                                ws.title,
                                col,
                                n,
                            )
                        )
            yield finish(data, out)
    finally:
        for w in workbooks.values():
            w.close()


if __name__ == "__main__":
    acquire_files(json.loads(LOCK.read_bytes()).values())
