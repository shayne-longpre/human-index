import { rangeLabel, sensitivityLabel } from '../scoreMap';
import { povertyLabel } from '../povertyEvidence';
import {
  formatAstronomicalYear,
  type AtlasReleaseManifest,
  type PillarNode,
  type MvpMetricId,
} from '@atlas/contracts';
import type { pillarView } from '../pillarView';

export function PillarExplorer({
  manifest,
  node,
  year,
  from,
  view,
  navigate,
  setFrom,
  setRegion,
  selected,
}: {
  manifest: AtlasReleaseManifest;
  node: PillarNode;
  year: number;
  from: number | null;
  view: ReturnType<typeof pillarView> | null;
  navigate: (id: MvpMetricId, year?: number) => void;
  setFrom: (year: number | null) => void;
  setRegion: (region: string) => void;
  selected: string | null;
}) {
  const tree = manifest.pillar_index!;
  const nodes = new Map(tree.nodes.map((n) => [n.metric_id, n]));
  const parents: PillarNode[] = [];
  for (
    let n = tree.nodes.find((n) => n.children.includes(node.metric_id));
    n;
    n = tree.nodes.find((p) => p.children.includes(n!.metric_id))
  )
    parents.unshift(n);
  const metric = manifest.metrics.find((m) => m.id === node.metric_id)!;
  const earlier = metric.available_years.filter((y) => y < year);
  const current = metric.available_years.includes(year);
  const summary = view?.summary;
  const row = view?.dataset.observations.find((r) => r.id === selected);
  const levels = (row?.attributes[from === null ? 'child_levels' : 'child_contributions'] ??
    (row ? {} : summary?.children) ??
    {}) as Record<string, number | null>;
  const raw = row?.attributes.source_measure as
    | {
        value: number;
        ordinal_value?: number;
        parts?: Record<string, { group?: string; value: number }>;
        survey?: string;
        survey_year?: string;
        welfare_type?: string;
      }
    | undefined;
  return (
    <section className="pillar-explorer" aria-label="Explore the index">
      <nav aria-label="Index path">
        {parents.map((p) => (
          <span key={p.metric_id}>
            <button onClick={() => navigate(p.metric_id)}>{p.label}</button> ›{' '}
          </span>
        ))}
        <strong>{node.label}</strong>
      </nav>
      <div className="pillar-tools">
        {current && (
          <>
            <label>
              Map display
              <select
                aria-label="Map display"
                value={from === null ? 'level' : 'change'}
                onChange={(e) => setFrom(e.target.value === 'change' ? (from ?? earlier.at(-1)!) : null)}
              >
                <option value="level">Level</option>
                <option disabled={!earlier.length} value="change">
                  Change
                </option>
              </select>
            </label>
            {from !== null && (
              <label>
                Compare from
                <select value={from} onChange={(e) => setFrom(Number(e.target.value))}>
                  {earlier.map((y) => (
                    <option key={y}>{y}</option>
                  ))}
                </select>
              </label>
            )}
            {view && (
              <label>
                Region
                <select value={summary?.region ?? ''} onChange={(e) => setRegion(e.target.value)}>
                  <option value="">All regions</option>
                  {view.regions.map((r) => (
                    <option key={r}>{r}</option>
                  ))}
                </select>
              </label>
            )}
          </>
        )}
        {summary && current && (
          <p>
            <strong>{summary.mean === null ? 'Unknown' : summary.mean.toFixed(1) + ' points'}</strong> ·
            covered-resident mean {from !== null ? 'change' : 'level'}
            <small>
              {summary.known} of {summary.records} territories have{' '}
              {from === null ? 'a score' : 'comparable endpoints'}
              {summary.reference_residents > 0 &&
                ' (' +
                  ((100 * summary.scored_residents) / summary.reference_residents).toFixed(1) +
                  '% of reference residents)'}
              . {summary.cohort_territories} fixed-cohort territories in the mean ·{' '}
              {summary.reference_residents
                ? ((100 * summary.covered_residents) / summary.reference_residents).toFixed(1) + '%'
                : '0%'}{' '}
              of reference residents · {summary.weight_year} population weights
            </small>
            {summary.partial > 0 && (
              <small>
                {summary.partial} territories have a possible range. The endpoints allow missing inputs to
                take their full published values.
              </small>
            )}
            {from !== null && node.metric_id === tree.root && (
              <small>
                {summary.flips} of {summary.known} comparable changes reverse direction when one pillar
                receives 50% and the others 25%.
              </small>
            )}
            {summary.poverty_inputs && (
              <small>
                Poverty depth in these scores · {summary.poverty_inputs.survey} survey-based ·{' '}
                {summary.poverty_inputs.interpolated} with Atlas interpolation
                {from !== null ? ' at one or both dates' : ''}.{' '}
                {summary.poverty_inputs.provider > 0 && ` · ${summary.poverty_inputs.provider} World Bank modeled levels. `}
                {(summary.poverty_inputs.provider + summary.poverty_inputs.interpolated) > 0 && 'A gold ring marks estimated scores. '}
                <a href="#atlas-estimates">Estimate setting ↓</a>
              </small>
            )}
          </p>
        )}
      </div>
      {row && current && (
        <p className="pillar-selected">
          <strong>{view?.dataset.supports.find((s) => s.id === row.support_id)?.label}</strong> ·{' '}
          {row.value === null
            ? row.attributes.comparison_issue
              ? String(row.attributes.comparison_issue)
              : rangeLabel(row)
                ? 'Incomplete inputs · possible range ' + rangeLabel(row)
                : 'Insufficient evidence for a bounded score'
            : row.value.toFixed(2) + ' index points'}
          {from !== null && (
            <span>
              {' '}
              · {formatEndpoint(row.attributes.from_value)} → {formatEndpoint(row.attributes.to_value)}
            </span>
          )}
          {raw && (
            <span>
              {' '}
              ·{' '}
              {node.indicator_id === 'poverty_depth'
                ? (100 * raw.value).toLocaleString(undefined, { maximumFractionDigits: 3 }) +
                  '% average shortfall from the poverty line'
                : raw.value.toLocaleString(undefined, { maximumFractionDigits: 4 }) + ' ' + String(row.attributes.raw_unit)}{' '}
              in {year}
            </span>
          )}
          {raw?.ordinal_value !== undefined && <small>Original ordinal coding · {raw.ordinal_value}</small>}
          {sensitivityLabel(row) && <small>{sensitivityLabel(row)}</small>}
          {povertyLabel(row) && <small>{povertyLabel(row)}</small>}
          {raw?.parts && (
            <small>
              {Object.values(raw.parts)
                .filter((p) => p.group)
                .map((p) => p.group + ' · ' + p.value)
                .join(' / ')}
            </small>
          )}
          {raw?.survey && (
            <small>
              {raw.survey} · {raw.survey_year} survey · {raw.welfare_type} welfare
            </small>
          )}
          {Array.isArray(row.attributes.missing_inputs) && row.attributes.missing_inputs.length > 0 && (
            <small>
              Missing in {year} · {row.attributes.missing_inputs.join(', ')}
            </small>
          )}
          {from !== null &&
            Array.isArray(row.attributes.from_missing_inputs) &&
            row.attributes.from_missing_inputs.length > 0 && (
              <small>
                Missing in {from} · {row.attributes.from_missing_inputs.join(', ')}
              </small>
            )}
          {typeof row.attributes.poverty_issue === 'string' && <small>{row.attributes.poverty_issue}</small>}
        </p>
      )}
      {node.children.length > 0 && (
        <div className="pillar-children">
          {node.children.map((id) => (
            <button key={id} onClick={() => navigate(id)}>
              {nodes.get(id)!.label}{' '}
              <small>
                {(100 / node.children.length).toLocaleString(undefined, {
                  maximumFractionDigits: 1,
                })}
                % weight
                {levels[id] != null
                  ? ` · ${levels[id]!.toFixed(2)} ${from === null ? 'points' : 'points of change'}`
                  : ''}
              </small>
            </button>
          ))}
        </div>
      )}
      {!current && (
        <p>
          {year < metric.available_years[0]
            ? `Historical evidence at ${formatAstronomicalYear(year)} · ${summary?.known ?? 0} known records in the overview. Open a source layer for its full coverage.`
            : 'Comparable territorial levels cover 2012–2023.'}
        </p>
      )}
      {node.historical_metrics.length > 0 && (
        <details open={!current}>
          <summary>Historical evidence for this branch</summary>
          {!current && (
            <small>
              Choose a source layer to see documented differences among places. Counts and categories refer to
              the source period or sample.
            </small>
          )}
          <div className="pillar-links">
            {node.historical_metrics.map((id) => {
              const ref = manifest.condition_evidence?.find((r) => r.metric_id === id);
              return (
                ref && (
                  <button
                    key={id}
                    onClick={() =>
                      navigate(
                        id,
                        year < metric.available_years[0] || ref.available_years.includes(year)
                          ? year
                          : (tree.bce[id]?.example_year ?? ref.available_years[0]),
                      )
                    }
                  >
                    {ref.label} ↗
                  </button>
                )
              );
            })}
          </div>
        </details>
      )}
    </section>
  );
}

function formatEndpoint(v: unknown) {
  return typeof v === 'number' ? v.toFixed(2) : 'unknown';
}
