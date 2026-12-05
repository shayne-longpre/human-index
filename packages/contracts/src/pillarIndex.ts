import { comparePillarWeights, omissionTest, pillarWeightTest } from './scoreDiagnostics';
import type { ConditionDataset, ConditionObservation } from './conditions';
import type { AtlasReleaseManifest } from './release';

type Metric = ConditionDataset['metric_id'];
export type PillarTaxonomy =
  | { kind: 'mean'; concept: string }
  | {
      kind: 'signal';
      unit: string;
      zero: number;
      hundred: number;
      transform: 'linear' | 'log' | 'log1p';
      inputs: { label: string; file: string }[];
      categories?: Record<string, string>;
      paired_mean?: boolean;
      estimate_scale?: 'original_scale_posterior';
    };
export interface ScoreBand {
  lower: number;
  label: string;
}

export interface PillarNode {
  metric_id: Metric;
  label: string;
  children: Metric[];
  historical_metrics: Metric[];
  indicator_id?: string;
  taxonomy?: PillarTaxonomy;
  score_coverage?: {
    known: number;
    total: number;
    fixed_cohort: number;
    survey?: number;
    interpolated?: number;
    latest_year?: number;
    provider?: number;
    latest_provider?: number;
    latest_survey?: number;
    latest_interpolated?: number;
  };
}
export interface PillarIndex {
  version: string;
  root: Metric;
  validation_file?: string;
  display_bands?: ScoreBand[];
  nodes: PillarNode[];
  bce: Record<
    string,
    {
      records: number;
      supports: number;
      inferred: number;
      calculated?: number;
      example_year: number;
    }
  >;
}
export function validatePillarIndex(manifest: AtlasReleaseManifest) {
  const tree = manifest.pillar_index;
  if (!tree) return;
  if (tree.validation_file !== undefined && !manifest.artifacts[tree.validation_file])
    throw new Error('Index validation report is missing from the release manifest');
  const metrics = new Set(manifest.condition_evidence?.map((r) => r.metric_id));
  const nodes = new Map(tree.nodes.map((n) => [n.metric_id, n]));
  const indicators = new Set(
    manifest.research_hierarchy?.domains.flatMap((d) =>
      d.subdomains.flatMap((s) => s.indicators.map((i) => i.id)),
    ),
  );
  const seen = new Set<Metric>();
  function visit(id: Metric) {
    const node = nodes.get(id);
    if (!node || seen.has(id) || !metrics.has(id) || node.historical_metrics.some((m) => !metrics.has(m))) {
      throw new Error('Invalid pillar hierarchy or evidence reference');
    }
    if (node.children.length === 0 && (!node.indicator_id || !indicators.has(node.indicator_id)))
      throw new Error('A scored component needs a registered research indicator');
    if (tree?.display_bands) {
      const coverage = node.score_coverage;
      if (
        coverage &&
        (!Object.values(coverage).every((v) => Number.isInteger(v) && v >= 0) ||
          ((coverage.survey !== undefined || coverage.interpolated !== undefined) &&
            (coverage.survey ?? NaN) + (coverage.interpolated ?? NaN) + (coverage.provider ?? 0) !== coverage.known) ||
          coverage.known > coverage.total ||
          coverage.fixed_cohort > coverage.known)
      )
        throw new Error('Invalid scored territory-year coverage');
      const t = node.taxonomy;
      if (!t || (node.children.length > 0 ? t.kind !== 'mean' : t.kind !== 'signal'))
        throw new Error('Missing score taxonomy for ' + id);
      if (t.kind === 'mean' && !t.concept.trim()) throw new Error('Missing parent interpretation');
      if (
        t.kind === 'signal' &&
        (!t.unit ||
          !Number.isFinite(t.zero) ||
          !Number.isFinite(t.hundred) ||
          t.zero === t.hundred ||
          !['linear', 'log', 'log1p'].includes(t.transform) ||
          (t.transform === 'log' && Math.min(t.zero, t.hundred) <= 0) ||
          (t.transform === 'log1p' && Math.min(t.zero, t.hundred) < 0) ||
          (t.categories &&
            (t.transform !== 'linear' ||
              Object.entries(t.categories).length === 0 ||
              Object.entries(t.categories).some(([k, v]) => !Number.isFinite(Number(k)) || !v))) ||
          (t.paired_mean && (!t.categories || t.inputs.length !== (t.estimate_scale ? 3 : 2))) ||
          !t.inputs.length ||
          t.inputs.some((input) => !input.label || !manifest.artifacts[input.file]))
      )
        throw new Error('Invalid signal anchors or input artifacts for ' + id);
    }
    seen.add(id);
    node.children.forEach(visit);
  }
  if (
    tree.display_bands &&
    (tree.display_bands[0]?.lower !== 0 ||
      tree.display_bands.some(
        (b, i, a) =>
          !b.label || !Number.isFinite(b.lower) || b.lower >= 100 || (i > 0 && b.lower <= a[i - 1].lower),
      ))
  )
    throw new Error('Invalid index display bands');
  visit(tree.root);
  if (!tree.version || seen.size !== tree.nodes.length || nodes.get(tree.root)?.children.length !== 3)
    throw new Error('Incomplete three-pillar hierarchy');
}

