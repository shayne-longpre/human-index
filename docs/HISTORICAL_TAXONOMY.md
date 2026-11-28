# Historical concepts, precise measurements, and future indices

Release `atlas-mvp-2026-11-28-r18` implements a research hierarchy in
`data/registry/research-hierarchy-v1.json`, copied into the release with a
checksum. Sources renders this file's domains, subdomains, indicators and
evidence links. Its rows distinguish an Atlas measure, a source table, an
unpopulated vocabulary, and an indicator still needing development. Listing
a candidate source does not assert it contains a variable or covers an era.

## Life expectancy across historical ranges

The display intervals are `[0,20)`, `[20,30)`, `[30,40)`, `[40,50)`, `[50,60)`,
`[60,70)`, `[70,80)`, `[80,90)`, `[90,130)` years, plus unknown. These are
display choices, not source-authored historical classifications. The map uses
a fixed 0–100-year color range, saturating above 100; the actual value remains
available. Values outside the bin bounds fail publication rather than vanish.

R18 preserves every source observation and recomputes only the population
groupings, conserving total and unknown population in all 65 years. R17 keeps
its original bins and color scale when selected by URL. This remains World
Bank territorial life expectancy at birth, **1960–2024**. Lower bins add no
ancient evidence. The chart groups people by a territorial mean; it is not an
individual lifespan distribution or a global life-table estimate. A future
historical estimate must distinguish life expectancy at birth from survival
conditional on reaching adulthood; they cannot share a series indiscriminately.

## Hierarchy and domain indices

The structure is **domain → subdomain → indicator → source observation**.
Each indicator has one primary parent to limit double counting; common source
rows retain their original IDs and are not duplicated to create evidence.

- Human rights and governance: physical security/coercion, equal standing,
  justice/remedy, expression/information, conscience/religion, collective
  participation, personal autonomy, and social/material entitlements.
- Economics and material sufficiency: production/consumption, poverty and
  distribution, food access/adequacy.
- Population and settlement: population by area and settlement context.
- Health and survival: survival and nutritional outcomes.
- Conflict and security: organized violence and source fatality evidence.
- Infrastructure and basic services: electricity, water and sanitation.

The owner's November 28 direction authorizes designing future domain indices,
updating the earlier blanket exclusion of composite scores. No index values
are computed in r18. Hierarchical membership alone supplies neither weights
nor comparability. A future calculation must publish named input series and
common supports, normalization/direction, explicit weights, applicability and
coverage thresholds, and sensitivity to uncertainty and weighting choices.
Unknowns cannot become zero or cause silent weight redistribution. Historical
proxy versions and modern measurement versions require distinct definitions
until comparability is demonstrated. Population itself is context: having
more people is not assigned a higher progress score.

Material entitlements describe law or practice for a named group; nutritional
outcomes describe conditions. They have separate leaves. New nutrition leaves
are a roadmap, with source selection pending, not ingested observations.

## Participation over 12,000 years

National suffrage percentage remains a precise modern measure under the
broader participation subdomain. A zero percentage does not imply there was
no community assembly or council. Historical participation uses four separate
facets, scoped to the named institution and affected group:

| Facet | Candidate vocabulary |
| --- | --- |
| Form | explicitly absent; community assembly; status-restricted council; citizen assembly; representative body |
| Power | advisory; required consent/veto; shared binding decisions; final authority in named matters |
| Selection | open attendance; inherited/status membership; appointment; lot/rotation; election; consensus delegation |
| Inclusion | narrow status group; broader constituency with exclusions; broad adult scope within the documented community |

Record the actual eligible/excluded groups and matters under the body's
authority. These categories are not civilization stages or interchangeable
democracy scores. Several bodies or selection methods can coexist: code
separate claims for them, each with its institution in the scope. A categorical
possibility set expresses uncertainty about one claim, **not** simultaneous
presence of all its members. Absence requires explicit positive evidence;
silence remains unknown. No historical participation claims have been published
in these new vocabularies yet.

`HistoricalResearchClaim` extends the existing `EvidenceClaim` with affected
group, aspect (`law`, `practice`, `institutional_form`, `outcome`) and scope.
Its validator enforces a registered leaf and vocabulary. Existing evidence
validation requires exact support/date, source locators and hashes, and full
derivation lineage for Atlas inferences. Validation establishes structural
consistency; it cannot establish historical truth or substitute for review.

## New rights evidence

The already acquired, hash-pinned V-Dem v16 source adds three source-native
country-year tables, preserving original rows, unknowns, country IDs, project
flags and historical names. Each has 28,092 source rows over 202 coding units;
known coverage varies by variable, unit and year. Aggregate endpoints below
do not imply every unit has continuous coverage.

| Source variable | Known values | Known endpoints | Codebook printed page |
| --- | ---: | --- | ---: |
| `v2cltort_ord` — state torture | 27,977 | 1789–2025 | 194 |
| `v2clacjust_ord` — class civil liberties | 27,902 | 1789–2025 | 199 |
| `v2mecenefm_ord` — print/broadcast censorship | 20,803 | 1789–2025 | 226 |

Total: **76,682** additional source-coded values. Source ordinal codes are
unchanged; display labels are concise paraphrases of the pinned
[V-Dem v16 codebook](https://www.v-dem.net/documents/70/codebook_v16.pdf).
Class equality may mean equally low liberties. A blank media observation,
including where that medium did not exist, cannot establish free or unfree
public discussion. Source expert-model categories are not measured percentages
of individuals. The tables have Sources links and full CSV downloads; the
Atlas map still offers the original eight core signals, not three new layers.

## Inference workflow and remaining work

Preserve a source record, identify its precise community/institution and date,
code the narrow group-specific claim, record counter-evidence, and review any
bounded derived claim. Store source-derived and Atlas-derived values separately
with input IDs, method/version, parameters, rationale and output hash. Broad
categories improve what can responsibly be expressed; they do not license
filling every ancient cell. Do not interpolate categorical institutions across
conquests, legal changes or unknown intervals.

Next work is source-variable review and historical claim coding for assembly
authority/inclusion, slavery/forced labor, justice, public discussion and group
legal status. Nutrition and child survival need exact source selection and
acquisition. Ancient life expectancy needs separately supported reconstructions.
All remain explicit gaps. The pre-existing 37-concept acquisition roadmap and
its 21 complete source sets are unchanged by this research framework.

## Reproduction

With the pinned local V-Dem input and r17 present:

```sh
uv run python -m pipelines.atlas_etl.publish_historical_taxonomy --output data/derived/r18-reproduced
uv run python -m unittest discover -s pipelines/tests
pnpm test
pnpm test:browser
pnpm build
```

The publisher refuses to overwrite a release, verifies inherited artifact
hashes, and records the hierarchy/source lock hashes and new output checksums.
R18 adds eight artifacts to the 594 unchanged r17 artifacts. Its new life
summary artifact preserves original observations; the original summary file
remains available. No raw input download runs during build or tests.

## Subsequent r19 implementation

The r18 state above is retained as release history. R19 publishes the three
rights tables as selectable Atlas evidence, adds six sex-specific rights
variables and religious freedom, ancient life reconstructions, nutrition
prevalence/proxies and five Seshat features. It replaces the separate tables
with [one research ledger](SOURCES_LEDGER.md). See
[the historical evidence methodology](HISTORICAL_CONDITIONS.md) for exact
coverage, inferences and the substantial historical gaps that remain.
