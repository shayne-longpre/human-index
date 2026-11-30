"""Native annual education evidence. Country/region totals never enter the territorial panel."""

import csv
import json
import tempfile
from pathlib import Path

from ..acquire_economic_sources import fetch
from ..conditions.common import dataset, finish, number, observation
from ..core import artifact_record

LOCK = Path("data/registry/education-source-lock.json")
PRODUCTS = {
    "schooling": (
        "schooling_years",
        "Mean years of schooling",
        "years completed by adults aged 25 and older",
        "UNDP's published education attainment series includes source estimates and interpolation. Years of formal schooling measure attainment; literacy is reported separately.",
    ),
    "literacy": (
        "adult_literacy",
        "Adult literacy",
        "% of people aged 15 and older",
        "UNESCO UIS adult literacy rate as disseminated by World Bank WDI. Definitions and survey years follow the source.",
    ),
}


def publish(out, supports):
    for key, item in json.loads(LOCK.read_text()).items():
        path = Path(item["path"])
        digest = artifact_record(path)
        if digest != {k: item[k] for k in digest}:
            raise ValueError(f"Education source checksum mismatch: {path}")
        src = {
            k: item[k]
            for k in ("id", "label", "url", "license", "citation", "terms_url")
        }
        src.update(
            registry_id=item["id"],
            artifact=digest,
            retrieved_at=item["retrieved_on"],
            download_url=item["download_url"],
        )
        slug, label, unit, definition = PRODUCTS[key]
        data = dataset(slug, label, unit, "education", definition, [src])
        if key == "schooling":
            # HDRO distributes this CSV in a Western European encoding.
            with path.open(encoding="cp1252", newline="") as stream:
                reader = csv.DictReader(stream)
                known = [
                    (r["iso3"], y, number(r[f"mys_{y}"]), f"CSV row {i}, mys_{y}")
                    for i, r in enumerate(reader, 2)
                    if r["iso3"] in supports
                    for y in range(1990, 2024)
                ]
        else:
            meta, rows = json.loads(path.read_bytes())
            if (
                len(rows) != meta["total"]
                or meta["pages"] != 1
                or any(r["indicator"]["id"] != "SE.ADT.LITR.ZS" for r in rows)
            ):
                raise ValueError("Incomplete literacy API response")
            known = [
                (
                    r["countryiso3code"],
                    int(r["date"]),
                    number(r["value"]),
                    f"API data array row {i}",
                )
                for i, r in enumerate(rows)
                if r["countryiso3code"] in supports
            ]
        for code, year, value, locator in known:
            if value is not None and (value < 0 or (key == "literacy" and value > 100)):
                raise ValueError(f"Invalid {slug}: {locator}")
            data["observations"].append(
                observation(
                    f"{slug}:{code}:{year}",
                    code,
                    year,
                    value,
                    src["id"],
                    locator,
                    evidence_kind="source_estimate",
                    attributes={
                        "source_field": f"mys_{year}"
                        if key == "schooling"
                        else "SE.ADT.LITR.ZS"
                    },
                )
            )
        data["supports"] = [
            supports[c] for c in sorted({r["support_id"] for r in data["observations"]})
        ]
        yield finish(data, out)


def acquire():
    """Retrieve only the two locked inputs, verifying before installing any new file."""
    for item in json.loads(LOCK.read_text()).values():
        path = Path(item["path"])
        expected = {k: item[k] for k in ("bytes", "sha256")}
        if path.exists():
            if artifact_record(path) != expected:
                raise ValueError(f"Local education input differs from lock: {path}")
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=path.parent) as work:
            copy = Path(work) / path.name
            fetch(item["download_url"], copy)
            if artifact_record(copy) != expected:
                raise ValueError(
                    f"Provider bytes changed since the pinned edition: {path.name}"
                )
            copy.replace(path)


if __name__ == "__main__":
    acquire()