export function comparisonYear(years: number[], year: number, requested: number | null): number | null {
  const earlier = years.filter((y) => y < year);
  if (!years.includes(year) || !earlier.length) return null;
  return requested !== null && earlier.includes(requested) ? requested : earlier.at(-1)!;
}

function incompatiblePovertySurveys(a: unknown, b: unknown) {
  if (a === undefined && b === undefined) return false;
  return !Array.isArray(a) || !Array.isArray(b) || !a[0] || !a[1] || a[0] !== b[0] || a[1] !== b[1];
}

export function pairedChange(
  end: ConditionObservation,
  start: ConditionObservation | undefined,
  from: number,
  artifact: string,
  sha: string,
): ConditionObservation {
  const before = start?.value ?? null;
  const after = end.value;
  const earlierBasis = start?.attributes.poverty_basis;
  const laterBasis = end.attributes.poverty_basis;
  const provider = end.attributes.poverty_method === 'provider' || start?.attributes.poverty_method === 'provider';
  const surveyBreak = provider ||
    earlierBasis !== undefined &&
    laterBasis !== undefined &&
    incompatiblePovertySurveys(earlierBasis, laterBasis);
  const delta = before !== null && after !== null && !surveyBreak ? after - before : null;
  const [a, b] = (start?.attributes.missing_weight_bounds as number[]) ?? [0, 100];
  const [c, d] = end.attributes.missing_weight_bounds as number[];
  const children = (end.attributes.child_levels ?? {}) as Record<string, number | null>;
  const initial = (start?.attributes.child_levels ?? {}) as Record<string, number | null>;
  const contributions = Object.fromEntries(
    Object.entries(children).map(([id, v]) => {
      const base = initial[id];
      const comparable = !surveyBreak || id !== end.attributes.poverty_child;
      return [
        id,
        v == null || base == null || !comparable ? null : (v - base) / Object.keys(children).length,
      ];
    }),
  );
  const sensitivity = comparePillarWeights(delta, contributions);
  const omitBefore = start?.attributes.omission_levels as Record<string, number> | undefined;
  const omitAfter = end.attributes.omission_levels as Record<string, number> | undefined;
  const altBefore = start?.attributes.alternative_levels as Record<string, number> | undefined;
  const altAfter = end.attributes.alternative_levels as Record<string, number> | undefined;
  const robustness = omissionTest(omitBefore, omitAfter, sensitivity, altBefore && altAfter ? {before:altBefore, after:altAfter} : undefined);
  return {
    ...end,
    id: `change:${from}:${end.id}`,
    status: delta === null ? 'unknown' : 'known',
    value: delta,
    attributes: {
      ...end.attributes,
      ...(end.attributes.change_cohort !== undefined ? { fixed_cohort: end.attributes.change_cohort } : {}),
      from_year: from,
      from_value: before,
      to_value: after,
      ...(start?.attributes.poverty_method
        ? {
            from_poverty_method: start.attributes.poverty_method,
            from_poverty_years: start.attributes.poverty_years,
            from_poverty_wdi_match: start.attributes.poverty_wdi_match,
          }
        : {}),
      ...(earlierBasis !== undefined ? { from_poverty_basis: earlierBasis } : {}),
      ...(surveyBreak
        ? { comparison_issue: provider ? 'World Bank reference-year estimates support levels only.' : 'PIP survey welfare types or comparability spells differ or are unspecified.' }
        : {}),
      ...(start?.attributes.missing_inputs ? { from_missing_inputs: start.attributes.missing_inputs } : {}),
      baseline_residents: start?.attributes.residents ?? null,
      child_contributions: contributions,
      ...(sensitivity ? { weight_sensitivity: sensitivity } : {}),
      ...(robustness ? { robustness, from_omission_levels: omitBefore, ...(altBefore ? {from_alternative_levels:altBefore} : {}) } : {}),
      unbounded_endpoint: b - a >= 100 - 1e-9 || d - c >= 100 - 1e-9,
      missing_weight_bounds: surveyBreak ? [-100, 100] : [c - b, d - a],
    },
    derivation: {
      id: 'same-territory-point-change',
      version: '1.0',
      input_ids: [...(start ? [start.id] : []), end.id],
      parameters: { from, to: end.start_year, file: artifact, sha256: sha },
      rationale:
        'Subtract the earlier level from the later level on the same territorial support and index node.',
    },
  };
}

