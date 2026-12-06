import { HousingEvidence, isHousingSample } from './HousingEvidence';
import { changeColor, rangeColor, rangeLabel, sensitivityOf, sensitivityLabel } from '../scoreMap';
import { usesInterpolatedPoverty } from '@atlas/contracts';
import { povertyLabel } from '../povertyEvidence';
import { conditionCategoryColor, boundsColor } from '../conditionColors';
import type { Rgba } from '../format';
import { useMemo, useState } from 'react';
import { formatAstronomicalYear, type ConditionDataset, type ConditionObservation, type ConditionSupport } from '@atlas/contracts';

export interface EvidencePoint { id: string; point: [number, number]; label: string; value: number | null; color?: Rgba; boundsOnly?: boolean; partialRange?: string; weightFlip?: boolean; inferredPoverty?: boolean; radius?: number; gridDegrees?: 1; text: string }
export function conditionValue(data: ConditionDataset, row: ConditionObservation): string {
  const range = rangeLabel(row);
  if (range) return range + ' possible points';
  if (row.category != null) return data.category_labels?.[row.category] ?? row.category;
  if (row.value != null) return data.category_labels?.[String(row.value)] ?? `${row.value.toLocaleString(undefined, { maximumFractionDigits: data.metric_id === 'condition:progress_pilot' ? 1 : 3 })} ${data.unit}`;
  if (row.lower != null && row.upper != null) return `${row.lower.toLocaleString()}–${row.upper.toLocaleString()} ${data.unit}`;
  if (row.lower != null) return `At least ${row.lower.toLocaleString()} ${data.unit}`;
  if (row.upper != null) return `At most ${row.upper.toLocaleString()} ${data.unit}`;
  return row.status.replaceAll('_', ' ');
}
function evidenceBasis(row: ConditionObservation) {
  if (isHousingSample(row)) return row.value === null && row.status !== 'known' ? 'Sample criteria unmet' : 'Calculated from measured floor areas';
  return row.evidence_kind.replaceAll('_', ' ');
}
export function conditionDate(row: ConditionObservation): string {
  if (row.derivation?.id === 'same-territory-point-change' && typeof row.attributes.from_year === 'number')
    return formatAstronomicalYear(row.attributes.from_year) + ' → ' + formatAstronomicalYear(row.start_year);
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
    const known = records.length === 1 && r.status === 'known';
    const boundsOnly = known && r.category == null && r.value == null && (r.lower != null || r.upper != null);
    const valueLabel = conditionValue(data, r);
    const status = r.status.replaceAll('_', ' ');
    const label = r.status === 'known' || valueLabel === status ? valueLabel : valueLabel + ' · ' + status;
    const partialRange = records.length === 1 ? rangeLabel(r) : '';
    return [{ id: r.id, boundsOnly, partialRange, weightFlip: sensitivityOf(r)?.flips, inferredPoverty: known && usesInterpolatedPoverty(r), point: support.point, label: support.label, value: known ? r.value : null,
      ...(support.kind === 'modeled_grid_bin' ? {gridDegrees: 1 as const} : {}),
      color: changeColor(r) ?? (partialRange ? rangeColor(r) : boundsOnly ? boundsColor : known && r.category != null ? conditionCategoryColor(r.category, data.category_labels ?? {}) : undefined),
      text: `${support.label}\n${records.length === 1 ? label + ' · ' + conditionDate(r) : records.length + ' distinct source records; no averaging'}${povertyLabel(r) ? '\n' + povertyLabel(r) : ''}${sensitivityLabel(r) ? '\n'+sensitivityLabel(r) : ''}\n${support.placement_note}` }];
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
    {selected ? <EvidenceDetail data={data} year={year} row={selected} support={supports.get(selected.support_id)!} onClose={() => onSelect(null)} /> : null}
    <label className="evidence-search">Find a place or evidence state <input type="search" value={query} onChange={e => { setQuery(e.target.value); setLimit(30); }} placeholder="Search this date’s evidence" /></label>
    <div className="table-scroll"><table className="condition-table">
      <caption>Source evidence · {filtered.length.toLocaleString()} records, {rows.length - known} without an undisputed known value</caption>
      <thead><tr><th>Place / sample</th><th>Value</th><th>Evidence date</th><th>Basis</th></tr></thead>
      <tbody>{filtered.slice(0, limit).map(r => <tr key={r.id}>
        <th scope="row"><button onClick={() => onSelect(r.id)}>{supports.get(r.support_id)?.label}</button></th>
        <td>{conditionValue(data, r)}{sensitivityOf(r)?.flips && <small>Direction flips with pillar weights</small>}{r.status !== 'known' && r.category ? <small>{r.status}</small> : null}</td>
        <td>{conditionDate(r)}</td><td>{povertyLabel(r) || evidenceBasis(r)}{r.derivation ? <small>Recorded derivation</small> : null}</td>
      </tr>)}</tbody>
    </table></div>
    {!rows.length ? <p>No source evidence for this date. No estimate has been invented to fill the gap.</p> : null}
    {filtered.length > limit ? <button onClick={() => setLimit(limit + 100)}>Show 100 more records</button> : null}
  </section>;
}
function EvidenceDetail({ data, row, year, support, onClose }: { data: ConditionDataset; year:number; row: ConditionObservation; support: ConditionSupport; onClose: () => void }) {
  const source = data.sources.find(s => s.id === row.source_id)!;
  const otherIds = Array.isArray(row.attributes.supporting_source_ids) ? row.attributes.supporting_source_ids : [];
  const citations = [source, ...data.sources.filter(s => s.id !== source.id && otherIds.includes(s.id))];
  const native = typeof row.attributes.native_metric==='string' && typeof row.attributes.native_id==='string'
    ? new URLSearchParams({metric:row.attributes.native_metric,evidence:row.attributes.native_id,year:String(year)}) : null;
  const release=new URLSearchParams(window.location.search).get('release');
  if(native && release) native.set('release',release);
  return <aside className="evidence-detail" aria-label="Selected evidence">
    <button className="detail-close" onClick={onClose}>Close evidence</button>
    <h3>{support.label} · {conditionValue(data, row)}</h3>
    <p>{conditionDate(row)} · {evidenceBasis(row)} · {row.status}</p>
    {sensitivityLabel(row) && <p>{sensitivityLabel(row)}</p>}
    {povertyLabel(row) && <p>{povertyLabel(row)}</p>}
    {typeof row.attributes.comparison_issue === 'string' && <p>{row.attributes.comparison_issue}</p>}
    {Array.isArray(row.attributes.missing_inputs) && row.attributes.missing_inputs.length > 0 &&
      <p>Missing inputs in {row.start_year} · {row.attributes.missing_inputs.join(', ')}</p>}
    {typeof row.attributes.statement === 'string' && <p>{row.attributes.statement}</p>}
    {typeof row.attributes.method === 'string' && <p>{row.attributes.method}</p>}
    {isHousingSample(row) && <HousingEvidence row={row} />}
    {typeof row.attributes.alternative === 'string' && <p>{row.attributes.alternative}</p>}
    {row.lower != null || row.upper != null ? <p>{data.metric_id==='condition:excavated_caries_people'?'Possible cases across the excavated sample ·':data.metric_id==='condition:development_bounds'?'Possible Atlas index range ·':'Source/reporting bounds:'} {row.lower ?? 'not supplied'} to {row.upper ?? 'not supplied'}. See the interval meaning below.</p> : null}
    {typeof row.attributes.atlas_category === 'string' && <p>Atlas category · <strong>{row.attributes.atlas_category}</strong></p>}
    {native && <p><a href={'?'+native.toString()+'#condition-title'}>Inspect the original evidence record ↗</a></p>}
    <p>{support.placement_note}</p>
    {citations.map(s => <div key={s.id}><p><a href={s.url} target="_blank" rel="noreferrer">{s.label} ↗</a> · {s.citation}</p><small>{s.terms_url ? <a href={s.terms_url} target="_blank" rel="noreferrer">{s.license} ↗</a> : s.license}</small></div>)}
    <details><summary>Original fields and derivation</summary><pre>{JSON.stringify({ ...row, support, source, transformation: data.transform }, null, 2)}</pre></details>
  </aside>;
}
