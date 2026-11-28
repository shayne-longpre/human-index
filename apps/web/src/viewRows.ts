import type {
  PopulationOutlookDataset,
  PublishedMetric,
  ViewRow,
} from '@atlas/contracts';
import type { MetricDataset, ReleaseBase } from './data';

// This join is intentionally independent of map geometry and camera state.
export function buildViewRows(
  release: ReleaseBase,
  metric: PublishedMetric,
  dataset: MetricDataset | undefined,
  year: number,
  estimatesEnabled = false,
): ViewRow[] {
  if (dataset && 'kind' in dataset && dataset.kind === 'condition_evidence') return [];
  if (dataset && 'kind' in dataset && dataset.kind === 'core_signal') {
    const observations = new Map(dataset.observations.filter((row) => row.year === year).map((row) => [row.code, row]));
    return dataset.entities.map((entity) => {
      const observation = observations.get(entity.code);
      return {
        entity: { ...entity, map_status: observation?.display_code ? 'placed' : 'unplaced' },
        year, population: null, metricValue: observation?.value ?? null, metricStatus: observation?.status ?? 'unknown',
        metricRecordLocator: observation?.original_record_locator ?? null,
        displayCode: observation?.display_code ?? null, placementDecisionId: observation?.placement_decision_id,
      };
    });
  }
  const outlook = dataset?.metric_id === 'population_outlook'
    ? dataset as PopulationOutlookDataset
    : null;
  const populationObservations = outlook?.observations ?? release.population.observations;
  const populationByCode = new Map(
    populationObservations
      .filter((observation) => observation.year === year)
      .map((observation) => [observation.code, observation]),
  );
  const metricByCode = new Map<string, {
    value: number | null;
    status: 'known' | 'unknown';
    locator: string;
    evidenceState?: 'estimate' | 'medium_projection';
  }>();

  if (metric.id === 'population_total') {
    for (const observation of populationByCode.values()) {
      metricByCode.set(observation.code, {
        value: observation.value,
        status: observation.status,
        locator: observation.original_record_locator,
      });
    }
  } else if (outlook) {
    for (const observation of outlook.observations) {
      if (observation.year !== year) continue;
      metricByCode.set(observation.code, {
        value: observation.value,
        status: observation.status,
        locator: observation.original_record_locator,
        evidenceState: observation.evidence_state,
      });
    }
  } else if (dataset?.metric_id === 'access_to_electricity') {
    for (const observation of dataset.observations) {
      if (observation.year === year) {
        metricByCode.set(observation.code, {
          value: observation.value_percent,
          status: observation.status,
          locator: observation.original_record_locator,
        });
      }
    }
  } else if (dataset?.metric_id === 'life_expectancy_at_birth') {
    for (const observation of dataset.observations) {
      if (observation.year === year) {
        metricByCode.set(observation.code, {
          value: observation.value_years,
          status: observation.status,
          locator: observation.original_record_locator,
        });
      }
    }
  } else if (dataset?.metric_id === 'gdp_per_capita_constant_2015_usd') {
    for (const observation of dataset.observations) {
      if (observation.year === year) {
        metricByCode.set(observation.code, {
          value: observation.value_constant_2015_usd,
          status: observation.status,
          locator: observation.original_record_locator,
        });
      }
    }
  }

  const estimates = new Map((estimatesEnabled ? dataset?.temporal_estimates ?? [] : [])
    .filter((estimate) => estimate.year === year).map((estimate) => [estimate.code, estimate]));
  return (outlook?.entities ?? release.entities).map((entity) => {
    const metricObservation = metricByCode.get(entity.code);
    const estimate = metricObservation?.value == null ? estimates.get(entity.code) : undefined;
    return {
      entity,
      year,
      population: populationByCode.get(entity.code) ?? null,
      metricValue: metricObservation?.value ?? estimate?.value ?? null,
      metricStatus: estimate ? 'known' : metricObservation?.status ?? 'unknown',
      metricRecordLocator: estimate ? null : metricObservation?.locator ?? null,
      metricEvidenceState: metricObservation?.evidenceState,
      metricInterpolation: estimate?.lineage,
    };
  });
}