export function validatePillarComparison(
  data: NonNullable<import('./viewBundle').AtlasViewBundle['condition_evidence']>,
  pinned: URLSearchParams,
  year: number,
  available: number[],
) {
  const comparing = pinned.get('mode') === 'change';
  const changed = data.transform.id === 'same-territory-point-change';
  if (comparing !== changed) throw new Error('Pillar display mode differs from the exported values');
  const region = pinned.get('region') ?? '';
  if (region && data.observations.some((r) => String(r.attributes.region).trim() !== region))
    throw new Error('Exported territories differ from the selected region');
  if (pinned.get('estimates') === '0' && data.observations.some(usesInterpolatedPoverty))
    throw new Error('Survey-only view contains interpolated poverty evidence');
  if (!comparing) return;
  const from = Number(pinned.get('from'));
  if (
    !pinned.has('from') ||
    comparisonYear(available, year, from) !== from ||
    data.transform.parameters?.from !== from ||
    data.transform.parameters?.to !== year ||
    data.transform.parameters?.region !== region ||
    data.transform.parameters?.artifact_file !== data.artifact_file ||
    data.transform.parameters?.artifact_sha256 !== data.artifact_sha256
  )
    throw new Error('Invalid pillar comparison endpoints');
  if (data.transform.parameters?.weight_sensitivity === pillarWeightTest.method) {
    const parameters = data.transform.parameters.weight_parameters as Record<string, unknown> | undefined;
    if (Object.entries(pillarWeightTest).some(([key, value]) => parameters?.[key] !== value))
      throw new Error('Invalid pillar weight scenario parameters');
  }
  for (const r of data.observations) {
    const a = r.attributes.from_value,
      b = r.attributes.to_value;
    const comparable = r.attributes.poverty_method !== 'provider' && r.attributes.from_poverty_method !== 'provider' && !incompatiblePovertySurveys(
      r.attributes.from_poverty_basis,
      r.attributes.poverty_basis,
    );
    if (data.transform.parameters?.weight_sensitivity === pillarWeightTest.method) {
      const sensitivity = comparePillarWeights(
        r.value,
        r.attributes.child_contributions as Record<string, number | null>,
      );
      const actual = r.attributes.weight_sensitivity as typeof sensitivity;
      if (
        sensitivity
          ? !actual ||
            actual.method !== sensitivity.method ||
            actual.flips !== sensitivity.flips ||
            Object.entries(sensitivity.changes).some(
              ([k, v]) => actual.changes?.[k as keyof typeof actual.changes] !== v,
            )
          : actual !== undefined
      )
        throw new Error('Exported pillar sensitivity differs from its endpoint contributions');
    }
    const altBefore = r.attributes.from_alternative_levels as Record<string,number> | undefined;
    const altAfter = r.attributes.alternative_levels as Record<string,number> | undefined;
    if (data.transform.parameters?.recipe_sensitivity === 'score-specifications-v2' &&
        r.value !== null && (!altBefore || !altAfter))
      throw new Error('Missing alternative score endpoints');
    const omission = omissionTest(r.attributes.from_omission_levels as Record<string, number> | undefined,
      r.attributes.omission_levels as Record<string, number> | undefined,
      r.attributes.weight_sensitivity as ReturnType<typeof comparePillarWeights>,
      altBefore && altAfter ? {before:altBefore,after:altAfter} : undefined);
    const actual = r.attributes.robustness as typeof omission;
    if (omission ? !actual || actual.method !== omission.method || actual.label !== omission.label ||
      Object.keys(actual.recipes ?? {}).length !== Object.keys(omission.recipes ?? {}).length ||
      Object.entries(omission.recipes ?? {}).some(([k,v]) => actual.recipes?.[k] !== v) ||
      actual.threshold !== omission.threshold || actual.low !== omission.low || actual.high !== omission.high ||
      Object.keys(actual.omissions ?? {}).length !== Object.keys(omission.omissions).length ||
      Object.entries(omission.omissions).some(([k,v]) => actual.omissions?.[k] !== v) : actual !== undefined)
      throw new Error('Exported omission test differs from endpoint levels');
    const v = comparable && typeof a === 'number' && typeof b === 'number' ? b - a : null;
    if (
      r.value !== v ||
      (r.status === 'known') !== (v !== null) ||
      !r.derivation?.input_ids.includes(
        `index:${data.dataset_metric_id.slice('condition:index_'.length)}:${r.support_id}:${year}`,
      ) ||
      (typeof a === 'number' &&
        !r.derivation.input_ids.includes(
          `index:${data.dataset_metric_id.slice('condition:index_'.length)}:${r.support_id}:${from}`,
        )) ||
      r.attributes.from_year !== from ||
      r.derivation?.parameters.sha256 !== data.artifact_sha256 ||
      r.derivation.parameters.to !== year ||
      r.derivation.parameters.from !== from
    )
      throw new Error('Exported change lacks matching endpoint evidence');
  }
}

