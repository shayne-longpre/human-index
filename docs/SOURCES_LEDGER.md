# One Sources ledger

R24 uses one expandable table. Its first branch follows **Human Progress → pillar → component → individual signal**. It reads the ordered children from the published `pillar_index`, the same recipe used for the Atlas drilldown. Every parent explains the concept being measured, the child weights and the attainable scale. Each scored signal exposes its exact input files, units, source categories or continuous bands, and normalization anchors. The open-ended raw bands include values clipped at the score anchors.

Expanding a signal reveals its wider source products, acquisition and release state, historical categories and dated coverage. The supporting evidence and research roadmap branch contains the other 66 research measures, grouped by domain and area. Each of the 75 measures appears once. Search and the BCE and remaining-work filters select branches without changing the published weights.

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
