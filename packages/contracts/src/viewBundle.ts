import { validatePillarComparison } from './pillarIndex';
import { conditionInView } from './conditions';
import type {
  AtlasEntity,
  AtlasReleaseManifest,
  HistoricalCity,
  HistoricalCityObservation,
  HistoricalContextSnapshotReference,
  HistoricalPopulationObservation,
  PopulationEvidenceState,
  PopulationUniverse,
  PopulationSurfaceReference,
  PublishedMetric,
  ViewRow,
  TemporalEstimateLineage,
  PopulationSurfaceDataset,
} from './release';

export interface PublishedMapCamera {
  longitude: number;
  latitude: number;
  zoom: number;
  pitch: number;
  bearing: number;
}

export interface AtlasViewBundleRow {
  entity: AtlasEntity;
  year: number;
  display_code?: string | null;
  placement_decision_id?: string;
  metric: {
    value: number | null;
    status: 'known' | 'unknown';
    original_record_locator: string | null;
    evidence_state?: PopulationEvidenceState;
    interpolation?: TemporalEstimateLineage;
  };
  population_weight: {
    value: number | null;
    status: 'known' | 'unknown';
    original_record_locator: string | null;
  };
}

export interface AtlasViewBundle {
  historical_representation?: {
    file: string; sha256: string; region: string; filters: {type: string; place: string};
    records: Array<{id: string; metric: string; place: string; start: number; end: number; interpolated: boolean}>;
  };
  condition_evidence?: { dataset_metric_id: string; viewing_window_years: number; observations: import('./conditions').ConditionObservation[]; supports: import('./conditions').ConditionSupport[]; sources: import('./conditions').ConditionSource[]; transform: import('./conditions').ConditionDataset['transform']; artifact_file?: string; artifact_sha256: string };

  schema_version: '0.1.0';
  kind: 'atlas_reproducible_view';
  view: {
    release_id: string;
    metric_id: PublishedMetric['id'];
    requested_year: number;
    metric_supported: boolean;
    selected_support_code: string | null;
    scale_mode: 'published';
    estimates_enabled?: boolean;
    layers: { historical_borders: boolean; historical_cities: boolean; population_grid_source_id: string | null };
    camera: PublishedMapCamera;
    effective_dates: {
      metric: number | null;
      political_context: number | null;
      historical_cities: number | null;
      population_grid: number | null;
    };
    pinned_query: string;
  };
  metric_definition: PublishedMetric;
  population_universe: PopulationUniverse | null;
  rows: AtlasViewBundleRow[];
  displayed_summary: unknown;
  historical_population_observation: HistoricalPopulationObservation | null;
  historical_context: {
    snapshot: HistoricalContextSnapshotReference | null;
    artifact: { bytes: number; sha256: string } | null;
    selected_source_feature_id: string | null;
  };
  population_surface: {
    snapshot: PopulationSurfaceReference | null;
    artifact: { bytes: number; sha256: string } | null;
    derived?: { dataset: PopulationSurfaceDataset; sha256: string; checksum_encoding: string };
  };
  historical_cities: Array<{ city: HistoricalCity; observation: HistoricalCityObservation }>;
  selected_historical_city_id: string | null;
  provenance: {
    release_manifest: AtlasReleaseManifest;
    reconciliation_decisions: unknown;
    source_releases: AtlasReleaseManifest['source_releases'];
    transformations: AtlasReleaseManifest['transformations'];
    citations: AtlasReleaseManifest['citations'];
    license_notices: Array<{ source_release_id: string; publisher: string; license: string }>;
  };
  interpretation: {
    safe_summary: string;
    prohibited_interpretations: string[];
    geometry_note: string;
    reproducibility_note: string;
  };
}

export interface CreateAtlasViewBundleInput {
  manifest: AtlasReleaseManifest;
  metric: PublishedMetric;
  requestedYear: number;
  metricSupported: boolean;
  selectedSupportCode: string | null;
  historicalBordersEnabled: boolean;
  historicalCitiesEnabled: boolean;
  populationSurfaceSourceId: string | null;
  populationSurface: PopulationSurfaceReference | null;
  derivedPopulationSurface?: { dataset: PopulationSurfaceDataset; sha256: string; checksum_encoding: string };
  estimatesEnabled?: boolean;
  camera: PublishedMapCamera;
  effectiveMetricYear: number | null;
  historicalSnapshot: HistoricalContextSnapshotReference | null;
  historicalCityEffectiveYear: number | null;
  pinnedQuery: string;
  rows: readonly ViewRow[];
  displayedSummary: unknown;
  historicalPopulationObservation: HistoricalPopulationObservation | null;
  historicalCities: Array<{ city: HistoricalCity; observation: HistoricalCityObservation }>;
  selectedHistoricalFeatureId: string | null;
  selectedHistoricalCityId: string | null;
  reconciliationDecisions: unknown;
}

