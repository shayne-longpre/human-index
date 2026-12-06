import type { ConditionDataset, ConditionObservation } from '@atlas/contracts';
import type { EvidencePoint } from './components/ConditionEvidence';
import { unknownColor, type Rgba } from './format';

const pillarColors: Record<string, Rgba> = {
  rights: [191, 155, 231, 255],
  material: [225, 185, 96, 255],
  quality: [108, 203, 193, 255],
  progress_bounds: [122, 170, 215, 255],
};
// One ring per pillar at each exact coordinate. Co-located records keep their individual table entries.
export function historicalPillarMarkers(
  data: ConditionDataset,
  rows: ConditionObservation[],
): EvidencePoint[] {
  const supports = new Map(data.supports.map((s) => [s.id, s]));
  const locations = new Map<string, Map<string, ConditionObservation[]>>();
  for (const r of rows) {
    const point = supports.get(r.support_id)?.point;
    const pillar = r.attributes.historical_pillar;
    if (!point || typeof pillar !== 'string') continue;
    const at =
      locations.get(point.join(',')) ??
      new Map<string, ConditionObservation[]>();
    const group = at.get(pillar) ?? [];
    group.push(r);
    at.set(pillar, group);
    locations.set(point.join(','), at);
  }
  return [...locations.values()].flatMap((at) =>
    [...at.entries()]
      .sort(([a], [b]) => a.localeCompare(b))
      .map(([pillar, group], i) => {
        const known = group.filter((r) => r.status === 'known');
        const record = known[0] ?? group[0];
        const support = supports.get(record.support_id)!;
        return {
          id: record.id,
          point: support.point!,
          label: support.label,
          value: null,
          color: known.length ? pillarColors[pillar] : unknownColor,
          radius: 5 + 3 * (at.size - i - 1),
          text: pillar === 'progress_bounds' ? `${support.label}\n${record.category}` : `${support.label}\n${known.length} known of ${group.length} ${pillar} records at this reference point\n${record.category}\nSelect to inspect the source and date.`,
        };
      }),
  );
}
