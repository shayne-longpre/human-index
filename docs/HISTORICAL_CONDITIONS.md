# Historical conditions: evidence, not universal backfill

Release r19 (2026-11-28) adds 23 selectable Atlas evidence measures. It publishes
370,576 known source values/codes or bounded results, including modern records.
This is **not** complete coverage for every population from 10000 BCE onward.
Three ancient life reconstructions, archaeological samples and dated/polity-period
institutional codes extend the available evidence without fabricating global series.

## Sources and scope

| Product | Published selection | Scope and interpretation |
| --- | --- | --- |
| OWID long-run life expectancy | 21,565 compiler records, 1543–2023 | Original compiler values; HMD, UN, Zijdeman and Riley components retained where attribution matches. Historical country labels are not historical boundaries. |
| Eshed et al. (2004) | Southern Levant Natufian and Neolithic reconstructions | 217 and 262 skeletons; reported life expectancy at birth 24.6 and 25.5 years. Source chronology 10500–8300 and 8300–5500 BC. Stationary-population Siler life-table assumptions retained. Period summaries, not annual population estimates. |
| Bocquet-Appel & Bacro (1997) | Loisy-en-Brie chamber reconstruction | Approximately 2000 BC, approximately 170 skeletons, reported 25–28 years. A reconstruction range, not an Atlas confidence interval. Coordinate unresolved; table only. |
| Parkinson (2026) | Adult stature, human carbon and nitrogen isotope records | European archaeological samples spanning approximately 15,000 years. Source specimen IDs, dates, sites, coordinates and references retained. Other archive tables are acquired but not integrated. |
| UNICEF–WHO–World Bank JME, March 2026 | Stunting models and age-adjusted wasting survey records | 4,050 known stunting values (2000–2024), with source bounds and male/female breakdowns; 1,187 known wasting records (1983–2024). Under-five universe; no all-age population weighting. |
| FAO via World Bank WDI | Undernourishment and moderate/severe food insecurity | 3,990 and 1,280 known national records, respectively; source reporting years retained. Aggregates are excluded using pinned nonaggregate ISO metadata. |
| Seshat Polaris 2026 | Legal codes, specialist judges, courts, food storage and human sacrifice | Curated public workbook, source polity IDs and presence/absence/inference codes. No claim that institutional form measures fairness, rights access or hunger. |
| V-Dem v16 | Ten rights measures | Torture, class disparities, media censorship, religious freedom, and sex-specific forced labor, justice access and discussion. Source ordinal estimates, missing rows, historical flags and locators retained; 1789–2025 variable-specific coverage. |

