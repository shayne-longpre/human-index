import { useMemo } from 'react';
import type { AtlasReleaseManifest, ConditionDataset, ConditionObservation } from '@atlas/contracts';
import { useReleaseArtifact } from './useReleaseArtifact';
import { tileOf, type CoverageSelection } from './representation';

export type Scenario = 'equal' | 'survival_priority';
type Summary = { score: number | null; lower: number; upper: number };
type Cell = {
  population: number | null;
  raw: Record<
    string,
    {
      value: number;
      normalized: number;
      locator: string;
      evidence_kind?: string;
      source_scenarios_per_100k?: number[];
      source_bounds?: (number | null)[];
    }
  >;
  scores: Record<Scenario, Summary & { domains: Summary[]; source_sensitivity: (number | null)[] }>;
};
type Pilot = {
  recipe: string;
  domain_order: string[];
  domains: Record<string, string[]>;
  measures: Record<string, [string, string, number, number, string]>;
  weights: Record<Scenario, number[]>;
  years: Record<string, Record<string, Cell>>;
  cohort: string[];
  entities: Record<string, { name: string; region: string }>;
  files: Record<string, string>;
  inputs: Record<string, { sha256: string }>;
  geographic_bins: Record<
    string,
    { regions: Record<string, number>; file: string; source_label: string; unassigned: number }
  >;
  missing_rule: string;
  aggregation: string;
};
export type HistoricalRecord = {
  basis: string;
  id: string;
  metric: string;
  label: string;
  category: string;
  start: number;
  end: number;
  point: [number, number] | null;
  date: string | null;
  locator: string;
  source: string;
};

export const scenarioLabels: Record<Scenario, string> = {
  equal: 'Equal weights',
  survival_priority: 'Survival priority',
};

/** Select the released score field for each territory. Placement and underlying inputs stay source-pinned. */
export function projectPilotScenario(
  source: ConditionDataset,
  rows: ConditionObservation[],
  pilot: Pilot,
  manifest: AtlasReleaseManifest,
  year: number,
  scenario: Scenario,
  region: string,
) {
  const panelFile = manifest.progress_pilot!.data_file;
  const parameters = {
    scenario,
    domain_weights: pilot.weights[scenario],
    region,
    panel_file: panelFile,
    panel_sha256: manifest.artifacts[panelFile].sha256,
    recipe: pilot.recipe,
  };
  const transform = { id: 'pilot-scenario-selection', version: '1.0.0', parameters };
  const observations = rows
    .filter((row) => !region || pilot.entities[row.support_id].region.trim() === region)
    .map((row) => {
      const score = pilot.years[String(year)][row.support_id].scores[scenario];
      const locator = `${panelFile}::years/${year}/${row.support_id}/scores/${scenario}`;
      return {
        ...row,
        value: score.score,
        status: score.score === null ? ('unknown' as const) : ('known' as const),
        original_record_locator: locator,
        attributes: { ...row.attributes, missing_weight_bounds: [score.lower, score.upper] },
        derivation: {
          ...transform,
          input_ids: [locator, ...(row.derivation?.input_ids ?? [])],
          rationale:
            'Select the published scenario score and missing-input bounds for this territory and year.',
        },
      };
    });
  const definition = `${scenarioLabels[scenario]} · ${pilot.weights[scenario].map((w) => w * 100 + '%').join(' / ')} in domain order. Each marker shows one territory. A score requires all nine inputs.`;
  return { ...source, observations, transform, definition };
}

