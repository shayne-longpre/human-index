# First evidence-backed Human Progress index: r20 readiness

R21 implements the six gates below at pilot scope. The released recipe, measured coverage, historical classifications and remaining research needs are documented in the [r21 pilot report](HUMAN_PROGRESS_PILOT.md).

The Atlas now has substantially more usable measurements. It does **not** yet
have a validated composite index, or enough evidence to score every population
from 10000 BCE to the present. Publication of a source product and complete
historical coverage are different achievements.

## What the first version should mean

Use a transparent, decomposable description of **human conditions**, with a
named recipe and normative choices. Do not rank cultures, religious identities,
or forms of government as inherently superior. The initial implementation can
show domain measures and coverage before enabling any overall summary.

Suggested hierarchy for a first research prototype:

| Domain | Components | Evidence already available | Remaining definition work |
| --- | --- | --- | --- |
| Survival and nutrition | Lifespan, child/maternal survival, growth restriction, food adequacy | WDI/OWID/Clio life; WDI mortality; JME stunting/wasting; FAO hunger/food insecurity; archaeological samples | Avoid counting closely correlated outcomes multiple times; distinguish births, children, residents and sampled skeletons |
| Material security | Consumption/resources, poverty depth/incidence, distribution, water/sanitation/electricity | WDI, PIP, Maddison/Clio, PWT, six service measures | Select a single comparable PPP/vintage per measure; Gini alone cannot describe distribution; access is not quality |
| Rights and agency | Freedom from coercion, equal standing, justice, expression, conscience, movement, participation | V-Dem direct features; Seshat source facts and four participation vocabularies | Separate law/practice and eligibility/real power; equal spacing of ordinal codes is an assumption; ancient rights need group-specific evidence |
| Physical security | Organized violence and civilian exposure | UCDP events/country-years; Clio historical occurrence | Match events to territorial/exposure denominators; occurrence is not severity and unreported violence is not zero |

Population, settlement, territorial boundaries and religious affiliation provide
context and denominators. They are not higher-is-better components. Education
and knowledge would be a valuable later domain, but need a selected source and
integration; a four-domain prototype should not claim to measure every aspect
of progress.

Keep each measure under one primary parent. Compare correlated alternatives
within a component rather than multiplying their weight by adding more series.
A draft sensitivity baseline is equal domain weights and equal component
weights within each domain, **not** equal weights across every raw variable.
Those are reviewable research choices, not findings in the data. R20 implements
neither those weights nor any index values.

## What the availability audit establishes

`index-readiness.json` is reproducible from checksum-pinned release artifacts.
It checks exact shared years, without interpolation or survey carry-forward.
The universe is pinned World Bank nonaggregate territories with population.
V-Dem matches use exact source text IDs and exclude the already reviewed
Palestine/Gaza, Somalia/Somaliland and Cyprus support conflicts.

| Exact-year basket | 2023 source territories | Residents in those territories, as share of the population reference |
| --- | ---: | ---: |
| Life, child mortality, basic water/sanitation, electricity | 176 | 98.1524% |
| 13-measure material/health/rights availability screen | 138 | 90.8730% |
| Life, PPP GDP, poverty, Gini, stunting, torture | 44 | 39.2784% |

The 13 measures are life expectancy, GDP per person at 2021 PPP, basic water,
basic sanitation, electricity, child stunting, torture, media censorship,
religious freedom, and male/female forced-labor and domestic-movement measures.
They are an availability screen, not the selected or weighted index recipe.
Its 2024 coverage is 136 territories / 90.7180%; the same-year survey basket
falls to 26 / 19.5464%. A first pilot should therefore examine **2012–2023**.

These percentages describe residents in territories with records. They do
**not** establish equivalent statistical supports, coverage of live births,
under-fives or rights-holders, or that a population-weighted composite is valid.
The full audit includes every year, contributing territory IDs and input hashes.

## Six concrete delivery gates

1. **Freeze a versioned recipe.** Name the exact input products, domains,
   definitions, direction, normalization anchors and weights. Prefer fixed
   interpretable anchors over min/max that changes with the release. Compare
   logarithmic GDP with alternatives; document any ordinal-to-numeric mapping.
   An index is not defined merely by choosing a list of indicators.
