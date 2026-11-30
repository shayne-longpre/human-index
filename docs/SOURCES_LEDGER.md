# One Sources ledger

Sources now renders one table, not separate completion, taxonomy and source
catalog tables. Its tree is:

**Data vertical → research area → measure → source product.**

R23 groups the three scored pillars and a fourth branch for map and population context. Pillar links open their maps. The nine scored components show their effective weights. The BCE filter opens measures with counted historical condition evidence.
The second groups related research questions. Measures show progress and
actual source coverage. Expanding a measure reveals its units or categorical
vocabulary, Atlas display boundaries, synthesis policy, gaps, source-specific
roles, original data links, acquisition and release status. Search opens the
matching path. All expanded source rows remain in the same table.

The current research and score trees ship together in r23’s `pillars/hierarchy.json`. The builder retains every r22 research measure under a single primary parent. `data/registry/research-hierarchy-v3.json` supplies the earlier reviewable plan.
`conditions/closure_hierarchy.py` extends v2 with reviewed r20 products and
specific unresolved issues. `conditions/hierarchy.py` originally built v2 from the prior hierarchy,
explicit concept aliases, prior roadmap, reviewed product bindings and new
condition catalog. The release contains that exact tree. Earlier release pins
with a v2/v3 tree use their own pinned plan; older releases use the current
fallback tree but calculate availability against their pinned manifest. No
later evidence is silently added to an old release.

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

No domain index is calculated. A later index needs a versioned normalization,
direction, input scope, weights, applicability and missingness thresholds,
plus sensitivity and uncertainty reporting. The hierarchy alone cannot define
weights or license filling unsupported cells.
