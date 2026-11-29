import { useEffect, useState } from 'react';
import { formatAstronomicalYear as date, type AtlasReleaseManifest } from '@atlas/contracts';
import { getJson, releaseRoot } from '../data';
import { HistoricalCoverage } from './HistoricalCoverage';
import { tileOf, type CoverageSelection } from '../representation';

type Scenario = 'equal' | 'survival_priority';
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
type History = {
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
const format = (v: number) => v.toLocaleString(undefined, { maximumFractionDigits: 1 });
function save(payload: unknown, year: number) {
  const url = URL.createObjectURL(
    new Blob([JSON.stringify(payload, null, 2)], { type: 'application/json' }),
  );
  const a = document.createElement('a');
  a.href = url;
  a.download = `human-progress-${year}.json`;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
function tileName(tile: string) {
  const [west, south] = tile.split(',').map(Number);
  return `${south}° to ${south + 30}° latitude · ${west}° to ${west + 30}° longitude`;
}
export default function ProgressPanel({
  manifest,
  year,
  selected,
  onSelect,
  tile,
  setTile,
  coverage,
  setCoverageKind,
  setCoveragePlace,
}: {
  manifest: AtlasReleaseManifest;
  year: number;
  selected: string | null;
  onSelect: (v: string | null) => void;
  tile: string;
  setTile: (s: string) => void;
  coverage: CoverageSelection;
  setCoverageKind: (s: string) => void;
  setCoveragePlace: (s: string) => void;
}) {
  const [data, setData] = useState<{ pilot: Pilot; history: History[] } | null>(null);
  const [error, setError] = useState('');
  const [region, setRegion] = useState('');
  const [historicalLimit, setHistoricalLimit] = useState(30);
  const [scenario, setScenario] = useState<Scenario>('equal');
  const ref = manifest.progress_pilot!;
  useEffect(() => {
    let active = true;
    Promise.all([
      getJson<Pilot>(`${releaseRoot}/${ref.data_file}`, manifest.artifacts[ref.data_file].sha256),
      getJson<History[]>(
        `${releaseRoot}/${ref.history_file}`,
        manifest.artifacts[ref.history_file].sha256,
      ),
    ])
      .then(([pilot, history]) => {
        if (active) setData({ pilot, history });
      })
      .catch((err: Error) => {
        if (active) setError(err.message);
      });
    return () => {
      active = false;
    };
  }, [manifest, ref]);
  if (!data)
    return (
      <section className="condition-panel" role="status">
        {error || 'Loading the index recipe and evidence…'}
      </section>
    );
  const { pilot, history } = data;
  const frame = pilot.years[String(year)];
  const provenance = {
    release: manifest.release_id,
    recipe: pilot.recipe,
    artifacts: manifest.artifacts[ref.data_file],
    inputs: pilot.inputs,
  };
  const href = (metric: string, y: number) =>
    `?metric=${encodeURIComponent(metric)}&year=${y}&release=${manifest.release_id}`;
  if (!frame) {
    const model = pilot.geographic_bins[String(year)];
    const available = history.filter((h) => h.start <= year && year < h.end);
    const records = available.filter((h) => !tile || (h.point && tileOf(h.point) === tile));
    const linked = new Set(coverage.eligible.flatMap((r) => r.links));
    const tiles = Array.from(
      new Set(Object.values(pilot.geographic_bins).flatMap((f) => Object.keys(f.regions))),
    ).sort();
    const mass =
      model && (tile ? model.regions[tile] : Object.values(model.regions).reduce((a, b) => a + b, 0));
    return (
      <section className="condition-panel progress-panel" id="index-breakdown">
        <h2>Historical evidence at {date(year)}</h2>
        <p>
          The four-domain pilot covers 2012–2023. For other dates, explore source-dated samples and
          modeled population.
        </p>
        {ref.representation_file && (
          <nav className="coverage-examples" aria-label="Historical case studies">
            {[
              [-9999, 'Natufian burials', 'condition:health_sample_people|sample:eshed-2004:natufian'],
              [-6599, 'Çatalhöyük', 'condition:catal_health_context|catal:middle'],
              [-4999, 'Neolithic Germany', 'condition:excavated_caries_people|caries:DEB'],
              [-2499, 'Old Kingdom Egypt', 'condition:polity_justice_population|justice:EgOldK1:-2649'],
              [1086, 'Domesday England', 'condition:domesday_status|domesday:1086'],
              [1860, 'U.S. Census', 'condition:enumerated_enslavement|us:1860:8'],
            ].map(([y, label, id]) => (
              <a
                key={y}
                href={
                  href('condition:progress_pilot', Number(y)) +
                  '&evidence=' +
                  encodeURIComponent(id) +
                  '#index-breakdown'
                }
              >
                {label}
              </a>
            ))}
          </nav>
        )}
        <label>
          Historical analysis region{' '}
          <select value={tile} onChange={(e) => setTile(e.target.value)}>
            <option value="">All regions and unplaced samples</option>
            {tiles.map((t) => (
              <option key={t} value={t}>
                {tileName(t)}
              </option>
            ))}
          </select>
        </label>
        <p>
          {mass !== undefined
            ? `${format(mass)} modeled residents · HYDE ${model.source_label}`
            : 'No population snapshot for this selection.'}{' '}
          · {records.length} dated evidence records
        </p>
        <p>
          Each region contains whole 1° HYDE cells. The region filter uses each record’s reference
          location. A settlement or jurisdiction can extend beyond that region.
        </p>
        {ref.representation_file &&
          (coverage.error ? (
            <p role="alert">{coverage.error}</p>
          ) : coverage.data ? (
            <HistoricalCoverage
              coverage={coverage}
              setKind={setCoverageKind}
              setPlace={setCoveragePlace}
              manifest={manifest}
              year={year}
              selected={selected}
              onSelect={onSelect}
            />
          ) : (
            <p role="status">Loading population records…</p>
          ))}
        <h3>Dated source evidence</h3>
        <ul>
          {records.slice(0, historicalLimit).map((h) => (
            <li key={h.metric + h.id}>
              <a
                href={
                  href(h.metric, year) + '&evidence=' + encodeURIComponent(h.id) + '#condition-title'
                }
              >
                {h.label} · {manifest.metrics.find((m) => m.id === h.metric)?.label} · {h.category}
              </a>{' '}
              ·{' '}
              {h.date ?? (h.end === h.start + 1 ? date(h.start) : date(h.start) + '–' + date(h.end - 1))}{' '}
              · {h.basis.replaceAll('_', ' ')}
              {coverage.data && (
                <small>
                  {linked.has(h.metric + '|' + h.id)
                    ? 'A population record is available for this date and region.'
                    : coverage.linkedRecords.has(h.metric + '|' + h.id)
                      ? 'A linked population record exists outside the current selection.'
                      : (coverage.data.unmatched_reasons[h.metric] ??
                        'No matching population record in this selection.')}
                </small>
              )}
            </li>
          ))}
        </ul>
        {records.length > historicalLimit && (
          <button onClick={() => setHistoricalLimit((n) => n + 50)}>Show more samples</button>
        )}
        <button
          onClick={() =>
            save(
              {
                ...provenance,
                year,
                tile,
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
              },
              year,
            )
          }
        >
          Export historical evidence
        </button>
        <p>
          <a href={href('condition:progress_pilot', 2023)}>Open the 2023 pilot</a>
        </p>
      </section>
    );
  }
  const code = selected?.split(':')[0] === 'pilot' ? selected.split(':')[1] : '';
  const unit = frame[code];
  const codes = Object.keys(frame).filter((c) => !region || pilot.entities[c].region === region);
  const cohort = pilot.cohort.filter((c) => codes.includes(c));
  const sumPop = (cs: string[], f: Record<string, Cell>) =>
    cs.reduce((n, c) => n + (f[c].population ?? 0), 0);
  const covered = sumPop(cohort, frame),
    total = sumPop(codes, frame);
  type Score = Cell['scores'][Scenario];
  const mean = (f: Record<string, Cell>, pick: (s: Score) => number | null) => {
    const denominator = sumPop(cohort, f);
    if (!denominator) return null;
    let weighted = 0;
    for (const territory of cohort) {
      const value = pick(f[territory].scores[scenario]);
      if (value === null) return null;
      weighted += (f[territory].population ?? 0) * value;
    }
    return weighted / denominator;
  };
  const score = unit ? unit.scores[scenario].score : mean(frame, (s) => s.score);
  const sensitivity = unit
    ? unit.scores[scenario].source_sensitivity
    : [0, 1].map((i) => mean(frame, (s) => s.source_sensitivity[i]));
  const trend = Object.entries(pilot.years).map(([y, f]) => ({
    year: y,
    score: unit ? f[code].scores[scenario].score : mean(f, (s) => s.score),
  }));
  return (
    <section
      className="condition-panel progress-panel"
      id="index-breakdown"
      aria-label="Index breakdown"
    >
      <h2>Human Progress pilot · {year}</h2>
      <div className="progress-controls">
        <label>
          Region{' '}
          <select
            aria-label="Region"
            value={region}
            onChange={(e) => {
              setRegion(e.target.value);
              onSelect(null);
            }}
          >
            <option value="">All regions</option>
            {Array.from(new Set(Object.values(pilot.entities).map((e) => e.region)))
              .sort()
              .map((r) => (
                <option key={r}>{r}</option>
              ))}
          </select>
        </label>
        <label>
          Population{' '}
          <select
            aria-label="Population"
            value={code}
            onChange={(e) => onSelect(e.target.value ? `pilot:${e.target.value}:${year}` : null)}
          >
            <option value="">Fixed regional cohort</option>
            {(unit && !codes.includes(code) ? [...codes, code] : codes).sort().map((c) => (
              <option key={c} value={c}>
                {pilot.entities[c].name}
              </option>
            ))}
          </select>
        </label>
        <label>
          Domain weights{' '}
          <select
            aria-label="Domain weights"
            value={scenario}
            onChange={(e) => setScenario(e.target.value as Scenario)}
          >
            <option value="equal">Equal · 25% each</option>
            <option value="survival_priority">Survival 40% · others 20%</option>
          </select>
        </label>
      </div>
      <p>
        <strong>{score === null ? 'Insufficient coverage' : format(score) + ' / 100'}</strong> ·{' '}
        {unit ? pilot.entities[code].name : `${cohort.length} territories shared across all 12 years`}
      </p>
      <p>
        {unit
          ? `${unit.population === null ? 'Unknown number of' : format(unit.population)} residents in this territory. ${Object.keys(unit.raw).length} of 9 components available.`
          : `${format(covered)} of ${format(total)} reference residents covered (${total ? format((100 * covered) / total) : 0}%). Regional results weight the same territories by each year’s resident population.`}
      </p>
      {unit && score === null && (
        <p>
          Possible score with missing inputs · {format(unit.scores[scenario].lower)}–
          {format(unit.scores[scenario].upper)}. Missing measures ·{' '}
          {Object.entries(pilot.measures)
            .filter(([key]) => !unit.raw[key])
            .map(([, measure]) => measure[0])
            .join(', ')}
          .
        </p>
      )}
      {score !== null && (
        <p>
          Published-input sensitivity ·{' '}
          {sensitivity.map((v) => (v === null ? 'gap' : format(v))).join('–')} points when varying the
          reported child-stunting interval and UCDP death estimates.{' '}
          {unit
            ? null
            : 'The regional envelope weights each included territory’s lower and upper results.'}
        </p>
      )}
      {pilot.domain_order.map((domain, i) => {
        const s = unit?.scores[scenario].domains[i];
        const v = unit ? s?.score : mean(frame, (s) => s.domains[i].score);
        return (
          <details key={domain}>
            <summary>
              {domain} · {v == null ? 'Incomplete' : format(v)} · {pilot.weights[scenario][i] * 100}%
              weight
            </summary>
            {pilot.domains[domain].map((k) => {
              const [label, denominator, worst, best, scale] = pilot.measures[k];
              const raw = unit?.raw[k];
              return (
                <p key={k}>
                  <strong>{label}</strong> ·{' '}
                  {raw ? format(raw.value) : unit ? 'Missing' : 'Select a territory for its observation'}{' '}
                  · {denominator}
                  <small>
                    Score anchors {worst} → {best} · {scale} · equal share within domain
                  </small>
                  {raw && (
                    <small>
                      {format(raw.normalized)} normalized points ·{' '}
                      {raw.evidence_kind?.replaceAll('_', ' ') ??
                        (k === 'violence' ? 'derived rate' : 'source estimate')}{' '}
                      · {raw.locator}
                      {raw.source_scenarios_per_100k
                        ? ' · source low/best/high per 100,000 ' +
                          raw.source_scenarios_per_100k.map(format).join(' / ')
                        : ''}
                      {raw.source_bounds?.every((v) => v != null)
                        ? ` · source interval ${raw.source_bounds.join('–')}`
                        : ''}
                    </small>
                  )}
                  <a href={`${releaseRoot}/${pilot.files[k]}`}>Source artifact ↓</a>
                </p>
              );
            })}
          </details>
        );
      })}
      <details>
        <summary>Trend across the pilot years</summary>
        <p>{trend.map((t) => `${t.year} · ${t.score === null ? 'gap' : format(t.score)}`).join('　')}</p>
      </details>
      <p>
        The map displays equal weights. The breakdown and export use the selected weights. Missing inputs
        give a range of possible scores. Original study intervals are retained separately.
      </p>
      <button
        onClick={() =>
          save(
            {
              ...provenance,
              year,
              region,
              code,
              scenario,
              source_sensitivity: sensitivity,
              weights: pilot.weights[scenario],
              domains: pilot.domains,
              domain_order: pilot.domain_order,
              measures: pilot.measures,
              files: pilot.files,
              score,
              trend,
              population_covered: unit ? unit.population : covered,
              population_reference: unit ? unit.population : total,
              rows: unit ? { [code]: unit } : Object.fromEntries(cohort.map((c) => [c, frame[c]])),
              missing_rule: pilot.missing_rule,
            },
            year,
          )
        }
      >
        Export index breakdown
      </button>
    </section>
  );
}
