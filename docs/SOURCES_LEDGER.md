# One Sources ledger

Sources now renders one table, not separate completion, taxonomy and source
catalog tables. Its tree is:

**Data vertical → research area → measure → source product.**

The top level groups possible future domain indices and descriptive context.
The second groups related research questions. Measures show progress and
actual source coverage. Expanding a measure reveals its units or categorical
vocabulary, Atlas display boundaries, synthesis policy, gaps, source-specific
roles, original data links, acquisition and release status. Search opens the
matching path. All expanded source rows remain in the same table.

`data/registry/research-hierarchy-v2.json` is the reviewable research plan.
`conditions/hierarchy.py` creates it deterministically from the prior hierarchy,
explicit concept aliases, prior roadmap, reviewed product bindings and new
condition catalog. The release contains that exact tree. Earlier release pins
use the current research plan but calculate availability against their pinned
manifest; no later evidence is silently added to an old release.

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
