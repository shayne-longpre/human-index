import { changeColor, rangeColor, rangeLabel, sensitivityLabel, sensitivityOf } from './scoreMap';
import { historicalPillarMarkers } from './pillarMarkers';
import { PillarExplorer } from './components/PillarExplorer';
import { povertyLabel } from './povertyEvidence';
import { pillarView } from './pillarView';
import { useCityPoints } from './useCityPoints';
import { projectPilotScenario, scenarioLabels, useProgressView, type Scenario } from './progress';
import { usePopulationCoverage } from './representation';
import { ConditionEvidence, evidencePoints } from './components/ConditionEvidence';
import {
  selectConditions,
  comparisonYear,
  aggregatePrevalence,
  atlasViewBundleFilename,
  buildEvidenceTimelineYears,
  createAtlasViewBundle,
  formatAstronomicalYear,
  nearestTimelineIndex,
  resolveHistoricalSnapshot,
  resolvePopulationSurface,
  interpolatePopulationSurface,
  validateAtlasViewBundle,
  type MvpMetricId,
  type LifeExpectancyDataset,
  type GdpPerCapitaDataset,
  type PopulationOutlookDataset,
  type PopulationSurfaceDataset,
} from '@atlas/contracts';
import { lazy, Suspense, useCallback, useEffect, useMemo, useState } from 'react';
import { DataTable } from './components/DataTable';
import { Inspector } from './components/Inspector';
import { HistoricalInspector } from './components/HistoricalInspector';
import { HistoricalPopulationTable } from './components/HistoricalPopulationTable';
import { HistoricalCityInspector } from './components/HistoricalCityInspector';
import { Legend } from './components/Legend';
import type { HistoricalCityPoint } from './components/MapView';
import { LifeExpectancyDistribution } from './components/LifeExpectancyDistribution';
import { PopulationBar } from './components/PopulationBar';
import { PopulationTimeline } from './components/PopulationTimeline';
import { PopulationOutlookSummary } from './components/PopulationOutlookSummary';
import { PopulationSurfacePanel, populationSurfaceName } from './components/PopulationSurfacePanel';
import { TerritorialCoverageSummary } from './components/TerritorialCoverageSummary';
import {
  downloadUrl,
  historicalPopulationDownloadUrl,
  loadHistoricalSnapshot,
  loadMetricData,
  loadPopulationSurface,
  loadReconciliationDecisions,
  loadReleaseBase,
  manifestUrl,
  artifactUrl,
  type HistoricalFeatureCollection,
  type HistoricalProperties,
  type MetricDataset,
  type ReleaseBase,
} from './data';
import { formatMetricValue, metricView } from './metricViews';
import { buildViewRows } from './viewRows';
import { downloadJson, gridExport } from './downloads';
import { ReleaseShell, ReleaseStatus } from './components/ReleaseShell';
import {
  atlasViewSearch,
  DEFAULT_MAP_CAMERA,
  normalizeAtlasMapCamera,
  parseAtlasViewState,
  type AtlasMapCamera,
  type AtlasUrlViewState,
} from './viewState';