export function usesInterpolatedPoverty(row: ConditionObservation) {
  return (
    row.attributes.poverty_method === 'interpolated' || row.attributes.from_poverty_method === 'interpolated' ||
    row.attributes.poverty_method === 'provider' || row.attributes.from_poverty_method === 'provider'
  );
}

/** Keep every territorial denominator and the other observed children when an estimate is disabled. */
export function surveyOnlyLevel(row: ConditionObservation): ConditionObservation {
  if (row.attributes.survey_only_cohort === undefined) return row;
  const attributes = { ...row.attributes, fixed_cohort: row.attributes.survey_only_cohort,
    ...(row.attributes.change_cohort !== undefined ? {change_cohort: Boolean(row.attributes.change_cohort && row.attributes.survey_only_cohort)} : {}) };
  if (!usesInterpolatedPoverty(row)) return { ...row, attributes };
  const masked: Record<string, unknown> = { ...attributes };
  for (const k of ['poverty_method', 'poverty_years', 'poverty_basis', 'source_measure', 'omission_levels', 'alternative_levels', 'provider_method', 'nearby_surveys']) delete masked[k];
  if (typeof masked.poverty_child === 'string') {
    masked.child_levels = {
      ...(masked.child_levels as Record<string, number | null>),
      [masked.poverty_child]: null,
    };
  }
  masked.missing_weight_bounds = masked.survey_only_bounds;
  masked.missing_inputs = [...(masked.missing_inputs as string[]), 'Poverty depth at $3 a day'];
  masked.poverty_issue = row.attributes.poverty_method === 'provider' ? 'World Bank reference-year estimate switched off.' : 'No survey in this reporting year. Atlas interpolation is switched off.';
  return {
    ...row,
    status: 'unknown',
    value: null,
    attributes: masked,
    derivation: {
      id: 'survey-only-poverty-view',
      version: '1',
      input_ids: [row.original_record_locator],
      parameters: { ...row.derivation?.parameters, estimates: false },
      rationale:
        'Withhold the interpolated poverty input and retain the observed contributions and territorial denominator.',
    },
  };
}
