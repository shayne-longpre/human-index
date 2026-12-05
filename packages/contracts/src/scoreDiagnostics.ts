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

/** Sensitivity band across four pillar weights and omission of each scored signal. */
export function omissionTest(
  before: Record<string, number> | undefined,
  after: Record<string, number> | undefined,
  weights: WeightSensitivity | undefined,
  alternatives?: { before: Record<string, number>; after: Record<string, number> },
) {
  if (!before || !after || !weights) return undefined;
  const keys = Object.keys(after);
  if (
    !keys.length ||
    Object.keys(before).length !== keys.length ||
    keys.some((k) => !Number.isFinite(after[k]) || !Number.isFinite(before[k]))
  )
    return undefined;
  const omissions = Object.fromEntries(keys.map((k) => [k, after[k] - before[k]]));
  let recipes: Record<string, number> | undefined;
  if (alternatives) {
    recipes = {};
    for (const key of ['ordinal', 'geometric']) {
      const a = alternatives.before[key],
        b = alternatives.after[key];
      if (!Number.isFinite(a) || !Number.isFinite(b)) throw new Error('Incomplete alternate recipe');
      recipes[key] = b - a;
    }
  }
  const changes = [
    ...Object.values(weights.changes),
    ...Object.values(omissions),
    ...Object.values(recipes ?? {}),
  ];
  const low = Math.min(...changes),
    high = Math.max(...changes);
  const threshold = 0.5;
  const label =
    low >= threshold
      ? 'Clear gain'
      : high <= -threshold
        ? 'Clear loss'
        : Math.max(Math.abs(low), Math.abs(high)) < threshold
          ? 'Small under all tests'
          : 'Sensitive';
  return {
    method: recipes ? 'score-specifications-v2' : 'omit-one-signal-v1',
    threshold,
    low,
    high,
    label,
    omissions,
    ...(recipes ? { recipes } : {}),
  };
}