function universeFor(metric: PublishedMetric, year: number, manifest: AtlasReleaseManifest): PopulationUniverse | null {
  const universeId = metric.population_universe_id
    ?? metric.population_universe_periods?.find(
      (period) => year >= period.start_year && year <= period.end_year,
    )?.population_universe_id;
  return manifest.population_universes.find((universe) => universe.id === universeId) ?? null;
}

export function createAtlasViewBundle(input: CreateAtlasViewBundleInput): AtlasViewBundle {
  const artifact = input.historicalSnapshot
    ? input.manifest.artifacts[input.historicalSnapshot.file] ?? null
    : null;
  const rows = [...input.rows]
    .sort((left, right) => left.entity.code.localeCompare(right.entity.code))
    .map((row): AtlasViewBundleRow => ({
      entity: row.entity,
      year: row.year,
      display_code: row.displayCode,
      placement_decision_id: row.placementDecisionId,
      metric: {
        value: row.metricValue,
        status: row.metricStatus,
        original_record_locator: row.metricRecordLocator,
        ...(row.metricEvidenceState ? { evidence_state: row.metricEvidenceState } : {}),
        ...(row.metricInterpolation ? { interpolation: row.metricInterpolation } : {}),
      },
      population_weight: {
        value: row.population?.value ?? null,
        status: row.population?.status ?? 'unknown',
        original_record_locator: row.population?.original_record_locator ?? null,
      },
    }));
  return {
    schema_version: '0.1.0',
    kind: 'atlas_reproducible_view',
    view: {
      release_id: input.manifest.release_id,
      metric_id: input.metric.id,
      requested_year: input.requestedYear,
      metric_supported: input.metricSupported,
      selected_support_code: input.selectedSupportCode,
      scale_mode: 'published',
      estimates_enabled: input.estimatesEnabled,
      layers: {
        historical_borders: input.historicalBordersEnabled,
        historical_cities: input.historicalCitiesEnabled,
        population_grid_source_id: input.populationSurfaceSourceId,
      },
      camera: input.camera,
      effective_dates: {
        metric: input.effectiveMetricYear,
        political_context: input.historicalSnapshot?.atlas_year ?? null,
        historical_cities: input.historicalCityEffectiveYear,
        population_grid: input.populationSurface?.year ?? input.derivedPopulationSurface?.dataset.source_year ?? null,
      },
      pinned_query: input.pinnedQuery,
    },
    metric_definition: input.metric,
    population_universe: universeFor(input.metric, input.requestedYear, input.manifest),
    rows,
    displayed_summary: input.displayedSummary,
    historical_population_observation: input.historicalPopulationObservation,
    historical_context: {
      snapshot: input.historicalSnapshot,
      artifact,
      selected_source_feature_id: input.selectedHistoricalFeatureId,
    },
    population_surface: {
      derived: input.derivedPopulationSurface,
      snapshot: input.populationSurface,
      artifact: input.populationSurface
        ? input.manifest.artifacts[input.populationSurface.data_file] ?? null
        : null,
    },
    historical_cities: input.historicalCities,
    selected_historical_city_id: input.selectedHistoricalCityId,
    provenance: {
      release_manifest: input.manifest,
      reconciliation_decisions: input.reconciliationDecisions,
      source_releases: input.manifest.source_releases,
      transformations: input.manifest.transformations,
      citations: input.manifest.citations,
      license_notices: input.manifest.source_releases.map((source) => ({
        source_release_id: source.id,
        publisher: source.publisher,
        license: source.license,
      })),
    },
    interpretation: {
      safe_summary: input.metric.safe_summary,
      prohibited_interpretations: input.metric.prohibited_interpretations,
      geometry_note: 'Statistical supports, historical political geography, and display geometry remain separate.',
      reproducibility_note: 'This bundle pins an immutable release and references release artifacts by SHA-256; it does not silently refresh source data.',
    },
  };
}

