import type { ConditionDataset, ConditionObservation } from './conditions';
import type { AtlasReleaseManifest } from './release';

type Metric = ConditionDataset['metric_id'];
export interface PillarNode {
  metric_id: Metric;
  label: string;
  children: Metric[];
  historical_metrics: Metric[];
  indicator_id?: string;
}
export interface PillarIndex {
  version: string;
  root: Metric;
  nodes: PillarNode[];
  bce: Record<
    string,
    {
      records: number;
      supports: number;
      inferred: number;
      example_year: number;
    }
  >;
}
export function validatePillarIndex(manifest: AtlasReleaseManifest) {
  const tree = manifest.pillar_index;
  if (!tree) return;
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
    if (
      !node ||
      seen.has(id) ||
      !metrics.has(id) ||
      node.historical_metrics.some((m) => !metrics.has(m))
    ) {
      throw new Error('Invalid pillar hierarchy or evidence reference');
    }
    if (
      node.children.length === 0 &&
      (!node.indicator_id || !indicators.has(node.indicator_id))
    )
      throw new Error(
        'A scored component needs a registered research indicator',
      );
    seen.add(id);
    node.children.forEach(visit);
  }
  visit(tree.root);
  if (
    !tree.version ||
    seen.size !== tree.nodes.length ||
    nodes.get(tree.root)?.children.length !== 3
  )
    throw new Error('Incomplete three-pillar hierarchy');
}

export function comparisonYear(
  years: number[],
  year: number,
  requested: number | null,
): number | null {
  const earlier = years.filter((y) => y < year);
  if (!years.includes(year) || !earlier.length) return null;
  return requested !== null && earlier.includes(requested)
    ? requested
    : earlier.at(-1)!;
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
  const delta = before !== null && after !== null ? after - before : null;
  const [a, b] = (start?.attributes.missing_weight_bounds as number[]) ?? [
    0, 100,
  ];
  const [c, d] = end.attributes.missing_weight_bounds as number[];
  const children = (end.attributes.child_levels ?? {}) as Record<
    string,
    number | null
  >;
  const initial = (start?.attributes.child_levels ?? {}) as Record<
    string,
    number | null
  >;
  const contributions = Object.fromEntries(
    Object.entries(children).map(([id, v]) => {
      const base = initial[id];
      return [
        id,
        v == null || base == null
          ? null
          : (v - base) / Object.keys(children).length,
      ];
    }),
  );
  return {
    ...end,
    id: `change:${from}:${end.id}`,
    status: delta === null ? 'unknown' : 'known',
    value: delta,
    attributes: {
      ...end.attributes,
      from_year: from,
      from_value: before,
      to_value: after,
      baseline_residents: start?.attributes.residents ?? null,
      child_contributions: contributions,
      missing_weight_bounds: [c - b, d - a],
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
  data: NonNullable<
    import('./viewBundle').AtlasViewBundle['condition_evidence']
  >,
  pinned: URLSearchParams,
  year: number,
  available: number[],
) {
  const comparing = pinned.get('mode') === 'change';
  const changed = data.transform.id === 'same-territory-point-change';
  if (comparing !== changed)
    throw new Error('Pillar display mode differs from the exported values');
  const region = pinned.get('region') ?? '';
  if (
    region &&
    data.observations.some((r) => String(r.attributes.region).trim() !== region)
  )
    throw new Error('Exported territories differ from the selected region');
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
  for (const r of data.observations) {
    const a = r.attributes.from_value,
      b = r.attributes.to_value;
    const v = typeof a === 'number' && typeof b === 'number' ? b - a : null;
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
