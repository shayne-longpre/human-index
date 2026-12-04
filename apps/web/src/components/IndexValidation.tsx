import { useEffect, useState } from 'react';
import { formatAstronomicalYear } from '@atlas/contracts';
import { artifactUrl, loadReleaseArtifact } from '../data';

interface Case {
  id: string;
  era: 'Modern' | 'Historical';
  place: string;
  title: string;
  from: number;
  to: number;
  claim: string;
  basis: string;
  url: string;
  status: string;
  reason: string;
  metric: string;
  unit: string;
  code?: string;
  composite_change?: number | null;
  source_values?: number[];
  source_unit?: string;
  pillar_contributions?: Record<string, number>;
  records: {
    id: string;
    value: number | null;
    category: string | null;
    bounds: [number | null, number | null];
  }[];
}
interface Report {
  cases: Case[];
  benchmarks: {
    case_comparisons: Record<string, { hdi_levels: [number, number]; status: string }>;
    levels: Record<string, { pairs: number; pearson: number }>;
    annual_change_signs: Record<string, { same: number; opposite: number; flat?: number }>;
  };
  annual_changes: Record<string, number>;
  coverage: {
    year: number;
    region: string;
    territories: number;
    complete?: number;
    covered?: number;
    residents: number;
    provider?: number;
  }[];
}

function mapLink(c: Case, release: string, composite = false) {
  const metric = composite ? 'index_progress' : c.metric;
  const query = new URLSearchParams({ release, metric: 'condition:' + metric, year: String(c.to) });
  if (c.era === 'Modern') {
    query.set('mode', 'change');
    query.set('from', String(c.from));
    query.set('evidence', 'change:' + c.from + ':index:' + metric.slice(6) + ':' + c.code + ':' + c.to);
  } else if (c.records.length) query.set('evidence', c.records.at(-1)!.id);
  return '?' + query.toString();
}
const fmt = new Intl.NumberFormat(undefined, { maximumFractionDigits: 2 });
const fraction = new Intl.NumberFormat(undefined, { maximumFractionDigits: 5 });
function reading(r: Case['records'][number]) {
  if (r.value !== null) return fmt.format(r.value);
  if (r.category !== null) return r.category;
  const [a, b] = r.bounds;
  return a !== null && b !== null ? fmt.format(a) + '–' + fmt.format(b) : 'Unknown';
}

