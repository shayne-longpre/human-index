# Integration closure — release r20, 2026-11-28

Release: `atlas-mvp-2026-11-28-r20`, parent `atlas-mvp-2026-11-28-r19`.
The publisher verifies every parent artifact and retains its bytes and path.
Changed and new products use `conditions/r20/`; old release pins still work.

## Delivered

The single Sources ledger now has **45/72 measures with all selected products
published, 9 partial and 18 without a published product** (previously 34/9/29).
No measure was deleted to improve the tally. Seven of the remaining 27 measures
are explicitly later scope. Checks describe delivery, not complete coverage.

R20 adds **22 condition products and revises five**, bringing this source-evidence
layer to 45 products: **701,555 known non-grid records**, plus **2,280,064 modeled
urban-population bin/date values**. The Atlas measure selector, reference markers,
table, source inspector, provenance and exact-view export expose these products.
They are independent source supports, not automatically joined to political borders.

| Group | Newly published products | Treatment |
| --- | --- | --- |
| WDI health/services | Child mortality, maternal mortality, basic/safely managed water, basic/safely managed sanitation | Complete API responses plus original indicator metadata; missing values retained; aggregates excluded; live-birth and resident denominators explicit |
| V-Dem | Domestic movement, men and women | Original five ordinal categories, separate source coding units and sexes |
| Clio Infra | Life expectancy, population, GDP/person, internal conflict, international conflict, executive recruitment | Six dataset-specific CC0 metadata records; source vintages and modern-2012 territorial supports preserved |
| Seshat Equinox | Polity population, governmental/external executive constraints, impeachment, equality ideology, divine rulers, religious legitimation | Canonical facts only; exact source polity/NGA keys; source imputed model sheets excluded |
| HYDE | All 128 baseline urban-population grids, 10000 BCE–2025 CE | Aligned one-degree count sums; valid zero retained; NODATA excluded; selected-year loading |

Clio population retains **thousands of inhabitants**, with no silent multiplication.
Clio GDP retains its archival international-dollar numeraire; the pinned OECD
methodology reference documents mixed PPP benchmarks. It is not spliced into
current PPP series. All **135 GDP records without a numeric source code** remain
separate unplaced source-row supports. Recruitment zero and the negative special
codes remain not applicable; conflict zero remains a source-coded non-occurrence.

HYDE urban counts are a subset of total population, never an additive population
layer. Every native urban cell is checked against the corresponding baseline
total (float32 numerical tolerance only), and each source date/mask is matched.
The largest aggregation residual is **0.0000019073486328125 people**. All 17,813
valid one-degree bins are retained per snapshot, including zero. Independent
urban control totals were not downloaded; no agreement with those totals is
claimed. The map uses one-degree cells and a fixed logarithmic color scale
over the whole-product range, not changing annual min/max. Gray means a valid
zero; blank means no source coverage. This display transform changes no count.
Source 0 AD remains an explicitly approximate era-boundary label. The current
provider license and embedded older metadata discrepancy remain inspectable.

## Corrections and the uncertainty retained

