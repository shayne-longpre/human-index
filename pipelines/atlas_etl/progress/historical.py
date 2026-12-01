"""Dated source observations for named societies and archaeological cohorts."""

import csv
import json
import re
from html.parser import HTMLParser
from pathlib import Path

from ..conditions.common import astronomical, dataset, finish, observation
from ..core import artifact_record
from . import subsistence

EA = Path("data/raw/dplace/ea-v3.3")
SITES = Path("data/decisions/progress-archaeological-sites-v1.json")
ARTICLE = Path("data/raw/index-pilot/caries.html")


class Tables(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tables = []
        self.cell = False

    def handle_starttag(self, tag, attrs):
        if tag == "table":
            self.tables.append([])
        elif tag == "tr":
            self.tables[-1].append([])
        elif tag in ("th", "td"):
            self.tables[-1][-1].append("")
            self.cell = True

    def handle_endtag(self, tag):
        if tag in ("th", "td"):
            self.cell = False

    def handle_data(self, data):
        if self.cell:
            self.tables[-1][-1][-1] += data


def table():
    parser = Tables()
    parser.feed(ARTICLE.read_text())
    return next(t for t in parser.tables if t[0][0] == "First author/year")


def csv_rows(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def ethnography(out, *, settlement_only=False):
    if settlement_only:
        locked = json.loads(
            Path("data/registry/progress-source-lock.json").read_bytes()
        )
        for item in locked["artifacts"]:
            if item["path"].startswith(str(EA) + "/") and artifact_record(
                Path(item["path"])
            ) != {k: item[k] for k in ("bytes", "sha256")}:
                raise ValueError(f"Changed ethnographic source {item['path']}")

    folder = EA / "cldf"
    societies = {r["ID"]: r for r in csv_rows(folder / "societies.csv")}
    codes = csv_rows(folder / "codes.csv")
    variables = {r["ID"]: r for r in csv_rows(folder / "variables.csv")}
    rows = csv_rows(folder / "data.csv")
    source = dict(
        id="dplace-ea-v3.3",
        registry_id="dplace_ea",
        label="D-PLACE · Ethnographic Atlas",
        citation=json.loads((EA / "metadata.json").read_text())["citation"]
        + ". Kirby et al. (2016), D-PLACE, v3.3.",
        license="CC BY-NC 4.0",
        url="https://doi.org/10.5281/zenodo.17984267",
        artifact=artifact_record(folder / "data.csv"),
    )
    placements = {
        sid: dict(
            id=sid,
            label=s["Name"],
            kind="ethnographic_sample",
            point=[float(s["Longitude"]), float(s["Latitude"])],
            placement_note="Source focal location for this society. The observation describes its recorded subcase.",
        )
        for sid, s in societies.items()
    }
    products = (
        [] if settlement_only else [subsistence.derive(rows, placements, source, out)]
    )
    for key, label in (
        [("EA030", "Settlement and mobility patterns")]
        if settlement_only
        else [
            ("EA070", "Slavery and heritability"),
            ("EA066", "Class differentiation"),
            ("EA072", "Selection of local leaders"),
            ("EA074", "Inheritance of land"),
        ]
    ):
        labels = {r["ID"]: r["Name"] for r in codes if r["Var_ID"] == key}
        data = dataset(
            key.lower(),
            label,
            "source category",
            "population" if settlement_only else "rights",
            variables[key]["Description"]
            + " Each record applies to the named subcase at the source focal date.",
            [source],
            category_labels=labels,
        )
        supports = {}
        undated = []
        for r in rows:
            if r["Var_ID"] != key:
                continue
            if not r["year"]:
                undated.append(r["ID"])
                continue
            year = astronomical(int(r["year"]))
            sid = r["Soc_ID"]
            supports[sid] = placements[sid]
            category = r["Code_ID"]
            if category not in labels:
                raise ValueError(category)
            attrs = dict(
                source_year=r["year"],
                subcase=r["sub_case"],
                source_keys=r["Source"],
                source_coded_data=r["source_coded_data"],
                comment=r["Comment"],
                raw_code=category,
            )
            if key == "EA070" and category != "EA070-NA":
                attrs["atlas_category"] = (
                    "Explicitly coded absent"
                    if category == "EA070-1"
                    else "Slavery documented"
                )
                attrs["category_rule"] = (
                    "ea070-presence-v1; code 1 → absent, codes 2–4 → documented. Heritability stays in the raw code."
                )
            data["observations"].append(
                observation(
                    r["ID"],
                    sid,
                    year,
                    None,
                    source["id"],
                    f"cldf/data.csv::ID={r['ID']}",
                    status="unknown" if category.endswith("-NA") else "known",
                    category=category,
                    evidence_kind="source_coding",
                    attributes=attrs,
                )
            )
        data["supports"] = list(supports.values())
        data["transform"]["parameters"] = dict(
            undated_source_ids=undated,
            variable=key,
            interpolation="none",
            category_rule="ea070-presence-v1"
            if key == "EA070"
            else "Source code retained",
            inputs={
                name: artifact_record(folder / name)
                for name in (
                    "data.csv",
                    "societies.csv",
                    "variables.csv",
                    "codes.csv",
                    "sources.bib",
                )
            },
        )
        products.append(finish(data, out))
    return products


def cohort_date(label):
    """Inclusive astronomical browsing limits derived solely from the printed date."""
    special = {
        "4th millennium BC": (-3999, -3000),
        "300 BC to 0": (-299, 0),
        "0–260": (1, 260),
        "7th century BC to 2nd century AD": (-699, 200),
        "900 BC to 400 AD": (-899, 400),
    }
    if label in special:
        return special[label]
    if label in ("Neolithic", "Late medieval to 1600"):
        return None
    vals = [int(n) for n in re.findall(r"\d+", label)]
    if len(vals) not in (1, 2):
        raise ValueError(label)
    early, late = min(vals), max(vals)
    bce = "BC" in label
    if "centur" in label:
        early, late = (early - 1) * 100 + 1, late * 100
    return (1 - late, 1 - early) if bce else (early, late)


def dental(out):
    source = dict(
        id="bertilsson-table2",
        registry_id="bertilsson_caries",
        label="Bertilsson et al. · dental caries",
        citation="Bertilsson et al. (2022), Caries Research 56, 15–28, Table 2. DOI 10.1159/000522326.",
        license="CC BY-NC 4.0, publisher article license",
        url="https://doi.org/10.1159/000522326",
        artifact=artifact_record(ARTICLE),
    )
    primary_path = ARTICLE.with_name("neolithic.html")
    primary = dict(
        id="lbk-table2",
        registry_id="lbk_dental",
        label="Early Neolithic central Germany · dental examination",
        citation="Nicklisch et al., A Healthier Smile in the Past? Dental Caries and Diet in Early Neolithic Farming Communities from Central Germany (2022), Table 2.",
        license="CC BY 4.0",
        url="https://pmc.ncbi.nlm.nih.gov/articles/PMC9105495/",
        artifact=artifact_record(primary_path),
    )
    native = Tables()
    native.feed(primary_path.read_text())
    places = json.loads(SITES.read_text())
    primary_rows = native.tables[1]
    columns = table()
    products = []
    for field, denominator, column, offset in [
        ("people", "examined individuals", 8, 2),
        ("teeth", "examined teeth", 9, 7),
    ]:
        data = dataset(
            "caries_" + field,
            "Dental caries · " + denominator,
            "% of " + denominator,
            "health",
            "Dental caries in a dated archaeological sample. Values apply to the examined material. The Atlas bands describe the reported sample percentage.",
            [source, primary],
            display_domain=[0, 100],
        )
        held = []

        def record(key, study, region, dates, value, attrs, src, locator, point=None):
            data["supports"].append(
                dict(
                    id=key,
                    label=region + " · " + study,
                    kind="archaeological_sample",
                    point=point,
                    placement_note="Published site reference coordinates, rounded to 0.01°. "
                    + places["locator"]
                    if point
                    else "Location retained at the geographic resolution reported in the table. Exact sample coordinates unverified.",
                )
            )
            band = (
                "Unreported"
                if value is None
                else "0%"
                if value == 0
                else "Above 0 to under 10%"
                if value < 10
                else "10 to under 25%"
                if value < 25
                else "25 to under 50%"
                if value < 50
                else "50% or more"
            )
            data["observations"].append(
                observation(
                    key,
                    key,
                    dates[0],
                    value,
                    src["id"],
                    locator,
                    end_year_exclusive=dates[1] + 1,
                    temporal_basis="period_summary",
                    evidence_kind="source_observation",
                    attributes={
                        **attrs,
                        "atlas_category": band,
                        "denominator": denominator,
                        "grouping_method": "sample-percent-bands-v1",
                        "input_sha256": src["artifact"]["sha256"],
                    },
                )
            )

        author = ""
        for n, row in enumerate(columns[1:], 1):
            if len(row) != 10:
                continue
            author = row[0] or author
            dates = cohort_date(row[2])
            # Section/date conflict, likely repeated Scottish cohort, or incompatible percentages.
            issues = {
                15: "Very broad dates conflict with early-farming study description. Verify against Lillie 2008.",
                39: "Printed CE centuries conflict with BCE table section.",
                121: "Possible repeat of Lunt cohort at row 71.",
                177: "Zero affected people conflicts with positive share of teeth.",
            }
            if n in issues or dates is None:
                held.append(
                    dict(
                        row=n,
                        date=row[2],
                        study=author,
                        reason=issues.get(n, "Missing numeric time boundary"),
                    )
                )
                continue
            value = None if row[column] in ("−", "-") else float(row[column])
            record(
                f"review:{n}:{field}",
                author,
                row[1],
                dates,
                value,
                dict(
                    date_label=row[2],
                    study=author,
                    age=row[4],
                    sex=row[5],
                    sample_size=row[column - 2],
                    printed_value=row[column],
                ),
                source,
                f"Table 2::HTML tr[{n}]::{columns[0][column]}",
            )
        for n in range(offset, offset + 3):
            row = primary_rows[n]
            for j, group in [(1, "adults"), (3, "subadults")]:
                record(
                    f"lbk:{n}:{j}:{field}",
                    places["sites"][row[0]]["name"] + " · " + group,
                    "Central Germany",
                    (-5449, -4774),
                    float(row[j + 1]),
                    dict(
                        date_label="5450–4775 cal BCE · study dating envelope",
                        group=group,
                        numerator_denominator=row[j],
                        site_code=row[0],
                        placement_source=places["source"],
                    ),
                    primary,
                    f"Table 2::{row[0]}::{group}::{denominator}",
                    point=places["sites"][row[0]]["point"],
                )
        data["transform"]["parameters"] = dict(
            band_edges=[0, 10, 25, 50, 100],
            version="sample-percent-bands-v1",
            zero="separate",
            input_artifacts=[source["artifact"], primary["artifact"], artifact_record(SITES)],
            held_rows=held,
            interpretation="Period pooled sample; no annual, regional or nutritional extrapolation.",
        )
        products.append(finish(data, out))
    return products


def legal_text(out):
    path = ARTICLE.with_name("hammurabi.html")
    date_path = ARTICLE.with_name("stele.html")
    source = dict(
        id="king-hammurabi",
        registry_id="babylonian_legal_text",
        label="Hammurabi · written legal distinctions",
        citation="L. W. King translation, Avalon Project. Louvre stele SB 8, engraving dated circa 1750 BCE.",
        license="Original Atlas factual annotations. Source text and museum images are linked.",
        url="https://avalon.law.yale.edu/ancient/hamcode.asp",
        artifact=artifact_record(path),
    )
    if "1750" not in date_path.read_text() or "175. If a State slave" not in path.read_text():
        raise ValueError("Unexpected primary edition or dating record")
    cases = [
        (
            "debt",
            [117],
            "Time-limited compulsory service",
            "Debtor household members covered by this clause",
            "Service for debt is permitted, with release specified in the fourth year.",
        ),
        (
            "children",
            [175],
            "Status-specific protection against enslavement",
            "Children of the unions specified in clause 175",
            "The father's master has no claim to enslave these children under the specified marriage conditions.",
        ),
        (
            "injury",
            [196, 198, 199],
            "Remedy differentiated by legal status",
            "Injured people of the specified statuses",
            "The prescribed remedy for eye injury varies with the injured person's status.",
        ),
    ]
    data = dataset(
        "babylon_law",
        "Legal status in Hammurabi’s judgments",
        "documentary category",
        "rights",
        "Interpretations of named clauses, scoped to the groups in the text. The stele documents prescribed treatment circa 1750 BCE. Enforcement and frequency remain unknown.",
        [source],
        category_labels={k: label for k, _, label, _, _ in cases},
    )
    data["supports"] = [
        dict(
            id="sb8",
            label="Babylonia · stele SB 8",
            point=None,
            kind="written_legal_instrument",
            placement_note="The source identifies Babylonia. The findspot at Susa is not a jurisdiction marker.",
        )
    ]
    for key, clauses, label, group, rationale in cases:
        ids = [f"king-hammurabi::clause-{n}" for n in clauses]
        data["observations"].append(
            observation(
                "sb8:" + key,
                "sb8",
                -1749,
                None,
                source["id"],
                ", ".join(ids),
                category=key,
                status="known",
                temporal_basis="approximate_date",
                evidence_kind="atlas_inference",
                attributes=dict(
                    date_label="c. 1750 BCE · date of inscription",
                    group=group,
                    aspect="prescribed treatment",
                    atlas_category=label,
                ),
                derivation=dict(
                    id="sb8-clause-coding-v1",
                    version="1",
                    input_ids=[*ids, "Louvre::SB8"],
                    parameters=dict(
                        edition_sha256=source["artifact"]["sha256"],
                        dating_sha256=artifact_record(date_path)["sha256"],
                        date_url="https://www.louvre.fr/en/the-code-of-hammurabi",
                    ),
                    rationale=rationale,
                ),
            )
        )
    return [finish(data, out)]