const MapView = lazy(() => import('./components/MapView').then((module) => ({ default: module.MapView })));
const ProgressPanel = lazy(() => import('./components/ProgressPanel'));
export function AtlasPage() {
  const [release, setRelease] = useState<ReleaseBase | null>(null);
  const [metricDatasets, setMetricDatasets] = useState<Record<string, MetricDataset | undefined>>({});
  const [metricId, setMetricId] = useState<MvpMetricId>('population_total');
  const [year, setYear] = useState(2024);
  const [selectedCode, setSelectedCode] = useState<string | null>(null);
  const [selectedEvidenceId, setSelectedEvidenceId] = useState<string | null>(null);
  const [region, setRegion] = useState('');
  const [compareFrom, setCompareFrom] = useState<number | null>(null);
  const [scenario, setScenario] = useState<Scenario>('equal');
  const [coverageTile, setCoverageTile] = useState('');
  const [coverageKind, setCoverageKind] = useState('');
  const [coveragePlace, setCoveragePlace] = useState('');
  const [tableOpen, setTableOpen] = useState(false);
  const [playing, setPlaying] = useState(false);
  const [historicalEnabled, setHistoricalEnabled] = useState(true);
  const [citiesEnabled, setCitiesEnabled] = useState(true);
  const [surfaceSourceId, setSurfaceSourceId] = useState<string | null>(null);
  const [estimatesEnabled, setEstimatesEnabled] = useState(true);
  const [loadedPopulationSurface, setPopulationSurface] = useState<PopulationSurfaceDataset | null>(null);
  const populationSurface = metricId === 'population_total'
    && loadedPopulationSurface?.source_year === year
    && loadedPopulationSurface.source_release_id === surfaceSourceId
    && (!loadedPopulationSurface.interpolation || estimatesEnabled) ? loadedPopulationSurface : null;
  const [surfaceLoading, setSurfaceLoading] = useState(false);
  const [surfaceError, setSurfaceError] = useState<string | null>(null);
  const [selectedSurfaceCell, setSelectedSurfaceCell] = useState<PopulationSurfaceDataset['cells'][number] | null>(null);
  const [camera, setCamera] = useState<AtlasMapCamera>(DEFAULT_MAP_CAMERA);
  const [historicalSnapshot, setHistoricalSnapshot] = useState<HistoricalFeatureCollection | null>(null);
  const [historicalLoading, setHistoricalLoading] = useState(false);
  const [historicalError, setHistoricalError] = useState<string | null>(null);
  const [selectedHistorical, setSelectedHistorical] = useState<HistoricalProperties | null>(null);
  const [selectedCityPoint, setSelectedCityPoint] = useState<HistoricalCityPoint | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [metricError, setMetricError] = useState<string | null>(null);
  const [bundleStatus, setBundleStatus] = useState<'idle' | 'building' | 'downloaded' | 'error'>('idle');
  const [shareStatus, setShareStatus] = useState<'idle' | 'copied' | 'error'>('idle');
  const [reducedMotion, setReducedMotion] = useState(
    () => window.matchMedia('(prefers-reduced-motion: reduce)').matches,
  );

  useEffect(() => {
    const media = window.matchMedia('(prefers-reduced-motion: reduce)');
    const update = () => setReducedMotion(media.matches);
    media.addEventListener('change', update);
    return () => media.removeEventListener('change', update);
  }, []);

  useEffect(() => {
    if (reducedMotion) setPlaying(false);
  }, [reducedMotion]);

  const applyView = useCallback((view: AtlasUrlViewState) => {
    setMetricId(view.metricId);
    setYear(view.year);
    setSelectedCode(view.selectedCode);
    setSelectedEvidenceId(view.evidenceId ?? null);
    setCoverageTile(view.tile ?? '');
    setCoverageKind(view.evidenceType ?? '');
    setCoveragePlace(view.evidencePlace ?? '');
    setHistoricalEnabled(view.historicalEnabled);
    setCitiesEnabled(view.citiesEnabled);
    setSurfaceSourceId(view.surfaceSourceId);
    setEstimatesEnabled(view.estimatesEnabled !== false);
    setCamera(view.camera);
    setRegion(view.region ?? '');
    setCompareFrom(view.comparisonFrom ?? null);
    setScenario(view.scenario ?? 'equal');
  }, []);

  useEffect(() => {
    let active = true;
    loadReleaseBase()
      .then((loaded) => {
        if (!active) return;
        const releaseYears = buildEvidenceTimelineYears(
          loaded.manifest,
          loaded.historicalContext,
          loaded.historicalCities,
          loaded.historicalCityCompanions,
        );
        const initial = parseAtlasViewState(
          window.location.search,
          loaded.manifest,
          releaseYears,
          new Set(loaded.entities.map((entity) => entity.code)),
        );
        setRelease(loaded);
        applyView(initial);
        setMetricDatasets({ population_total: loaded.population });
      })
      .catch((cause: unknown) => {
        if (active) setError(cause instanceof Error ? cause.message : 'The release could not be loaded');
      });
    return () => { active = false; };
  }, [applyView]);

  const timelineYears = useMemo(
    () => release
      ? buildEvidenceTimelineYears(release.manifest, release.historicalContext, release.historicalCities, release.historicalCityCompanions)
      : [2024],
    [release],
  );

  useEffect(() => {
    if (!release) return;
    const restore = () => {
      try {
        const restored = parseAtlasViewState(
          window.location.search,
          release.manifest,
          timelineYears,
          new Set(release.entities.map((entity) => entity.code)),
        );
        applyView(restored);
        setError(null);
      } catch (cause: unknown) {
        setError(cause instanceof Error ? cause.message : 'The pinned view could not be restored');
      }
    };
    window.addEventListener('popstate', restore);
    return () => window.removeEventListener('popstate', restore);
  }, [applyView, release, timelineYears]);

  const pushViewHistory = useCallback(() => {
    if (release) window.history.pushState(null, '', window.location.href);
  }, [release]);

  const yearFiles = release?.manifest.condition_evidence?.find(c => c.metric_id === metricId)?.year_files;
  const metricDataKey = yearFiles ? `${metricId}@${year}` : metricId;
  useEffect(() => {
    setMetricError(null);
    if (!release || metricDatasets[metricDataKey]) return;
    let active = true;
    loadMetricData(metricId, release.manifest, year)
      .then((dataset) => {
        if (active) setMetricDatasets((current) => ({ ...Object.fromEntries(Object.entries(current).filter(([key])=>!key.startsWith(`${metricId}@`))), [metricDataKey]: dataset }));
      })
      .catch((cause: unknown) => {
        if (active) setMetricError(cause instanceof Error ? cause.message : `Could not load ${metricId}`);
      });
    return () => { active = false; };
  }, [metricDatasets, metricId, metricDataKey, release, year]);

  const historicalReference = useMemo(
    () => release ? resolveHistoricalSnapshot(release.historicalContext, year) : null,
    [release, year],
  );

  const surfaceSelection = useMemo(
    () => metricId === 'population_total' && surfaceSourceId && release
      ? resolvePopulationSurface(release.manifest, surfaceSourceId, year, estimatesEnabled)
      : null,
    [estimatesEnabled, metricId, release, surfaceSourceId, year],
  );
  const surfaceReference = surfaceSelection?.method === 'source' ? surfaceSelection.endpoints[0] : null;

  useEffect(() => {
    setSelectedSurfaceCell(null);
    setSurfaceError(null);
    setPopulationSurface(null);
    if (!surfaceSelection || !release) {
      setSurfaceLoading(false);
      return;
    }
    let active = true;
    setSurfaceLoading(true);
    const hashes = surfaceSelection.endpoints.map((endpoint) => release.manifest.artifacts[endpoint.data_file].sha256);
    Promise.all(surfaceSelection.endpoints.map(endpoint => loadPopulationSurface(endpoint)))
      .then((datasets) => {
        const dataset = surfaceSelection.method === 'source' ? datasets[0]
          : interpolatePopulationSurface(surfaceSelection, datasets[0], datasets[1], [hashes[0], hashes[1]]);
        if (active) setPopulationSurface(dataset);
      })
      .catch((cause: unknown) => {
        if (active) setSurfaceError(cause instanceof Error ? cause.message : 'Could not load population grid');
      })
      .finally(() => { if (active) setSurfaceLoading(false); });
    return () => { active = false; };
  }, [release, surfaceSelection]);

  useEffect(() => {
    setSelectedHistorical(null);
    setHistoricalError(null);
    if (!historicalEnabled || !historicalReference) {
      setHistoricalSnapshot(null);
      setHistoricalLoading(false);
      return;
    }
    let active = true;
    setHistoricalSnapshot(null);
    setHistoricalLoading(true);
    loadHistoricalSnapshot(historicalReference)
      .then((snapshot) => {
        if (active) setHistoricalSnapshot(snapshot);
      })
      .catch((cause: unknown) => {
        if (active) {
          setHistoricalError(cause instanceof Error ? cause.message : 'Could not load historical context');
        }
      })
      .finally(() => {
        if (active) setHistoricalLoading(false);
      });
    return () => { active = false; };
  }, [historicalEnabled, historicalReference]);

  const metric = useMemo(
    () => release?.manifest.metrics.find((candidate) => candidate.id === metricId) ?? null,
    [metricId, release],
  );
  const currentDataset = metricDatasets[metricDataKey];
  const publishedCondition = currentDataset && 'kind' in currentDataset && currentDataset.kind === 'condition_evidence' ? currentDataset : null;
  const publishedRows = useMemo(() => publishedCondition ? selectConditions(publishedCondition, year, estimatesEnabled) : [],
    [publishedCondition, year, estimatesEnabled]);
  const historicalPilot = metricId === 'condition:progress_pilot'
    && Boolean(release?.manifest.progress_pilot?.representation_file)
    && !metric?.available_years.includes(year);
  const coverage = usePopulationCoverage(
    release?.manifest, historicalPilot, year, coverageTile, estimatesEnabled, coverageKind, coveragePlace,
  );
  const isPilot = metricId === 'condition:progress_pilot';
  const progress = useProgressView(release?.manifest, isPilot, year, selectedEvidenceId, region, scenario, coverageTile, estimatesEnabled, coverage);
  const modernPilotYear = isPilot && Boolean(metric?.available_years.includes(year));
  const projection = useMemo(() => {
    if (!modernPilotYear || !publishedCondition || !release || !progress.pilot || !progress.modern) return null;
    return projectPilotScenario(publishedCondition, publishedRows, progress.pilot, release.manifest,
      year, scenario, progress.modern.summary.region);
  }, [modernPilotYear, publishedCondition, publishedRows, release, progress.pilot, progress.modern, year, scenario]);
  const node = release?.manifest.pillar_index?.nodes.find(n => n.metric_id === metricId);
  const historicBranch = Boolean(node && metric && year < metric.available_years[0]);
  const from = node && metric && compareFrom !== null ? comparisonYear(metric.available_years,year,compareFrom) : null;
  const pillar = useMemo(() => node && metric && release && publishedCondition
    ? pillarView(publishedCondition,publishedRows,year,from,region,metric.data_file,release.manifest.artifacts[metric.data_file].sha256,metric.available_years[0],estimatesEnabled)
    : null,[node,metric,release,publishedCondition,publishedRows,year,from,region,estimatesEnabled]);
  const conditionData = pillar?.dataset ?? projection ?? publishedCondition;
  const conditionRows = modernPilotYear ? projection?.observations ?? [] : pillar?.dataset.observations ?? publishedRows;
  // Keep the selected territorial support when the user scrubs time or changes mode.
  useEffect(() => {
    if (!node || !pillar || !selectedEvidenceId || !metric?.available_years.includes(year)) return;
    const match = /^(?:change:\d+:)?index:[a-z_]+:([A-Z0-9]{3}):\d+$/.exec(selectedEvidenceId);
    if (!match) return;
    const row = pillar.dataset.observations.find(r => r.support_id === match[1]);
    if (row?.id !== selectedEvidenceId) setSelectedEvidenceId(row?.id ?? null);
  }, [node, pillar, selectedEvidenceId, metric, year]);
  const conditionPoints = useMemo(() => {
    if (!conditionData) return [];
    return historicBranch ? historicalPillarMarkers(conditionData,conditionRows) : evidencePoints(conditionData,conditionRows);
  }, [conditionData, conditionRows, historicBranch]);
  const supported = conditionData ? conditionRows.some(r => r.status === 'known') : metric?.available_years.includes(year) ?? false;
  const rows = useMemo(
    () => release && metric ? buildViewRows(release, metric, currentDataset, year, estimatesEnabled) : [],
    [currentDataset, estimatesEnabled, metric, release, year],
  );
  useEffect(() => {
    if (!selectedCode || !metric) return;
    const selectionHasNoStatisticalMeaning = metric.id === 'population_total' && year < 1960;
    const selectionIsAbsentFromLoadedDataset = currentDataset
      ? !rows.some((row) => row.entity.code === selectedCode)
      : false;
    if (selectionHasNoStatisticalMeaning || selectionIsAbsentFromLoadedDataset) {
      setSelectedCode(null);
    }
  }, [currentDataset, metric, rows, selectedCode, year]);
  const valueByCode = useMemo(
    () => new Map(rows.filter((row) => row.displayCode !== null).map((row) => [row.displayCode ?? row.entity.code, row.metricValue])),
    [rows],
  );
  const valueLabelByCode = useMemo(
    () => new Map(rows.filter((row) => row.displayCode !== null).map((row) => [
      row.displayCode ?? row.entity.code,
      metric ? `${formatMetricValue(metric, row.metricValue)} · ${row.metricInterpolation ? 'Atlas interpolation' : 'source value'}` : '',
    ])), [metric, rows],
  );
  const mappedPillar = useMemo(() => {
    if (!pillar || !release || !metric?.available_years.includes(year)) return null;
    const placed = new Set(release.entities.filter(e => e.map_status === 'placed').map(e => e.code));
    return new Map(pillar.dataset.observations.filter(r => placed.has(r.support_id)).map(r => [r.support_id,r]));
  },[pillar,release,metric,year]);
  const mapValues = useMemo(() => mappedPillar ? new Map([...mappedPillar].map(([code,r])=>[code,r.value])) : valueByCode,[mappedPillar,valueByCode]);
  const pillarStyles = useMemo(() => mappedPillar && new Map([...mappedPillar].map(([code, r]) => [
    code, { partial: changeColor(r) ?? rangeColor(r), flip: Boolean(sensitivityOf(r)?.flips) }
  ])), [mappedPillar]);
  const mapLabels = useMemo(() => mappedPillar ? new Map([...mappedPillar].map(([code, r]) => {
    const range = rangeLabel(r);
    const label = r.value === null ? range ? 'Possible range · '+range+' points' : String(r.attributes.comparison_issue ?? 'Insufficient evidence')
      : r.value.toFixed(2)+' index points';
    return [code, [label+' · '+(from === null ? year : from+' → '+year), povertyLabel(r), sensitivityLabel(r)].filter(Boolean).join('\n')];
  })) : valueLabelByCode, [mappedPillar,from,year,valueLabelByCode]);
  const selectedRow = useMemo(
    () => rows.find((row) => row.entity.code === selectedCode) ?? null,
    [rows, selectedCode],
  );
  const populationSummary = useMemo(
    () => release?.population.summaries.find((summary) => summary.year === year) ?? null,
    [release, year],
  );
  const prevalenceSummary = useMemo(() => {
    if (metricId !== 'access_to_electricity' || !supported || !currentDataset) return null;
    return aggregatePrevalence(rows.map((row) => ({
      id: row.entity.code,
      population: row.population?.value ?? null,
      rate: row.metricValue === null ? null : row.metricValue / 100,
    })));
  }, [currentDataset, metricId, rows, supported]);
  const lifeExpectancySummary = useMemo(() => {
    if (metricId !== 'life_expectancy_at_birth' || currentDataset?.metric_id !== 'life_expectancy_at_birth') {
      return null;
    }
    return (currentDataset as LifeExpectancyDataset).summaries.find((summary) => summary.year === year) ?? null;
  }, [currentDataset, metricId, year]);
  const populationOutlookSummary = useMemo(() => {
    if (metricId !== 'population_outlook' || currentDataset?.metric_id !== 'population_outlook') return null;
    return (currentDataset as PopulationOutlookDataset).summaries.find((summary) => summary.year === year) ?? null;
  }, [currentDataset, metricId, year]);
  const gdpPerCapitaSummary = useMemo(() => {
    if (
      metricId !== 'gdp_per_capita_constant_2015_usd'
      || currentDataset?.metric_id !== 'gdp_per_capita_constant_2015_usd'
    ) return null;
    return (currentDataset as GdpPerCapitaDataset).summaries.find((summary) => summary.year === year) ?? null;
  }, [currentDataset, metricId, year]);
  const historicalPopulationObservation = useMemo(
    () => release?.historicalPopulation.observations.find((observation) => observation.year === year) ?? null,
    [release, year],
  );
  const cities = useCityPoints(release, year, citiesEnabled);
  const cityPoints = cities.points;

  const displayedSummary = useMemo(() => {
    if (!metric) return null;
    if (metric.id === 'population_total' && populationSurface) return {
        selected_population_surface: populationSurface.transformation,
        temporal_interpolation: populationSurface.interpolation ?? null,
        separate_world_bank_territorial_reference: populationSummary,
    };
    if (pillar) return pillar.summary;
    if (isPilot) return progress.summary;
    if (conditionData) return { known_records: conditionRows.filter(r => r.status === 'known').length, source_records: conditionRows.length, viewing_window_years: conditionData.default_window ?? 0, aggregation: 'none; source-specific records and period summaries' };
    if (!supported) return null;
    if ((currentDataset && 'kind' in currentDataset) || rows.some((row) => row.metricInterpolation)) return {
      known_supports: rows.filter((row) => row.metricValue !== null).length,
      interpolated_supports: rows.filter((row) => row.metricInterpolation).length,
      mapped_supports: rows.filter((row) => row.metricValue !== null && row.entity.map_status === 'placed').length,
      unknown_supports: rows.filter((row) => row.metricValue === null).length,
      aggregation: 'coverage_only_no_global_average',
    };
    if (metric.id === 'population_total') {
      return year < 1960 ? historicalPopulationObservation : populationSummary;
    }
    if (metric.id === 'population_outlook') return populationOutlookSummary;
    if (metric.id === 'life_expectancy_at_birth') return lifeExpectancySummary;
    if (metric.id === 'gdp_per_capita_constant_2015_usd') return gdpPerCapitaSummary;
    return prevalenceSummary && populationSummary
      ? { prevalence: prevalenceSummary, population_accounting: populationSummary }
      : null;
  }, [
    pillar, conditionData, conditionRows, isPilot, progress.summary,
    historicalPopulationObservation,
    gdpPerCapitaSummary,
    lifeExpectancySummary,
    metric,
    populationOutlookSummary,
    populationSummary,
    prevalenceSummary,
    supported,
    surfaceReference,
    populationSurface,
    currentDataset,
    rows,
    year,
  ]);

  const select = useCallback((code: string) => {
    pushViewHistory();
    setSelectedHistorical(null);
    setSelectedCityPoint(null);
    setSelectedCode(code);
  }, [pushViewHistory]);
  const selectHistorical = useCallback((properties: HistoricalProperties) => {
    setSelectedCode(null);
    setSelectedCityPoint(null);
    setSelectedHistorical(properties);
  }, []);
  const selectCity = useCallback((point: HistoricalCityPoint) => {
    setSelectedCode(null);
    setSelectedHistorical(null);
    setSelectedCityPoint(point);
  }, []);

  useEffect(() => {
    setSelectedCityPoint(null);
  }, [year]);
  const firstYear = timelineYears[0];
  const lastYear = timelineYears[timelineYears.length - 1];
  const timelineIndex = nearestTimelineIndex(timelineYears, year);

  const pinnedSearch = release ? atlasViewSearch(release.manifest, {
    evidenceId: isPilot && progress.modern
      ? (progress.modern.summary.code ? `pilot:${progress.modern.summary.code}:${year}` : null)
      : metricId.startsWith('condition:') ? selectedEvidenceId : null,
    tile: isPilot && !metric?.available_years.includes(year) ? coverageTile : '',
    comparisonFrom: from ?? undefined,
    region: node && metric?.available_years.includes(year) ? pillar?.summary.region ?? region : isPilot && metric?.available_years.includes(year) ? progress.modern?.summary.region ?? region : '',
    scenario: isPilot && metric?.available_years.includes(year) ? scenario : 'equal',
    evidenceType: historicalPilot ? (coverage.data ? coverage.kind : coverageKind) : '',
    evidencePlace: historicalPilot ? coveragePlace : '',
    metricId,
    year,
    selectedCode,
    historicalEnabled,
    citiesEnabled,
    surfaceSourceId,
    estimatesEnabled,
    scaleMode: 'published',
    camera,
  }) : '';

  useEffect(() => {
    if (pinnedSearch) {
      window.history.replaceState(null, '', window.location.pathname + pinnedSearch + window.location.hash);
    }
  }, [pinnedSearch]);

  useEffect(() => {
    setBundleStatus('idle');
    setShareStatus('idle');
  }, [pinnedSearch]);

  const awaitingEvidence = !currentDataset || cities.loading || Boolean(cities.error) || Boolean(surfaceSelection && !populationSurface)
    || Boolean(historicalEnabled && historicalReference && historicalSnapshot?.atlas_year !== historicalReference.atlas_year)
    || Boolean(isPilot && !progress.summary) || (modernPilotYear && !projection);
  const downloadViewBundle = useCallback(async () => {
    if (!release || !metric || awaitingEvidence) return;
    setBundleStatus('building');
    try {
      const decisions = await loadReconciliationDecisions(release.manifest);
      const bundle = createAtlasViewBundle({
        manifest: release.manifest,
        metric,
        requestedYear: year,
        metricSupported: supported,
        selectedSupportCode: selectedCode,
        historicalBordersEnabled: historicalEnabled,
        historicalCitiesEnabled: citiesEnabled,
        populationSurfaceSourceId: metric.id === 'population_total' ? surfaceSourceId : null,
        populationSurface: surfaceReference,
        derivedPopulationSurface: populationSurface?.interpolation ? await gridExport(populationSurface) : undefined,
        estimatesEnabled,
        camera: normalizeAtlasMapCamera(camera),
        effectiveMetricYear: conditionData ? null : supported ? year : null,
        historicalSnapshot: historicalEnabled ? historicalReference : null,
        historicalCityEffectiveYear: citiesEnabled && cityPoints.length > 0 ? year : null,
        pinnedQuery: pinnedSearch,
        rows: metric.id === 'population_total' && year < 1960 ? [] : rows,
        displayedSummary,
        historicalPopulationObservation: metric.id === 'population_total'
          ? historicalPopulationObservation
          : null,
        historicalCities: citiesEnabled ? cityPoints : [],
        selectedHistoricalFeatureId: selectedHistorical?.source_feature_id ?? null,
        selectedHistoricalCityId: selectedCityPoint?.city.id ?? null,
        reconciliationDecisions: decisions,
      });
      if (conditionData) { const supportIds=new Set(conditionRows.map(r=>r.support_id)); bundle.condition_evidence = { dataset_metric_id: conditionData.metric_id, viewing_window_years: conditionData.default_window ?? 0, observations: conditionRows, supports: conditionData.supports.filter(s => supportIds.has(s.id)), sources: conditionData.sources, transform: conditionData.transform, artifact_file:conditionData.artifact_file ?? metric.data_file, artifact_sha256: release.manifest.artifacts[conditionData.artifact_file ?? metric.data_file].sha256 }; }
      if (projection || pillar) bundle.interpretation.safe_summary = conditionData!.definition;
      if (historicalPilot) {
        if (!coverage.data) throw new Error('Historical population records are still loading');
        const file = release.manifest.progress_pilot!.representation_file!;
        bundle.historical_representation = {
          file, sha256: release.manifest.artifacts[file].sha256, region: coverageTile,
          filters: {type: coverage.kind, place: coverage.place}, records: coverage.cases,
        };
      }
      validateAtlasViewBundle(bundle);
      downloadJson(bundle, atlasViewBundleFilename(bundle));
      setBundleStatus('downloaded');
    } catch {
      setBundleStatus('error');
    }
  }, [
    awaitingEvidence, projection, pillar, conditionData, conditionRows, historicalPilot, coverage.data, coverage.cases, coverage.kind, coverage.place, coverageTile,
    camera,
    citiesEnabled,
    cityPoints,
    displayedSummary,
    estimatesEnabled,
    populationSurface,
    historicalEnabled,
    historicalPopulationObservation,
    historicalReference,
    metric,
    pinnedSearch,
    release,
    rows,
    selectedCityPoint,
    selectedCode,
    selectedHistorical,
    surfaceSourceId,
    surfaceReference,
    surfaceSelection,
    supported,
    year,
  ]);

  const copyPinnedLink = useCallback(async () => {
    if (!release) return;
    try {
      await navigator.clipboard.writeText(`${window.location.origin}${window.location.pathname}${pinnedSearch}`);
      setShareStatus('copied');
    } catch {
      setShareStatus('error');
    }
  }, [pinnedSearch, release]);

  useEffect(() => {
    if (!playing) return;
    const timer = window.setInterval(() => {
      setYear((current) => {
        const next = timelineYears.find((candidate) => candidate > current);
        return next ?? timelineYears[0];
      });
    }, 700);
    return () => window.clearInterval(timer);
  }, [playing, timelineYears]);

  if (error || !release || !metric) return <ReleaseStatus error={error}/>;

  const presentation = from === null ? metric : {...metric, unit:'index-point change', display_scale:{...metric.display_scale,fixed_domain:[-100,100] as [number,number]}};
  const view = metricView(presentation);
  function navigate(id:MvpMetricId, targetYear?:number) {
    pushViewHistory(); setPlaying(false); setMetricId(id);
    const support = pillar?.dataset.observations.find(r=>r.id===selectedEvidenceId)?.support_id;
    const target=release?.manifest.pillar_index?.nodes.find(n=>n.metric_id===id);
    if(target && support && metric?.available_years.includes(year) && targetYear===undefined){
      const base='index:'+id.slice('condition:index_'.length)+':'+support+':'+year;
      setSelectedEvidenceId(from===null?base:'change:'+from+':'+base);
    } else setSelectedEvidenceId(null);
    if(!target) { setCompareFrom(null); setRegion(''); }
    if(targetYear!==undefined) setYear(targetYear);
  }
  const nearestYear = metric.available_years.reduce((nearest, candidate) =>
    Math.abs(candidate - year) < Math.abs(nearest - year) ? candidate : nearest,
  );
  const deepTimePopulation = metric.id === 'population_total' && year < 1960;
  const download = surfaceReference
    ? artifactUrl(surfaceReference.download_file)
    : deepTimePopulation
      ? historicalPopulationDownloadUrl(release.manifest)
      : downloadUrl(metric, release.manifest, year);
  const dateMagnitude = year <= 0 ? 1 - year : year;
  const dateEra = year <= 0 ? 'BCE' : 'CE';

  return (
    <ReleaseShell manifest={release.manifest} atlasUrl={pinnedSearch} active="atlas">
      <main id="main-content" tabIndex={-1}>
        <section className="hero-copy">
          <div>
            <span className="eyebrow">A measured view of our shared world</span>
            <h1>Where people lived.<br />What the evidence can tell us.</h1>
          </div>
          {release.manifest.progress_pilot?.representation_file ? <p>Explore where people lived and what we can measure about their lives. <span className="atlas-entry-links"><a href={`?metric=${release.manifest.pillar_index?.root ?? "condition:progress_pilot"}&year=2023&release=${release.manifest.release_id}`}>{release.manifest.pillar_index ? "Three-pillar Human Progress Index" : "Human Progress pilot"} ↗</a><a href={release.manifest.pillar_index?.validation_file ? `?page=sources&release=${release.manifest.release_id}#index-validation` : `?metric=condition:progress_pilot&year=-4999&release=${release.manifest.release_id}#index-breakdown`}>{release.manifest.pillar_index?.validation_file ? '30 case studies' : 'Historical case studies'} ↗</a></span></p> : <p>
            Explore population through deep time, changing political maps, economic conditions, health,
            voting eligibility and religion policy. Source evidence and Atlas estimates stay visibly distinct.
          </p>}
        </section>

          {node && <PillarExplorer manifest={release.manifest} node={node} year={year} from={from} view={pillar} selected={selectedEvidenceId} navigate={navigate}
            setFrom={v=>{pushViewHistory(); setCompareFrom(v);}}
            setRegion={v=>{pushViewHistory();setRegion(v);setSelectedEvidenceId(null);}}/>}
        <section className="atlas-stage" aria-label="Interactive atlas">
          <div className="stage-toolbar">
            <div className="metric-picker" aria-label="Metric">
              <label><span className="control-label">Measure</span>
                <select aria-label="Measure" value={metric.id} onChange={(event) => {
                  navigate(event.target.value as MvpMetricId);
                }}>
                  <optgroup label="Core Atlas signals">{release.manifest.metrics.filter(c => !c.id.startsWith('condition:')).map(c => <option key={c.id} value={c.id}>{c.label}</option>)}</optgroup>
                  {Object.entries({index:'Human Progress',health:'Health and nutrition',education:'Education and learning',economics:'Food and resources',rights:'Rights and institutions',basic_services:'Basic services',population:'Population context',conflict:'Conflict',religious_context:'Religious context'}).map(([domain,label]) => <optgroup key={domain} label={`${label} · source evidence`}>{(release.manifest.condition_evidence ?? []).filter(c => c.domain === domain).map(c => <option key={c.metric_id} value={c.metric_id}>{c.label}</option>)}</optgroup>)}
                </select>
              </label>
              <small>{historicBranch ? "Historical source evidence · " : ""}{node ? "Territorial scores " : ""}{formatAstronomicalYear(metric.available_years[0])}–{formatAstronomicalYear(metric.available_years.at(-1) ?? metric.available_years[0])} · source coverage varies by place</small>
            </div>
            <div className="context-controls">
              <button
                type="button"
                className={historicalEnabled ? 'context-toggle context-toggle-active' : 'context-toggle'}
                aria-pressed={historicalEnabled}
                onClick={() => {
                  pushViewHistory();
                  setHistoricalEnabled((enabled) => !enabled);
                  setSelectedHistorical(null);
                }}
              >
                <span className="release-dot" aria-hidden="true" />
                Historical borders & names
              </button>
              <button
                type="button"
                className={citiesEnabled ? 'context-toggle context-toggle-active' : 'context-toggle'}
                aria-pressed={citiesEnabled}
                onClick={() => {
                  pushViewHistory();
                  setCitiesEnabled((enabled) => !enabled);
                  setSelectedCityPoint(null);
                }}
              >
                <span className="city-dot" aria-hidden="true" />
                City estimates
              </button>
              <div className="release-badge">
                <span className="release-dot" aria-hidden="true" />
                {pillar?.summary.poverty_inputs ? ((pillar.summary.poverty_inputs.interpolated + pillar.summary.poverty_inputs.provider) ? 'Poverty · surveys + estimates' : 'Poverty · survey years') : 'Genuine source data'}
              </div>
            </div>
          </div>

          <Suspense fallback={<div className="map-loading" role="status"><span className="loading-mark" aria-hidden="true" />Loading map renderer…</div>}>
            <MapView
              evidencePoints={historicalPilot ? coverage.points : conditionPoints}
              onEvidenceSelect={(id) => { setSelectedEvidenceId(id); document.getElementById(metric.id === 'condition:progress_pilot' ? 'index-breakdown' : 'condition-title')?.scrollIntoView({ block: 'start' }); }}
              geometry={release.geometry}
              metricId={metric.id}
              metricLabel={metric.label}
              metricDomain={presentation.display_scale.fixed_domain}
              year={year}
              valueByCode={mapValues}
              valueLabelByCode={mapLabels}
              pillarStyles={pillarStyles}
              loading={!currentDataset || (modernPilotYear && !projection && !progress.error)}
              historicalSnapshot={historicalSnapshot}
              historicalLoading={historicalLoading}
              historicalEnabled={historicalEnabled}
              cityPoints={cityPoints}
              citiesEnabled={citiesEnabled}
              selectedCityId={selectedCityPoint?.city.id ?? null}
              selectedHistoricalId={selectedHistorical?.source_feature_id ?? null}
              populationSurface={populationSurface}
              populationSurfaceLabel={populationSurfaceName(surfaceSourceId)}
              selectedSurfaceCell={selectedSurfaceCell}
              onSurfaceSelect={(cell) => setSelectedSurfaceCell(cell)}
              caption={populationSurface ? populationSurface.interpolation ? 'Atlas interpolation between HYDE model snapshots' : 'Source-native modeled population grid' : deepTimePopulation ? 'Global population estimate only' : modernPilotYear ? `Territory scores · ${scenarioLabels[scenario]}` : historicBranch ? 'Historical evidence · study or polity location' : node ? (from === null ? 'Territorial index level' : 'Territorial change · '+from+' → '+year) : view.mapCaption}
              caution={populationSurface ? 'Columns mark 1° bins; no population is assigned to political borders.' : deepTimePopulation ? 'No historical population is assigned to these polities.' : modernPilotYear ? 'Color shows the selected score on a fixed 0–100 scale. Gray indicates incomplete evidence.' : node ? historicBranch ? 'Each marker retains the date and scope of the original evidence.' : 'Blue territories have partial evidence. Select one for the possible range.' : view.mapCaution}
              selectedCode={selectedRow?.displayCode ?? selectedCode}
              onSelect={(code) => mappedPillar ? setSelectedEvidenceId(mappedPillar.get(code)?.id ?? null) : select(rows.find((row) => (row.displayCode ?? row.entity.code) === code)?.entity.code ?? code)}
              onHistoricalSelect={selectHistorical}
              onCitySelect={selectCity}
              camera={camera}
              resetCamera={DEFAULT_MAP_CAMERA}
              onCameraChange={(nextCamera) => setCamera(normalizeAtlasMapCamera(nextCamera))}
            />
          </Suspense>
          {historicBranch ? <div className="legend" aria-label="Historical evidence by pillar"><div className="legend-heading">Historical evidence by pillar</div><div className="pillar-key"><span>Rights</span><span>Material conditions</span><span>Quality of life</span>{node?.historical_metrics.includes('condition:development_bounds') && <span>Possible index range</span>}</div><small>Rings share a location · gray means unresolved</small></div> : historicalPilot ? <div className="legend" aria-label="Historical evidence locations"><div className="legend-heading">Historical evidence</div><div className="legend-unknown"><i className="coverage-marker"/> Dated reference location · select to inspect</div></div> : <Legend metric={presentation} robustness={Boolean(node?.metric_id === release.manifest.pillar_index?.root && from !== null && release.manifest.pillar_index?.validation_file)} partial={Boolean(pillar?.summary.partial && !historicBranch)} flips={Boolean(pillar?.summary.flips)} hasBounds={conditionPoints.some(point => point.boundsOnly)} unavailable={deepTimePopulation} surface={populationSurface !== null} />}

          <div className="date-display" aria-label={`Requested date ${formatAstronomicalYear(year)}`}>
            <span>Requested date</span>
            <strong>{dateMagnitude}</strong>
            <em>{dateEra}</em>
          </div>

          <Inspector
            row={deepTimePopulation ? null : selectedRow}
            metric={metric}
            manifest={release.manifest}
            onClose={() => setSelectedCode(null)}
          />
          <HistoricalInspector
            feature={selectedHistorical}
            snapshotYear={historicalSnapshot?.atlas_year ?? null}
            onClose={() => setSelectedHistorical(null)}
          />
          <HistoricalCityInspector
            city={selectedCityPoint?.city ?? null}
            observation={selectedCityPoint?.observation ?? null}
            onClose={() => setSelectedCityPoint(null)}
          />
        </section>

        {metric.id === 'population_total' ? <PopulationSurfacePanel
          manifest={release.manifest}
          year={year}
          sourceId={surfaceSourceId}
          onSourceChange={(id) => { pushViewHistory(); setSurfaceSourceId(id); }}
          reference={surfaceReference}
          selection={surfaceSelection}
          dataset={populationSurface}
          loading={surfaceLoading}
          error={surfaceError}
          selectedCell={selectedSurfaceCell}
        /> : null}

        <section className="time-panel" aria-labelledby="time-title">
          <div className="time-heading">
            <div>
              <span className="eyebrow">One requested date · independent evidence layers</span>
              <h2 id="time-title">Time</h2>
            </div>
            <div className="year-controls">
              <button
                type="button"
                disabled={reducedMotion}
                aria-describedby={reducedMotion ? 'reduced-motion-note' : undefined}
                onClick={() => setPlaying((current) => !current)}
              >
                {playing ? 'Pause' : 'Play'}
              </button>
              {reducedMotion ? <span id="reduced-motion-note" className="motion-note">Playback off: reduced motion</span> : null}
              <label className="year-entry">
                <span>Requested date</span>
                <span className="era-entry">
                  <input
                    type="number"
                    min="1"
                    value={dateMagnitude}
                    onChange={(event) => {
                      const magnitude = Math.max(1, Math.round(Number(event.target.value)));
                      setYear(dateEra === 'BCE' ? 1 - magnitude : magnitude);
                    }}
                    aria-label="Requested year number"
                  />
                  <select
                    value={dateEra}
                    onChange={(event) => setYear(event.target.value === 'BCE' ? 1 - dateMagnitude : dateMagnitude)}
                    aria-label="Requested era"
                  >
                    <option>BCE</option>
                    <option>CE</option>
                  </select>
                </span>
              </label>
            </div>
          </div>
          <input
            className="timeline-range"
            type="range"
            min="0"
            max={timelineYears.length - 1}
            step="1"
            value={timelineIndex}
            onChange={(event) => {
              setPlaying(false);
              setYear(timelineYears[Number(event.target.value)]);
            }}
            aria-label={`Date, ${formatAstronomicalYear(year)}`}
          />
          <div className="timeline-labels" aria-hidden="true">
            <span>{formatAstronomicalYear(firstYear)}</span>
            <strong>{formatAstronomicalYear(year)}</strong>
            <span>{formatAstronomicalYear(lastYear)}</span>
          </div>
          <p>
            One requested date drives independent layers. Slider steps follow source cadence; enter any year in the date box.
            HYDE can estimate between its model snapshots;
            eligible continuous measures can fill short internal gaps. Categories and city estimates use source dates.
            Political context uses the latest published snapshot within Cliopatria coverage.
          </p>
          <label className="estimate-toggle">
            <input id="atlas-estimates" type="checkbox" checked={estimatesEnabled} onChange={(event) => { pushViewHistory(); setEstimatesEnabled(event.target.checked); }} />
            {node?.score_coverage?.provider !== undefined ? 'Include Atlas interpolation and World Bank reference-year levels' : 'Include bounded Atlas estimates between source dates'}
          </label>
          <p className="scope-note">{(historicalPilot || metric.id === 'condition:clio_life_population' || metric.id === 'condition:life_band_inference') ? 'Disabling estimates hides records that use temporal interpolation for residents or a lifespan band. Study-period summaries retain their original dating.' : node?.score_coverage?.survey !== undefined ? 'Disabling estimates requires survey-year poverty depth for each score and both dates of a change.' : metric.interpolation_policy?.note ?? 'Survey-based poverty and inequality series retain their source dates. HYDE count interpolation preserves totals and does not reconstruct intervening events.'}</p>
          <div className={metric.id === 'population_total' ? 'layer-date-grid layer-date-grid-four' : 'layer-date-grid'} aria-label="Effective evidence dates">
            <article className={supported || (historicalPilot && coverage.cases.length) ? 'layer-date-available' : 'layer-date-unavailable'}>
              <span>{historicalPilot ? 'Historical population evidence' : 'Selected measure'}</span>
            <strong>
              {historicalPilot ? (coverage.data ? `${coverage.cases.length} population records in view` : 'Loading evidence…') : supported
                ? conditionData ? `${conditionRows.length} source records in view` : `${populationOutlookSummary?.evidence_state === 'medium_projection'
                    ? 'Medium projection'
                    : populationOutlookSummary ? 'Estimate' : rows.some((row) => row.metricInterpolation) ? 'Includes interpolation' : 'Source date'} · ${formatAstronomicalYear(year)}`
                : 'No exact observation'}
            </strong>
              <small>{historicalPilot ? 'Source periods and reference locations' : `${metric.label} · ${metric.available_years.length} published dates`}</small>
            </article>
            {metric.id === 'population_total' ? <article className={surfaceSelection && !surfaceError ? 'layer-date-available' : 'layer-date-unavailable'}>
              <span>Population grid</span>
              <strong>{!surfaceSourceId ? 'Layer hidden' : surfaceError ? 'Grid unavailable' : surfaceSelection ? `${surfaceSelection.method === 'source' ? 'Source snapshot' : 'Interpolated'} · ${formatAstronomicalYear(year)}` : 'No eligible grid'}</strong>
              <small>{populationSurfaceName(surfaceSourceId)}</small>
            </article> : null}
            <article className={historicalEnabled && historicalReference && !historicalError ? 'layer-date-available' : 'layer-date-unavailable'}>
              <span>Political context</span>
              <strong>
                {!historicalEnabled
                  ? 'Layer hidden'
                  : historicalError
                    ? 'Boundary unavailable'
                  : historicalReference
                    ? `Effective · ${formatAstronomicalYear(historicalReference.atlas_year)}`
                    : 'Outside source coverage'}
              </strong>
              <small>{historicalError ?? (historicalReference ? `${historicalReference.feature_count} published polity features` : 'Cliopatria · 3400 BCE–2024 CE')}</small>
            </article>
            <article className={citiesEnabled && cityPoints.length ? 'layer-date-available' : 'layer-date-unavailable'}>
              <span>Historical cities</span>
              <strong>
                {!citiesEnabled ? 'Layer hidden' : cities.error ? 'City evidence unavailable' : cities.loading ? 'Loading city evidence…' : cityPoints.length ? `Exact · ${formatAstronomicalYear(year)}` : 'No exact observation'}
              </strong>
              <small>{cities.error ?? (cityPoints.length ? `${cityPoints.length} source-specific city estimates` : 'Reba city series · exact dates only')}</small>
            </article>
          </div>
          {!supported ? (
            <div className="unsupported-year" role="status">
              <span>{surfaceSelection
                ? `The territorial ${metric.label.toLowerCase()} series has no observation for ${formatAstronomicalYear(year)}; the selected grid is separate modeled population evidence.`
                : historicalPilot ? "The four-domain score covers 2012–2023. Historical population records for the selected date appear below." : conditionData ? `${metric.label} has no known value for ${formatAstronomicalYear(year)}; uncertain or missing source records remain in the table.` : `${metric.label} has no published observation for ${formatAstronomicalYear(year)}.`}</span>
              <button type="button" onClick={() => { pushViewHistory(); setYear(nearestYear); }}>
                Show {formatAstronomicalYear(nearestYear)}
              </button>
            </div>
          ) : null}
        </section>

        {metric.id === 'condition:progress_pilot' && release.manifest.progress_pilot && (
          <Suspense fallback={<p>Loading index…</p>}>
            <ProgressPanel view={progress} setScenario={value => { pushViewHistory(); setScenario(value); }} setRegion={value => { pushViewHistory(); setRegion(value); }} manifest={release.manifest} year={year} selected={selectedEvidenceId}
              onSelect={setSelectedEvidenceId} tile={coverageTile} setTile={setCoverageTile}
              coverage={coverage} setCoverageKind={setCoverageKind} setCoveragePlace={setCoveragePlace}/>
          </Suspense>
        )}
        {conditionData ? !historicalPilot && <ConditionEvidence key={metric.id} data={conditionData} rows={conditionRows} year={year} selectedId={selectedEvidenceId} onSelect={setSelectedEvidenceId} /> : metric.id === 'population_total' ? (
          <PopulationTimeline
            summaries={release.population.summaries}
            historical={release.historicalPopulation}
            historicalDownload={historicalPopulationDownloadUrl(release.manifest)}
            year={year}
            entityCount={release.entities.length}
            surfaceReferences={release.manifest.population_surfaces.snapshots}
            selectedSurfaceSourceId={surfaceSourceId}
            surfaceDataset={populationSurface}
          />
        ) : (currentDataset && 'kind' in currentDataset) || rows.some((row) => row.metricInterpolation) ? (
          <section className="population-panel" aria-live="polite">
            <span className="eyebrow">Evidence coverage · {formatAstronomicalYear(year)}</span>
            <h2>{rows.filter((row) => row.metricValue !== null).length} of {rows.length} source supports have values</h2>
            <p>{rows.filter((row) => row.metricInterpolation).length} Atlas interpolations · {rows.filter((row) => row.metricValue !== null && row.entity.map_status === 'placed').length} placed on modern reference outlines.
              {' '}All supports remain in the evidence table. No global average is constructed.</p>
          </section>
        ) : metric.id === 'population_outlook' && populationOutlookSummary ? (
          <PopulationOutlookSummary summary={populationOutlookSummary} />
        ) : metric.id === 'life_expectancy_at_birth' && lifeExpectancySummary ? (
          <LifeExpectancyDistribution summary={lifeExpectancySummary} metric={metric} />
        ) : metric.id === 'gdp_per_capita_constant_2015_usd' && gdpPerCapitaSummary ? (
          <TerritorialCoverageSummary summary={gdpPerCapitaSummary} />
        ) : prevalenceSummary && populationSummary ? (
          <PopulationBar
            summary={prevalenceSummary}
            year={year}
            unplacedPopulation={populationSummary.unplaced_population}
          />
        ) : (
          <section className="population-panel unavailable-summary" aria-live="polite">
            <span className="eyebrow">Population accounting</span>
            <h2>{metricError ?? (currentDataset ? 'Choose a supported year to calculate this view.' : 'Loading metric observations…')}</h2>
          </section>
        )}

        <section className="method-strip" id="sources" aria-labelledby="method-title">
          <div>
            <span className="eyebrow">What this view means</span>
            <h2 id="method-title">{populationSurface
              ? `${populationSurfaceName(surfaceSourceId)} ${formatAstronomicalYear(year)} ${populationSurface.interpolation ? 'interpolated' : 'modeled'} population is displayed in one-degree bins.`
              : pillar?.dataset.definition ?? projection?.definition ?? metric.safe_summary}</h2>
          </div>
          <p>
            {populationSurface
              ? 'The grid is a separately sourced population reconstruction. Color shows people per 1° bin and height shows people divided by full-bin geodesic area. The country series, historical polities, and grid are not joined or added.'
              : projection?.definition ?? metric.definition} {populationSurface
              ? 'The physical source total, bin total, outside-grid residual, and original raster checksum are recorded in the release.'
              : deepTimePopulation
              ? 'Historical values use world support only; political geometry is a separate context layer.'
              : metric.id === 'population_outlook'
                ? 'Values remain on the source-native UN Country/Area support; modern display geometry is only a visual placement.'
                : 'Values retain the source’s statistical coding units; modern outlines are reference geometry.'}
            {' '}This view must not be interpreted as {populationSurface
              ? 'exact residential locations, population assigned to historical polities, or measured local settlement density'
              : metric.prohibited_interpretations.join(', ')}.
          </p>
          <div className="method-actions">
            <a className="primary-action" href={download} download>
              Download {yearFiles && !yearFiles[String(year)] ? 'grid coverage audit' : surfaceReference ? 'selected grid bins' : deepTimePopulation ? 'historical world estimates' : node ? 'published levels and evidence' : modernPilotYear ? 'published equal-weight series' : 'source series'} · {download.endsWith('.json') ? 'JSON' : /\.(gz|gzip)$/.test(download) ? 'CSV.gz' : 'CSV'}
            </a>
            {metric.estimates_file ? <a className="secondary-link" href={artifactUrl(metric.estimates_file)} download>
              Download all Atlas estimates and endpoint lineage · JSON
            </a> : null}
            <button
              type="button"
              className="secondary-action"
              disabled={bundleStatus === 'building' || awaitingEvidence}
              onClick={() => { void downloadViewBundle(); }}
            >
              {bundleStatus === 'building' ? 'Building exact-view bundle…' : 'Download this exact view · JSON'}
            </button>
            <button type="button" className="secondary-action" onClick={() => { void copyPinnedLink(); }}>
              Copy pinned view link
            </button>
            {!conditionData && <button type="button" className="secondary-action" onClick={() => setTableOpen((open) => !open)}>
              {tableOpen ? 'Hide evidence table' : 'Open evidence table'}
            </button>}
            <a className="manifest-action" href={manifestUrl} target="_blank" rel="noreferrer">
              Open release manifest ↗
            </a>
            <span className="view-action-status" aria-live="polite">
              {bundleStatus === 'downloaded'
                ? 'Exact-view bundle downloaded.'
                : bundleStatus === 'error'
                  ? 'The exact-view bundle could not be built.'
                  : shareStatus === 'copied'
                    ? 'Pinned link copied.'
                    : shareStatus === 'error'
                      ? 'Clipboard unavailable; copy the pinned browser URL.'
                      : 'Release, dates, layers, scale, camera, evidence, and decisions are pinned.'}
            </span>
          </div>
          <details className="release-citations">
            <summary>All release citations (not all used in this view)</summary>
            <div className="source-list">
              {release.manifest.citations.map((citation) => (
                <a key={citation.url} href={citation.url} target="_blank" rel="noreferrer">
                  <span>{citation.label}</span>
                  <small>{citation.license} ↗</small>
                </a>
              ))}
            </div>
          </details>
        </section>

        {tableOpen && !conditionData ? (
          deepTimePopulation ? (
            <HistoricalPopulationTable
              observation={release.historicalPopulation.observations.find((observation) => observation.year === year) ?? null}
              historicalSnapshot={historicalSnapshot}
              cityPoints={cityPoints}
              populationArtifactSha256={release.manifest.artifacts[release.manifest.deep_time_population.data_file].sha256}
            />
          ) : <DataTable rows={rows} metric={metric} onSelect={select} />
        ) : null}
      </main>
    </ReleaseShell>
  );
}
