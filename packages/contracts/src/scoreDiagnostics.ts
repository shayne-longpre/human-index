import type { ConditionObservation } from './conditions';

const PILLARS = ['rights', 'material', 'quality'] as const;
export const pillarWeightTest = {
  method: 'three-pillar-priority-v1',
  equal_weight: 1 / 3,
  priority_weight: 0.5,
  other_weight: 0.25,
  zero_tolerance: 1e-9,
} as const;

export interface WeightSensitivity {
  method: typeof pillarWeightTest.method;
  /** Earlier-to-later point changes under equal weights and each 50/25/25 scenario. */
  changes: Record<'equal' | (typeof PILLARS)[number], number>;
  flips: boolean;
}

export function comparePillarWeights(
  value: number | null,
  contributions: Record<string, number | null>,
): WeightSensitivity | undefined {
  if (value === null) return undefined;
  const parts = PILLARS.map((k) => contributions['condition:index_' + k]);
  if (parts.some((v) => typeof v !== 'number' || !Number.isFinite(v))) return undefined;
  // Recover each pillar's change before applying the alternate weights.
  const priority = (i: number) =>
    parts.reduce<number>(
      (sum, part, j) =>
        sum +
        (part! / pillarWeightTest.equal_weight) *
          (i === j ? pillarWeightTest.priority_weight : pillarWeightTest.other_weight),
      0,
    );
  const changes = { equal: value, rights: priority(0), material: priority(1), quality: priority(2) };
  const values = Object.values(changes);
  return {
    method: pillarWeightTest.method,
    changes,
    flips:
      Math.min(...values) < -pillarWeightTest.zero_tolerance &&
      Math.max(...values) > pillarWeightTest.zero_tolerance,
  };
}

/** Arithmetic limits under the published recipe. A wholly unconstrained endpoint conveys no change range. */
export function partialScoreRange(row: ConditionObservation): [number, number] | undefined {
  if (!row.id.startsWith('index:') && !row.id.startsWith('change:')) return undefined;
  if (row.value !== null || row.attributes.historical_pillar || row.attributes.comparison_issue)
    return undefined;
  const changing = row.attributes.from_year !== undefined;
  if (changing && row.attributes.unbounded_endpoint) return undefined;
  const limits = row.attributes.missing_weight_bounds;
  if (!Array.isArray(limits) || limits.length !== 2) return undefined;
  const [lo, hi] = limits;
  if (!Number.isFinite(lo) || !Number.isFinite(hi) || hi < lo || hi - lo >= (changing ? 200 : 100) - 1e-9)
    return undefined;
  return [lo, hi];
}
