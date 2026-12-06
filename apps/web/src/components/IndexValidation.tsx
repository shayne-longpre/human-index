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
  period_witness?: boolean;
  regional_context?: {
    regional_label: string;
    basis_url: string;
    overlap: [number, number];
    records: {metric: string; id: string; label: string; value: number; unit: string}[];
  };
  alternative_changes?: { ordinal: number; geometric: number };
  endpoint_ranges?: [number, number][];
  source_counts?: { artifact: string; unit: string; records: { value: number; year: number }[] };
  supporting?: { metric: string; unit: string; records: { id: string; start: number; value: number }[] };
  composite_change?: number | null;
  source_values?: number[];
  source_unit?: string;
  pillar_contributions?: Record<string, number>;
  records: {
    id: string;
    start: number;
    end: number;
    value: number | null;
    category: string | null;
    bounds: [number | null, number | null];
  }[];
}
interface ProxyReview {
  reference_hdi: {
    pearson: number;
    level_pairs: number;
    change_directions: Record<string, Record<string, number>>;
  };
  food_security: {
    pearson: number;
    level_pairs: number;
    latest_period: string;
    change_directions: Record<string, number>;
  };
  poverty_span_check: { results: Record<string, { n: number; territories: number; qualifies: boolean }> };
  remaining_2023: { signal: string; missing: number; only_gap: number; residents_if_resolved: number }[];
  historical_overlap: {
    first: number;
    last: number;
    supports: number;
    maximum_simultaneous_pillars: Record<string, number>;
    anchor_years: Record<string, Record<string, number>>;
  };
}
interface Report {
  proxy_review?: ProxyReview;
  development_indices?: {
    signal_count: number;
    hdi_replayed: number;
    ahdi_checked: number;
    ahdi_exceptions: { support: string; label: string; locator: string; year: number; published: number; recomputed: number }[];
    overlap: Record<string, { pairs: number; atlas_ahdi_r: number; mean_abs_life_difference: number }>;
    r30_comparison: { territories: number; mean_absolute_change: number };
  };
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
  const query = new URLSearchParams({
    release,
    metric: 'condition:' + metric,
    year: String(c.period_witness && c.records.length ? Math.min(c.to, c.records[0].end) : c.to),
  });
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
  return a !== null && b !== null
    ? fmt.format(a) + '–' + fmt.format(b)
    : a !== null
      ? 'At least ' + fmt.format(a)
      : b !== null
        ? 'At most ' + fmt.format(b)
        : 'Unknown';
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
    if (location.hash === '#index-validation') document.getElementById('index-validation')?.scrollIntoView();
  }, []);
  const cases = report?.cases.filter((c) => c.era === era) ?? [];
  const caseCounts = ['Consistent', 'Opposite', 'Flat', 'Period overlap only', 'Insufficient evidence']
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
                  {c.source_counts && (
                    <p>
                      {c.source_counts.unit} ·{' '}
                      {c.source_counts.records
                        .map((r) => r.year + ' (' + fmt.format(r.value) + ')')
                        .join(' → ')}
                      .{' '}
                      <a href={artifactUrl(c.source_counts.artifact)} download>
                        Source rows ↓
                      </a>
                    </p>
                  )}
                  {c.supporting && (
                    <p>
                      <a
                        href={
                          '?' +
                          new URLSearchParams({
                            release,
                            metric: 'condition:' + c.supporting.metric,
                            year: String(c.supporting.records[0].start),
                            evidence: c.supporting.records[0].id,
                          })
                        }
                      >
                        Inspect the supporting study ↗
                      </a>
                    </p>
                  )}
                  {c.regional_context && (
                    <div>
                      <p>
                        <strong>{c.regional_context.regional_label}.</strong> The site study and regional records
                        overlap from {formatAstronomicalYear(c.regional_context.overlap[0])} to{' '}
                        {formatAstronomicalYear(c.regional_context.overlap[1])}. Excavated adults supply the health
                        evidence. The institutional and settlement codes describe the surrounding region.{' '}
                        <a href={c.regional_context.basis_url}>Site and regional setting ↗</a>
                      </p>
                      <ul>
                        {c.regional_context.records.map((r) => (
                          <li key={r.id}>
                            <a href={'?' + new URLSearchParams({
                              release, metric: 'condition:' + r.metric, evidence: r.id,
                              year: String(c.regional_context!.overlap[0]),
                            })}>{r.label} · {r.value} ↗</a>
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}
                  {c.endpoint_ranges && (
                    <p>
                      Possible material score at each endpoint ·{' '}
                      {c.endpoint_ranges.map((pair) => pair.map((v) => fmt.format(v)).join('–')).join(' → ')}{' '}
                      points.
                    </p>
                  )}
                  {c.alternative_changes && (
                    <p>
                      Same dates with ordinal rights categories · {fmt.format(c.alternative_changes.ordinal)}{' '}
                      points. With a geometric mean of the three pillars ·{' '}
                      {fmt.format(c.alternative_changes.geometric)} points.
                    </p>
                  )}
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
                      · {report.benchmarks.case_comparisons[c.id].status.toLowerCase()} direction relative to
                      the full Index.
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
            {report.development_indices && <DevelopmentComparison review={report.development_indices} release={release} />}
            {report.proxy_review && <ValidationBenchmarks review={report.proxy_review} />}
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
              Across comparable annual changes, four choices of pillar weights and {report.development_indices?.signal_count ?? 17} individual signal
              omissions give{' '}
              {Object.entries(report.annual_changes)
                .map(([label, n]) => label.toLowerCase() + ' (' + n + ')')
                .join(', ')}
              . The display threshold is half an index point.{' '}
              {report.proxy_review &&
                'The tests also include ordinal rights coding and a geometric pillar mean.'}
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
              HDI shares schooling and survival inputs with Atlas. Under-five mortality is outside the recipe
              and shares demographic evidence with life expectancy. Lower child mortality counts as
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

function ValidationBenchmarks({ review }: { review: ProxyReview }) {
  const hdi = review.reference_hdi;
  const food = review.food_security;
  const history = review.historical_overlap;
  const signs = (c: Record<string, number>) =>
    (c.same ?? 0) + ' agree, ' + (c.opposite ?? 0) + ' disagree and ' + (c.flat ?? 0) + ' are flat';
  return (
    <>
      <p>
        <strong>What HDI measures.</strong> UNDP combines life expectancy, adult and expected schooling, and
        income per person using a geometric mean. Atlas also scores rights, material hardship, basic services
        and safety. <a href="https://hdr.undp.org/data-center/human-development-index">UNDP methodology ↗</a>
      </p>
      <p>
        <strong>New benchmark edition.</strong> The 2026 HDI release gives a 2023 level correlation of{' '}
        {hdi.pearson.toFixed(3)} across {hdi.level_pairs} territories. Over five-year windows{' '}
        {signs(hdi.change_directions['5'])}. Both HDI editions share health and schooling concepts with Atlas.{' '}
        <a href="https://hdr.undp.org/data-center/documentation-and-downloads">UNDP time series ↗</a>
      </p>
      <p>
        <strong>Household food hardship.</strong> The correlation with FAO moderate or severe food insecurity
        in {food.latest_period} is {food.pearson.toFixed(3)} across {food.level_pairs} territories. Comparing
        2016–2018 with 2021–2023, {signs(food.change_directions)}. Lower prevalence counts as improvement.
        This survey outcome is outside the scoring recipe.{' '}
        <a href="https://data.fao.org/catalog/dataset/955d6564-40a9-48b4-b51b-f19d65bb3539">FAO source ↗</a>
      </p>
      <details>
        <summary>Can the three pillars be compared historically?</summary>
        <p>
          From {formatAstronomicalYear(history.first)} to {formatAstronomicalYear(history.last)}, the overview
          has evidence for {history.supports} source-defined places or populations. At overlapping dates,{' '}
          {history.maximum_simultaneous_pillars['2']} have evidence for two pillars and{' '}
          {history.maximum_simultaneous_pillars['3']} for all three on the same source identifier. A site sample
          and an empire require a documented population match before their records can be combined.
        </p>
        <ul>
          {Object.entries(history.anchor_years).sort(([a], [b]) => Number(a) - Number(b)).map(([year, counts]) => (
            <li key={year}>
              {formatAstronomicalYear(Number(year))} · {counts['1']} with one pillar, {counts['2']} with two,{' '}
              {counts['3']} with three
            </li>
          ))}
        </ul>
      </details>
      <details>
        <summary>Remaining gaps in 2023</summary>
        <p>
          Six-to-eight-year poverty interpolation was tested on withheld surveys.{' '}
          {Object.entries(review.poverty_span_check.results)
            .map(([k, v]) => k + ' surveys: ' + v.n + ' observations in ' + v.territories + ' territories')
            .join(' · ')}
          . Both groups fell below the minimum of 30 surveys across ten territories.
        </p>
        <ul>
          {review.remaining_2023.map((r) => (
            <li key={r.signal}>
              {r.signal} · missing in {r.missing} territories · sole missing signal in {r.only_gap} (
              {(r.residents_if_resolved / 1e6).toFixed(1)} million residents).
            </li>
          ))}
        </ul>
      </details>
    </>
  );
}

function DevelopmentComparison({
  review,
  release,
}: {
  review: NonNullable<Report['development_indices']>;
  release: string;
}) {
  const sourceView = (slug: string, year: number, evidence?: string) =>
    '?' + new URLSearchParams({
      release, metric: 'condition:' + slug, year: String(year), ...(evidence ? { evidence } : {}),
    });
  return (
    <section aria-label="Development index inputs">
      <h3>How Atlas uses HDI and AHDI</h3>
      <p>
        UNDP supplies life expectancy, adult schooling, expected schooling and national income. The two
        schooling measures share the education weight. GDP and GNI share the economic resources weight.
        The published HDI and AHDI each have zero weight in the Atlas total.
      </p>
      <p>
        Atlas reproduces {review.hdi_replayed.toLocaleString()} published UNDP country-year scores to three
        decimals. Across {review.r30_comparison.territories} complete 2023 territories, the average absolute
        revision to Atlas is {review.r30_comparison.mean_absolute_change.toFixed(2)} points.
      </p>
      <p>
        The historical workbook provides benchmark dates from 1870 to 2020. Its schooling series starts at
        age 15 and its GDP uses 1990 Geary–Khamis dollars. Both retain their own definitions. The historical
        bounds show how much of the Atlas score the comparable components constrain.
      </p>
      <p>All three indices share concepts and some inputs. Their correlations describe how closely their levels agree.</p>
      <ul>
        {Object.entries(review.overlap).map(([year, r]) => (
          <li key={year}>
            {year} · {r.pairs} matched territories · Atlas–AHDI correlation {r.atlas_ahdi_r.toFixed(3)} ·
            average absolute life-expectancy difference between the providers {r.mean_abs_life_difference.toFixed(2)} years.
          </li>
        ))}
      </ul>
      <p>
        Atlas checked {review.ahdi_checked.toLocaleString()} published AHDI values against their four
        component cells. {review.ahdi_exceptions.length} differed by more than 0.00000001.
      </p>
      {review.ahdi_exceptions.map((r) => (
        <p key={r.support + r.year}>
          <a href={sourceView('ahdi', r.year, 'ahdi:' + r.support + ':' + r.year)}>
            {r.label}, {r.year} · {r.locator} ↗
          </a>
          {' · '}published {r.published.toFixed(4)}, recalculated {r.recomputed.toFixed(4)}.
        </p>
      ))}
      <p>
        <a href={sourceView('hdr_hdi', 2025)}>Official HDI ↗</a> ·{' '}
        <a href={sourceView('ahdi', 1870)}>Historical AHDI ↗</a> ·{' '}
        <a href={sourceView('development_bounds', 1870)}>1870 Atlas score bounds ↗</a>
      </p>
    </section>
  );
}
