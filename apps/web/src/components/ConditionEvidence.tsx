import { conditionCategoryColor } from '../conditionColors';
import type { Rgba } from '../format';
import { useMemo, useState } from 'react';
import { formatAstronomicalYear, type ConditionDataset, type ConditionObservation, type ConditionSupport } from '@atlas/contracts';

export interface EvidencePoint { id: string; point: [number, number]; label: string; value: number | null; color?: Rgba; gridDegrees?: 1; text: string }
export function conditionValue(data: ConditionDataset, row: ConditionObservation): string {
  if (row.category != null) return data.category_labels?.[row.category] ?? row.category;
  if (row.value != null) return data.category_labels?.[String(row.value)] ?? `${row.value.toLocaleString(undefined, { maximumFractionDigits: 3 })} ${data.unit}`;
  if (row.lower != null && row.upper != null) return `${row.lower}–${row.upper} ${data.unit}`;
  return row.status.replaceAll('_', ' ');
}
export function conditionDate(row: ConditionObservation): string {
  if (typeof row.attributes.date_label === 'string') return `${row.temporal_basis === 'period_summary' ? 'Period summary · ' : ''}${row.attributes.date_label}`;
  const first = formatAstronomicalYear(row.start_year);
  const period = row.end_year_exclusive > row.start_year + 1 ? `${first}–${formatAstronomicalYear(row.end_year_exclusive - 1)}` : first;
  return `${row.temporal_basis === 'period_summary' ? 'Period summary · ' : row.temporal_basis === 'approximate_date' ? 'Approx. ' : ''}${period}`;
}
export function evidencePoints(data: ConditionDataset, rows: ConditionObservation[]): EvidencePoint[] {
  const supports = new Map(data.supports.map(s => [s.id, s]));
  const groups = new Map<string, ConditionObservation[]>();
  for (const r of rows) { const group = groups.get(r.support_id) ?? []; group.push(r); groups.set(r.support_id, group); }
  return [...groups].flatMap(([id, records]) => {
    const support = supports.get(id)!;
    if (!support.point) return [];
    const r = records[0];
    return [{ id: r.id, point: support.point, label: support.label, value: records.length === 1 && r.status === 'known' ? r.value : null,
      ...(support.kind === 'modeled_grid_bin' ? {gridDegrees: 1 as const} : {}),
      color: records.length === 1 && r.status === 'known' && r.category != null ? conditionCategoryColor(r.category, data.category_labels ?? {}) : undefined,
      text: `${support.label}\n${records.length === 1 ? conditionValue(data, r) + ' · ' + conditionDate(r) : records.length + ' distinct source records; no averaging'}\n${support.placement_note}` }];
  });
}
export function ConditionEvidence({ data, rows, year, selectedId, onSelect }: {
  data: ConditionDataset; rows: ConditionObservation[]; year: number; selectedId: string | null; onSelect: (id: string | null) => void;
}) {
  const [query, setQuery] = useState('');
  const [limit, setLimit] = useState(30);
  const supports = useMemo(() => new Map(data.supports.map(s => [s.id, s])), [data]);
  const filtered = useMemo(() => rows.filter(r => `${supports.get(r.support_id)?.label} ${r.category ?? ''} ${r.status}`.toLowerCase().includes(query.toLowerCase())), [rows, supports, query]);
  const selected = rows.find(r => r.id === selectedId);
  const known = rows.filter(r => r.status === 'known').length;
  const placed = rows.filter(r => supports.get(r.support_id)?.point).length;
  return <section className="condition-panel" aria-labelledby="condition-title">
    <span className="eyebrow">Evidence at {formatAstronomicalYear(year)}</span>
    <h2 id="condition-title">{known.toLocaleString()} known {known === 1 ? 'record' : 'records'} · {placed.toLocaleString()} with reference locations</h2>
    <p>{data.definition}</p>
    <p className="scope-note">{data.default_window ? `Samples within ±${data.default_window} years are shown at their own dates. This viewing window is not an uncertainty interval or an estimate at the selected year. ` : ''}
      Period summaries describe a sampled period; they do not assert a value in every year. Unknown, uncoded, disputed and uncertain records stay distinct. Markers do not assign values to political borders.</p>
    {selected ? <EvidenceDetail data={data} row={selected} support={supports.get(selected.support_id)!} onClose={() => onSelect(null)} /> : null}
    <label className="evidence-search">Find a place or evidence state <input type="search" value={query} onChange={e => { setQuery(e.target.value); setLimit(30); }} placeholder="Search this date’s evidence" /></label>
    <div className="table-scroll"><table className="condition-table">
      <caption>Source evidence · {filtered.length.toLocaleString()} records, {rows.length - known} without an undisputed known value</caption>
      <thead><tr><th>Place / sample</th><th>Value</th><th>Evidence date</th><th>Basis</th></tr></thead>
      <tbody>{filtered.slice(0, limit).map(r => <tr key={r.id}>
        <th scope="row"><button onClick={() => onSelect(r.id)}>{supports.get(r.support_id)?.label}</button></th>
        <td>{conditionValue(data, r)}{r.status !== 'known' && r.category ? <small>{r.status}</small> : null}</td>
        <td>{conditionDate(r)}</td><td>{r.evidence_kind.replaceAll('_', ' ')}{r.derivation ? <small>Recorded derivation</small> : null}</td>
      </tr>)}</tbody>
    </table></div>
    {!rows.length ? <p>No source evidence for this date. No estimate has been invented to fill the gap.</p> : null}
    {filtered.length > limit ? <button onClick={() => setLimit(limit + 100)}>Show 100 more records</button> : null}
  </section>;
}
function EvidenceDetail({ data, row, support, onClose }: { data: ConditionDataset; row: ConditionObservation; support: ConditionSupport; onClose: () => void }) {
  const source = data.sources.find(s => s.id === row.source_id)!;
  return <aside className="evidence-detail" aria-label="Selected evidence">
    <button className="detail-close" onClick={onClose}>Close evidence</button>
    <h3>{support.label} · {conditionValue(data, row)}</h3>
    <p>{conditionDate(row)} · {row.evidence_kind.replaceAll('_', ' ')} · {row.status}</p>
    {row.lower != null || row.upper != null ? <p>Source/reporting bounds: {row.lower ?? 'not supplied'} to {row.upper ?? 'not supplied'}. See the source’s interval meaning below.</p> : null}
    {typeof row.attributes.atlas_category === 'string' && <p>Atlas category · <strong>{row.attributes.atlas_category}</strong></p>}
    <p>{support.placement_note}</p>
    <p><a href={source.url} target="_blank" rel="noreferrer">{source.label} ↗</a> · {source.citation}</p>
    <small>{source.license}</small>
    <details><summary>Original fields and derivation</summary><pre>{JSON.stringify({ ...row, support, source, transformation: data.transform }, null, 2)}</pre></details>
  </aside>;
}
