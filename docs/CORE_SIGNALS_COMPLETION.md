# Core signals completion — 27 November 2026

The bounded release objective is eight signals in the Atlas, with a map where
geographic support is defensible, an accessible table, a reproducible download,
and source/derivation provenance: population by area, GDP per person, poverty,
inequality, electricity access, life expectancy, statutory voting eligibility,
and government religion policy. Historical borders remain independent context.
This is an implementation objective, not a claim that every society has measured
values for every year. Genuine evidence gaps remain visible.

## Work plan

1. Acquire and validate all baseline HYDE population snapshots, the current
   provider notices, grid metadata, and control totals. Preserve original files.
2. Sum aligned 5-arcminute population cells into one-degree display bins. Audit
   count conservation, masks, year conventions, and source totals for every date.
3. Publish core signals on explicit statistical supports. Retain conflicting
   survey records and historical coding units; never resolve geography by name.
4. Add user-controlled, clearly identified bounded interpolation, with unchanged source
   observations and endpoint lineage. Do not interpolate categories or legal
   regime transitions, extrapolate beyond endpoints, or splice source releases.
5. Update the Sources roadmap from actual published artifacts. Test numerical
   invariants, provenance/export behavior, browser interactions, accessibility,
   and the production build. Record exact outcomes before committing/pushing.

## HYDE authorization and source notices

The project owner explicitly authorized full HYDE integration on 27 November
2026. Independently, the provider directory's current `License.txt` specifies
CC BY 4.0, and `yoda-metadata[1790593895].json` specifies that same license and
open access. Both were acquired through the provider's ordinary browser access.
The old CC BY-NC notice is retained in its original raw location; it is not
overwritten. The new dated acquisition and lock record preserve both the
current notice and its checksum. The HYDE variants are model scenarios, not
statistical confidence intervals.

## Estimation rules

An interpolated value is a separate derived observation, never a replacement
source record. It must carry both endpoint IDs, dates and values, the pinned
source-artifact hashes, the method version, weights and gap limit. No endpoint
means no estimate. Different sources, units, support identities, survey welfare
concepts, comparability groups or projections cannot silently become one series.
No derived interval is described as a confidence interval.

Population-grid interpolation uses a weighted arithmetic blend of counts on
compatible cells; its total must equal the same weighted blend of endpoint
totals. Missing cells stay missing. Political boundaries are never used as
population weights. Economic and health interpolation uses short, explicitly
bounded gaps; categorical institutional evidence remains on source dates.

## Completed release

`atlas-mvp-2026-11-27-r17` completes all eight signals in the defined slice.
The Atlas selector, map on reviewed supports, inspector, accessible tables,
source-only downloads, and exact-view exports expose their evidence and dates.
The primary navigation has only Atlas and Sources; source-native specialist
views remain available through evidence links and existing URLs.

| Signal | Source values | Source date range | New Atlas estimates |
| --- | ---: | --- | --- |
| Population by area | 14,292 scalar values plus 2,280,064 HYDE bin values | 10000 BCE–2025 CE | 11,897 intervening HYDE grid years available on demand |
| GDP per person, constant 2015 US dollars | 11,533 | 1960–2025 | 0 eligible internal gaps |
| Poverty at $3/day, 2021 PPP | 2,434 | 1963–2025 | None without survey-comparability evidence |
| Welfare inequality, Gini | 2,434 | 1963–2025 | None without survey-comparability evidence |
| Electricity access | 6,747 | 1990–2024 | Uganda 1992 and 1993 |
| Life expectancy at birth | 14,071 | 1960–2024 | 0 eligible internal gaps |
| Statutory voting eligibility | 27,923 | 1789–2025 | No categorical/legal interpolation |
| Government repression of religious organizations | 27,595 | 1789–2025 | No categorical interpolation |

These ranges describe the union of available source dates, not continuous
coverage for each place. The 107,029 scalar values remain source observations.
HYDE contributes 128 baseline snapshots, each with 17,813 one-degree bins.
Each bin sums its aligned 12×12 native five-arcminute cells; this avoids
inventing local precision or allocating people to overlapping political claims.
The maximum native-to-bin population residual is 0.00000762939453125 people;
the maximum float32 difference from source control totals is 2.06943 people
worldwide. Every date shares the same valid land mask.