2. **Approve a support and denominator matrix.** For each measure/date, record
   which statistical unit and subgroup it describes, eligible joins, excluded
   overlaps, regional membership and weighting denominator. Reference capital
   and NGA markers are not territories. Regional mortality needs births or
   appropriate life-table inputs, not an unqualified resident-weighted average.
   A population-weighted mean of national life expectancy is not global life
   expectancy. A mean of country Ginis is not a regional Gini.
3. **Implement a small pure calculation module.** Input records → normalized
   components → domain outputs → optional summary. Every output should retain
   input IDs, recipe version, parameters and checksum. Carry unknown weight
   explicitly. Do not silently redistribute missing weight. Require a stated
   coverage threshold in *each* domain and report failures. Missing-component
   sensitivity bounds obtained by letting unknown normalized values vary from
   0 to 1 are identification bounds, **not statistical confidence intervals**.
4. **Validate time comparability and inference.** Freeze a comparable population
   cohort for trends or show composition changes separately. Short-gap
   interpolation needs two compatible endpoints, a metric-specific maximum gap,
   source version, weights and no known structural break. Never fill an absent
   survey year with the last result without labeling it. Report source-model
   estimates separately from Atlas interpolations; test on withheld observations.
5. **Add drill-down and sensitivity to Atlas.** Region/population/date selection
   should expose domain contributions, denominators, coverage, source versus
   inferred values, uncertainty and alternative weights. Export that exact view.
   Show unsupported dates as gaps, not low progress. Start with the modern pilot
   and a few reviewed historical case studies.
6. **Build the historical evidence and allocation bridge.** Fix stable analysis
   regions; aggregate HYDE people conservatively, preserving unassigned/ambiguous
   mass. Link historical observations only where their sampled geography and
   population are supported. Add dated, cited annotations for coercion, legal
   status, justice, participation, nutrition and survival. Validate any
   proxy-to-measure model before using it across eras; compare alternative models
   and counterevidence. Century/millennium summaries are often defensible where
   annual values are not.

The first five gates deliver a useful modern prototype; gate six is the major
remaining research effort for a 12000-year atlas. HYDE supplies population
weights and settlement models, not ancient life expectancy, nutrition or rights.
Clio's modern-2012 territorial series cannot be painted onto earlier empires.
Skeletal stature/isotopes do not directly yield malnutrition percentages;
executive constraints, courts and food stores do not directly yield individual
rights or access. Broad ranges help only when a cited model supports them.

No finite amount of interpolation can turn the current sparse ancient evidence
into a defensible complete global annual panel. Preserve a useful distinction:
**modern measured/model-estimated panel; documented historical samples and
periods; explicitly uncertain inferences where validated; unknown elsewhere.**

## Acquisition still blocked or unresolved

- COW World Religion: written redistribution permission, under its explicit
  [data-use terms](https://correlatesofwar.org/data-sets/).
- CCP coded exports: a dataset-specific redistribution license or permission;
  the official page's constitutional-text discussion does not resolve this.
- WorldPop: resolve this product's CC BY / Microsoft-derived ODbL applicability.
- Pew, ARDA and Religion and State: account/agreement access and actual dataset
  publication terms remain unresolved; no downloaded values are claimed.
- WID: choose exact concepts/percentiles/population units, pin a release and
  verify dataset-level terms rather than borrowing a report's license.
- CShapes: the official shapefile and GeoJSON both omit the codebook's
  dependency/status/undefined-border fields; source repair or an explicit
  limited rendering contract is needed, alongside geometry validation.
- HYDE land use: completed cropland/grazing downloads are still needed. The
  ordinary-browser cropland attempt timed out after 120 seconds; urban
  population completed. No access protection was bypassed.
- WHG: select individual source datasets, obtain their public records and
  audit their licenses. A gazetteer is not itself a complete border archive.

These do not all block the modern pilot. Religious affiliation is context;
existing HYDE total population and current political geometry can support a
carefully scoped first geography pass while alternate sources remain pending.
