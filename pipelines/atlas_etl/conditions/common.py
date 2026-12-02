from __future__ import annotations

import csv
import gzip
import json
import math
from pathlib import Path

from ..core import artifact_record, sha256, write_json

ROOT = Path('data/raw/historical-conditions/2026-11-28')
LOCK = Path('data/registry/historical-conditions-lock.json')
BASE = Path('apps/web/public/atlas/releases/atlas-mvp-2026-11-28-r18')


def pinned(key: str) -> tuple[Path, dict]:
    item = next(row for row in json.loads(LOCK.read_text())['artifacts'] if row['id'] == key)
    path = Path(item['path'])
    if artifact_record(path) != {k: item[k] for k in ('bytes', 'sha256')}:
        raise ValueError(f'Pinned input changed: {key}')
    return path, item


def number(value: object) -> float | None:
    if value is None or str(value).strip() in ('', '-', 'NA', 'N/A', '..'):
        return None
    result = float(str(value).strip())
    if not math.isfinite(result):
        raise ValueError(f'Non-finite source value: {value}')
    return result


def astronomical(year: int | float) -> int:
    """Signed BCE/CE input without year zero. Zero requires explicit source review."""
    if int(year) != year or year == 0:
        raise ValueError(f'Invalid historical source year: {year}')
    return int(year) + (1 if year < 0 else 0)


def country_supports() -> dict:
    path = Path('data/raw/world_bank/2026-09-20/countries.json')
    countries = json.loads(path.read_text())[1]
    placement_hash = sha256(path)
    return {row['id']: {'id': row['id'], 'label': row['name'], 'kind': 'statistical_unit',
        'point': [float(row['longitude']), float(row['latitude'])] if row['longitude'] and row['latitude'] else None,
        'placement_note': 'World Bank country-reference capital marker; not the observation footprint or a claim of historical jurisdiction.',
        'placement_artifact_sha256': placement_hash, 'placement_locator': f'countries.json::{row["id"]}',
    } for row in countries if row['region']['id'] != 'NA'}


def source(key: str, registry_id: str, label: str, citation: str, license: str, url: str | None = None) -> dict:
    _, item = pinned(key)
    return {'id': key, 'registry_id': registry_id, 'label': label, 'citation': citation,
            'license': license, 'url': url or item['url'], 'artifact': {k: item[k] for k in ('sha256', 'bytes')},
            'retrieved_at': item['retrieved_at']}


def observation(id: str, support: str, year: int, value: float | None, source_id: str, locator: str, **kwargs) -> dict:
    return {'id': id, 'support_id': support, 'start_year': year, 'end_year_exclusive': year + 1,
            'temporal_basis': 'source_year', 'value': value, 'status': 'known' if value is not None else 'unknown',
            'evidence_kind': 'source_estimate', 'source_id': source_id, 'original_record_locator': locator, **kwargs}


def dataset(slug: str, label: str, unit: str, domain: str, definition: str, sources: list, **kwargs) -> dict:
    return {'kind': 'condition_evidence', 'schema_version': '1.0.0', 'metric_id': f'condition:{slug}',
            'label': label, 'unit': unit, 'domain': domain, 'definition': definition, 'sources': sources,
            'supports': [], 'observations': [], 'transform': {'id': f'conditions-{slug}-v1', 'version': '1.0.0'},
            'aggregation': 'source_records_only_no_population_total_or_global_average', **kwargs}


def finish(data: dict, output: Path) -> dict:
    supports = {s['id']: s for s in data['supports']}
    sources = {s['id'] for s in data['sources']}
    if len(supports) != len(data['supports']) or len(sources) != len(data['sources']):
        raise ValueError('Duplicate support/source IDs')
    seen = set()
    for row in data['observations']:
        if row['id'] in seen or row['support_id'] not in supports or row['source_id'] not in sources:
            raise ValueError(f'Duplicate or unresolved observation: {row["id"]}')
        seen.add(row['id'])
        if row['start_year'] >= row['end_year_exclusive'] or not isinstance(row['start_year'], int) or not isinstance(row['end_year_exclusive'], int):
            raise ValueError(f'Invalid source dates: {row["id"]}')
        for value in [row['value'], row.get('lower'), row.get('upper')]:
            if value is not None and not math.isfinite(value):
                raise ValueError('Nonfinite evidence')
        if row['status'] == 'known' and all(row.get(key) is None for key in ('value', 'category', 'lower', 'upper')):
            raise ValueError('Known observation needs a value, category or bounds')
        if row['evidence_kind'] in ('atlas_inference', 'atlas_calculation') and not row.get('derivation', {}).get('input_ids'):
            raise ValueError('Derived evidence needs lineage')
        if row.get('lower') is not None and row.get('upper') is not None and row['lower'] > row['upper']:
            raise ValueError('Reversed bounds')
    data['observations'].sort(key=lambda r: (r['start_year'], r['support_id'], r['id']))
    data['supports'] = sorted(supports.values(), key=lambda r: r['id'])
    known = [r for r in data['observations'] if r['status'] == 'known']
    if not data.get('display_domain') and not data.get('category_labels'):
        values = [r[k] for r in known for k in ('value','lower','upper') if r.get(k) is not None]
        if values:
            low, high = min(values), max(values)
            data['display_domain'] = [min(0, low), high if high > min(0, low) else low + 1]
            data['transform'].setdefault('parameters', {})['display_domain_rule'] = 'Fixed whole-product numeric extent, including source bounds and zero; display only, not normalization for an index.'
    years = sorted({r['start_year'] for r in known} | {r['end_year_exclusive'] - 1 for r in known})
    data['coverage'] = {'known_values': len(known), 'source_rows': len(data['observations']),
                        'support_count': len(supports), 'start_year': min(years), 'end_year': max(years),
                        'inferred_values': sum(r['evidence_kind'] == 'atlas_inference' for r in known)}
    slug = data['metric_id'].split(':', 1)[1]
    output.mkdir(parents=True, exist_ok=True)
    json_path, csv_path = output / f'{slug}.json', output / f'{slug}.csv'
    write_json(json_path, data)
    columns = ['id', 'support_id', 'start_year', 'end_year_exclusive', 'temporal_basis', 'value', 'lower', 'upper',
               'category', 'status', 'evidence_kind', 'source_id', 'original_record_locator', 'attributes', 'derivation']
    with csv_path.open('w', newline='') as file:
        writer = csv.DictWriter(file, fieldnames=columns, lineterminator='\n')
        writer.writeheader()
        for row in data['observations']:
            writer.writerow({key: json.dumps(row[key], ensure_ascii=False, sort_keys=True) if isinstance(row.get(key), (dict, list)) else row.get(key) for key in columns})
    for path in [json_path, csv_path]:
        with path.with_suffix(path.suffix + '.gzip').open('wb') as stream:
            stream.write(gzip.compress(path.read_bytes(), mtime=0))
    json_path, csv_path = [p.with_suffix(p.suffix + '.gzip') for p in [json_path, csv_path]]
    return {'metric_id': data['metric_id'], 'label': data['label'], 'unit': data['unit'], 'domain': data['domain'],
            'definition': data['definition'], 'sources': data['sources'], 'coverage': data['coverage'],
            'available_years': years, 'display_domain': data.get('display_domain'), 'category_labels': data.get('category_labels'),
            'default_window': data.get('default_window', 0), 'data_file': f'conditions/{slug}.json.gzip',
            'download_file': f'conditions/{slug}.csv.gzip', 'artifacts': {f'conditions/{p.name}': artifact_record(p) for p in [json_path, csv_path]}}
