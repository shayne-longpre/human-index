import type { PillarIndex, PillarNode, PillarTaxonomy, ScoreBand } from '@atlas/contracts';

/** Read the same ordered edges as the map. A filtered branch keeps its published denominator. */
export function indexLedger(index: PillarIndex) {
  const nodes = new Map(index.nodes.map((n) => [n.metric_id, n]));
  const rows = new Map<string, IndexEntry>();
  const signals = new Map<string, IndexEntry>();
  function visit(node: PillarNode, path: string[], weight: number): IndexEntry {
    const labels = [...path, node.label];
    const children = node.children.map((id) => visit(nodes.get(id)!, labels, weight / node.children.length));
    const t = node.taxonomy;
    const codes = t?.kind === 'signal' && t.categories && !t.estimate_scale
      ? Object.keys(t.categories).map(Number)
      : null;
    // A mean of discrete children can take only the attainable sums divided by the child count.
    let levels: number[] | null = null;
    if (codes && t?.kind === 'signal') {
      const values = t.paired_mean
        ? [...new Set(codes.flatMap((a) => codes.map((b) => (a + b) / 2)))]
        : codes;
      levels = values.map((c) => (100 * (c - t.zero)) / (t.hundred - t.zero)).sort((a, b) => a - b);
    } else if (children.length && children.every((c) => c.levels)) {
      let sums = [0];
      for (const c of children) sums = [...new Set(sums.flatMap((s) => c.levels!.map((v) => s + v)))];
      levels = sums.sort((a, b) => a - b).map((sum) => sum / children.length);
    }
    const entry = { node, children, path: labels, weight, levels };
    rows.set(node.metric_id, entry);
    if (node.indicator_id) signals.set(node.indicator_id, entry);
    return entry;
  }
  const root = visit(nodes.get(index.root)!, [], 1);
  return { root, rows, signals };
}
export interface IndexEntry {
  node: PillarNode;
  children: IndexEntry[];
  path: string[];
  weight: number;
  levels: number[] | null;
}
export function bandLabel(bands: ScoreBand[], i: number) {
  const next = bands[i + 1];
  return bands[i].label + ' · ' + bands[i].lower + (next ? '–<' + next.lower : '–100');
}
export const points = (n: number) => n.toLocaleString('en-US', { maximumFractionDigits: 2 });

// Invert the published normalization at the internal score boundaries. Outer ranges
// include clipped inputs; decreasing indicators reverse the endpoint inclusions.
export function rawBand(
  t: Extract<PillarTaxonomy, { kind: 'signal' }>,
  bands: ScoreBand[],
  i: number,
): string {
  function cut(score: number) {
    const f = score / 100;
    if (t.transform === 'linear') return t.zero + (t.hundred - t.zero) * f;
    const shift = t.transform === 'log1p' ? 1 : 0;
    return Math.exp(Math.log(t.zero + shift) * (1 - f) + Math.log(t.hundred + shift) * f) - shift;
  }
  const low = i === 0 ? null : points(cut(bands[i].lower));
  const high = i === bands.length - 1 ? null : points(cut(bands[i + 1].lower));
  if (t.hundred > t.zero)
    return low === null ? 'under ' + high : high === null ? low + ' or more' : low + ' to under ' + high;
  return low === null ? 'over ' + high : high === null ? low + ' or less' : 'over ' + high + ' to ' + low;
}