function modernBreakdown(
  pilot: Pilot,
  year: number,
  selected: string | null,
  requestedRegion: string,
  scenario: Scenario,
) {
  const frame = pilot.years[String(year)];
  const regions = [...new Set(Object.values(pilot.entities).map((e) => e.region.trim()))].sort();
  const [, candidate, observationYear] = selected?.match(/^pilot:([A-Z0-9]{3}):([0-9]+)$/) ?? [];
  const code =
    candidate && observationYear === String(year) && Object.hasOwn(frame, candidate) ? candidate : '';
  const unit = code ? frame[code] : undefined;
  const region =
    regions.includes(requestedRegion) &&
    (!code || pilot.entities[code].region.trim() === requestedRegion)
      ? requestedRegion
      : '';
  const codes = Object.keys(frame).filter((c) => !region || pilot.entities[c].region.trim() === region);
  const cohort = pilot.cohort.filter((c) => codes.includes(c));
  const sum = (group: string[], f: Record<string, Cell>) =>
    group.reduce((n, c) => n + (f[c].population ?? 0), 0);
  const covered = unit
    ? unit.scores[scenario].score === null
      ? 0
      : unit.population
    : sum(cohort, frame);
  const total = unit ? unit.population : sum(codes, frame);
  type Score = Cell['scores'][Scenario];
  const summarize = (f: Record<string, Cell>, pick: (s: Score) => number | null) => {
    if (unit) return f[code] ? pick(f[code].scores[scenario]) : null;
    let population = 0,
      weighted = 0;
    for (const c of cohort) {
      const record = f[c];
      if (!record || record.population === null) return null;
      const value = pick(record.scores[scenario]);
      if (value === null) return null;
      population += record.population;
      weighted += record.population * value;
    }
    return population ? weighted / population : null;
  };
  const score = summarize(frame, (s) => s.score);
  const sensitivity = [0, 1].map((i) => summarize(frame, (s) => s.source_sensitivity[i]));
  const trend = Object.entries(pilot.years).map(([year, f]) => ({
    year,
    score: summarize(f, (s) => s.score),
  }));
  const domainScores = pilot.domain_order.map((_, i) => summarize(frame, (s) => s.domains[i].score));
  const summary = {
    year,
    region,
    code,
    scenario,
    source_sensitivity: sensitivity,
    weights: pilot.weights[scenario],
    domains: pilot.domains,
    domain_order: pilot.domain_order,
    domain_scores: domainScores,
    measures: pilot.measures,
    files: pilot.files,
    score,
    trend,
    population_covered: covered,
    population_reference: total,
    rows: unit ? { [code]: unit } : Object.fromEntries(cohort.map((c) => [c, frame[c]])),
    missing_rule: pilot.missing_rule,
  };
  return { regions, codes, unit, cohort, summary };
}

export function useProgressView(
  manifest: AtlasReleaseManifest | undefined,
  enabled: boolean,
  year: number,
  selected: string | null,
  region: string,
  scenario: Scenario,
  tile: string,
  estimates: boolean,
  coverage: CoverageSelection,
) {
  const ref = enabled ? manifest?.progress_pilot : undefined;
  const pilotFile = useReleaseArtifact<Pilot>(ref?.data_file);
  const pilot = pilotFile?.data;
  const historical = Boolean(pilot && !Object.hasOwn(pilot.years, String(year)));
  const history = useReleaseArtifact<HistoricalRecord[]>(historical ? ref?.history_file : undefined);
  const modern = useMemo(
    () => (pilot && !historical ? modernBreakdown(pilot, year, selected, region, scenario) : null),
    [pilot, historical, year, selected, region, scenario],
  );
  const records = useMemo(
    () =>
      history?.data?.filter(
        (r) =>
          r.start <= year &&
          year < r.end &&
          (!tile || (r.point && tileOf(r.point) === tile)) &&
          (estimates || r.metric !== 'condition:life_band_inference'),
      ),
    [history?.data, tile, year, estimates],
  );
  const model = pilot?.geographic_bins[String(year)];
  const mass =
    model && (tile ? model.regions[tile] : Object.values(model.regions).reduce((a, b) => a + b, 0));
  const summary = useMemo(() => {
    if (!pilot || !manifest || !ref) return null;
    const provenance = {
      release: manifest.release_id,
      recipe: pilot.recipe,
      artifacts: manifest.artifacts[ref.data_file],
      inputs: pilot.inputs,
    };
    if (modern) return { ...provenance, ...modern.summary };
    if (!records || (ref.representation_file && !coverage.data)) return null;
    return {
      ...provenance,
      year,
      tile,
      estimates_enabled: estimates,
      sample_records: records,
      modeled_residents: mass ?? null,
      model: model?.file,
      history_hash: manifest.artifacts[ref.history_file].sha256,
      assigned_to_conditions: null,
      ...(ref.representation_file && coverage.data
        ? {
            population_cases: coverage.cases,
            population_filters: { type: coverage.kind, place: coverage.place },
            coverage_artifact: manifest.artifacts[ref.representation_file],
            coverage_version: coverage.data.version,
          }
        : {}),
    };
  }, [
    pilot,
    manifest,
    ref,
    modern,
    records,
    year,
    tile,
    estimates,
    model,
    mass,
    coverage.data,
    coverage.cases,
    coverage.kind,
    coverage.place,
  ]);
  return {
    pilot,
    modern,
    historical,
    records,
    mass,
    model,
    summary,
    error: pilotFile?.error || history?.error,
  };
}
export type ProgressView = ReturnType<typeof useProgressView>;
