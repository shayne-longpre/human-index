# Population surfaces: source-native mapping contract

## Published scope

The population map has three distinct evidence supports, not one reconciled population series:

| Support | Published source | Dates | What the map may say |
| --- | --- | --- | --- |
| World | U.S. Census Bureau historical compilation | 10,000 BCE–1950 CE, sparse exact dates | Global estimate or disagreement range only; no geographic placement. |
| Modern statistical territories | World Bank WDI; separately UN WPP 2024 Country/Area | Source-specific annual dates | Source-native territorial totals on modern display geometry. |
| Source raster cells | European Commission JRC GHS-POP R2023A | 1975–2020 estimates at five-year intervals; 2025/2030 projections | Modeled residential population distribution, displayed independently of country and historical-polity accounting. |
| Source raster cells | HYDE 3.5 distribution, baseline population | 128 snapshots, 10000 BCE–2025 CE | Modeled population distribution with explicit optional bounded interpolation; independent of political claims and other population series. |

The GHSL source raster is a model-informed disaggregation of census/administrative population informed by built-up settlement layers. It is not a direct observation of individual residences. Its underlying demographic input includes GPWv4.11; GPW is therefore documented as a lineage input, not added as a second population total. The GHSL 2025/2030 products are labeled projections, not silently appended as estimates. The app never interpolates a grid between GHSL dates, never assigns its cells to Cliopatria polities, and never sums it with World Bank or UN population.