export function IndexValidation({ release, file }: { release: string; file: string }) {
  const [open, setOpen] = useState(location.hash === '#index-validation');
  const [report, setReport] = useState<Report | null>(null);
  const [error, setError] = useState('');
  const [era, setEra] = useState<Case['era']>('Modern');
  const [year, setYear] = useState(2023);
  useEffect(() => {
    if (!open || report) return;
    let active = true;
    loadReleaseArtifact<Report>(file)
      .then((d) => {
        if (active) setReport(d);
      })
      .catch((e) => {
        if (active) setError(String(e));
      });
    return () => {
      active = false;
    };
  }, [open, file, report]);
  useEffect(() => {
    if (location.hash === '#index-validation')
      document.getElementById('index-validation')?.scrollIntoView();
  }, []);
  const cases = report?.cases.filter((c) => c.era === era) ?? [];
  const caseCounts = ['Consistent', 'Opposite', 'Flat', 'Insufficient evidence']
    .map((status) => ({ status, n: cases.filter((c) => c.status === status).length }))
    .filter(({ n }) => n > 0);
  return (
    <details
      id="index-validation"
      className="index-validation"
      open={open}
      onToggle={(e) => setOpen(e.currentTarget.open)}
    >
      <summary>Index validation · 30 case studies</summary>
      {error && <p role="alert">{error}</p>}
      {!report && !error && open && <p role="status">Loading the release checks…</p>}
      {report && (
        <>
          <p>
            Each case tests a dated claim against one measure. Modern cases also show the full Index at
            comparable endpoints. A case using the same census, survey or excavation checks how faithfully
            Atlas represents that source.
          </p>
          <label>
            Case studies{' '}
            <select value={era} onChange={(e) => setEra(e.target.value as Case['era'])}>
              <option>Modern</option>
              <option>Historical</option>
            </select>
          </label>
          <p>
            {caseCounts.map(({ status, n }) => n + ' ' + status.toLowerCase()).join(' · ')}.
            {era === 'Modern' &&
              ' Comparable full Index changes in ' +
                cases.filter((c) => c.composite_change != null).length +
                ' of ' +
                cases.length +
                ' cases.'}
          </p>
          <ul className="case-list">
            {cases.map((c) => (
              <li key={c.id}>
                <details>
                  <summary>
                    <span>
                      <strong>{c.place}</strong> · {c.title}
                      <small>
                        {formatAstronomicalYear(c.from)}
                        {c.from !== c.to && ' – ' + formatAstronomicalYear(c.to)}
                      </small>
                    </span>
                    <span className={'case-status ' + (c.status === 'Consistent' ? 'supported' : '')}>
                      {c.status}
                    </span>
                  </summary>
                  <p>{c.claim}</p>
                  <p>
                    {c.records.length > 0 && (
                      <strong>
                        {c.records.map(reading).join(' → ')} {c.unit}.{' '}
                      </strong>
                    )}
                    {c.reason}
                  </p>
                  {c.source_values && (
                    <p>
                      Source measure ·{' '}
                      {c.source_values
                        .map((v) => (c.metric === 'index_poverty' ? fraction : fmt).format(v))
                        .join(' → ')}{' '}
                      {c.source_unit}
                    </p>
                  )}
                  {c.pillar_contributions && (
                    <p>
                      Contributions to the total change ·{' '}
                      {Object.entries(c.pillar_contributions)
                        .map(
                          ([key, v]) =>
                            key.replace('condition:index_', '') + ' ' + (v > 0 ? '+' : '') + fmt.format(v),
                        )
                        .join(' · ')}{' '}
                      points
                    </p>
                  )}
                  {c.era === 'Modern' && (
                    <p>
                      Full Index change ·{' '}
                      {c.composite_change == null
                        ? 'insufficient comparable evidence'
                        : fmt.format(c.composite_change) + ' points'}
                      . <a href={mapLink(c, release, true)}>Inspect the composite ↗</a>
                    </p>
                  )}
                  {report.benchmarks.case_comparisons[c.id] && (
                    <p>
                      UNDP HDI over these same dates ·{' '}
                      {report.benchmarks.case_comparisons[c.id].hdi_levels
                        .map((v) => v.toFixed(3))
                        .join(' → ')}{' '}
                      · {report.benchmarks.case_comparisons[c.id].status.toLowerCase()} direction relative
                      to the full Index.
                    </p>
                  )}
                  <p>
                    <a href={mapLink(c, release)}>Open measure on map ↗</a> ·{' '}
                    <a href={c.url} target="_blank" rel="noreferrer">
                      {c.basis} ↗
                    </a>
                  </p>
                </details>
              </li>
            ))}
          </ul>
          <details>
            <summary>Population coverage and benchmark results</summary>
            <label>
              Coverage year{' '}
              <select value={year} onChange={(e) => setYear(Number(e.target.value))}>
                {[...new Set(report.coverage.map((r) => r.year))].map((y) => (
                  <option key={y}>{y}</option>
                ))}
              </select>
            </label>
            <ul>
              {report.coverage
                .filter((r) => r.year === year)
                .map((r) => (
                  <li key={r.region}>
                    {r.region} · {r.complete ?? 0}/{r.territories} territories ·{' '}
                    {r.residents
                      ? ((100 * (r.covered ?? 0)) / r.residents).toFixed(1) + '% of reference residents'
                      : 'population unavailable'}{' '}
                    · {r.provider ?? 0} scores using World Bank modeled poverty
                  </li>
                ))}
            </ul>
            <p>
              Across comparable annual changes, four choices of pillar weights and 17 individual signal
              omissions give{' '}
              {Object.entries(report.annual_changes)
                .map(([label, n]) => label.toLowerCase() + ' (' + n + ')')
                .join(', ')}
              . The display threshold is half an index point.
            </p>
            {Object.entries(report.benchmarks.levels).map(([name, b]) => {
              const s = report.benchmarks.annual_change_signs[name];
              return (
                <p key={name}>
                  <strong>{name}.</strong> 2023 level correlation {b.pearson.toFixed(2)} across {b.pairs}{' '}
                  territories. Annual changes agree in direction for {s.same} comparisons, disagree for{' '}
                  {s.opposite}, and are flat on one or both measures for {s.flat ?? 0}.
                </p>
              );
            })}
            <p>
              HDI shares schooling and survival inputs with Atlas. Under-five mortality is outside the
              recipe and shares demographic evidence with life expectancy. Lower child mortality counts as
              improvement.
            </p>
          </details>
          <a href={artifactUrl(file)} download>
            Download case results, discrepancies and population coverage ↓
          </a>
        </>
      )}
    </details>
  );
}
