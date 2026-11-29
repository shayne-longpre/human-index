import json
import re
import openpyxl
from ..conditions.common import dataset, finish, observation
from ..core import artifact_record
from .common import RAW, derived, support


def us_census(evidence, out):
    refs = []
    places = {}
    rows = []
    audit = {}
    for n in range(19, 27):
        year = 1860 - (n - 19) * 10
        filename = f"census-A-{n}.xlsx"
        artifact = next(a for a in evidence.lock["artifacts"] if a["id"] == filename)
        src = dict(
            id=filename,
            registry_id="us_census_status_1790_1860",
            label=f"U.S. Census Bureau · {year} enumeration",
            citation=f"Gibson and Jung (2002), Working Paper 56, Table A-{n}, number columns.",
            license="U.S. federal government statistical tables, public domain.",
            url=artifact["url"],
            artifact=artifact_record(RAW / filename),
        )
        refs.append(src)
        book = openpyxl.load_workbook(RAW / filename, read_only=True, data_only=True)
        data = list(book.active.values)
        book.close()
        start = next(i for i, r in enumerate(data) if str(r[0]).strip() == "DIVISION AND STATE")
        end = next(
            i
            for i, r in enumerate(data)
            if "AS PUBLISHED IN" in str(r[0]) or "Footnotes" in str(r[0])
        )
        if "Slave" not in [r[9] for r in data[:7]] or data[5][9] != "Number":
            raise ValueError("Census header changed")

        def number(v):
            if isinstance(v, int) and v >= 0:
                return v
            if str(v).strip() == "-":
                return 0  # footnote for an integer number cell
            raise ValueError(f"Unreviewed Census cell {v}")

        states = []
        regions = []
        national = None
        for index, r in enumerate(data[:end]):
            name = re.sub(r"[. …]+$", "", str(r[0]).strip().lstrip(".").strip())
            national_row = index == 7
            region_row = 8 < index < start and name in {"Northeast", "Midwest", "South", "West"}
            if not (national_row or region_row or (index > start and isinstance(r[1], int))):
                continue
            sid = "us-enumeration" if national_row else f"census:{n}:row:{index + 1}"
            level = "national" if national_row else "region" if region_row else "state"
            geo = {
                "national": "National enumeration",
                "region": "U.S. Census Bureau region",
                "state": "Census working paper's harmonized state/territory breakdown",
            }[level]
            total, black, free, enslaved = [number(r[c]) for c in (1, 5, 7, 9)]
            if free + enslaved != black or black > total:
                raise ValueError(f"Census class count mismatch {name}")
            if national_row:
                national = (total, enslaved)
            elif region_row:
                regions.append((total, enslaved))
            else:
                states.append((total, enslaved))
            places[sid] = support(
                sid,
                name if national_row else f"{name} · United States",
                evidence.marker("USA") if national_row else None,
                geo
                + ". Historical tabulation geography is retained. National marker uses a modern World Bank reference point only.",
            )
            rows.append(
                observation(
                    f"us:{year}:{index + 1}",
                    sid,
                    year,
                    enslaved,
                    filename,
                    f"Table A-{n}!A{index + 1}:K{index + 1}",
                    evidence_kind="source_observation",
                    attributes=dict(
                        frame="enumerated residents",
                        frame_size=total,
                        recorded_free_black=free,
                        level=level,
                        linked=[],
                        statement=f"{enslaved:,} people recorded as enslaved among {total:,} enumerated ({100 * enslaved / total:.2f}%).",
                        method=geo
                        + ". Census coverage and territorial definitions changed. People outside the enumeration are unquantified. National, regional and state rows overlap.",
                    ),
                )
            )
        subtotal = [sum(v[i] for v in states) for i in (0, 1)]
        regional = [sum(v[i] for v in regions) for i in (0, 1)]
        if regional != list(national) or subtotal[1] != national[1]:
            raise ValueError(f"Census geography reconciliation failed for {year}")
        audit[year] = dict(source_national=national, regional_sum=regional, subdivision_sum=subtotal)
        if subtotal != list(national):
            note = f"The listed subdivision totals differ from the published national population by {subtotal[0] - national[0]:+,} people. The published national figure is used."
            for row in rows:
                if row["start_year"] == year:
                    row["attributes"]["method"] += " " + note
    d = dataset(
        "enumerated_enslavement",
        "People enumerated as enslaved",
        "people enumerated as enslaved",
        "rights",
        "Federal census counts for eight decennial enumerations. National, regional and state counts are alternate views. Use the published national total for each year.",
        refs,
    )
    d.update(observations=rows, supports=list(places.values()))
    d["transform"]["parameters"] = {
        "state_reconciliation": audit,
        "subset": "Number cells for the nation, published regions and harmonized states. Excludes alternate historical-geography subtotals.",
    }
    return finish(d, out)