Primary references: [Eshed et al.](https://doi.org/10.1002/ajpa.10332),
[Bocquet-Appel & Bacro](https://pubmed.ncbi.nlm.nih.gov/9140546/),
[Parkinson dataset](https://doi.org/10.5281/zenodo.18999959),
[WHO JME](https://www.who.int/teams/nutrition-and-food-safety/monitoring-nutritional-status-and-food-safety-and-events/joint-child-malnutrition-estimates/latest-estimates),
[FAO undernourishment via WDI](https://data.worldbank.org/indicator/SN.ITK.DEFC.ZS),
[food insecurity via WDI](https://data.worldbank.org/indicator/SN.ITK.MSFI.ZS),
[Seshat public releases](https://seshatdatabank.info/data),
[Seshat coding protocols](https://www.seshat-db.com/core/all_datatypes/),
[V-Dem](https://v-dem.net/data/the-v-dem-dataset/).

The Parkinson **dataset** is CC BY 4.0; the article's different license is not
used to license the dataset. Seshat's public data terms are CC BY-SA 4.0;
the repository's code license is not substituted for its data terms. WHO hosts
the official 2026 JME workbooks; UNICEF direct downloads returned 403. We did
not bypass that endpoint. The HMD data agreement and OWID origin metadata
resolve the previously recorded life-series component licensing question.
Article findings remain attributed, compact factual extractions, not article copies.

## One small data contract

`ConditionDataset` contains sources, supports, observations, a transformation
and coverage. Each source has a pinned input checksum. Each observation has a
stable source-derived ID, original row/sheet locator, untouched source fields,
value or bounds/category, missing-state code, dates and evidence kind.

The published gzip artifacts and CSV downloads have manifest checksums. The
`.gzip` suffix intentionally treats these as binary files: some static servers
automatically decompress `.gz` before browser code can verify its byte checksum.
The browser verifies bytes **before** decompression and validates identities,
dates, values and derivation lineage after parsing. Full raw archives remain
outside Git and the app bundle. Only the selected metric is fetched.

The schema distinguishes:

- `source_year`: the publisher's reporting year, without an Atlas annualization.
- `source_valid_interval`: the source supplies both dates for the coded trait.
- `period_summary`: one finding summarizes a sampled period, or an undated
  Seshat trait is attached to its source polity period for browsing. Its value
  is not asserted independently for every intervening year.
- `approximate_date`: an approximate sample date. Archaeological measures show
  a ±500-year **viewing window**, explicitly not dating uncertainty or imputation.
  Original dates stay visible; the selected cursor year never replaces them.

The single Atlas slider drives these independent temporal rules. The exact-view
JSON includes selected original records, supports, sources, transformation,
viewing window and artifact checksum. Its single effective metric date is null
for these heterogeneous evidence views; each record supplies its own dates.

## What is inferred, and what is not

1. **Source reconstructions** retain the source's demographic assumptions and
   original reported range. No new confidence interval is invented.
2. **Source-inferred Seshat presence/absence** remains labeled `IP`/`IA` and
   `source_inference`. `U`, `SU`, blank/uncoded, disputed and uncertain states
   stay separate. Absence of a court does not mean absence of law or rights.
3. **Atlas reporting bounds:** WDI states that a reported undernourishment value
   of 2.5 may signify a value below 2.5%. For 1,221 such records, Atlas keeps
   the raw reported 2.5 and represents the compatible set [0, 2.5], with no
   point estimate. This is a reporting bound, not a confidence interval. Input
   record IDs, metadata ID, transformation version, parameters and rationale
   are recorded. It is not affected by the “between source dates” interpolation toggle.
4. **Atlas date-context derivation:** undated Seshat rows are joined by exact
   source polity ID to the Polities sheet. Both input locators and period
   parameters are recorded. This supplies context, not an annual persistence claim.
5. No nutrition prevalence is inferred from stature or isotope ratios. Diet
   composition is not food adequacy. No modern rights value is extrapolated
   into antiquity. Existing r17 bounded interpolation policies remain unchanged.

These evidence kinds can support later reviewed historical claims. They do
not supply the normalization, weights, denominators or coverage rules required
for a Human Progress Index.

## Geography and unresolved evidence

Map points use source coordinates or explicitly labeled reference capitals.
They never paint historical territories or assign people to a polity. Source
polity IDs join capital metadata; a name match alone is not used. Multiple
candidate capitals and missing or malformed coordinates remain unplaced.
The Southern Levant marker [35.2, 32.0] is explicitly an approximate Atlas
reference marker, not an excavation coordinate or political boundary.
V-Dem uses reviewed text IDs for reference markers, retains excluded coding
units unplaced, and does not claim historical capital occupancy. Counts are
source records, not independent people or populations.

Remaining review items are explicit:

- Four Seshat records involve unresolved date endpoints (including source year
  zero); original records and reasons are retained in `quarantined_records`.
- Ten Belgium compiler/attribution-sheet life values differ beyond the sheet's
  two-decimal rounding. Original compiler values remain unchanged; the component
  attribution is marked unresolved and both values are retained.
- Some archaeological coordinates are absent or malformed; no guessed sites.
- Ancient rights claims about participation, legal personhood, servitude,
  equality and remedy still need direct, group-specific evidence. Institutional
  infrastructure alone cannot close those gaps.
- Ancient hunger rates and worldwide annual life expectancy remain unsupported.
  Archaeological sample selection, mortality stationarity and chronology limit
  generalization. Unquantified uncertainty is not zero uncertainty.

## Reproduce

No startup, install or test downloads data. Explicit acquisition:

```sh
uv run python -m pipelines.atlas_etl.acquire_historical_conditions <artifact-key> ...
uv run python -m pipelines.atlas_etl.publish_historical_conditions --derive-only
```

The acquisition lock records actual URLs, retrieval dates, hashes, byte counts
and failed attempts. With the pinned inputs and r18 present, `publish(...)`
accepts an alternate output path for a reproducibility check; the publisher
refuses to overwrite an existing release. `--reuse-derived` is a development
shortcut; authoritative reproduction starts from pinned raw inputs.

Checks: `python -m unittest discover -s pipelines/tests`, `pnpm test`,
`pnpm exec playwright test`, `pnpm build`. Browser tests exercise ancient
life evidence and exports, archaeological date windows, explicit absence versus
missing rights, modern nutrition intervals, one Sources table, older release
pins and mobile accessibility.

## Verification recorded for this implementation

- `.venv/bin/python -m unittest discover -s pipelines/tests`: **38 passed**.
- `pnpm test`: **70 passed**, including all new artifact checksums and temporal,
  missingness, reporting-floor and progress-binding assertions.
- `pnpm exec playwright test`: **26 passed**. Targeted historical-condition
  tests were repeated after final Sources and map interaction refinements.
- `pnpm build`: production build passed. Vite still reports its existing large
  map-renderer chunk advisory; no new build error.
- `.venv/bin/python -m pipelines.atlas_etl.publish_historical_conditions --derive-only`:
  23 datasets regenerated from pinned inputs; all **46 JSON/CSV gzip artifacts**
  matched the released SHA-256/byte records exactly.
- Browser screenshots were produced in ignored `test-results/`, including the
  ancient life map/evidence, stature map, Sources overview and expanded rows.
  Desktop renderings were visually inspected; mobile layout and serious/critical
  accessibility violations were checked by Playwright/axe. No such accessibility
  violations were found in the tested Sources view.

Raw upstream files and reproducible intermediates remain ignored. Earlier
release artifacts are unchanged. Failed UNICEF/Clio acquisition attempts,
source disagreements and quarantined dates remain recorded rather than hidden.

## R20 follow-up

The r19 evidence described above remains immutable. R20 resolves four Nok
period dates, attributes ten life-expectancy rows while retaining their numeric
disagreements, and adds source-native Clio, Equinox, mortality/services, movement
and HYDE urban products. See [INTEGRATION_CLOSURE_REPORT.md](INTEGRATION_CLOSURE_REPORT.md)
for decisions, lineage and validation. No universal ancient fill or composite
score is introduced.
