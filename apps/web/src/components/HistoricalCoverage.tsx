import { useState } from 'react';
import { formatAstronomicalYear as date, type AtlasReleaseManifest } from '@atlas/contracts';
import { caseCount, keyOf, numberOf, type CoverageSelection } from '../representation';

export function HistoricalCoverage({
  coverage,
  manifest,
  year,
  selected,
  onSelect,
  setKind,
  setPlace,
}: {
  coverage: CoverageSelection;
  manifest: AtlasReleaseManifest;
  year: number;
  selected: string | null;
  onSelect: (id: string | null) => void;
  setKind: (s: string) => void;
  setPlace: (s: string) => void;
}) {
  const [limit, setLimit] = useState(8);
  const { cases: rows, eligible, kind, kinds, place } = coverage;
  const chosen = rows.find((r) => keyOf(r) === selected);
  const visible = [...rows].sort(
    (a, b) => Number(b.level === 'national') - Number(a.level === 'national'),
  );
  const list = visible.slice(0, limit);
  if (chosen && !list.includes(chosen)) list.unshift(chosen);
  return (
    <section className="historical-coverage" aria-label="Historical population coverage">
      <h3>How many people does the evidence cover?</h3>
      <p>
        Choose a record to see who was counted, the period it describes and the assumption behind the
        estimate.
      </p>
      <div className="coverage-toolbar">
        <label>
          Evidence type{' '}
          <select
            value={kind}
            onChange={(e) => {
              setKind(e.target.value);
              setLimit(8);
            }}
          >
            <option value="">All evidence types</option>
            {manifest.metrics
              .filter((m) => kinds.has(m.id) || m.id === kind)
              .map((m) => (
                <option key={m.id} value={m.id}>
                  {m.label}
                </option>
              ))}
          </select>
        </label>
        <label>
          Find a place
          <input
            type="search"
            value={place}
            onChange={(e) => {
              setPlace(e.target.value);
              setLimit(8);
            }}
          />
        </label>
        <span aria-live="polite">
          {rows.length.toLocaleString()} of {eligible.length.toLocaleString()} population records
        </span>
      </div>
      <div className="coverage-list">
        {list.map((r) => (
          <details key={keyOf(r)} open={chosen === r}>
            <summary
              onClick={(event) => {
                event.preventDefault();
                onSelect(chosen === r ? null : keyOf(r));
              }}
            >
              <span>
                {r.place}
                <small>{r.unit}</small>
              </span>
              <strong>{caseCount(r)}</strong>
            </summary>
            <p>{r.statement}</p>
            <small>Population frame · {r.frame}</small>
            <p>{r.method}</p>
            {r.low != null && r.high != null && r.value != null && (
              <p>
                Possible count · {numberOf(r.low)}–{numberOf(r.high)}
              </p>
            )}
            {r.alternative && <p>{r.alternative}</p>}
            <small>
              {r.basis === 'period_summary' ? 'Period summary · ' : ''}
              {date(r.start)}
              {r.end > r.start + 1 ? '–' + date(r.end - 1) : ''}
            </small>
            <a
              href={
                '?metric=' +
                encodeURIComponent(r.metric) +
                '&year=' +
                year +
                '&release=' +
                manifest.release_id +
                '&evidence=' +
                encodeURIComponent(r.id) +
                '#condition-title'
              }
            >
              Inspect this record and its sources ↗
            </a>
          </details>
        ))}
      </div>
      {visible.length > limit && (
        <button onClick={() => setLimit(limit + 20)}>Show more population records</button>
      )}
      {!eligible.length && (
        <p>No compatible population frame has been established for this selection.</p>
      )}
      {eligible.length > 0 && !rows.length && <p>No population records match these filters.</p>}
    </section>
  );
}
