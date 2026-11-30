import { Fragment, useMemo, useState } from 'react';
import { formatAstronomicalYear as date, type AtlasReleaseManifest } from '@atlas/contracts';
import sourceRegistry from '../../../../data/registry/sources.json';
import fallbackHierarchy from '../../../../data/registry/research-hierarchy-v3.json';
import { artifactUrl } from '../data';
import { ledgerProgress, productInRelease, type LedgerIndicator, type SourceProduct } from '../sourceLedger';

const registry = new Map(sourceRegistry.sources.map(s => [s.id, s]));
export function SourcesPage({ manifest }: { manifest: AtlasReleaseManifest }) {
  const tree = ['2.0.0','3.0.0','4.0.0','5.0.0'].includes(manifest.research_hierarchy?.version ?? '') ? manifest.research_hierarchy! : fallbackHierarchy;
  const [query, setQuery] = useState('');
  const [domain, setDomain] = useState('all');
  const index=manifest.pillar_index;
  const [bceOnly,setBceOnly]=useState(false);
  const weights = new Map<string,number>();
  function addWeight(id:string,weight:number) {
    const n=index?.nodes.find(n=>n.metric_id===id);
    if(!n) return;
    weights.set(id,weight);
    for(const child of n.children) addWeight(child,weight/n.children.length);
  }
  if(index) addWeight(index.root,1);
  const [gapsOnly, setGapsOnly] = useState(false);
  const [expanded, setExpanded] = useState<Set<string>>(() => new Set());
  const [closedMatches, setClosedMatches] = useState<Set<string>>(() => new Set());
  const search = query.trim().toLowerCase();
  const filtering = Boolean(search || gapsOnly || bceOnly);
  const all = tree.domains.flatMap(d => d.subdomains.flatMap(s => s.indicators)) as LedgerIndicator[];
  const complete = all.filter(i => ledgerProgress(i, manifest).complete).length;
  const some = all.filter(i => ledgerProgress(i, manifest).released > 0).length;
  const historical = manifest.progress_pilot?.representation_summary;
  const toggle = (id: string) => setExpanded(previous => { const next = new Set(previous); if (next.has(id)) next.delete(id); else next.add(id); return next; });
  const visible = useMemo(() => tree.domains.filter(d => domain === 'all' || d.id === domain).map(d => ({ ...d,
    subdomains: d.subdomains.map(s => ({ ...s, indicators: (s.indicators as LedgerIndicator[]).filter(i => {
      const sourceNames = i.source_ids.map(id => sourceLabel(id,manifest)).join(' ');
      return `${d.label} ${s.label} ${i.label} ${sourceNames}`.toLowerCase().includes(search) && (!gapsOnly || !ledgerProgress(i, manifest).complete) && (!bceOnly || historicalProducts(i,manifest).length>0);
    }) })).filter(s => s.indicators.length),
  })).filter(d => d.subdomains.length), [tree, domain, search, gapsOnly, bceOnly, manifest]);
  const groupIds = visible.flatMap(d => [d.id, ...d.subdomains.map(s => s.id)]);
  const open = (id: string) => filtering ? !closedMatches.has(id) : expanded.has(id);
  const allOpen = groupIds.length > 0 && groupIds.every(open);
  const setGroups = (ids: string[], show: boolean) => {
    const update = filtering ? setClosedMatches : setExpanded;
    update(previous => {
      const next = new Set(previous);
      for (const id of ids) {
        if (filtering ? !show : show) next.add(id);
        else next.delete(id);
      }
      return next;
    });
  };
  return <main id="main-content" tabIndex={-1} className="sources-ledger">
    <header className="ledger-heading"><div><span className="eyebrow">The evidence behind the Atlas</span><h1>From sources to understanding.</h1>
      <p>One research tree. Expand a measure to see its taxonomy, sources, coverage and synthesis.</p></div>
      <div className="ledger-tally"><strong>{complete}<span> / {all.length}</span></strong><span>measures with every selected source product in release</span><small>{some} have some evidence · {all.length - some} await integration or source selection</small></div>
    </header>
    {historical && <p className="ledger-explainer">A population estimate or study count accompanies {historical.historical_with_frame.toLocaleString()} of {historical.historical_total.toLocaleString()} dated historical evidence records for at least part of their period. <a href={`?metric=condition:progress_pilot&year=-4999&release=${manifest.release_id}#index-breakdown`}>Explore the historical evidence ↗</a></p>}
    <p className="ledger-explainer">A check marks delivery of a specific source product. Coverage varies by place, date and measure. {index ? <a href={`?metric=${index.root}&year=2023&release=${manifest.release_id}`}>Explore the three-pillar index ↗</a> : manifest.progress_pilot ? <a href={`?metric=condition:progress_pilot&year=2023&release=${manifest.release_id}`}>Explore the four-domain Human Progress pilot ↗</a> : 'Domain indices are planned; no composite scores have been calculated.'}</p>
    <div className="ledger-toolbar">
      <label>Find a measure or source<input type="search" value={query} onChange={e => { setQuery(e.target.value); setClosedMatches(new Set()); }} placeholder="Life expectancy, justice, Seshat…" /></label>
      <label>Data vertical<select value={domain} onChange={e => setDomain(e.target.value)}><option value="all">All verticals</option>{tree.domains.map(d => <option key={d.id} value={d.id}>{d.label}</option>)}</select></label>
      {index && <label className="ledger-check"><input type="checkbox" checked={bceOnly} onChange={e=>{setBceOnly(e.target.checked);setClosedMatches(new Set());}}/> BCE condition evidence</label>}
      <label className="ledger-check"><input type="checkbox" checked={gapsOnly} onChange={e => { setGapsOnly(e.target.checked); setClosedMatches(new Set()); }} /> Remaining work</label>
      <button disabled={!groupIds.length} onClick={() => setGroups(groupIds, !allOpen)}>{allOpen ? 'Collapse groups' : 'Expand groups'}</button>
    </div>
    <div className="ledger-scroll" role="region" aria-label="Research evidence ledger" tabIndex={0}><table className="ledger-table">
      <caption>Data vertical → research area → measure → source product. Status applies to release {manifest.release_id}.</caption>
      <colgroup><col className="ledger-concept-col"/><col className="ledger-source-col"/><col className="ledger-coverage-col"/><col/><col/></colgroup>
      <thead><tr><th>Taxonomy / measure</th><th>Sources & synthesis</th><th>Coverage / next step</th><th>Acquired</th><th>In release</th></tr></thead>
      <tbody>{visible.map(d => {
        const leaves = d.subdomains.flatMap(s => s.indicators);
        const ready = leaves.filter(i => ledgerProgress(i, manifest).complete).length;
        const branch=index?.nodes.find(n=>n.metric_id==='condition:index_'+d.id);
        return <Fragment key={d.id}>
          <tr className="ledger-domain"><th scope="row"><TreeButton label={d.label} open={open(d.id)} onClick={() => setGroups([d.id], !open(d.id))} /></th><td>{branch ? <a href={`?metric=${branch.metric_id}&year=2023&release=${manifest.release_id}`}>⅓ of Human Progress ↗</a> : d.role === 'context' ? 'Descriptive context' : manifest.progress_pilot ? 'Research domain' : 'Future domain index'}<small>{leaves.length} measures · {d.subdomains.length} research areas</small></td><td>{ready} / {leaves.length} measures fully delivered</td><td colSpan={2}><span className="ledger-progress" role="img" aria-label={`${ready} of ${leaves.length} measures complete`}><span style={{width:`${100*ready/leaves.length}%`}}/></span></td></tr>
          {open(d.id) ? d.subdomains.map(s => <Fragment key={s.id}>
            <tr className="ledger-subdomain"><th scope="row"><TreeButton label={s.label} open={open(s.id)} onClick={() => setGroups([s.id], !open(s.id))} /></th><td colSpan={4}>{s.indicators.length} measures</td></tr>
            {open(s.id) ? s.indicators.map(i => {
              const p = ledgerProgress(i, manifest);
              const component=index?.nodes.find(n=>n.indicator_id===i.id);
              const bce=historicalProducts(i,manifest);
              const acquired = p.total > 0 && p.products.every(product => product.acquired ?? (productInRelease(product,manifest) || registry.get(product.source_id)?.downloaded === true));
              const conditions = (manifest.condition_evidence ?? []).filter(c => p.products.some(product => product.metric_ids.includes(c.metric_id)));
              const metrics = manifest.metrics.filter(m => p.products.some(product => product.metric_ids.includes(m.id)));
              const native = [...(manifest.economic_evidence?.datasets ?? []),...(manifest.institutional_evidence?.datasets ?? [])].filter(ds => p.products.some(product => product.dataset_ids.includes(ds.id)));
              // A shared product can contain observations from sources assigned to a different measure.
              const scoped = conditions.filter(c => c.sources.every(source => p.products.some(product =>
                product.source_id === source.registry_id && product.metric_ids.includes(c.metric_id))));
              const shared = conditions.length > scoped.length;
              const nativeMetrics = metrics.filter(m => !conditions.some(c => c.metric_id === m.id));
              const years = [...scoped.flatMap(c => [c.coverage.start_year,c.coverage.end_year]),...nativeMetrics.flatMap(m=>m.available_years),...native.flatMap(ds=>ds.available_years)];
              const vocab = tree.vocabularies.find(v => v.id === i.vocabulary_id);
              return <Fragment key={i.id}>
                <tr className="ledger-indicator"><th scope="row"><TreeButton label={i.label} open={expanded.has(i.id)} onClick={() => toggle(i.id)} />{component && <small><a href={`?metric=${component.metric_id}&year=2023&release=${manifest.release_id}`}>{((weights.get(component.metric_id) ?? 0)*100).toFixed(1)}% of index ↗</a></small>}{i.mvp_priority === 'later' ? <small>Later scope</small> : null}</th>
                  <td>{p.total ? `${p.released} / ${p.total} source products in release` : 'Source selection needed'}<small>{p.products.map(product => sourceLabel(product.source_id,manifest)).join(' · ')}</small></td>
                  <td>{years.length ? `${date(Math.min(...years))}–${date(Math.max(...years))}` : p.released ? 'Source-specific dates' : 'Evidence gap'}<small>{scoped.length ? `${scoped.reduce((n,c)=>n+c.coverage.known_values,0).toLocaleString()} known records · sampled coverage` : 'Expand for scope and taxonomy'}</small>{bce.length>0 && <small>{bce.length} dated BCE series · expand for records</small>}{shared && <small>Counts and dates exclude the shared study-sample dataset.</small>}</td>
                  <td><Status yes={acquired}/></td><td><Status yes={p.complete} partial={p.released > 0}/></td></tr>
                {expanded.has(i.id) ? <>
                  <tr className="ledger-detail"><td colSpan={5}>
                    <div className="ledger-detail-grid"><div><strong>Taxonomy & units</strong>
                      {vocab ? <div className="taxonomy-chips">{vocab.codes.map(c=><span key={c.id}>{c.label}</span>)}</div> : null}
                      {metrics.map(m=><p key={m.id}><a href={`?metric=${encodeURIComponent(m.id)}&year=${m.available_years.at(-1)}&release=${manifest.release_id}`}>{m.label} ↗</a><small>{m.unit}</small>{m.category_labels ? Object.values(m.category_labels).join(' · ') : m.display_scale.bins ? `Display boundaries: ${m.display_scale.bins.join(' / ')}. Bins are presentation, not inferred categories.` : vocab ? 'Source values retain their original units.' : 'Continuous source values.'}</p>)}
                      {!vocab && !metrics.length ? <p>{native.length ? 'Source-native units and categories are preserved in each linked data product.' : 'Detailed coding scheme and evidence still to be completed.'}</p> : null}
                    </div><div>{bce.length>0 && <><strong>BCE evidence</strong>{bce.map(ref=>{const count=index!.bce[ref.metric_id];return <p key={ref.metric_id}><a href={`?metric=${ref.metric_id}&year=${count.example_year}&release=${manifest.release_id}`}>{ref.label} ↗</a><small>{count.records} known records · {count.supports} source supports · {count.inferred} source or Atlas inferences</small></p>;})}</>}<strong>How it contributes</strong><p>{i.synthesis ?? tree.index_design.note}</p><p>{i.gap_note ?? 'No imputation or composite weighting is implied by this hierarchy.'}</p><small>Missing ≠ absent ≠ not applicable ≠ uncertain ≠ disputed. Source coverage is specific to each measure.</small></div></div>
                  </td></tr>
                  {p.products.map(product=><SourceRow key={product.source_id} product={product} manifest={manifest}/>)}
                </> : null}
              </Fragment>;
            }) : null}
          </Fragment>) : null}
        </Fragment>;
      })}</tbody>
    </table></div>
    {!visible.length ? <p>No matching measures.</p> : null}
    <details className="ledger-method"><summary>{manifest.progress_pilot ? 'How the pilot combines evidence' : 'How evidence will become an index'}</summary><p>{tree.index_design.note}</p><ul>{tree.index_design.requirements.map(r=><li key={r}>{r}</li>)}</ul><p>Original source values remain intact. Derived records carry input IDs, a versioned method, parameters and artifact checksums. Source models, source inferences and Atlas transformations are identified separately. No universal ancient backfill is claimed.</p></details>
  </main>;
}
function historicalProducts(i:LedgerIndicator,manifest:AtlasReleaseManifest) {
  return (manifest.condition_evidence ?? []).filter(c=> manifest.pillar_index?.bce[c.metric_id] &&
    c.sources.every(s=>i.products?.some(p=>p.source_id===s.registry_id && p.metric_ids.includes(c.metric_id))));
}
function TreeButton({label,open,onClick}:{label:string;open:boolean;onClick:()=>void}) { return <button className="tree-button" aria-expanded={open} onClick={onClick}><span aria-hidden="true">{open?'−':'+'}</span>{label}</button>; }
function Status({yes,partial=false}:{yes:boolean;partial?:boolean}) {return <span className={`ledger-status ${yes?'is-yes':partial?'is-partial':'is-open'}`}>{yes?'✓ Yes':partial?'◐ Some':'— No'}</span>;}
function sourceLabel(id:string,manifest:AtlasReleaseManifest) {return registry.get(id)?.label ?? (manifest.condition_evidence ?? []).flatMap(c=>c.sources).find(s=>s.registry_id===id)?.label ?? id.replaceAll('_',' ');}
function SourceRow({product:p,manifest}:{product:SourceProduct;manifest:AtlasReleaseManifest}) {
  const entry=registry.get(p.source_id);
  const sources=[...new Map((manifest.condition_evidence ?? []).filter(c=>p.metric_ids.includes(c.metric_id)).flatMap(c=>c.sources).filter(s=>s.registry_id===p.source_id).map(s=>[s.id,s])).values()];
  const released=productInRelease(p,manifest);
  const acquired=p.acquired ?? (released || entry?.downloaded === true);
  const url=sources[0]?.url ?? entry?.urls[0];
  const files=[...manifest.metrics.filter(m=>p.metric_ids.includes(m.id)),...(manifest.economic_evidence?.datasets ?? []).filter(d=>p.dataset_ids.includes(d.id)),...(manifest.institutional_evidence?.datasets ?? []).filter(d=>p.dataset_ids.includes(d.id))];
  return <tr className="ledger-source"><th scope="row">{url?<a href={url} target="_blank" rel="noreferrer">{sourceLabel(p.source_id,manifest)} ↗</a>:sourceLabel(p.source_id,manifest)}<small>{sources[0]?.license ?? entry?.license ?? 'Terms review outstanding'}</small></th>
    <td><p>{p.role}</p>{sources.length > 1 ? sources.map(s=><a key={s.id} className="ledger-download" href={s.url} target="_blank" rel="noreferrer">{s.label} · citation ↗</a>) : null}{files.map(f=><a className="ledger-download" key={f.id} href={artifactUrl(f.download_file)}>{f.label} · data ↓</a>)}</td>
    <td><small>{p.issue ?? (released ? 'Specified product is published. Geographic, temporal and methodological limits remain explicit.' : !acquired ? 'Acquire and pin this specific data product.' : 'Acquired source; selected measure still needs a validated adapter and release product.')}</small>{!released && !p.issue && entry?.blockers.length ? <details><summary>Open issue</summary><p>{entry.blockers.map(b=>b.replaceAll('_',' ')).join('; ')}</p></details> : null}</td>
    <td><Status yes={acquired}/></td><td><Status yes={released}/></td></tr>;
}
