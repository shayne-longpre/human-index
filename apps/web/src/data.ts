import releases from '../releases.json';
import { validateAtlasReleaseManifest, decodeConditionGrid, validateConditionDataset, type ConditionGrid, type ConditionDataset } from '@atlas/contracts';
import { decodeConflictEventRow, validateAncientPlaceDataset, validateConflictEventYearDataset, validateConflictEvidenceDataset, validateEconomicEvidenceDataset, validateHistoricalCityCompanionDataset, validateInstitutionalEvidenceDataset, validateLaborYearDataset, validatePopulationSurfaceDataset } from '@atlas/contracts';
import type {
  AncientPlaceDataset,
  AncientPlaceEvidenceReference,
  AtlasEntity,
  AtlasReleaseManifest,
  PublishedMetric,
  CoreSignalDataset,
  TemporalEstimate,
  ElectricityDataset,
  EconomicDatasetReference,
  EconomicEvidenceDataset,
  InstitutionalDatasetReference,
  InstitutionalEvidenceDataset,
  ConflictDatasetReference,
  ConflictEvidenceDataset,
  ConflictEventEvidenceReference,
  ConflictEventYearDataset,
  ConflictEventYearReference,
  ConflictEventRow,
  GdpPerCapitaDataset,
  HistoricalCityDataset,
  HistoricalContextIndex,
  HistoricalContextSnapshotReference,
  HistoricalSnapshotQuality,
  HistoricalPopulationDataset,
  LifeExpectancyDataset,
  LaborDictionary,
  LaborTableReference,
  LaborYearDataset,
  LaborYearReference,
  MvpMetricId,
  PopulationOutlookDataset,
  PopulationDataset,
  PopulationSurfaceDataset,
  PopulationSurfaceReference,
} from '@atlas/contracts';
import type { FeatureCollection, Geometry } from 'geojson';

export interface CountryProperties {
  code: string;
  name: string;
}

export type CountryFeatureCollection = FeatureCollection<Geometry, CountryProperties>;
export interface HistoricalProperties {
  name: string;
  feature_kind: 'polity';
  source_feature_index: number;
  source_feature_id: string;
  source_release_id: string;
  source_from_year: number;
  source_to_year: number;
  area_km2: number;
  wikipedia: string | null;
  wikidata: string | null;
  seshat_id: string | null;
  source_components: string[];
  source_member_of: string | null;
  source_relation_role: 'composite' | 'member' | 'unspecified';
  reconciliation_decision_set_id: string;
  reconciliation_status:
    | 'source_declared_hierarchy'
    | 'unresolved_overlap'
    | 'mixed_source_hierarchy_and_unresolved_overlap'
    | 'not_in_review_pilot';
  reconciliation_decision_ids: string[];
  overlap_decisions: Array<{
    decision_id: string;
    counterpart_source_feature_index: number;
    counterpart_name: string;
    disposition: 'source_declared_hierarchy' | 'unresolved_overlap';
  }>;
  unresolved_overlap_count: number;
  evidence_status: 'published_contestable_reconstruction';
  precision_class: string;
  label_position: [number, number];
  show_label: boolean;
}

export type HistoricalFeatureCollection = FeatureCollection<Geometry, HistoricalProperties> & {
  source_release_id: string;
  source_year: number;
  atlas_year: number;
  feature_count: number;
  excluded_feature_types: string[];
  dating_status: string;
  geometry_method: string;
  reconciliation_decision_set_id: string;
  quality: HistoricalSnapshotQuality;
};
export type MetricDataset = (
  | PopulationDataset
  | PopulationOutlookDataset
  | ElectricityDataset
  | LifeExpectancyDataset
  | GdpPerCapitaDataset
  | CoreSignalDataset
  | ConditionDataset) & { temporal_estimates?: TemporalEstimate[] };

export interface CitySeries { data_file: string; years: number[] }

export interface ReleaseBase {
  entities: AtlasEntity[];
  geometry: CountryFeatureCollection;
  manifest: AtlasReleaseManifest;
  population: PopulationDataset;
  historicalPopulation: HistoricalPopulationDataset;
  historicalContext: HistoricalContextIndex;
  historicalCities: CitySeries;
  historicalCityCompanions: CitySeries[];
}

export interface ReconciliationDecisionArtifact {
  schema_version: string;
  decision_set_id: string;
  status: string;
  summary: Record<string, unknown>;
  source_policies: Array<Record<string, unknown>>;
  place_clusters: Array<Record<string, unknown>>;
  city_identity_decisions: Array<Record<string, unknown>>;
  border_overlap_decisions: Array<Record<string, unknown>>;
  [key: string]: unknown;
}

