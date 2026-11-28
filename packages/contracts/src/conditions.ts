/** Sparse source evidence. Intervals describe their declared temporal meaning, not automatic annual values. */
export interface ConditionSource {
  id: string; registry_id: string; label: string; citation: string; license: string; url: string;
  artifact: { bytes: number; sha256: string };
}
export interface ConditionSupport {
  id: string; label: string; kind: string; point: [number, number] | null; placement_note: string;
}
export interface ConditionObservation {
  id: string; support_id: string; start_year: number; end_year_exclusive: number;
  temporal_basis: 'source_year' | 'source_valid_interval' | 'period_summary' | 'approximate_date';
  value: number | null; lower?: number | null; upper?: number | null; category?: string | null;
  status: 'known' | 'unknown' | 'uncoded' | 'uncertain' | 'disputed' | 'not_applicable';
  evidence_kind: 'source_estimate' | 'source_observation' | 'source_model' | 'source_inference' | 'source_coding' | 'atlas_inference';
  source_id: string; original_record_locator: string; attributes: Record<string, unknown>;
  derivation?: { id: string; version: string; input_ids: string[]; parameters: Record<string, unknown>; rationale: string };
}
export interface ConditionCoverage {
  known_values: number; source_rows: number; support_count: number; start_year: number; end_year: number; inferred_values: number;
}
export interface ConditionDataset {
  kind: 'condition_evidence'; schema_version: '1.0.0'; metric_id: `condition:${string}`;
  label: string; unit: string; domain: string; definition: string; sources: ConditionSource[];
  supports: ConditionSupport[]; observations: ConditionObservation[]; coverage: ConditionCoverage;
  category_labels?: Record<string, string>; display_domain?: [number, number]; default_window?: number;
  transform: { id: string; version: string; parameters?: Record<string, unknown> };
}
export interface ConditionReference {
  metric_id: ConditionDataset['metric_id']; label: string; unit: string; domain: string; definition: string;
  sources: ConditionSource[]; coverage: ConditionCoverage; available_years: number[];
  category_labels?: Record<string, string>; display_domain?: [number, number]; default_window: number;
  data_file: string; download_file: string;
}
export function validateConditionDataset(data: ConditionDataset): void {
  if (data.kind !== 'condition_evidence' || data.schema_version !== '1.0.0' || !data.metric_id.startsWith('condition:')) throw new Error('Invalid condition evidence');
  const supports = new Set(data.supports.map(s => s.id));
  const sources = new Set(data.sources.map(s => s.id));
  if (supports.size !== data.supports.length || sources.size !== data.sources.length) throw new Error('Duplicate evidence identity');
  for (const s of data.supports) if (s.point && (s.point.length !== 2 || !s.point.every(Number.isFinite) || Math.abs(s.point[0]) > 180 || Math.abs(s.point[1]) > 90)) throw new Error('Invalid marker');
  const ids = new Set<string>();
  for (const row of data.observations) {
    if (ids.has(row.id) || !supports.has(row.support_id) || !sources.has(row.source_id)) throw new Error('Unresolved evidence identity');
    ids.add(row.id);
    if (!Number.isInteger(row.start_year) || !Number.isInteger(row.end_year_exclusive) || row.start_year >= row.end_year_exclusive) throw new Error('Invalid evidence date');
    for (const n of [row.value, row.lower, row.upper]) if (n != null && !Number.isFinite(n)) throw new Error('Invalid evidence value');
    if (row.lower != null && row.upper != null && row.lower > row.upper) throw new Error('Reversed evidence bounds');
    if (row.status === 'known' && row.value === null && row.category == null && row.lower == null && row.upper == null) throw new Error('Known evidence needs a value, category or bounds');
    if (row.evidence_kind === 'atlas_inference' && (!row.derivation?.input_ids.length || !row.derivation.version)) throw new Error('Inference requires lineage');
  }
}
/** Nearby archaeological samples are a viewing window, never interpolated values at the cursor year. */
export function selectConditions(data: ConditionDataset, year: number): ConditionObservation[] {
  const window = data.default_window ?? 0;
  return data.observations.filter(row => row.temporal_basis === 'approximate_date'
    ? Math.abs(row.start_year - year) <= window
    : row.start_year <= year && year < row.end_year_exclusive);
}
