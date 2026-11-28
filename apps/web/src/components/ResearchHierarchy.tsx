import type { AtlasReleaseManifest, ResearchIndicator } from '@atlas/contracts';
import registry from '../../../../data/registry/sources.json';
import { releaseRoot } from '../data';

export function ResearchHierarchy({ manifest }: { manifest: AtlasReleaseManifest }) {
  const hierarchy = manifest.research_hierarchy;
  if (!hierarchy) return null;
  const tables = [
    ...(manifest.institutional_evidence?.datasets ?? []).map((item) => ({ ...item, page: 'institutions' })),
    ...(manifest.economic_evidence?.datasets ?? []).map((item) => ({ ...item, page: 'economics' })),
  ];
  const sources = new Map(registry.sources.map((item) => [item.id, item]));
  function evidence(indicator: ResearchIndicator) {
    const metric = manifest.metrics.find((item) => item.id === indicator.metric_id);
    if (metric) return <a href={`?release=${manifest.release_id}&metric=${metric.id}&year=${metric.available_years.at(-1)}`}>Atlas measure ↗</a>;
    const table = tables.find((item) => item.id === indicator.dataset_id);
    if (table) return <a href={`?release=${manifest.release_id}&page=${table.page}&indicator=${table.id}&year=${table.available_years.at(-1)}`}>Source table · {table.known_value_count.toLocaleString()} values ↗</a>;
    return <span>{indicator.vocabulary_id ? 'Vocabulary defined · claims not yet coded' : 'Indicator development pending'}</span>;
  }
  return <section className="source-section" aria-labelledby="research-hierarchy-title">
    <div className="section-intro">
      <span className="eyebrow">Research hierarchy · version {hierarchy.version}</span>
      <h2 id="research-hierarchy-title">Domains, questions and their evidence</h2>
      <p>Domain → subdomain → indicator → source observation. Broad historical concepts retain precise modern measurements as children.
        Each indicator has one primary home. Source candidates below do not establish historical coverage.</p>
    </div>
    <p>{hierarchy.index_design.note}</p>
    <a href={`${releaseRoot}/research-hierarchy.json`} download>Download the versioned hierarchy · JSON</a>
    {hierarchy.domains.map((domain) => <details className="surface-details" key={domain.id} open={domain.id === 'rights'}>
      <summary>{domain.label} · {domain.role === 'context' ? 'descriptive context' : 'domain index planned; not computed'}</summary>
      <div className="source-matrix-scroll" role="region" aria-label={`${domain.label} indicator hierarchy`} tabIndex={0}>
        <table className="source-matrix"><thead><tr><th scope="col">Subdomain</th><th scope="col">Indicator</th><th scope="col">Evidence available</th><th scope="col">Sources / candidates</th></tr></thead>
          <tbody>{domain.subdomains.flatMap((subdomain) => subdomain.indicators.map((indicator, index) => <tr key={indicator.id}>
            {index === 0 ? <th scope="rowgroup" rowSpan={subdomain.indicators.length}>{subdomain.label}</th> : null}
            <th scope="row">{indicator.label}</th><td>{evidence(indicator)}</td>
            <td>{indicator.source_ids.length ? indicator.source_ids.map((id) => <div key={id}><a href={`#source-${id}`}>{sources.get(id)?.label ?? id}</a></div>) : 'Source selection needed'}</td>
          </tr>))}</tbody>
        </table>
      </div>
    </details>)}
    <details className="surface-details"><summary>Historical participation and rights vocabularies</summary>
      <p>Forms and selection methods can coexist; they are not a ladder of civilization. Each claim needs an affected group, place, time, and law/practice distinction.
        Unknown, not applicable and disputed remain evidence states. An explicit absence requires positive source support.</p>
      {hierarchy.vocabularies.map((vocabulary) => <div key={vocabulary.id}><h3>{vocabulary.label}</h3><ul>{vocabulary.codes.map((code) => <li key={code.id}>{code.label}</li>)}</ul></div>)}
    </details>
    <details className="surface-details"><summary>What must be defined before calculating an index</summary>
      <ul>{hierarchy.index_design.requirements.map((requirement) => <li key={requirement}>{requirement}</li>)}</ul>
    </details>
  </section>;
}
