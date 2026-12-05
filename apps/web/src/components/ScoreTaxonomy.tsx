import type { ScoreBand } from '@atlas/contracts';
import { artifactUrl } from '../data';
import { bandLabel, rawBand, points, type IndexEntry } from '../indexLedger';

export function ScoreScale({ entry, bands }: { entry: IndexEntry; bands: ScoreBand[] }) {
  const coverage = entry.node.score_coverage;
  return (
    <>
      <Scale entry={entry} bands={bands} />
      {coverage?.latest_year !== undefined && (
        <small>
          <strong>{coverage.latest_year}</strong> · {coverage.latest_survey} survey-based ·{' '}
          {coverage.latest_interpolated} interpolated{coverage.provider !== undefined && ` · ${coverage.latest_provider} World Bank modeled levels`}
        </small>
      )}
      {coverage?.survey !== undefined && (
        <small>
          All scored years, poverty depth · {coverage.survey.toLocaleString()} survey-based ·{' '}
          {coverage.interpolated!.toLocaleString()} with Atlas interpolation{coverage.provider !== undefined && ` · ${coverage.provider} World Bank modeled levels`}
        </small>
      )}
      {coverage && (
        <small>
          {coverage.known.toLocaleString()} / {coverage.total.toLocaleString()} territory-years scored ·{' '}
          {(coverage.total - coverage.known).toLocaleString()} missing
        </small>
      )}
    </>
  );
}

function Scale({ entry, bands }: { entry: IndexEntry; bands: ScoreBand[] }) {
  const t = entry.node.taxonomy!;
  if (t.kind === 'signal' && t.categories)
    return (
      <div className="score-scale">
        <strong>{t.estimate_scale
          ? 'Continuous estimate on the source category scale'
          : `Ordinal · ${Object.keys(t.categories).length} source categories`}</strong>
        {t.estimate_scale && (
          <small>
            V-Dem estimates positions between these category anchors. The download includes the original
            ordinal codes and each source field’s published uncertainty bounds.
          </small>
        )}
        {t.paired_mean && t.estimate_scale && (
          <small>Women’s and men’s estimates each receive half the weight. Both are required.</small>
        )}
        {t.paired_mean && !t.estimate_scale && (
          <small>
            Women’s and men’s codes each carry half the weight. Both are required. Their mean has{' '}
            {entry.levels?.length} possible levels.
          </small>
        )}
        <ul>
          {Object.entries(t.categories).map(([code, label]) => (
            <li key={code}>
              <b>{code}</b> {label}
            </li>
          ))}
        </ul>
      </div>
    );
  if (entry.levels)
    return (
      <div className="score-scale">
        <strong>Discrete · {entry.levels.length} territorial levels</strong>
        <small>{entry.levels.map(points).join(' · ')} points. Regional means can fall between levels.</small>
      </div>
    );
  if (t.kind === 'signal')
    return (
      <div className="score-scale">
        <strong>Continuous · {t.unit}</strong>
        <ul>
          {bands.map((b, i) => (
            <li key={b.lower}>
              {b.label} · {rawBand(t, bands, i)}
            </li>
          ))}
        </ul>
        {t.transform !== 'linear' && <small>Raw thresholds rounded for display.</small>}
      </div>
    );
  return (
    <div className="score-scale">
      <strong>Continuous · 0–100 points</strong>
      <div className="score-bands">
        {bands.map((b, i) => (
          <span key={b.lower}>{bandLabel(bands, i)}</span>
        ))}
      </div>
    </div>
  );
}

export function ScoredInput({ entry }: { entry: IndexEntry }) {
  const t = entry.node.taxonomy!;
  if (t.kind !== 'signal') return null;
  const mapping = t.categories
    ? Object.keys(t.categories)
        .map((c) => c + ' → ' + points((100 * (Number(c) - t.zero)) / (t.hundred - t.zero)))
        .join(' · ')
    : points(t.zero) + ' → 0 points · ' + points(t.hundred) + ' → 100 points';
  return (
    <div className="scored-input">
      {t.inputs.map((i) => (
        <a key={i.file} href={artifactUrl(i.file)} download>
          {i.label} ↓
        </a>
      ))}
      <small>
        {t.unit} ·{' '}
        {t.transform === 'log' ? 'logarithmic' : t.transform === 'log1p' ? 'log(1 + rate)' : 'linear'}
      </small>
      <small>
        {t.categories ? 'Source code → points · ' : ''}
        {mapping}
      </small>
    </div>
  );
}