declare const __ATLAS_SEPARATE_FILES__: Record<string, string[]>;
declare const __ATLAS_CITY_YEARS__: Record<string, number[]>;
const currentRelease = releases.current;
const pinnedRelease = typeof window === 'undefined' ? null : new URLSearchParams(window.location.search).get('release');
const availableReleases = new Set([currentRelease, ...releases.archives]);
const selectedRelease = pinnedRelease && availableReleases.has(pinnedRelease) ? pinnedRelease : currentRelease;
export const manifestUrl = `/atlas/releases/${selectedRelease}/manifest.json`;
const separateFiles = new Set(__ATLAS_SEPARATE_FILES__[selectedRelease]);

export function artifactUrl(file: string): string {
  const owner = import.meta.env.PROD && !separateFiles.has(file) ? currentRelease : selectedRelease;
  return `/atlas/releases/${owner}/${file}`;
}

async function sha256(bytes: BufferSource): Promise<string> {
  const digest = await crypto.subtle.digest('SHA-256', bytes);
  return Array.from(new Uint8Array(digest), byte => byte.toString(16).padStart(2, '0')).join('');
}

export function textChecksum(text: string): Promise<string> {
  return sha256(new TextEncoder().encode(text));
}

async function getJson<T>(url: string, expectedHash?: string, compressedTransport = false): Promise<T> {
  const response = await fetch(compressedTransport ? url + '.gzip' : url);
  if (!response.ok) throw new Error(`Could not load ${url} (${response.status})`);
  let bytes = await response.arrayBuffer();
  if (compressedTransport) {
    // Some hosts declare the sidecar as HTTP gzip, so fetch already returns GeoJSON bytes.
    const header = new Uint8Array(bytes, 0, Math.min(2, bytes.byteLength));
    if (header[0] === 0x1f && header[1] === 0x8b) {
      bytes = await new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer();
    }
  }
  if (expectedHash && await sha256(bytes) !== expectedHash) {
    throw new Error(`Artifact checksum mismatch: ${url}`);
  }
  const text = url.endsWith('.gzip')
    ? await new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'))).text()
    : new TextDecoder().decode(bytes);
  const parsed = JSON.parse(text);
  if (parsed.kind === 'condition_grid') return decodeConditionGrid(parsed as ConditionGrid) as T;
  if (parsed.kind === 'condition_evidence' || url.includes('/conditions/')) validateConditionDataset(parsed as ConditionDataset);
  return parsed as T;
}

let manifestRequest: Promise<AtlasReleaseManifest> | undefined;

export function loadReleaseManifest(): Promise<AtlasReleaseManifest> {
  if (pinnedRelease && !availableReleases.has(pinnedRelease)) {
    return Promise.reject(new Error(`This link pins Atlas release ${pinnedRelease}, which is unavailable in this build.`));
  }
  return manifestRequest ??= getJson<AtlasReleaseManifest>(manifestUrl).then(manifest => {
    if (manifest.release_id !== (pinnedRelease || currentRelease)) throw new Error('Release identity mismatch');
    validateAtlasReleaseManifest(manifest);
    return manifest;
  }).catch(error => {
    manifestRequest = undefined;
    throw error;
  });
}

export async function loadReleaseArtifact<T>(file: string): Promise<T> {
  const manifest = await loadReleaseManifest();
  const hash = manifest.artifacts[file]?.sha256;
  if (!hash) throw new Error(`No published checksum for ${file}`);
  return getJson<T>(artifactUrl(file), hash, import.meta.env.PROD && file.endsWith('.geojson'));
}

let baseRequest: Promise<ReleaseBase> | undefined;
export function loadReleaseBase(): Promise<ReleaseBase> {
  return baseRequest ??= readReleaseBase().catch(error => {
    baseRequest = undefined;
    throw error;
  });
}

async function readReleaseBase(): Promise<ReleaseBase> {
  const manifest = await loadReleaseManifest();
  const [entityPayload, geometry, population, historicalPopulation, historicalContext] = await Promise.all([
    loadReleaseArtifact<{ entities: AtlasEntity[] }>('entities.json'),
    loadReleaseArtifact<CountryFeatureCollection>('countries.geojson'),
    loadReleaseArtifact<PopulationDataset>('population.json'),
    loadReleaseArtifact<HistoricalPopulationDataset>(manifest.deep_time_population.data_file),
    loadReleaseArtifact<HistoricalContextIndex>(manifest.historical_context.index_file),
  ]);
  const citySeries = ({data_file}: { data_file: string }): CitySeries => ({
    data_file, years: __ATLAS_CITY_YEARS__[manifest.artifacts[data_file].sha256],
  });
  return {
    entities: entityPayload.entities,
    geometry,
    manifest,
    population,
    historicalPopulation,
    historicalContext,
    historicalCities: citySeries(manifest.historical_cities),
    historicalCityCompanions: (manifest.historical_city_companions ?? []).map(citySeries),
  };
}

