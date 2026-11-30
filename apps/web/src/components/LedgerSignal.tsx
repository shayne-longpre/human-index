import { Fragment } from 'react';
import {
  formatAstronomicalYear as date,
  type AtlasReleaseManifest,
  type ResearchHierarchy,
} from '@atlas/contracts';
import sourceRegistry from '../../../../data/registry/sources.json';
import { artifactUrl } from '../data';
import { ledgerProgress, productInRelease, type LedgerIndicator, type SourceProduct } from '../sourceLedger';
import { points, type IndexEntry } from '../indexLedger';
import { ScoredInput, ScoreScale } from './ScoreTaxonomy';

const registry = new Map(sourceRegistry.sources.map((s) => [s.id, s]));
export function LedgerSignal({
  indicator: i,
  manifest,
  entry,
  mapEntry,
  expanded,
  toggle,
  vocab,
  note,
}: {
  indicator: LedgerIndicator;
  manifest: AtlasReleaseManifest;
  entry?: IndexEntry;
  mapEntry?: IndexEntry;
  expanded: boolean;
  toggle: () => void;
  vocab?: ResearchHierarchy['vocabularies'][number];
  note: string;
}) {
  const p = ledgerProgress(i, manifest);
  const index = manifest.pillar_index;
  const bce = historicalProducts(i, manifest);
  const acquired =
    p.total > 0 &&
    p.products.every(
      (product) =>
        product.acquired ??
        (productInRelease(product, manifest) || registry.get(product.source_id)?.downloaded === true),
    );
  const conditions = (manifest.condition_evidence ?? []).filter((c) =>
    p.products.some((product) => product.metric_ids.includes(c.metric_id)),
  );
  const metrics = manifest.metrics.filter((m) =>
    p.products.some((product) => product.metric_ids.includes(m.id)),
  );
  const native = [
    ...(manifest.economic_evidence?.datasets ?? []),
    ...(manifest.institutional_evidence?.datasets ?? []),
  ].filter((ds) => p.products.some((product) => product.dataset_ids.includes(ds.id)));
  // A shared product can contain observations from sources assigned to a different measure.
  const scoped = conditions.filter((c) =>
    c.sources.every((source) =>
      p.products.some(
        (product) => product.source_id === source.registry_id && product.metric_ids.includes(c.metric_id),
      ),
    ),
  );
  const shared = conditions.length > scoped.length;
  const nativeMetrics = metrics.filter((m) => !conditions.some((c) => c.metric_id === m.id));
  const years = [
    ...scoped.flatMap((c) => [c.coverage.start_year, c.coverage.end_year]),
    ...nativeMetrics.flatMap((m) => m.available_years),
    ...native.flatMap((ds) => ds.available_years),
  ];

  return (
    <Fragment key={i.id}>
      <tr className="ledger-indicator" data-indicator={i.id}>
        <th scope="row">
          <TreeButton label={entry?.node.label ?? i.label} open={expanded} onClick={toggle} />
          {mapEntry && (
            <small>
              <a href={`?metric=${mapEntry.node.metric_id}&year=2023&release=${manifest.release_id}`}>
                {points(mapEntry.weight * 100)}% of index ↗
              </a>
            </small>
          )}
          {i.mvp_priority === 'later' ? <small>Later scope</small> : null}
        </th>
        <td>
          {entry && <ScoredInput entry={entry} />}
          <small>
            {p.total ? `${p.released} / ${p.total} source products in release` : 'Source selection needed'}
          </small>
          <small>{p.products.map((product) => sourceLabel(product.source_id, manifest)).join(' · ')}</small>
        </td>
        <td>
          {entry && <ScoreScale entry={entry} bands={index!.display_bands!} />}
          <small>
            {years.length
              ? `${entry ? 'Related evidence · ' : ''}${date(Math.min(...years))}–${date(Math.max(...years))}`
              : p.released
                ? 'Source-specific dates'
                : 'Evidence gap'}
          </small>
          <small>
            {scoped.length
              ? `${scoped.reduce((n, c) => n + c.coverage.known_values, 0).toLocaleString()} known records · sampled coverage`
              : 'Expand for scope and taxonomy'}
          </small>
          {bce.length > 0 && <small>{bce.length} dated BCE series · expand for records</small>}
          {shared && <small>Counts and dates exclude the shared study-sample dataset.</small>}
        </td>
        <td>
          <Status yes={acquired} />
        </td>
        <td>
          <Status yes={p.complete} partial={p.released > 0} />
        </td>
      </tr>
      {expanded ? (
        <>
          <tr className="ledger-detail">
            <td colSpan={5}>
              <div className="ledger-detail-grid">
                <div>
                  <strong>{entry ? 'Source products and native taxonomies' : 'Taxonomy & units'}</strong>
                  {vocab ? (
                    <div className="taxonomy-chips">
                      {vocab.codes.map((c) => (
                        <span key={c.id}>{c.label}</span>
                      ))}
                    </div>
                  ) : null}
                  {metrics.map((m) => (
                    <p key={m.id}>
                      <a
                        href={`?metric=${encodeURIComponent(m.id)}&year=${m.available_years.at(-1)}&release=${manifest.release_id}`}
                      >
                        {m.label} ↗
                      </a>
                      <small>{m.unit}</small>
                      {m.category_labels
                        ? Object.values(m.category_labels).join(' · ')
                        : m.display_scale.bins
                          ? `Display boundaries: ${m.display_scale.bins.join(' / ')}. Bins are presentation, not inferred categories.`
                          : vocab
                            ? 'Source values retain their original units.'
                            : 'Continuous source values.'}
                    </p>
                  ))}
                  {!vocab && !metrics.length ? (
                    <p>
                      {native.length
                        ? 'Source-native units and categories are preserved in each linked data product.'
                        : 'Detailed coding scheme and evidence still to be completed.'}
                    </p>
                  ) : null}
                </div>
                <div>
                  {bce.length > 0 && (
                    <>
                      <strong>BCE evidence</strong>
                      {bce.map((ref) => {
                        const count = index!.bce[ref.metric_id];
                        return (
                          <p key={ref.metric_id}>
                            <a
                              href={`?metric=${ref.metric_id}&year=${count.example_year}&release=${manifest.release_id}`}
                            >
                              {ref.label} ↗
                            </a>
                            <small>
                              {count.records} known records · {count.supports} source supports ·{' '}
                              {count.inferred} source or Atlas inferences
                            </small>
                          </p>
                        );
                      })}
                    </>
                  )}
                  <strong>How it contributes</strong>
                  <p>{i.synthesis ?? note}</p>
                  <p>{i.gap_note ?? 'No imputation or composite weighting is implied by this hierarchy.'}</p>
                  <small>
                    Missing ≠ absent ≠ not applicable ≠ uncertain ≠ disputed. Source coverage is specific to
                    each measure.
                  </small>
                </div>
              </div>
            </td>
          </tr>
          {p.products.map((product) => (
            <SourceRow key={product.source_id} product={product} manifest={manifest} />
          ))}
        </>
      ) : null}
    </Fragment>
  );
}
export function historicalProducts(i: LedgerIndicator, manifest: AtlasReleaseManifest) {
  return (manifest.condition_evidence ?? []).filter(
    (c) =>
      manifest.pillar_index?.bce[c.metric_id] &&
      c.sources.every((s) =>
        i.products?.some((p) => p.source_id === s.registry_id && p.metric_ids.includes(c.metric_id)),
      ),
  );
}
export function TreeButton({ label, open, onClick }: { label: string; open: boolean; onClick: () => void }) {
  return (
    <button className="tree-button" aria-expanded={open} onClick={onClick}>
      <span aria-hidden="true">{open ? '−' : '+'}</span>
      {label}
    </button>
  );
}
function Status({ yes, partial = false }: { yes: boolean; partial?: boolean }) {
  return (
    <span className={`ledger-status ${yes ? 'is-yes' : partial ? 'is-partial' : 'is-open'}`}>
      {yes ? '✓ Yes' : partial ? '◐ Some' : '— No'}
    </span>
  );
}
export function sourceLabel(id: string, manifest: AtlasReleaseManifest) {
  return (
    registry.get(id)?.label ??
    (manifest.condition_evidence ?? []).flatMap((c) => c.sources).find((s) => s.registry_id === id)?.label ??
    id.replaceAll('_', ' ')
  );
}
function SourceRow({ product: p, manifest }: { product: SourceProduct; manifest: AtlasReleaseManifest }) {
  const entry = registry.get(p.source_id);
  const sources = [
    ...new Map(
      (manifest.condition_evidence ?? [])
        .filter((c) => p.metric_ids.includes(c.metric_id))
        .flatMap((c) => c.sources)
        .filter((s) => s.registry_id === p.source_id)
        .map((s) => [s.id, s]),
    ).values(),
  ];
  const released = productInRelease(p, manifest);
  const acquired = p.acquired ?? (released || entry?.downloaded === true);
  const url = sources[0]?.url ?? entry?.urls[0];
  const files = [
    ...manifest.metrics.filter((m) => p.metric_ids.includes(m.id)),
    ...(manifest.economic_evidence?.datasets ?? []).filter((d) => p.dataset_ids.includes(d.id)),
    ...(manifest.institutional_evidence?.datasets ?? []).filter((d) => p.dataset_ids.includes(d.id)),
  ];
  return (
    <tr className="ledger-source">
      <th scope="row">
        {url ? (
          <a href={url} target="_blank" rel="noreferrer">
            {sourceLabel(p.source_id, manifest)} ↗
          </a>
        ) : (
          sourceLabel(p.source_id, manifest)
        )}
        <small>{sources[0]?.license ?? entry?.license ?? 'Terms review outstanding'}</small>
      </th>
      <td>
        <p>{p.role}</p>
        {sources.length > 1
          ? sources.map((s) => (
              <a key={s.id} className="ledger-download" href={s.url} target="_blank" rel="noreferrer">
                {s.label} · citation ↗
              </a>
            ))
          : null}
        {files.map((f) => (
          <a className="ledger-download" key={f.id} href={artifactUrl(f.download_file)}>
            {f.label} · data ↓
          </a>
        ))}
      </td>
      <td>
        <small>
          {p.issue ??
            (released
              ? 'Specified product is published. Geographic, temporal and methodological limits remain explicit.'
              : !acquired
                ? 'Acquire and pin this specific data product.'
                : 'Acquired source; selected measure still needs a validated adapter and release product.')}
        </small>
        {!released && !p.issue && entry?.blockers.length ? (
          <details>
            <summary>Open issue</summary>
            <p>{entry.blockers.map((b) => b.replaceAll('_', ' ')).join('; ')}</p>
          </details>
        ) : null}
      </td>
      <td>
        <Status yes={acquired} />
      </td>
      <td>
        <Status yes={released} />
      </td>
    </tr>
  );
}