def sweden(evidence, out):
    p = RAW / "TAB4365.json"
    raw = json.loads(p.read_bytes())
    src = dict(
        id="scb-tab4365",
        registry_id="scb_historical_vitals",
        label="Statistics Sweden · historical population and vital events",
        citation="Statistics Sweden, TAB4365, total sex category, population at 31 December, annual births and deaths.",
        license="CC0 1.0, Statistics Sweden open data.",
        url="https://statistikdatabasen2.scb.se/en/table/TAB4365",
        artifact=artifact_record(p),
    )
    if raw["id"] != ["Kon", "ContentsCode", "Tid"] or raw["dimension"]["Kon"]["category"][
        "index"
    ] != {"1+2": 0}:
        raise ValueError("Unexpected SCB dimensions")
    index = raw["dimension"]["ContentsCode"]["category"]["index"]
    years = raw["dimension"]["Tid"]["category"]["index"]

    def cell(metric, i):
        return raw["value"][index[metric] * len(years) + i]

    d = dataset(
        "registered_deaths_sweden",
        "Sweden · registered deaths and population",
        "registered deaths",
        "health",
        "The national register combines annual flows of deaths and births with the end-of-year resident stock. The Atlas crude death rate uses the mean of two year-end populations.",
        [src],
    )
    d["supports"] = [
        support(
            "scb:sweden",
            "Sweden · national register",
            evidence.marker("SWE"),
            "Capital reference marker from released Swedish territorial metadata. Historical enumeration follows the statistical office.",
        )
    ]
    for y, i in years.items():
        year = int(y)
        population = cell("000000LV", i)
        births = cell("0000001H", i)
        deaths = cell("0000001F", i)
        prev = cell("000000LV", years[str(year - 1)]) if str(year - 1) in years else None
        avg = (population + prev) / 2 if prev and population else None
        if population is None or deaths is None:
            continue
        d["observations"].append(
            observation(
                f"scb:{year}",
                "scb:sweden",
                year,
                deaths,
                src["id"],
                f"TAB4365::Kon=1+2::ContentsCode=0000001F,000000LV,0000001H::Tid={year}",
                evidence_kind="source_observation",
                attributes=dict(
                    frame="31 December residents",
                    frame_size=population,
                    live_births=births,
                    mean_population=avg,
                    crude_deaths_per_1000=deaths * 1000 / avg if avg else None,
                    linked=[],
                    statement=f"{deaths:,} registered deaths, {population:,} year-end residents."
                    + (f" Estimated crude rate {deaths * 1000 / avg:.1f} per 1,000." if avg else ""),
                    method="The rate uses mean successive year-end stocks as exposure. Migration and age composition affect comparisons. Source revises selected war-year totals; 2025 includes disclosure noise.",
                    rate_inputs=[
                        f"TAB4365::0000001F/{year}",
                        f"TAB4365::000000LV/{year}",
                        f"TAB4365::000000LV/{year - 1}",
                    ]
                    if avg
                    else [],
                ),
            )
        )
    d["transform"]["parameters"] = dict(
        version="midyear-exposure-v1",
        denominator="(previous and current December stocks)/2",
        source_sha256=src["artifact"]["sha256"],
    )
    return finish(d, out)


def domesday(evidence, out):
    case = evidence.decisions["domesday"]
    source = dict(
        id="domesday-1086",
        registry_id="domesday_population_benchmark",
        label="Domesday survey · medieval population benchmark",
        citation=case["citation"],
        url=case["url"],
        license="Atlas calculation from published numerical facts. Source publication linked.",
        artifact=artifact_record(RAW / "medieval-england.pdf"),
    )
    d = dataset(
        "domesday_status",
        "Domesday · people represented by slave entries",
        "people under individual-entry assumption",
        "rights",
        "England's estate survey leaves the reporting unit ambiguous. The individual-entry interpretation counts each slave entry as one person. The alternative estimates household residents.",
        [source],
    )
    d["supports"] = [
        support(
            "domesday-england",
            "England · Domesday survey",
            None,
            "Estate survey with incomplete geographic enumeration. No whole-country polygon or point allocation.",
        )
    ]
    n = case["entries"]
    factor = case["household_size"]
    d["observations"] = [
        derived(
            "domesday:1086",
            "domesday-england",
            1086,
            1087,
            n,
            source["id"],
            [case["citation"] + " §I.1", case["citation"] + " Table 1"],
            dict(entries=n, household_size=factor, source_sha256=source["artifact"]["sha256"]),
            "Under the individual-entry interpretation each recorded unit represents one person. Under Russell's household assumption multiply the recorded units by 3.5.",
            attributes=dict(
                frame="people if entries enumerate individuals",
                statement=f"{n:,} slave units in the authors' tabulation of the 1086 survey.",
                linked=[],
                alternative=f"If entries represent household heads, {n:,} × {factor} gives about {n * factor:,.0f} household residents. The status of household members is unknown.",
                household_residents=round(n * factor),
                method="Alternative interpretations change the group being estimated. The survey omits some people and places.",
            ),
        )
    ]
    return finish(d, out)