const cityCache = new Map<string, Promise<HistoricalCityDataset>>();
export function loadCitySeries(manifest: AtlasReleaseManifest, file: string) {
  const cached = cityCache.get(file);
  if (cached) return cached;
  const request = loadReleaseArtifact<HistoricalCityDataset>(file).then(dataset => {
    const companion = manifest.historical_city_companions?.find(ref => ref.data_file === file);
    if (companion) validateHistoricalCityCompanionDataset(dataset, companion);
    return dataset;
  }).catch(error => { cityCache.delete(file); throw error; });
  cityCache.set(file, request);
  return request;
}

const laborCache = new Map<string, Promise<{ dictionary: LaborDictionary; dataset: LaborYearDataset }>>();

export function loadLaborYear(table: LaborTableReference, slice: LaborYearReference): Promise<{
  dictionary: LaborDictionary; dataset: LaborYearDataset;
}> {
  const key = `${table.source_release_id}:${slice.year}`;
  const existing = laborCache.get(key);
  if (existing) return existing;
  const pending = Promise.all([
    loadReleaseArtifact<LaborDictionary>(table.dictionary_file),
    loadReleaseArtifact<LaborYearDataset>(slice.data_file),
  ]).then(([dictionary, dataset]) => {
    validateLaborYearDataset(dataset, table, slice);
    return { dictionary, dataset };
  }).catch((error: unknown) => { laborCache.delete(key); throw error; });
  laborCache.set(key, pending);
  return pending;
}

const placeCache = new Map<string, Promise<Record<AncientPlaceDataset['kind'], AncientPlaceDataset>>>();

export function loadAncientPlaces(reference: AncientPlaceEvidenceReference): Promise<
  Record<AncientPlaceDataset['kind'], AncientPlaceDataset>
> {
  const existing = placeCache.get(reference.source_release_id);
  if (existing) return existing;
  const kinds = ['places', 'names', 'location_points'] as const;
  const pending = Promise.all(kinds.map((kind) =>
    loadReleaseArtifact<AncientPlaceDataset>(reference.files[kind].data_file).then((dataset) => {
      validateAncientPlaceDataset(dataset, reference, kind);
      return dataset;
    }),
  )).then(([places, names, location_points]) => ({ places, names, location_points }))
    .catch((error: unknown) => { placeCache.delete(reference.source_release_id); throw error; });
  placeCache.set(reference.source_release_id, pending);
  return pending;
}

const metricCache = new Map<string, Promise<MetricDataset>>();

export function loadMetricData(
  metricId: MvpMetricId,
  manifest: AtlasReleaseManifest,
  year?: number,
): Promise<MetricDataset> {
  const reference=manifest.condition_evidence?.find(c=>c.metric_id===metricId);
  const key=reference?.year_files ? `${metricId}@${year}` : metricId;
  const existing = metricCache.get(key);
  if (existing) return existing;
  const metric = manifest.metrics.find((candidate) => candidate.id === metricId);
  if (!metric) return Promise.reject(new Error(`Release does not define ${metricId}`));
  const file=(year!==undefined ? reference?.year_files?.[String(year)]?.data_file : undefined) ?? metric.data_file;
  // At most one grid year per measure stays cached; rapid slider changes never retain the entire raster archive.
  if(reference?.year_files) for(const k of metricCache.keys()) if(k.startsWith(`${metricId}@`) && k!==key) metricCache.delete(k);
  const pending = Promise.all([
    loadReleaseArtifact<MetricDataset>(file),
    metric.estimates_file ? loadReleaseArtifact<{ estimates: TemporalEstimate[] }>(metric.estimates_file) : null,
  ]).then(([dataset, estimates]) => ({ ...dataset, artifact_file:file, temporal_estimates: estimates?.estimates ?? [] })).catch((error: unknown) => {
    if (metricCache.get(key) === pending) metricCache.delete(key);
    throw error;
  });
  metricCache.set(key, pending);
  return pending;
}

export function downloadUrl(metric: PublishedMetric, manifest: AtlasReleaseManifest, year: number): string {
  const reference = manifest.condition_evidence?.find(r => r.metric_id === metric.id);
  const file = reference?.year_files?.[String(year)]?.download_file ?? metric.download_file;
  return artifactUrl(file);
}

export function historicalPopulationDownloadUrl(manifest: AtlasReleaseManifest): string {
  return artifactUrl(manifest.deep_time_population.download_file);
}

const surfaceCache = new Map<string, Promise<PopulationSurfaceDataset>>();