Interpolation is visible, enabled by default and reversible using the
"Include bounded Atlas estimates" checkbox. HYDE uses a straight blend of
same-mask population counts between adjacent source dates, at most 1,000 years
apart. Electricity and life expectancy allow linear estimates between endpoints
at most three years apart; positive GDP values use log-linear change with that
same limit. The pinned scalar evidence yields only the two electricity values
above. Known territorial breaks block interpolation. No rule fills an open-ended
gap, crosses sources/releases, supplies uncertainty bounds, or interpolates a
survey or institutional category. The HYDE source's ambiguous `0AD` anchor is
explicitly presented as approximately 1 CE. See `POPULATION_SURFACES.md` and
`DATA_MODEL.md` for metadata, lineage and export contracts.

V-Dem retains all 202 source coding units and all 28,092 rows for each variable,
including unknowns. Its source IDs remain separate from display codes. Reviewed
modern-outline placement is limited to 2012–2025; earlier observations and
known territorial mismatches remain available in tables and downloads. This
does not imply that a modern outline describes an earlier historical state.

## Verification actually completed

- `.venv/bin/python -m unittest discover -s pipelines/tests`: **34 passed**.
- `pnpm test`: **59 passed** across 12 files.
- `pnpm test:browser`: **20 passed**, including browser exports, interpolation
  toggling, source preservation, historical placement restrictions, desktop and
  mobile visual checks, and no serious/critical axe violations on tested pages.
- `pnpm typecheck` and `pnpm build`: **passed**. The build retains a renderer
  chunk-size warning (1,981.27 kB minified / 544.77 kB gzip); this is a later
  delivery-size optimization, not a failed check.
- Code/document whitespace checks passed. Published evidence preserves source
  CRLF and whitespace byte-for-byte through `.gitattributes`; normalizing it
  would invalidate source hashes. The large native NetCDF is ignored by Git;
  the largest published artifact is 11,239,008 bytes.
- A separate HYDE derivation and core publication reproduced **all 594
  published artifacts and the manifest byte-for-byte**. The manifest SHA-256 is
  `001704c437d7314f5a0412d7aad51ec45861388967f651a53ff9087c48ae749a`.
- Inspected actual `hyde-interpolated-map.png`, `religion-policy-map.png` and
  desktop/mobile evidence-panel screenshots. Updated three deliberate visual
  baselines for the selector, interpolation control, and evidence language.

Reproduction commands used separate ignored output directories:

```sh
.venv/bin/python -m pipelines.atlas_etl.hyde_population --output data/derived/hyde-final-audit
.venv/bin/python -m pipelines.atlas_etl.publish_core_signals --hyde data/derived/hyde-final-audit --output data/derived/core-release-final-audit
```

## Exact remaining scope

There are **zero pending implementation tasks or known failing checks in the
eight-signal slice** at this verification point. Interface iteration can begin.
This is not a claim of universal historical coverage or a bug-free application.

The broader Sources roadmap still has **16 of 37 first-version concepts with
incomplete source sets** (21 ready), including **five without a selected source**:
child mortality, maternal mortality, safe drinking water, sanitation, and legal
status/civic protections. Ten additional concepts are explicitly proposed later.

Across all 32 registered sources, **27 are acquired**, and **20 have a reviewed
product in release**. The **12 wholly unpublished sources** comprise:

- **Seven acquired:** WorldPop, Seshat, Comparative Constitutions Project,
  World Religion Project, Clio Infra, OWID life expectancy, and CShapes. Their
  exact remaining artifact terms, source semantics or geographic review are
  recorded individually in Sources; acquired does not mean publication-ready.
- **Five not acquired:** WID, Pew religious composition, ARDA state religion,
  Religion and State Project, and World Historical Gazetteer. These require
  exact source selection, provider access or agreement, and artifact review.

HYDE lower/upper population scenarios and land-use variables are outside this
baseline-population slice. In particular, acquiring HYDE population does not
mark its land-use row as acquired or released. Ancient local economic and
institutional evidence gaps, pre-2012 institutional map crosswalks, and
unresolved political overlaps remain visible. They do not prevent using the
finished signals on their supported dates and geographies.