export function validateAtlasViewBundle(bundle: AtlasViewBundle): void {
  if (bundle.kind !== 'atlas_reproducible_view' || bundle.schema_version !== '0.1.0') {
    throw new Error('Unknown Atlas view-bundle contract');
  }
  if (bundle.view.release_id !== bundle.provenance.release_manifest.release_id) {
    throw new Error('View bundle release does not match its manifest');
  }
  if (bundle.view.metric_id !== bundle.metric_definition.id) {
    throw new Error('View bundle metric does not match its definition');
  }
  const pinned = new URLSearchParams(bundle.view.pinned_query);
  const coverage = bundle.historical_representation;
  if (coverage) {
    const manifest = bundle.provenance.release_manifest;
    const {type, place} = coverage.filters;
    if (bundle.view.metric_id !== 'condition:progress_pilot' || coverage.file !== manifest.progress_pilot?.representation_file
      || coverage.sha256 !== manifest.artifacts[coverage.file]?.sha256
      || coverage.region !== (pinned.get('tile') ?? '') || type !== (pinned.get('evidenceType') ?? '') || place !== (pinned.get('find') ?? '')
      || coverage.records.some(r => r.start > bundle.view.requested_year || r.end <= bundle.view.requested_year
        || (type && type !== r.metric) || !r.place.toLowerCase().includes(place.trim().toLowerCase())
        || (r.interpolated && bundle.view.estimates_enabled === false))) {
      throw new Error('Invalid historical population coverage');
    }
  }
  const evidence = bundle.condition_evidence;
  if (bundle.view.metric_id.startsWith('condition:')) {
    const ref = bundle.provenance.release_manifest.condition_evidence?.find(c => c.metric_id === bundle.view.metric_id);
    const file = ref?.year_files?.[String(bundle.view.requested_year)]?.data_file ?? bundle.metric_definition.data_file;
    if (!evidence || evidence.dataset_metric_id !== bundle.view.metric_id || (evidence.artifact_file ?? bundle.metric_definition.data_file) !== file || evidence.artifact_sha256 !== bundle.provenance.release_manifest.artifacts[file]?.sha256) throw new Error('Condition view requires verified evidence and lineage');
    if (bundle.provenance.release_manifest.pillar_index?.nodes.some(n => n.metric_id === evidence.dataset_metric_id))
      validatePillarComparison(evidence,pinned,bundle.view.requested_year,bundle.metric_definition.available_years);
    const scenario = pinned.get('weights') ?? 'equal';
    const projection = evidence.transform.id === 'pilot-scenario-selection';
    if (projection || (bundle.view.metric_id === 'condition:progress_pilot' && scenario !== 'equal')) {
      const panel = bundle.provenance.release_manifest.progress_pilot?.data_file;
      const params = evidence.transform.parameters;
      if (!projection || !panel || bundle.view.metric_id !== 'condition:progress_pilot'
        || params?.scenario !== scenario || params.region !== (pinned.get('region') ?? '')
        || !['equal', 'survival_priority'].includes(scenario)
        || params.panel_file !== panel || params.panel_sha256 !== bundle.provenance.release_manifest.artifacts[panel]?.sha256
        || evidence.observations.some(row => row.derivation?.parameters.scenario !== scenario ||
          row.original_record_locator !== `${panel}::years/${bundle.view.requested_year}/${row.support_id}/scores/${scenario}`)) {
        throw new Error('Progress map scores do not match the pinned weighting scenario');
      }
    }
    const supports = new Set(evidence.supports.map(s => s.id));
    const sources = new Set(evidence.sources.map(s => s.id));
    if (!ref || evidence.viewing_window_years !== ref.default_window || bundle.view.effective_dates.metric !== null) throw new Error('Condition temporal context cannot be mislabeled as one effective observation year');
    for (const row of evidence.observations) {
      const selected = conditionInView(row, bundle.view.requested_year, evidence.viewing_window_years, bundle.view.estimates_enabled);
      if (!selected || !supports.has(row.support_id) || !sources.has(row.source_id)) throw new Error('Unresolved or out-of-view condition evidence');
    }
  } else if (evidence) throw new Error('Unexpected condition evidence for another metric');
  const expectedPinnedValues: Array<[string, string]> = [
    ['release', bundle.view.release_id],
    ['metric', bundle.view.metric_id],
    ['year', String(bundle.view.requested_year)],
    ['borders', bundle.view.layers.historical_borders ? '1' : '0'],
    ['cities', bundle.view.layers.historical_cities ? '1' : '0'],
    ['surface', bundle.view.layers.population_grid_source_id ?? 'off'],
    ['scale', bundle.view.scale_mode],
  ];
  for (const [key, expected] of expectedPinnedValues) {
    if (pinned.get(key) !== expected) throw new Error(`View bundle query does not pin ${key}`);
  }
  if (pinned.get('place') !== bundle.view.selected_support_code) {
    throw new Error('View bundle query does not pin its selected support');
  }
  const surface = bundle.population_surface.snapshot;
  const derived = bundle.population_surface.derived;
  if (surface && derived) throw new Error('Population view cannot be both a source snapshot and an Atlas interpolation');
  if (bundle.view.estimates_enabled !== undefined && pinned.get('estimates') !== (bundle.view.estimates_enabled ? '1' : '0')) {
    throw new Error('View bundle does not pin its interpolation setting');
  }
  if (surface) {
    if (surface.source_release_id !== bundle.view.layers.population_grid_source_id
      || surface.year !== bundle.view.requested_year
      || bundle.view.effective_dates.population_grid !== surface.year
      || bundle.population_surface.artifact?.sha256 !== bundle.provenance.release_manifest.artifacts[surface.data_file]?.sha256) {
      throw new Error('View bundle population grid does not match its release artifact');
    }
  } else if (derived) {
    const { dataset } = derived;
    const lineage = dataset.interpolation;
    if (!bundle.view.estimates_enabled || !lineage || lineage.method !== 'linear_counts'
      || lineage.version !== '1.0.0' || lineage.endpoints.length !== 2
      || dataset.source_year !== bundle.view.requested_year || lineage.requested_year !== dataset.source_year
      || dataset.source_release_id !== bundle.view.layers.population_grid_source_id
      || bundle.view.effective_dates.population_grid !== dataset.source_year
      || bundle.population_surface.artifact !== null || !/^[a-f0-9]{64}$/.test(derived.sha256)) {
      throw new Error('Derived population grid has invalid temporal lineage');
    }
    const [left, right] = lineage.endpoints;
    const policy = bundle.provenance.release_manifest.population_surfaces.interpolation;
    if (!(left.reference.year < dataset.source_year && dataset.source_year < right.reference.year)
      || !policy || lineage.max_gap_years !== policy.max_gap_years || dataset.source_release_id !== policy.source_release_id
      || right.reference.year - left.reference.year > lineage.max_gap_years
      || Math.abs(lineage.right_weight - (dataset.source_year - left.reference.year) / (right.reference.year - left.reference.year)) > 1e-12
      || lineage.endpoints.some((endpoint) => endpoint.reference.source_release_id !== dataset.source_release_id
        || endpoint.artifact_sha256 !== bundle.provenance.release_manifest.artifacts[endpoint.reference.data_file]?.sha256
        || JSON.stringify(endpoint.reference) !== JSON.stringify(bundle.provenance.release_manifest.population_surfaces.snapshots.find((item) => item.data_file === endpoint.reference.data_file)))) {
      throw new Error('Derived population grid endpoints do not match the release');
    }
    const cellIds = new Set(dataset.cells.map(([col, row]) => `${col}:${row}`));
    if (cellIds.size !== dataset.cells.length || dataset.cells.some(([col, row, value]) =>
      !Number.isInteger(col) || col < 0 || col >= 360 || !Number.isInteger(row) || row < 0 || row >= 180
      || !Number.isFinite(value) || value < 0)
      || dataset.source_artifact.sha256 !== left.reference.source_artifact_sha256
      || dataset.source_artifact.sha256 !== right.reference.source_artifact_sha256
      || dataset.transformation.temporal_policy !== 'bounded_linear_counts') {
      throw new Error('Derived grid contains invalid cells or source identity');
    }
    const total = dataset.cells.reduce((sum, cell) => sum + cell[2], 0);
    const expected = left.reference.published_bin_total_people * (1 - lineage.right_weight) + right.reference.published_bin_total_people * lineage.right_weight;
    if (Math.abs(total - expected) > 0.002) throw new Error('Derived view-bundle grid does not conserve people');
  } else if (bundle.view.effective_dates.population_grid !== null || bundle.population_surface.artifact !== null) {
    throw new Error('Unavailable population grid cannot have an effective date or artifact');
  }
  const decisionSet = bundle.provenance.reconciliation_decisions as { decision_set_id?: unknown };
  if (decisionSet?.decision_set_id !== bundle.provenance.release_manifest.reconciliation.decision_set_id) {
    throw new Error('View bundle reconciliation artifact does not match the release');
  }
  const rowCodes = bundle.rows.map((row) => row.entity.code);
  if (new Set(rowCodes).size !== rowCodes.length) throw new Error('View bundle repeats a statistical support');
  if (
    bundle.rows.length > 0
    && bundle.view.selected_support_code !== null
    && !rowCodes.includes(bundle.view.selected_support_code)
  ) {
    throw new Error('View bundle selects a support absent from its rows');
  }
  for (const row of bundle.rows) {
    if (row.year !== bundle.view.requested_year) throw new Error('View bundle row uses another year');
    if (row.metric.status === 'unknown' && row.metric.value !== null) {
      throw new Error('Unknown view-bundle metric value must be null');
    }
    if (row.metric.status === 'known' && (row.metric.value === null || !Number.isFinite(row.metric.value))) {
      throw new Error('Known view-bundle metric value must be numeric');
    }
    if (row.metric.interpolation) {
      const lineage = row.metric.interpolation;
      const [left, right] = lineage.endpoints;
      if (!bundle.view.estimates_enabled || lineage.endpoints.length !== 2 || !left || !right
        || row.metric.original_record_locator !== null || lineage.parameters.support_id !== row.entity.code
        || !(left.year < row.year && row.year < right.year)
        || right.year - left.year > lineage.parameters.max_gap_years
        || lineage.parameters.extrapolation !== false || lineage.version !== '1.0.0' || !['linear', 'log_linear'].includes(lineage.method)
        || !/^[a-f0-9]{64}$/.test(lineage.source_artifact_sha256)) throw new Error('Invalid scalar interpolation lineage');
      const weight = (row.year - left.year) / (right.year - left.year);
      const value = lineage.method === 'linear' ? left.value * (1 - weight) + right.value * weight
        : Math.exp(Math.log(left.value) * (1 - weight) + Math.log(right.value) * weight);
      if (!Number.isFinite(value) || Math.abs(weight - lineage.parameters.right_weight) > 1e-12
        || Math.abs(value - (row.metric.value ?? NaN)) > Math.max(1e-9, value * 1e-12)) throw new Error('Interpolated value cannot be reproduced from endpoints');
    }
    if (row.population_weight.status === 'unknown' && row.population_weight.value !== null) {
      throw new Error('Unknown view-bundle population weight must be null');
    }
    if (row.population_weight.status === 'known' && row.population_weight.value === null) {
      throw new Error('Known view-bundle population weight must be numeric');
    }
  }
  const camera = bundle.view.camera;
  if (
    camera.longitude < -180 || camera.longitude > 180
    || camera.latitude < -80 || camera.latitude > 80
    || camera.zoom < 0.75 || camera.zoom > 7
    || camera.pitch < 0 || camera.pitch > 60
    || camera.bearing < -180 || camera.bearing > 180
  ) {
    throw new Error('View bundle camera is outside published bounds');
  }
  const pinnedCamera = {
    longitude: Number(pinned.get('lng')),
    latitude: Number(pinned.get('lat')),
    zoom: Number(pinned.get('z')),
    pitch: Number(pinned.get('pitch')),
    bearing: Number(pinned.get('bearing')),
  };
  if (
    !Number.isFinite(pinnedCamera.longitude)
    || !Number.isFinite(pinnedCamera.latitude)
    || !Number.isFinite(pinnedCamera.zoom)
    || !Number.isFinite(pinnedCamera.pitch)
    || !Number.isFinite(pinnedCamera.bearing)
    || pinnedCamera.longitude !== camera.longitude
    || pinnedCamera.latitude !== camera.latitude
    || pinnedCamera.zoom !== camera.zoom
    || pinnedCamera.pitch !== camera.pitch
    || pinnedCamera.bearing !== camera.bearing
  ) {
    throw new Error('View bundle query camera does not match the exported camera');
  }
}

export function atlasViewBundleFilename(bundle: AtlasViewBundle): string {
  return `atlas-view-${bundle.view.release_id}-${bundle.view.metric_id}-${bundle.view.requested_year}.json`;
}