export function loadPopulationSurface(reference: PopulationSurfaceReference): Promise<PopulationSurfaceDataset> {
  const existing = surfaceCache.get(reference.data_file);
  if (existing) return existing;
  const pending = loadReleaseArtifact<PopulationSurfaceDataset>(reference.data_file)
    .then((dataset) => {
      validatePopulationSurfaceDataset(dataset, reference);
      return dataset;
    })
    .catch((error: unknown) => {
      if (surfaceCache.get(reference.data_file) === pending) surfaceCache.delete(reference.data_file);
      throw error;
    });
  surfaceCache.set(reference.data_file, pending);
  // Two endpoints per view; a small cache supports scrubbing without retaining
  // the full multi-century raster collection in browser memory.
  if (surfaceCache.size > 8) surfaceCache.delete(surfaceCache.keys().next().value!);
  return pending;
}

const economicCache = new Map<string, Promise<EconomicEvidenceDataset>>();

export function loadEconomicDataset(reference: EconomicDatasetReference): Promise<EconomicEvidenceDataset> {
  const existing = economicCache.get(reference.id);
  if (existing) return existing;
  const pending = loadReleaseArtifact<EconomicEvidenceDataset>(reference.data_file)
    .then((dataset) => {
      validateEconomicEvidenceDataset(dataset, reference);
      return dataset;
    })
    .catch((error: unknown) => {
      economicCache.delete(reference.id);
      throw error;
    });
  economicCache.set(reference.id, pending);
  return pending;
}

const institutionalCache = new Map<string, Promise<InstitutionalEvidenceDataset>>();

export function loadInstitutionalDataset(reference: InstitutionalDatasetReference): Promise<InstitutionalEvidenceDataset> {
  const existing = institutionalCache.get(reference.id);
  if (existing) return existing;
  const pending = loadReleaseArtifact<InstitutionalEvidenceDataset>(reference.data_file)
    .then((dataset) => {
      validateInstitutionalEvidenceDataset(dataset, reference);
      return dataset;
    })
    .catch((error: unknown) => {
      institutionalCache.delete(reference.id);
      throw error;
    });
  institutionalCache.set(reference.id, pending);
  return pending;
}

const conflictCache = new Map<string, Promise<ConflictEvidenceDataset>>();

export function loadConflictDataset(reference: ConflictDatasetReference): Promise<ConflictEvidenceDataset> {
  const existing = conflictCache.get(reference.source_release_id);
  if (existing) return existing;
  const pending = loadReleaseArtifact<ConflictEvidenceDataset>(reference.data_file)
    .then((dataset) => {
      validateConflictEvidenceDataset(dataset, reference);
      return dataset;
    })
    .catch((error: unknown) => {
      conflictCache.delete(reference.source_release_id);
      throw error;
    });
  conflictCache.set(reference.source_release_id, pending);
  return pending;
}

const conflictEventCache = new Map<string, Promise<ConflictEventRow[]>>();

export function loadConflictEventYear(
  reference: ConflictEventEvidenceReference,
  slice: ConflictEventYearReference,
): Promise<ConflictEventRow[]> {
  const cacheKey = `${reference.source_release_id}:${slice.year}`;
  const existing = conflictEventCache.get(cacheKey);
  if (existing) return existing;
  const pending = loadReleaseArtifact<ConflictEventYearDataset>(slice.data_file)
    .then((dataset) => {
      validateConflictEventYearDataset(dataset, reference, slice);
      return dataset.rows.map((row) => decodeConflictEventRow(row, slice.year));
    })
    .catch((error: unknown) => {
      conflictEventCache.delete(cacheKey);
      throw error;
    });
  conflictEventCache.set(cacheKey, pending);
  return pending;
}

let reconciliationCache: Promise<ReconciliationDecisionArtifact> | null = null;

export function loadReconciliationDecisions(
  manifest: AtlasReleaseManifest,
): Promise<ReconciliationDecisionArtifact> {
  if (reconciliationCache) return reconciliationCache;
  reconciliationCache = loadReleaseArtifact<ReconciliationDecisionArtifact>(
    manifest.reconciliation.data_file,
  ).then((artifact) => {
    if (artifact.decision_set_id !== manifest.reconciliation.decision_set_id) {
      throw new Error('Reconciliation artifact does not match the release manifest');
    }
    return artifact;
  }).catch((error: unknown) => {
    reconciliationCache = null;
    throw error;
  });
  return reconciliationCache;
}

const historicalSnapshotCache = new Map<string, Promise<HistoricalFeatureCollection>>();

export function loadHistoricalSnapshot(
  reference: HistoricalContextSnapshotReference,
): Promise<HistoricalFeatureCollection> {
  const existing = historicalSnapshotCache.get(reference.file);
  if (existing) return existing;
  const pending = loadReleaseArtifact<HistoricalFeatureCollection>(reference.file).catch(
    (error: unknown) => {
      historicalSnapshotCache.delete(reference.file);
      throw error;
    },
  );
  historicalSnapshotCache.set(reference.file, pending);
  return pending;
}
