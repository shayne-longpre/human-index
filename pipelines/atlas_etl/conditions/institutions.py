"""Historical institutional forms and modern rights stay separate, source-native measures."""
from __future__ import annotations
import csv
import html
import json
import re
from collections import defaultdict
from pathlib import Path
import openpyxl
from ..institutional_evidence import derive as derive_vdem, FIELDS
from ..publish_historical_taxonomy import RIGHTS_FIELDS
from .common import BASE, astronomical, country_supports, dataset, finish, observation, pinned, source

FORCED = {0: 'Widespread and accepted by the state', 1: 'Substantial; state fails to contain', 2: 'Limited groups or not widespread', 3: 'Infrequent and actively opposed', 4: 'Virtually nonexistent'}
JUSTICE = {0: 'Absent', 1: 'Usually not established', 2: 'Inconsistent', 3: 'Usually respected', 4: 'Almost always respected'}
DISCUSSION = {0: 'Harsh intervention', 1: 'Frequent harassment', 2: 'Occasional harassment', 3: 'Minor restraints', 4: 'Unrestricted'}
EXTRA = {}
for field, label, page, codes, meaning in [
    ('v2clslavem_ord', 'Freedom from forced labor · men', 195, FORCED, 'Forced labor and servitude; ordinary conscription and civic duties excluded. Economic necessity alone is not servitude.'),
    ('v2clslavef_ord', 'Freedom from forced labor · women', 196, FORCED, 'Forced labor and servitude; ordinary conscription and civic duties excluded. Economic necessity alone is not servitude.'),
    ('v2clacjstm_ord', 'Access to justice · men', 198, JUSTICE, 'Ability to obtain effective and fair justice, including secure and effective access to courts.'),
    ('v2clacjstw_ord', 'Access to justice · women', 198, JUSTICE, 'Ability to obtain effective and fair justice, including secure and effective access to courts.'),
    ('v2cldiscm_ord', 'Freedom of discussion · men', 202, DISCUSSION, 'Open discussion of political issues in public and private without fear of harassment.'),
    ('v2cldiscw_ord', 'Freedom of discussion · women', 203, DISCUSSION, 'Open discussion of political issues in public and private without fear of harassment.'),
]:
    EXTRA[field] = {'label': label, 'codebook_page': page, 'codes': codes, 'meaning': meaning,
                    'domain': 'government_institutions', 'kind': 'ordinal', 'unit': 'source category'}


def vdem(output: Path, fields: dict | None = None) -> list[dict]:
    selected = fields if fields is not None else EXTRA
    native = output / 'vdem-native'
    derive_vdem(Path('data/registry/candidate-source-lock.json'), native, fields=selected, transform_id='vdem-rights-r20-v1' if fields is not None else 'vdem-rights-r19-v1')
    lock = json.loads(Path('data/registry/candidate-source-lock.json').read_text())
    raw = next(x for x in lock['artifacts'] if x['id'] == 'vdem_v16_country_year_rdata')
    source_info = {'id': 'vdem_v16_country_year_rdata', 'registry_id': 'vdem', 'label': 'V-Dem v16',
        'citation': 'V-Dem Country-Year Dataset v16 (2026); source ordinal estimates and v16 codebook.',
        'license': 'CC BY-SA 4.0', 'url': 'https://v-dem.net/data/the-v-dem-dataset/',
        'artifact': {k: raw[k] for k in ('bytes', 'sha256')}}
    countries = country_supports()
    excluded = set(json.loads(Path('data/decisions/core-signal-geography-v1.json').read_text())['vdem']['excluded_text_ids'])
    results = []
    for field in list(selected) if fields is not None else [*EXTRA, *RIGHTS_FIELDS, 'v2clrelig_ord']:
        origin = native if field in selected else BASE / 'institutions'
        original = json.loads((origin / f'vdem16-{field}.json').read_text())
        data = dataset(field, original['label'], 'source category', 'rights', original['meaning'], [source_info],
                       category_labels=original['category_labels'], display_domain=[0, max(map(int,original['category_labels']))])
        data['supports'] = [{
            'id': s['code'], 'label': s['name'], 'kind': 'source_coding_unit',
            'point': countries.get(s['source_text_id'], {}).get('point') if s['source_text_id'] not in excluded else None,
            'placement_note': 'Reference capital linked by reviewed source text ID; not a historical jurisdiction, observation footprint or population assignment.',
            'source_text_id': s['source_text_id'],
        } for s in original['source_supports']]
        # CSV preserves missing rows and within-source historical flags omitted by the compact native JSON.
        for r in csv.DictReader((origin / f'vdem16-{field}.csv').open()):
            value = float(r['value']) if r['value'] else None
            data['observations'].append(observation(f'{field}:{r["country_id"]}:{r["year"]}', r['country_id'], int(r['year']), value,
                source_info['id'], r['original_record_locator'], evidence_kind='source_model',
                attributes={'historical': r['historical'], 'histname': r['histname'], 'project': r['project'],
                            'source_variable': field, 'codebook_page': original['codebook_page']}))
        results.append(finish(data, output))
    return results


