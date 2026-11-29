# Human Progress pilot, release r21

Atlas asks what conditions surrounded a population at a given time. The first numerical pilot covers 2012–2023. Select **Human Progress Index · pilot** in Atlas, choose a year, then choose a region or a territory. Expand any domain to inspect its measures. **Export index breakdown** saves the displayed weights, inputs, dates, coverage and trend. The map uses the baseline weights. The Sources ledger explains each contributing measure.

R22 adds population matches and inspectable historical case studies to this pilot. [Population coverage, assumptions and validation](HISTORICAL_POPULATION_COVERAGE.md)

## What earns a point

A point needs all nine inputs on compatible territorial supports in the same year. Each of four domains receives 25% of the baseline weight. Components within a domain share that weight equally. The survival-priority scenario gives survival and nutrition 40% and each other domain 20%. The anchors and weights are research choices open to revision. They describe a few dimensions of human conditions at territorial scale.

| Domain | Source measure and statistical population | Anchors for 0 → 100 points |
| --- | --- | --- |
| Survival and nutrition | WDI life expectancy at birth, a period life table | 20 → 85 years |
| | Joint Malnutrition Estimates, share of under-fives with stunted growth | 60 → 0 percent |
| Material security | WDI GDP per resident, constant 2021 international dollars | 100 → 75,000, logarithmic |
| | WDI basic drinking-water services, share of residents | 0 → 100 percent |
| | WDI electricity access, share of residents | 0 → 100 percent |
| Rights and agency | V-Dem state torture, political-unit expert coding, v2cltort_ord | 0 → 4 |
| | V-Dem government media censorship effort, v2mecenefm_ord | 0 → 4 |
| | V-Dem freedom of religion, v2clrelig_ord | 0 → 4 |
| Physical security | UCDP recorded organized-violence deaths divided by matching annual WDI residents | 100 → 0 per 100,000, log(1 + rate) |

All components are linear between their transformed anchors and clipped to 0–100. The V-Dem mapping assumes equal distances between consecutive ordinal categories. The logarithmic GDP choice gives a larger increment to an additional dollar at low incomes. In a controlled comparison across all 1,603 complete territory-years, changing GDP alone to a linear scale reduced the median score by 4.27 points. The largest absolute change was 4.70. Poverty and Gini remain separate survey measures in Atlas. Introducing both into the earlier exact-year survey basket reduced its 2023 coverage to 44 territories.

## Geography, time and missing inputs

The denominator for geographic coverage is annual WDI population on 217 nonaggregate statistical supports. V-Dem requires an eligible exact territory ID. UCDP requires a unique dated Gleditsch–Ward to ISO correspondence. The pinned crosswalk supplies 2012–2020. The recorded decisions supply specific 2021–2023 continuations by code and UCDP identity. Ambiguous and overlapping supports are listed individually in the decision file. A published zero-fatality UCDP row yields a zero recorded rate. A missing or geographically unmatched row leaves the rate unknown. [Territory decisions](../data/decisions/progress-territories-v1.json)

In 2012, 134 territories have a point. In 2023, 131 do. For a trend, Atlas uses the same 130 territories complete in all 12 years and weights each territory by its resident population in that year. Their share of the population reference rises from 68.98% to 70.91%. A region uses its members of that fixed cohort and its own reference population. Births, under-fives and politically affected groups retain their original statistical meanings. A regional result describes the average territorial context surrounding covered residents. An individual outcome distribution or a pooled regional life table would require different data.

For each missing component, the possible domain and overall scores retain its full weight and allow its normalized value to vary over 0–100. The display withholds a point whenever any component is missing. Separately, the release varies the JME bounds and the three UCDP estimates to measure sensitivity to those inputs. Neither range has a confidence level. Other source and model uncertainties remain unquantified.

The modern pilot uses exact-year data even where short interpolation looks accurate. Leave-one-year-out checks on three consecutive source years gave median absolute errors of 0.10 years for life expectancy, 144 international dollars for GDP, and 0.05 percentage points for both stunting and electricity. The pilot artifact records the sample count and native-unit error for each tested series. Source-modeled annual observations can be smooth by construction, so these tests give limited evidence about missing crises.

## What can be inferred in history