- **Four Nok rows:** exact source polity `ni_nok_2` and its
  [publisher page](https://www.seshat-db.com/core/polity/615) establish the
  source's 900 BCE–0 CE period. “0 CE” is retained as written and displayed as
  an approximate era boundary, with possible endpoint 1 BCE–1 CE. These undated
  legal-code/judge/court/food-storage facts remain period summaries. Their lack
  of verified coordinates is not repaired with an invented map location.
- **Ten life-expectancy attributions:** compiler lineage and the pinned
  [OWID transformation](https://raw.githubusercontent.com/owid/etl/master/etl/steps/data/garden/demography/2025-10-22/life_expectancy.py)
  identify HMD. All **21,568 life values remain unchanged**. Ten compiler versus
  lineage-sheet differences of 0.01–0.02 years remain recorded; their cause is
  not established and is not described as rounding or revision without evidence.
- **Five Equinox cells:** two source-declared lists remain uncertain alternative
  numbers, not averages or intervals; two explicitly labeled ranges have ordered
  endpoints with original cells retained; one source `0CE` start is an approximate
  era-boundary choice. No quarantines remain in the seven selected products.

## Exactly what remains in the ledger

| Remaining work | Measures affected | Needed next |
| --- | --- | --- |
| Direct historical rights evidence | Servitude, legal personhood, justice access, expression, four participation facets, autonomy, material entitlements | Dated, cited group/institution-specific annotations. Existing courts/constraints/ideology are different concepts; CCP also has unresolved export terms |
| Subsistence interpretation | Subsistence organization | Explicit activity codes, a supported geographic join and distinction between land use and population livelihoods |
| Dataset terms/access | Religion policy, inequality, wealth, population alternate grid, written constitutional provisions, affiliation, denominations | RAS/ARDA/Pew agreement/access; WID snapshot and dataset terms; WorldPop derivative terms; CCP coded export terms; COW written redistribution permission |
| Geometry/names | Historical borders; dated polity/place names | CShapes missing codebook fields and geometry repair; select and acquire individual WHG datasets |
| Incomplete acquisition | Gridded land use | Completed HYDE cropland/grazing downloads; browser and automated access attempts are logged |
| Source selection | Famines, earnings, real wages, migration, disease burden, displacement/civilian exposure | Select precise measures and authoritative products before creating adapters |

The immutable hierarchy identifies the exact unfinished source product under
each measure. These groups overlap where a measure needs both evidence and terms.
The complete remaining measure count is **27**, not the sum of table cells.
No reviewed, acquired, semantically supported product in this pass is left
waiting only for an adapter. Historical factual gaps are still real gaps.

The official CShapes ZIP was acquired and inspected; it has the same missing
dependency/status/undefined-border fields as the GeoJSON. Noncommercial use
authorization is recorded; another use-permission request is not the blocker.
COW's explicit redistribution restriction is different from an unspecified
license. Actual access and terms findings are recorded in the registry and
source rows, without changing an unknown historical value into zero.

## Reproduction and validation

Small published fixtures are sufficient for the tests; no raw acquisition runs
at install, startup or test time. Full derivation requires the separately acquired
hash-pinned local sources. From repository root:

```sh
PYTHONPATH=pipelines .venv/bin/python -m atlas_etl.acquire_integration_closure
PYTHONPATH=pipelines .venv/bin/python -m atlas_etl.conditions.hyde_urban
PYTHONPATH=pipelines .venv/bin/python -m atlas_etl.publish_integration_closure --derive-only
PYTHONPATH=pipelines .venv/bin/python -m atlas_etl.publish_integration_closure --reuse-derived
.venv/bin/python -m unittest discover -s pipelines/tests
pnpm test
pnpm build
pnpm exec playwright test
```

Acquisition is bounded and explicit; the HYDE command records/derives an already
downloaded NetCDF and does not bypass provider access controls. The publisher
refuses to overwrite an existing release. For independent reproduction call
`derive()` and `publish()` with a new temporary output directory, then compare
hashes; do not edit or delete a published release.

Validation completed: 45 Python tests, 72 TypeScript tests, the production build,
and 29 browser tests passed. An independent raw-source derivation reproduced
all 27 catalogs and 310 artifact hashes exactly. Desktop/mobile Sources and
the urban map were visually inspected. Axe found no serious/critical issues in
the tested Sources view. Vite still reports its existing large-chunk advisory
(the lazy map chunk is about 545 KB gzip).

Screenshots produced: `test-results/integration-closure-r20-sh-2078d-actionable-remaining-issues/r20-sources-overview.png`,
`r20-sources-mobile.png` in the same directory, and
`test-results/integration-closure-urban--b13a5-and-export-that-exact-shard/r20-urban-map.png`.

The next index milestone
and measured availability are in [HUMAN_PROGRESS_INDEX_READINESS.md](HUMAN_PROGRESS_INDEX_READINESS.md).
