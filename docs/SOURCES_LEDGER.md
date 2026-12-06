# One Sources ledger

The current release uses one expandable table. Its first branch follows **Human Progress → pillar → component → individual signal**. It reads the ordered children from the published `pillar_index`, the same recipe used for the Atlas drilldown. Every parent explains the concept being measured, the child weights and the attainable scale. Each scored signal exposes its exact input files, units, source categories or continuous bands, and normalization anchors. The open-ended raw bands include values clipped at the score anchors.

R31 adds national income and expected schooling to the scored branch. The UNDP 2026 component rows name the exact source fields. The research rows retain the AHDI country and regional products, including their distinct time, currency and age definitions. Under **Index validation → Population coverage and benchmark results**, inspect the published benchmarks, the cross-release score revision, matched-territory comparisons and the workbook discrepancy. [Development index integration](THREE_PILLAR_INDEX.md#r31--building-on-the-development-indices)

R30 shows the continuous original-scale rights estimates alongside their category anchors. The validation disclosure compares two UNDP editions and FAO household food insecurity, identifies the last missing signal for each incomplete territory where possible, and links the new archaeological and mortality evidence. [Interpretation and validation rules](THREE_PILLAR_INDEX.md)

R29 gives poverty depth a source row for World Bank reference-year estimates and separates the counts of survey, between-survey and provider-based levels. The stunting row links to the JME survey supplement. The expandable **Index validation** section replays 15 modern and 15 historical cases and links each one to its source and Atlas measure. Expand population coverage to see year-specific territory and resident denominators and the external benchmark comparisons. The discrepancy file is downloadable directly from this section. [Validation method](THREE_PILLAR_INDEX.md#r29-coverage-and-baseline-validation)

R28 adds **Within-settlement housing inequality** under the material pillar’s distribution research area. Of 85 research signals, 17 enter the modern score. The row shows one of two source products in release. The Southwest Asian replication archive is acquired and mapped. The global SiteGiniLevel deposit is pending access, reuse review and overlap reconciliation. Expand the row or use the BCE filter to open the dated site records. [Coverage, area distribution and calculation](THREE_PILLAR_INDEX.md#inequality-in-residential-floor-area)

R27 lists 84 distinct signals. Seventeen contribute to the composite. Under **Human rights & governance → Political participation**, expand **Effective participation** to see voluntary civic participation and policy consultation. Both have released V-Dem products and each covers 1,956 of 2,604 scored-panel territory-years. The supporting research area keeps assembly form, powers, selection and inclusion visible. D-PLACE documents local leader selection in dated samples. The Athenian decree witnesses one decision. Historical membership, representation and binding powers have uneven coverage.

Five additional supporting signals describe settlement and mobility, settlement tiers, administrative levels, market infrastructure and nonwritten recordkeeping. Open each product to see its source definition, dates and evidence states. Recorded and source-inferred absence have separate labels. The BCE filter finds records dated to that period. [Coverage and examples](THREE_PILLAR_INDEX.md)

R25 lists all 77 signals once. Fifteen contribute to the composite and 62 appear under supporting evidence, including adult literacy. Every scored row shows its known and missing territory-year count across the 217-territory, 12-year panel. The two sex-specific series for justice or forced labor share one facet weight. Expand a signal to see its source products, acquisition and release state, historical categories and dated coverage.

In r26 the poverty depth row lists the PIP surveys, the released WDI cross-check and the acquired LIS candidate. Coverage shows survey-based and interpolated scores for 2023 and the full panel. The LIS aggregate review is the remaining source product for this indicator. Across the ledger 49 signals now have every selected product in release. [Poverty method and validation](THREE_PILLAR_INDEX.md)

In r25, 50 signals have all selected products in release, 13 have some and 14 have none. The delivery filter divides the 27 unfinished signals by their next step. Six need a source selected, seven have a selected product awaiting acquisition, and fourteen have all selected products acquired with release work outstanding. The filter can be combined with a vertical, search or BCE evidence and shared in the URL. Expanding or filtering the ledger preserves the published weights.

R24 publishes the node metadata and display bands in `pillars/hierarchy.json` and in the release manifest. The writer reads thresholds from the numerical recipe, the exact input paths from the release panel and the ordinal labels from those input products. Older release links open their own ledger and provide a link to the current hierarchy. [Score scales and historical interpretation](THREE_PILLAR_INDEX.md)

## Progress means a product, not a publisher

Each measure has `products`, keyed by source ID with explicit metric IDs,
dataset IDs or narrowly scoped release-feature IDs. Every required product
must be present in the pinned manifest before “In release” says Yes. An empty
product binding is unfinished. Downloading or publishing some V-Dem variables
does not complete slavery, justice or political participation automatically.
HYDE's acquired population files do not complete its unacquired land-use files.

Acquired refers to the actual product when overridden; otherwise the pinned
release or recorded source acquisition supplies the evidence. “Some” means
only part of the selected source set is released. Source selection remains
explicit when no source is assigned. Counts include later-scope items, which
are labeled; they are not claims about the original smaller MVP denominator.

R19's combined research plan has **72 measures: 34 with all selected products
in release, 9 partly released, and 29 with no released product**. These include
broader research ambitions and earlier deferred candidates. They do not mean
34 measures have universal geographic or historical coverage. Delivery checks
and evidence completeness are intentionally different concepts.

R20 keeps the same 72 measures: **45 complete, 9 partial, 18 without a released
product**. The 27 outstanding measures include seven later-scope items.
Each expanded source row now explains its concrete evidence, acquisition or
terms gap. Shared concepts do not merge incompatible units, dates or geography.
See [INTEGRATION_CLOSURE_REPORT.md](INTEGRATION_CLOSURE_REPORT.md) for the exact
products and [HUMAN_PROGRESS_INDEX_READINESS.md](HUMAN_PROGRESS_INDEX_READINESS.md)
for the separate requirements for a composite index.

## Synthesis remains inspectable

Related products share a concept, e.g. Population by area or Life expectancy,
without concatenating different statistical territories or models. Poverty
incidence, depth and inequality retain distinct meanings. Rights infrastructure
is separate from realized rights. Skeletal growth/diet proxies are separate
from malnutrition prevalence. Religious affiliation and population are context,
not higher-is-better values.

The three scored pillars use the normalization, fixed weights and missing-input
rules in the release recipe. Supporting research groups describe relationships
among measures and carry no aggregate score.