| Question | Released evidence and decision |
| --- | --- |
| Which justice institutions did a polity have? | 295 paired Seshat observations cover 294 polities. A court and a formal legal code must each have one compatible coding on the same polity and exact dating scope. Four categories distinguish presence or absence of each feature. The inputs retain direct versus source-inferred coding. Of the 295 profiles, 94 start before 1 CE. An undated trait attached to a polity period remains period context. |
| What legal treatment was prescribed? | Three clause-level interpretations of Hammurabi’s stele, circa 1750 BCE, concern debt service, children of specified unions and injury remedies by legal status. Each record states its group, clause numbers, date source and rationale. Enforcement and prevalence remain unknown. |
| How were people governed and treated? | 4,021 known Ethnographic Atlas observations describe slavery and its heritability, class differentiation, local leadership succession, and the transmission of men's land. These come from 1,221 named society supports. Twelve records have focal dates before 1 CE and 3,914 date to 1800 CE or later. Each applies to its original subcase and focal year. |
| How did a community obtain food? | 936 dated subcases can be classified from five published gathering, hunting, fishing, husbandry and agriculture bands. A majority requires a lower bound above 50%. A mixed classification requires every upper bound below 50%. In 346 further cases the threshold remains ambiguous and one lacks a full set of inputs. Each row retains the five original source codes and references where available. Seshat communal-storage records add period context. Food quantity, adequacy and distribution require separate evidence. |
| Which health outcomes were observed? | 53 known sample percentages describe examined people with caries and 82 describe examined teeth. The earliest published tooth cohort in this release is dated 9300–9030 BCE in the review. Six questionable or undatable rows are held with reasons. Twelve adult/subadult observations from three Central German sites preserve numerator, denominator and site reference coordinates. The bands are zero, above zero to under 10%, 10 to under 25%, 25 to under 50%, and 50% or more. |
| When can a missing life-expectancy band be filled? | 54 gaps across 20 Clio territorial supports yield 176 categorized years during 1901–1949. Two observed endpoints must be in the same band, on the same support and in the same century, with at most four missing years between them. Both conflict series must explicitly record no occurrence throughout. At least 30 analogous held-out blocks in that century and gap width must achieve at least 90% whole-block agreement. The release stores the actual agreement and source rows. Overlapping holdouts, selection of better-documented places and unrecorded mortality shocks limit generalization. |
| Who had drinking water? | Equinox adds 202 known historical drinking-water infrastructure records out of 273 source rows. Polity infrastructure establishes an institutional feature. The share of households receiving safe water requires additional evidence. |

Historical categories describe specific features. A category about formal courts, for example, can coexist with very different levels of access for enslaved people, household dependants or free residents. The historical explorer contains **7,023** known or explicitly inferred records across these products and selected earlier releases. They include linked inputs and summaries of the same evidence. Adding their counts would overstate independent evidence.

Primary datasets and documents used for these decisions include the [Ethnographic Atlas archive](https://doi.org/10.5281/zenodo.17984267), [Seshat public datasets](https://seshatdatabank.info/datasets), [Hammurabi translation](https://avalon.law.yale.edu/ancient/hamcode.asp), [Louvre dating](https://www.louvre.fr/en/the-code-of-hammurabi), [Bertilsson et al., Table 2](https://doi.org/10.1159/000522326), [Nicklisch et al., Table 2](https://doi.org/10.3390/nu14091831) and the [site coordinates, Table 1](https://doi.org/10.1111/eva.12655).

## Population through deep time

The historical view sums whole released 1° HYDE bins into fixed 30° latitude/longitude rectangles on all 128 published snapshots. Each input bin belongs to exactly one rectangle. The build checks that the resulting sum matches the input sum to within 0.0001 person. These coarse regions provide a reproducible population denominator independent of changing political boundaries. Where a dated sample has a location, it can be inspected in the corresponding rectangle. Records lacking reliable coordinates remain visible in the all-regions view. The number of residents sharing the sampled condition remains unknown.

The largest remaining gap for a 12,000-year series is a population sampling frame for historical *outcomes*. Assigning residents to health or rights states requires group-specific area and date coverage, a model linking the measured feature to that outcome, and independent tests in additional regions and periods. The current pilot and historical evidence can be used and questioned separately while that work proceeds.

## Reading a pilot view

A shared modern view preserves the region, territory selection and domain weights. The map, evidence table and breakdown select the same published weight scenario. Each marker shows the score for its territory and year on a fixed 0–100 scale. Selecting a region limits visible markers to its territories. The regional score is the population-weighted mean for the fixed cohort. The JSON breakdown and the exact-view bundle record the same summary. Reference residents and residents with a calculable score are separate counts. For an incomplete territory the latter is zero, even when its population is known.

In historical views a source can supply a range or a single bound without a point estimate. A separate map symbol identifies these records, and the evidence table shows the published bounds. The estimates switch also governs Atlas temporal lifespan inferences. The historical case filters stay selected when a year has no matches.

## Reproduction

The default app serves released static evidence. R21 keeps earlier source products byte-for-byte. New records include source row or clause IDs, an evidence kind and date semantics. Derived categories include a named rule and input references. The release manifest pins the source files, transformation parameters and output hashes. The lock records the upstream URL, required path, bytes and SHA-256 for the additional inputs. Full ETL uses those inputs plus the r20 release and the pinned Equinox, Polaris placement and geographic metadata used by the existing adapter. A changed source response requires a reviewed new pin. [Input lock](../data/registry/progress-source-lock.json)

From the repository root with the acquired sources available, use a new output directory for an independent build.

```sh
PYTHONPATH=pipelines .venv/bin/python -m atlas_etl.progress.release --output /tmp/atlas-r21-check
PYTHONPATH=. .venv/bin/python -m unittest discover -s pipelines/tests
pnpm test
pnpm build
pnpm test:browser
```