Source: [GHS-POP R2023A product and citation](https://human-settlement.emergency.copernicus.eu/ghs_pop2023.php). Data and derived display bins retain CC BY 4.0 attribution.

## Derivation and accounting

`pipelines/atlas_etl/population_surface.py` reads each immutable, checksum-pinned 1 km Mollweide source TIFF. It treats `-200` as NODATA, rejects other negative or nonfinite population values, transforms each valid source-pixel centre to WGS84, and assigns the whole source count to exactly one 1° geographic bin. Valid zero pixels count as covered; bins with no valid source pixels remain NODATA. A source pixel whose centre falls outside the display grid is **not discarded**: its population and pixel count are recorded as an explicit outside-grid residual. The build verifies:

`source raster total = published bin total + outside-grid population + floating-point residual`

The floating-point residual must be below one part in 10 billion of source total (or 0.001 person); otherwise publication fails. The release manifest records the source ZIP SHA-256, raster dimensions/CRS/NODATA, transformation version/parameters, output checksums, source total, published total, and outside-grid residual for each date. The original rasters are ignored by Git; only compact derived JSON/CSV snapshots ship to browsers.

The one-degree bins are *display aggregation*, not exact outlines of population support. Colour is fixed-log modeled people per bin. Column height is fixed-log people divided by the physical area of the full 1° WGS84 geodesic bin, in people/km². This full-bin density includes ocean within partly coastal bins and should not be interpreted as local settlement density. A column is a marker centered in the bin, not its footprint. Valid-zero markers appear only after zooming in, because thousands of subpixel dots merged into misleading horizontal bands at world scale. Their coverage remains counted and available in the table at every zoom. Historical context is outline-only while this grid is active, avoiding translucent polygon fill artifacts. All counts, areas, and densities are downloadable, with a paginated accessible table when WebGL is unavailable.

## Rebuild

Large acquisition is explicit and never part of install, dev startup, or tests:

```sh
pnpm data:acquire:population-grids
pnpm data:derive:population-grids
pnpm data:publish:population-grids
pnpm test
pnpm build
```

The first command writes `data/registry/population-surface-lock.json`; raw ZIP files and derived intermediates stay under ignored `data/raw/` and `data/derived/`. The publisher refuses to overwrite an existing release. It copies the previous immutable release into `atlas-mvp-2026-10-06-r8` and adds only validated surface artifacts, their manifest records, and citations. To reproduce it after r8 already exists, run the publisher module with an empty comparison output path and compare its checksums with r8; it retains the r8 manifest ID. Publishing a distinct new release requires explicitly versioning the publisher's release ID and output path.

## Candidates and gaps

WorldPop Global2 R2025A v1 is a separate, annual 2015–2030 modeled reconstruction, with national totals constrained to UN WPP 2024 January 1 estimates. Its official [release statement](https://data.worldpop.org/repo/prj/Global_2015_2030/R2025A/doc/Global2_Release_Statement_R2025A_v1.pdf) cautions about input-census dates, country differences, small-area comparisons, and cross-version grid alignment. The official 2020 global BigTIFF is acquired and hashed in `data/registry/population-surface-lock.json`; a review-only derived file under ignored `data/derived/population-surfaces-worldpop-review/` conserves 7,849,969,310.541 modeled people over 15,432 covered bins, with 18 valid-zero bins and no outside-grid mass. The official [hub record](https://hub.worldpop.org/doi/10.5258/SOTON/WP00845) declares CC BY 4.0 for datasets; WorldPop's general terms also flag ODbL for derivatives of Microsoft Building Footprints, which this release statement expressly names as an input. WorldPop also uses GHSL built-settlement layers, so the two products are not statistically independent. The exact derivative terms need to be resolved before publication. When published, it must remain a separate selector, never a cross-source splice or statistical confidence interval.

The WorldPop sample is reproduced separately from publication:

```sh
.venv/bin/python -m pipelines.atlas_etl.acquire_population_surfaces --source worldpop --years 2020 --output data/raw --lockfile data/registry/population-surface-lock.json
.venv/bin/python -m pipelines.atlas_etl.population_surface --source worldpop --year 2020 --raw-root data/raw --output data/derived/population-surfaces-worldpop-review
```

The r8 publisher rejects WorldPop even if review files are accidentally placed in its input directory; resolving terms and completing source-specific QA must precede a new release.

Clio Infra's official [Total Population](https://clio-infra.eu/Indicators/TotalPopulation.html) workbook supplies 3,221 sparse country/year observations for 1500–2000 on modern 2012 geography; Seshat Equinox v1 contains 395 source-coded Polity Population rows. Both are acquired for review, not mapped: Clio's exact reuse terms, units, underlying row references, and territorial crosswalk remain unresolved; the 275 Seshat population PolIDs have no exact match to the 426 distinct Seshat IDs in published Cliopatria geometry, and many date/value fields require interpretation. Neither can be joined to a historical outline by name or used as a global partition. See [SOURCES.md](SOURCES.md).

No non-HYDE source currently establishes a verified global population grid from the dawn of civilization to 1974. The historical world total and ancient city points cannot legitimately be turned into one. HYDE baseline population is now published in r17 as described below. GPWv4.11 and other population grids may be evaluated as alternate modern reconstructions, but duplicative lineage or inaccessible/unclear terms are not evidence of extra coverage.

## HYDE baseline population — r17

All 128 population snapshots in the provider's `gbc2025_7apr_base/NetCDF/population.nc`
are acquired and pinned, together with country/region control totals, general
masks/country codes, README, current license and current provider metadata.
The dated acquisition lock is `data/registry/hyde-population-lock.json`. Native
files remain ignored by Git. The current License.txt and September 28 provider
metadata both say CC BY 4.0; the owner also explicitly cleared project use.
Older notices remain preserved, not overwritten.

The adapter reads native 4320 × 2160 population **counts**, not density. Each
one-degree bin sums its aligned 12 × 12 five-arcminute pixels. The native
validity mask is identical across all dates: 2,215,829 valid native cells per
snapshot become 17,813 covered bins, including valid zeros. Other bins stay
NODATA. Each bin's input cells are reproducible from source band, row/column
formula, source checksum and transform version. No political allocation occurs.
The valid native mask also matches `landlake.asc == 1` exactly; its 17,221 lake
cells and 7,098,150 remaining NODATA cells are excluded rather than converted
to population zeros.
WGS84 geodesic full-bin area supplies the display density; HYDE's NetCDF has
longitude/latitude coordinates but no explicit datum, so WGS84 is documented as
the display-area convention rather than asserted as native metadata.

The total of all native counts and the total of display bins differ by at most
0.0000076294 people. Country and regional text totals agree; the largest
float32 raster difference from those totals is 2.06943 people globally. The
README's older claim that summaries are in thousands is contradicted by the
acquired `popc_*` tables, whose totals match the raster's `capita` units. Both
the evidence and this decision are preserved in `hyde-source-metadata.json`.

Source labels run from −10000 to 2025. Negative BCE labels convert to
astronomical years by adding one. The explicit source `0AD` snapshot is an
approximate era-boundary anchor, displayed as approximately 1 CE; it is not an
asserted historical year-zero observation. Embedded `HYDE3.4` and older license
strings are retained alongside the provider's HYDE 3.5 distribution identity.
No silent version substitution takes place.

For a requested year between adjacent baseline snapshots, the optional Atlas
estimate is `left_count * (1-w) + right_count * w` in each covered bin, where
`w = (requested_year-left_year)/(right_year-left_year)`. The endpoint gap may
not exceed 1,000 years, the largest source cadence. This is a simple transition
between two coarse reconstructions, not evidence of what happened each year.
It cannot recover epidemics, wars, migrations, or temporary settlement changes.
The same blend of endpoint totals must equal the interpolated grid total within
0.002 people. Different masks, source files/releases, and projection states
cannot be blended. No extrapolation, political allocation, invented intervals,
or blending with GHSL/World Bank takes place. Lower/upper HYDE scenarios are
separate future acquisitions, not confidence bounds around this baseline.

The map, cell table, global total, inspector text and JSON export label Atlas
interpolation. The export contains all bin values, endpoint artifact paths and
SHA-256 hashes, source checksum, method version, weight and assumptions; it also
has a checksum of the derived dataset. Turning estimates off restores source
snapshots only. URLs pin that setting. The browser verifies loaded artifact
hashes and retains only eight grid snapshots in memory.

```sh
# First download the seven files named in the adapter through ordinary provider access.
.venv/bin/python -m pipelines.atlas_etl.hyde_population --record-acquisition
.venv/bin/python -m pipelines.atlas_etl.hyde_population
.venv/bin/python -m pipelines.atlas_etl.publish_core_signals --output /tmp/atlas-core-reproduction
```

Publication refuses to overwrite an existing release. The first two commands
are explicit offline acquisition-recording/derivation steps and never run on
installation, startup, or unit tests.
