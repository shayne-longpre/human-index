/** Sparse source evidence. Intervals describe their declared temporal meaning, not automatic annual values. */
export interface ConditionSource {
  id: string; registry_id: string; label: string; citation: string; license: string; url: string;
  terms_url?: string;
  artifact: { bytes: number; sha256: string };
}
export interface ConditionSupport {
  id: string; label: string; kind: string; point: [number, number] | null; placement_note: string;
}
export interface ConditionObservation {
  id: string; support_id: string; start_year: number; end_year_exclusive: number;
  temporal_basis: 'source_year' | 'atlas_inferred_interval' | 'source_valid_interval' | 'period_summary' | 'approximate_date';
  value: number | null; lower?: number | null; upper?: number | null; category?: string | null;
  status: 'known' | 'unknown' | 'uncoded' | 'uncertain' | 'disputed' | 'not_applicable';
  evidence_kind: 'source_estimate' | 'source_observation' | 'source_model' | 'source_inference' | 'source_coding' | 'atlas_inference' | 'atlas_calculation';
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
  artifact_file?: string;
}
export interface ConditionReference {
  metric_id: ConditionDataset['metric_id']; label: string; unit: string; domain: string; definition: string;
  sources: ConditionSource[]; coverage: ConditionCoverage; available_years: number[];
  category_labels?: Record<string, string>; display_domain?: [number, number]; default_window: number;
  data_file: string; download_file: string;
  year_files?: Record<string, { data_file: string; download_file: string }>;
}

/** Compact, exact-year gridded source models are expanded only for the selected year. */
export interface ConditionGrid extends Omit<ConditionDataset, 'kind'> {
  kind: 'condition_grid'; year: number; source_date_label: string; grid_degrees: number;
  cells: Array<[number,number,number]>;
}
export function decodeConditionGrid(grid: ConditionGrid): ConditionDataset {
  if (grid.kind !== 'condition_grid' || grid.schema_version !== '1.0.0' || grid.grid_degrees !== 1 || !Number.isInteger(grid.year) || grid.sources.length !== 1) throw new Error('Invalid condition grid');
  const band = grid.transform.parameters?.source_band;
  const variable = grid.transform.parameters?.native_variable;
  if (typeof band !== 'number' || !Number.isInteger(band) || band < 1 || typeof variable !== 'string' || !/^[a-z_]+$/.test(variable)) throw new Error('Invalid grid source locator');
  const supports: ConditionSupport[]=[]; const observations: ConditionObservation[]=[];
  const source=grid.sources[0]; const seen=new Set<string>();
  for (const [column,row,value] of grid.cells) {
    const id=`${grid.metric_id}:${grid.year}:${column}:${row}`;
    if (!Number.isInteger(column)||!Number.isInteger(row)||column<0||column>=360||row<0||row>=180||!Number.isFinite(value)||value<0||seen.has(id)) throw new Error('Invalid or duplicate grid cell');
    seen.add(id);
    supports.push({id,label:`1° bin · ${-179.5+column}°, ${89.5-row}°`,kind:'modeled_grid_bin',point:[-179.5+column,89.5-row],placement_note:'Aligned one-degree bin centre; sums source model cells, not a city footprint or polity allocation.'});
    const locator=`${variable}[time=${band-1}, north_up_rows=${12*row}:${12*row+11}, columns=${12*column}:${12*column+11}]`;
    observations.push({id,support_id:id,start_year:grid.year,end_year_exclusive:grid.year+1,temporal_basis:'source_year',value,status:'known',evidence_kind:'source_model',source_id:source.id,original_record_locator:locator,
      attributes:{bin_column:column,bin_row:row,date_label:grid.source_date_label,source_year_as_written:grid.transform.parameters?.source_year_as_written},
      derivation:{id:grid.transform.id,version:grid.transform.version,input_ids:[`${source.id}::${locator}`],parameters:{source_sha256:source.artifact.sha256,bin_column:column,bin_row:row},rationale:'Sum native source-model counts in an aligned block; preserve zero and exclude NODATA. No temporal interpolation.'}});
  }
  const {cells:_cells,kind:_kind,...metadata}=grid;
  const data:ConditionDataset={...metadata,kind:'condition_evidence',supports,observations};
  if (data.coverage.known_values!==observations.length) throw new Error('Grid coverage count mismatch');
  validateConditionDataset(data);return data;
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
    if ((row.evidence_kind === 'atlas_inference' || row.evidence_kind === 'atlas_calculation') && (!row.derivation?.input_ids.length || !row.derivation.version)) throw new Error('Derived evidence requires lineage');
  }
}
/** Nearby archaeological samples are a viewing window, never interpolated values at the cursor year. */
export function conditionInView(row: ConditionObservation, year: number, window: number, estimates = true): boolean {
  if (!estimates && (row.temporal_basis === 'atlas_inferred_interval'
      || row.attributes.temporal_population_estimate === true || row.attributes.temporal_health_estimate === true)) return false;
  return row.temporal_basis === 'approximate_date'
    ? Math.abs(row.start_year - year) <= window
    : row.start_year <= year && year < row.end_year_exclusive;
}

export function selectConditions(data: ConditionDataset, year: number, estimates = true): ConditionObservation[] {
  return data.observations.filter(row => conditionInView(row, year, data.default_window ?? 0, estimates));
}