POLARIS_FIELDS = {
    'formal_legal_code': ('Formal legal codes', 'rights', 'Documented formal legal code; absence does not imply no customary law or rights.'),
    'judge': ('Specialist judges', 'rights', 'Documented specialist judges; presence is not a measure of fairness or access to justice.'),
    'court': ('Specialist courts', 'rights', 'Documented specialist courts; customary or community adjudication may exist without them.'),
    'food_storage_site': ('Communal food storage', 'economics', 'Documented food storage infrastructure, not calories, hunger prevalence or equitable access.'),
    'human_sacrifice': ('Human sacrifice · documented practice', 'rights', 'Source-coded human sacrifice. Absence does not establish general protection from violence or coercion.'),
}
CODES = {'P': 'Present', 'A': 'Absent', 'IP': 'Inferred present (source)', 'IA': 'Inferred absent (source)',
         'U': 'Unknown', 'SU': 'Suspected unknown', 'P~A': 'Transition: present → absent', 'A~P': 'Transition: absent → present'}


def capitals() -> dict:
    content = pinned('seshat_capitals')[0].read_text()
    coords = defaultdict(set)
    for tr in re.findall(r'<tr\b[^>]*>(.*?)</tr>', content, re.S):
        ids = re.findall(r'title=["\']([^"\']+)["\'][^>]*href=["\']/core/polity/|href=["\']/core/polity/[^"\']+["\'][^>]*title=["\']([^"\']+)', tr)
        points = re.findall(r'\((-?\d+(?:\.\d+)?),\s*(-?\d+(?:\.\d+)?)\)', html.unescape(re.sub('<[^>]+>', '', tr)))
        for pair in ids:
            for a, b in points:
                lon, lat = float(a), float(b)
                if -180 <= lon <= 180 and -90 <= lat <= 90:
                    coords[next(x for x in pair if x)].add((lon, lat))
    return {k: sorted(v) for k, v in coords.items()}


def polaris(output: Path) -> list[dict]:
    book = openpyxl.load_workbook(pinned('polaris_data')[0], read_only=True, data_only=True)
    def records(sheet):
        rows = iter(book[sheet].values)
        header = next(rows)
        return [(n, dict(zip(header, row))) for n, row in enumerate(rows, 2)]
    polities = {r['polity_id']: (n, r) for n, r in records('Polities')}
    all_rows = records('Social complexity') + records('Religion')
    markers = capitals()
    source_info = source('polaris_data', 'seshat_polaris', 'Seshat Polaris 2026',
        'Seshat Global History Databank, public Polaris2026 workbook; curated snapshot linked by the official data page.',
        'CC BY-SA 4.0 (public data); source attributions retained.', 'https://seshatdatabank.info/data')
    results = []
    for field, (label, domain, definition) in POLARIS_FIELDS.items():
        data = dataset(f'seshat_{field}', label, 'source code', domain, definition, [source_info], category_labels=CODES)
        supports, quarantine = {}, []
        for n, r in all_rows:
            if r['variable_name'] != field:
                continue
            pn, polity = polities[r['polity_id']]
            a, b = r['year_from'], r['year_to']
            period_summary = a is None and b is None
            if period_summary:
                a, b = polity['start_year'], polity['end_year']
            if a is None or b is None or a == 0 or b == 0 or a > b:
                quarantine.append({'locator': f'{field}::row-{n}', 'reason': 'Missing, partial, zero or reversed date endpoints require source review', 'raw': r})
                continue
            sid = r['polity_id']
            points = markers.get(sid, [])
            supports[sid] = {'id': sid, 'label': polity['long_name'], 'kind': 'historical_polity',
                'point': list(points[0]) if len(points) == 1 else None,
                'placement_note': 'Source capital reference marker, not territorial extent or dated capital occupancy.' if len(points) == 1 else 'No unique verified capital marker; retained in the evidence table.',
                'home_nga': polity['homeNGA'], 'source_capital_candidates': points}
            raw = r['value_from']
            if raw not in CODES and raw is not None:
                raise ValueError(f'Unreviewed Seshat code: {raw}')
            status = 'uncoded' if raw is None else 'unknown' if raw in ('U', 'SU') else 'known'
            if r['is_disputed']:
                status = 'disputed'
            elif r['is_uncertain']:
                status = 'uncertain'
            derivation = None
            if period_summary:
                derivation = {'id': 'seshat-polity-context-v1', 'version': '1.0.0', 'input_ids': [f'polaris_data::{field}::{n}', f'polaris_data::Polities::{pn}'],
                    'parameters': {'polity_id': sid, 'source_start': a, 'source_end': b},
                    'rationale': 'Undated trait attached to its source polity period for browsing; does not assert continuous presence or absence in every year.'}
            data['observations'].append(observation(f'{field}:{n}', sid, astronomical(a), None, 'polaris_data', f'Polaris2026.xlsx::{field}::row-{n}',
                end_year_exclusive=astronomical(b) + 1, category=raw, status=status,
                temporal_basis='period_summary' if period_summary else 'source_valid_interval',
                evidence_kind='source_inference' if raw in ('IP', 'IA') else 'source_coding',
                attributes={**r, 'polity_metadata': polity, 'date_semantics': 'Polity-period context only' if period_summary else 'Source dated interval; uncertainty flags retained'},
                **({'derivation': derivation} if derivation else {})))
        data['supports'] = list(supports.values())
        data['quarantined_records'] = quarantine
        data['transform']['parameters'] = {'year_convention': 'signed BCE without zero converted to astronomical; inclusive source endpoints',
            'date_completion': 'undated traits shown as polity-period context, not annual observations', 'interpolation': 'none',
            'codes_reference': 'https://www.seshat-db.com/core/all_datatypes/', 'capital_input_sha256': pinned('seshat_capitals')[1]['sha256']}
        results.append(finish(data, output))
    book.close()
    return results


def derive(output: Path) -> list[dict]:
    return polaris(output) + vdem(output)
