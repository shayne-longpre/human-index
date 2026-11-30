import { Fragment, useMemo, useState } from 'react';
import { type AtlasReleaseManifest } from '@atlas/contracts';
import fallbackHierarchy from '../../../../data/registry/research-hierarchy-v3.json';
import releases from '../../releases.json';
import { ledgerProgress, type LedgerIndicator } from '../sourceLedger';
import { indexLedger, points, type IndexEntry } from '../indexLedger';
import { LedgerSignal, historicalProducts, sourceLabel, TreeButton } from './LedgerSignal';
import { ScoreScale } from './ScoreTaxonomy';

export function SourcesPage({ manifest }: { manifest: AtlasReleaseManifest }) {
  const tree = ['2.0.0', '3.0.0', '4.0.0', '5.0.0'].includes(manifest.research_hierarchy?.version ?? '')
    ? manifest.research_hierarchy!
    : fallbackHierarchy;
  const [query, setQuery] = useState('');
  const [domain, setDomain] = useState('all');
  const index = manifest.pillar_index;
  const [bceOnly, setBceOnly] = useState(false);
  const scoring = useMemo(() => (index ? indexLedger(index) : null), [index]);
  const showIndex = Boolean(index?.display_bands && scoring);
  const [gapsOnly, setGapsOnly] = useState(false);
  const [expanded, setExpanded] = useState<Set<string>>(
    () => new Set(showIndex && index ? [index.root] : []),
  );
  const [closedMatches, setClosedMatches] = useState<Set<string>>(() => new Set());
  const search = query.trim().toLowerCase();
  const filtering = Boolean(search || gapsOnly || bceOnly || (showIndex && domain !== 'all'));
  const all = tree.domains.flatMap((d) => d.subdomains.flatMap((s) => s.indicators)) as LedgerIndicator[];
  const complete = all.filter((i) => ledgerProgress(i, manifest).complete).length;
  const some = all.filter((i) => ledgerProgress(i, manifest).released > 0).length;
  const historical = manifest.progress_pilot?.representation_summary;
  const toggle = (id: string) =>
    setExpanded((previous) => {
      const next = new Set(previous);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  const visible = useMemo(
    () =>
      tree.domains
        .filter((d) => domain === 'all' || d.id === domain)
        .map((d) => ({
          ...d,
          subdomains: d.subdomains
            .map((s) => ({
              ...s,
              indicators: (s.indicators as LedgerIndicator[]).filter((i) => {
                const sourceNames = i.source_ids.map((id) => sourceLabel(id, manifest)).join(' ');
                const signal = showIndex ? scoring?.signals.get(i.id) : undefined;
                const taxonomy = signal?.node.taxonomy;
                const labels =
                  taxonomy?.kind === 'signal'
                    ? [
                        taxonomy.unit,
                        ...Object.values(taxonomy.categories ?? {}),
                        ...taxonomy.inputs.map((input) => input.label),
                      ].join(' ')
                    : '';
                return (
                  `${d.label} ${s.label} ${i.label} ${sourceNames} ${signal?.path.join(' ') ?? ''} ${labels}`
                    .toLowerCase()
                    .includes(search) &&
                  (!gapsOnly || !ledgerProgress(i, manifest).complete) &&
                  (!bceOnly || historicalProducts(i, manifest).length > 0)
                );
              }),
            }))
            .filter((s) => s.indicators.length),
        }))
        .filter((d) => d.subdomains.length),
    [tree, domain, search, gapsOnly, bceOnly, manifest, scoring, showIndex],
  );
  const matches = new Map(
    visible.flatMap((d) => d.subdomains.flatMap((s) => s.indicators.map((i) => [i.id, i] as const))),
  );
  const research = showIndex
    ? visible
        .map((d) => ({
          ...d,
          subdomains: d.subdomains
            .map((s) => ({ ...s, indicators: s.indicators.filter((i) => !scoring!.signals.has(i.id)) }))
            .filter((s) => s.indicators.length),
        }))
        .filter((d) => d.subdomains.length)
    : visible;
  function hasMatch(entry: IndexEntry): boolean {
    return entry.node.indicator_id ? matches.has(entry.node.indicator_id) : entry.children.some(hasMatch);
  }
  const groupIds = [
    ...research.flatMap((d) => [d.id, ...d.subdomains.map((s) => s.id)]),
    ...(showIndex && research.length ? ['research-catalog'] : []),
    ...(showIndex
      ? [...scoring!.rows.values()]
          .filter((n) => n.children.length && hasMatch(n))
          .map((n) => n.node.metric_id)
      : []),
  ];
  const open = (id: string) => (filtering ? !closedMatches.has(id) : expanded.has(id));
  const allOpen = groupIds.length > 0 && groupIds.every(open);
  const setGroups = (ids: string[], show: boolean) => {
    const update = filtering ? setClosedMatches : setExpanded;
    update((previous) => {
      const next = new Set(previous);
      for (const id of ids) {
        if (filtering ? !show : show) next.add(id);
        else next.delete(id);
      }
      return next;
    });
  };
  function signal(i: LedgerIndicator, entry?: IndexEntry) {
    return (
      <LedgerSignal
        key={i.id}
        indicator={i}
        manifest={manifest}
        entry={entry}
        mapEntry={scoring?.signals.get(i.id)}
        vocab={tree.vocabularies.find((v) => v.id === i.vocabulary_id)}
        note={tree.index_design.note}
        expanded={expanded.has(i.id)}
        toggle={() => toggle(i.id)}
      />
    );
  }
  function indexRows(entry: IndexEntry, depth: number): React.ReactNode {
    if (!hasMatch(entry)) return null;
    const n = entry.node;
    if (n.indicator_id) return signal(matches.get(n.indicator_id)!, entry);
    const t = n.taxonomy;
    if (t?.kind !== 'mean') return null;
    const count = entry.children.length;
    const rule =
      count === 1
        ? 'Uses the single child score directly.'
        : 'Average of ' + count + ' inputs, ' + points(100 / count) + '% each.';
    return (
      <Fragment key={n.metric_id}>
        <tr className={depth === 0 ? 'ledger-index-root' : 'ledger-index-parent'} data-node={n.metric_id}>
          <th scope="row" style={{ paddingLeft: 16 + depth * 12 }}>
            <TreeButton
              label={n.label}
              open={open(n.metric_id)}
              onClick={() => setGroups([n.metric_id], !open(n.metric_id))}
            />
            <small>
              <a href={`?metric=${n.metric_id}&year=2023&release=${manifest.release_id}`}>
                {depth === 0 ? 'Open index map' : points(entry.weight * 100) + '% of index'} ↗
              </a>
            </small>
          </th>
          <td>
            {t.concept}
            <small>
              {rule} {entry.children.map((c) => c.node.label).join(' · ')}
            </small>
          </td>
          <td>
            <ScoreScale entry={entry} bands={index!.display_bands!} />
          </td>
          <td colSpan={2}>
            <small>Calculated from {count === 1 ? 'its input' : 'all child scores'}</small>
          </td>
        </tr>
        {open(n.metric_id) && entry.children.map((c) => indexRows(c, depth + 1))}
      </Fragment>
    );
  }
  return (
    <main id="main-content" tabIndex={-1} className="sources-ledger">
      <header className="ledger-heading">
        <div>
          <span className="eyebrow">The evidence behind the Atlas</span>
          <h1>From sources to understanding.</h1>
          <p>
            {showIndex
              ? 'Follow the index from its three pillars to the signals and sources behind each score.'
              : 'Expand a measure to see its taxonomy, sources, coverage and synthesis.'}
          </p>
        </div>
        <div className="ledger-tally">
          <strong>
            {complete}
            <span> / {all.length}</span>
          </strong>
          <span>measures with every selected source product in release</span>
          <small>
            {some} have some evidence · {all.length - some} await integration or source selection
          </small>
        </div>
      </header>
      {manifest.release_id !== releases.current && (
        <p className="ledger-explainer">
          Viewing an archived release.{' '}
          <a href={`?page=sources&release=${releases.current}`}>Open the current index hierarchy ↗</a>
        </p>
      )}
      {historical && !showIndex && (
        <p className="ledger-explainer">
          A population estimate or study count accompanies {historical.historical_with_frame.toLocaleString()}{' '}
          of {historical.historical_total.toLocaleString()} dated historical evidence records for at least
          part of their period.{' '}
          <a
            href={`?metric=condition:progress_pilot&year=-4999&release=${manifest.release_id}#index-breakdown`}
          >
            Explore the historical evidence ↗
          </a>
        </p>
      )}
      {showIndex && (
        <p className="ledger-explainer">
          Scores cover 2012–2023. Each parent needs every child. Low, lower-middle, upper-middle and high
          denote successive 25-point bands. For continuous signals the table shows their equivalents in source
          units. Historical evidence retains its source categories and dates.
        </p>
      )}
      <p className="ledger-explainer">
        A check marks delivery of a specific source product. Coverage varies by place, date and measure.{' '}
        {index ? (
          <a href={`?metric=${index.root}&year=2023&release=${manifest.release_id}`}>
            Explore the three-pillar index ↗
          </a>
        ) : manifest.progress_pilot ? (
          <a href={`?metric=condition:progress_pilot&year=2023&release=${manifest.release_id}`}>
            Explore the four-domain Human Progress pilot ↗
          </a>
        ) : (
          'Domain indices are planned; no composite scores have been calculated.'
        )}
      </p>
      <div className="ledger-toolbar">
        <label>
          Find a measure or source
          <input
            type="search"
            value={query}
            onChange={(e) => {
              setQuery(e.target.value);
              setClosedMatches(new Set());
            }}
            placeholder="Life expectancy, justice, Seshat…"
          />
        </label>
        <label>
          Data vertical
          <select
            value={domain}
            onChange={(e) => {
              setDomain(e.target.value);
              setClosedMatches(new Set());
            }}
          >
            <option value="all">All verticals</option>
            {tree.domains.map((d) => (
              <option key={d.id} value={d.id}>
                {d.label}
              </option>
            ))}
          </select>
        </label>
        {index && (
          <label className="ledger-check">
            <input
              type="checkbox"
              checked={bceOnly}
              onChange={(e) => {
                setBceOnly(e.target.checked);
                setClosedMatches(new Set());
              }}
            />{' '}
            BCE condition evidence
          </label>
        )}
        <label className="ledger-check">
          <input
            type="checkbox"
            checked={gapsOnly}
            onChange={(e) => {
              setGapsOnly(e.target.checked);
              setClosedMatches(new Set());
            }}
          />{' '}
          Remaining work
        </label>
        <button disabled={!groupIds.length} onClick={() => setGroups(groupIds, !allOpen)}>
          {allOpen ? 'Collapse groups' : 'Expand groups'}
        </button>
      </div>
      <div className="ledger-scroll" role="region" aria-label="Research evidence ledger" tabIndex={0}>
        <table className="ledger-table">
          <caption>
            {showIndex
              ? 'Index → pillar → signal → source product.'
              : 'Data vertical → research area → measure → source product.'}{' '}
            Status applies to release {manifest.release_id}.
          </caption>
          <colgroup>
            <col className="ledger-concept-col" />
            <col className="ledger-source-col" />
            <col className="ledger-coverage-col" />
            <col />
            <col />
          </colgroup>
          <thead>
            <tr>
              <th>Taxonomy / measure</th>
              <th>Sources & synthesis</th>
              <th>{showIndex ? 'Scale / coverage' : 'Coverage / next step'}</th>
              <th>Acquired</th>
              <th>In release</th>
            </tr>
          </thead>
          <tbody>
            {showIndex && indexRows(scoring!.root, 0)}
            {showIndex && research.length > 0 && (
              <tr className="ledger-domain ledger-catalog">
                <th scope="row">
                  <TreeButton
                    label="Supporting evidence & research roadmap"
                    open={open('research-catalog')}
                    onClick={() => setGroups(['research-catalog'], !open('research-catalog'))}
                  />
                </th>
                <td colSpan={4}>
                  Additional measures grouped by subject. These groups have no aggregate score.
                </td>
              </tr>
            )}
            {(!showIndex || open('research-catalog')) &&
              research.map((d) => {
                const leaves = d.subdomains.flatMap((s) => s.indicators);
                const ready = leaves.filter((i) => ledgerProgress(i, manifest).complete).length;
                const branch =
                  !showIndex && index?.nodes.find((n) => n.metric_id === 'condition:index_' + d.id);
                return (
                  <Fragment key={d.id}>
                    <tr className="ledger-domain">
                      <th scope="row">
                        <TreeButton
                          label={d.label}
                          open={open(d.id)}
                          onClick={() => setGroups([d.id], !open(d.id))}
                        />
                      </th>
                      <td>
                        {branch ? (
                          <a href={`?metric=${branch.metric_id}&year=2023&release=${manifest.release_id}`}>
                            ⅓ of Human Progress ↗
                          </a>
                        ) : d.role === 'context' ? (
                          'Descriptive context'
                        ) : manifest.progress_pilot ? (
                          'Research domain'
                        ) : (
                          'Future domain index'
                        )}
                        <small>
                          {leaves.length} measures · {d.subdomains.length} research areas
                        </small>
                      </td>
                      <td>
                        {ready} / {leaves.length} measures fully delivered
                      </td>
                      <td colSpan={2}>
                        <span
                          className="ledger-progress"
                          role="img"
                          aria-label={`${ready} of ${leaves.length} measures complete`}
                        >
                          <span style={{ width: `${(100 * ready) / leaves.length}%` }} />
                        </span>
                      </td>
                    </tr>
                    {open(d.id)
                      ? d.subdomains.map((s) => (
                          <Fragment key={s.id}>
                            <tr className="ledger-subdomain">
                              <th scope="row">
                                <TreeButton
                                  label={s.label}
                                  open={open(s.id)}
                                  onClick={() => setGroups([s.id], !open(s.id))}
                                />
                              </th>
                              <td colSpan={4}>{s.indicators.length} measures</td>
                            </tr>
                            {open(s.id)
                              ? s.indicators.map((i) => {
                                  return signal(i);
                                })
                              : null}
                          </Fragment>
                        ))
                      : null}
                  </Fragment>
                );
              })}
          </tbody>
        </table>
      </div>
      {!visible.length ? <p>No matching measures.</p> : null}
      <details className="ledger-method">
        <summary>
          {showIndex
            ? 'How the index combines evidence'
            : manifest.progress_pilot
              ? 'How the pilot combines evidence'
              : 'How evidence will become an index'}
        </summary>
        <p>{tree.index_design.note}</p>
        <ul>
          {tree.index_design.requirements.map((r) => (
            <li key={r}>{r}</li>
          ))}
        </ul>
        <p>
          Original source values remain intact. Derived records carry input IDs, a versioned method,
          parameters and artifact checksums. Source models, source inferences and Atlas transformations are
          identified separately. No universal ancient backfill is claimed.
        </p>
      </details>
    </main>
  );
}
