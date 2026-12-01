import { partialScoreRange, type ConditionObservation, type WeightSensitivity } from '@atlas/contracts';
import type { Rgba } from './format';

export const rangeWidths: { minimum: number; label: string; color: Rgba }[] = [
  { minimum: 50, label: '50+', color: [48, 66, 87, 255] },
  { minimum: 25, label: '25–<50', color: [74, 108, 144, 255] },
  { minimum: 0, label: '<25', color: [108, 158, 202, 255] },
];
export function rangeColor(row: ConditionObservation) {
  const bounds = partialScoreRange(row);
  if (!bounds) return undefined;
  return rangeWidths.find((band) => bounds[1] - bounds[0] >= band.minimum - 1e-9)?.color;
}
export const flipColor: Rgba = [255, 127, 153, 255];

export function sensitivityOf(row: ConditionObservation) {
  return row.attributes.weight_sensitivity as WeightSensitivity | undefined;
}

export function rangeLabel(row: ConditionObservation) {
  const bounds = partialScoreRange(row);
  if (!bounds) return '';
  // Round outwards, so the displayed interval still contains every admissible score.
  return (Math.floor(bounds[0] * 10) / 10).toFixed(1) + ' to ' + (Math.ceil(bounds[1] * 10) / 10).toFixed(1);
}

export function sensitivityLabel(row: ConditionObservation) {
  const test = sensitivityOf(row);
  if (!test) return '';
  const fmt = (v: number) =>
    v.toLocaleString(undefined, { signDisplay: 'exceptZero', maximumFractionDigits: 3 });
  const d = test.changes;
  return (
    (test.flips ? 'Direction flips' : 'No reversal under tested weights') +
    ` · equal ${fmt(d.equal)}, rights-first ${fmt(d.rights)}, economics-first ${fmt(d.material)}, quality-first ${fmt(d.quality)} points`
  );
}
