import { useState } from 'react';
import { formatAstronomicalYear as date, type AtlasReleaseManifest } from '@atlas/contracts';
import { artifactUrl } from '../data';
import { downloadJson } from '../downloads';
import { HistoricalCoverage } from './HistoricalCoverage';
import type { CoverageSelection } from '../representation';
import type { ProgressView, Scenario } from '../progress';

const format = (v: number) => v.toLocaleString(undefined, { maximumFractionDigits: 1 });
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
  view,
  setRegion,
  setScenario,
}: {
  manifest: AtlasReleaseManifest;
  view: ProgressView;
  setRegion: (value: string) => void;
  setScenario: (value: Scenario) => void;
  year: number;
  selected: string | null;
  onSelect: (v: string | null) => void;
  tile: string;
  setTile: (s: string) => void;
  coverage: CoverageSelection;
  setCoverageKind: (s: string) => void;
  setCoveragePlace: (s: string) => void;
}) {
  const [historicalLimit, setHistoricalLimit] = useState(30);
  const { pilot, modern, model, mass, summary } = view;
  const ref = manifest.progress_pilot!;
  const href = (metric: string, y: number) =>
    `?metric=${encodeURIComponent(metric)}&year=${y}&release=${manifest.release_id}`;
  const save = () => {
    if (summary) downloadJson(summary, `human-progress-${year}.json`);
  };
  if (view.error)
    return (
      <section className="condition-panel" role="alert">
        {view.error}
      </section>
    );
  if (!pilot || (view.historical && !view.records))
    return (
      <section className="condition-panel" role="status">
        Loading dated evidence…
      </section>
    );
  if (!modern) {
    const records = view.records!;
    const linked = new Set(coverage.eligible.flatMap((r) => r.links));
    const tiles = Array.from(
      new Set(Object.values(pilot.geographic_bins).flatMap((f) => Object.keys(f.regions))),
    ).sort();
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
          {model && mass !== undefined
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
        <button disabled={!summary} onClick={save}>
          Export historical evidence
        </button>
        <p>
          <a href={href('condition:progress_pilot', 2023)}>Open the 2023 pilot</a>
        </p>
      </section>
    );
  }
  const { unit, codes, cohort, regions } = modern;
  const {
    region,
    code,
    scenario,
    score,
    trend,
    domain_scores: domainScores,
    source_sensitivity: sensitivity,
    population_covered: covered,
    population_reference: total,
  } = modern.summary;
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
            {regions.map((r) => (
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
            {codes
              .slice()
              .sort()
              .map((c) => (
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
          : `${format(covered ?? 0)} of ${format(total ?? 0)} reference residents covered (${total ? format((100 * (covered ?? 0)) / total) : 0}%). Regional results weight the same territories by each year’s resident population.`}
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
        const v = domainScores[i];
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
                  <a href={artifactUrl(pilot.files[k])}>Source artifact ↓</a>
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
        Map markers show individual territories under the selected weights. The regional breakdown combines
        the fixed cohort by resident population. Missing inputs give a range of possible scores.
      </p>
      <button onClick={save}>Export index breakdown</button>
    </section>
  );
}
