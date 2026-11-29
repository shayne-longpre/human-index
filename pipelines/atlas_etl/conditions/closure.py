"""Reviewed r20 source products; no changes to immutable r19 observations."""
from __future__ import annotations

import gzip
import json
from pathlib import Path

from ..acquire_integration_closure import LOCK, INDICATORS
from ..core import artifact_record
from .common import country_supports, dataset, finish, observation, pinned
from .institutions import vdem

BASE = Path('apps/web/public/atlas/releases/atlas-mvp-2026-11-28-r19')

def acquired(key: str) -> tuple[Path, dict]:
    item = next(x for x in json.loads(LOCK.read_text())['artifacts'] if x['id'] == key)
    path = Path(item['path'])
    if artifact_record(path) != {k: item[k] for k in ('bytes', 'sha256')}:
        raise ValueError(f'Changed closure input: {key}')
    return path, item

def source(key: str, registry: str, label: str, citation: str, license: str, url: str) -> dict:
    _, item = acquired(key)
    return {'id': key, 'registry_id': registry, 'label': label, 'citation': citation,
            'license': license, 'url': url, 'artifact': {k: item[k] for k in ('bytes', 'sha256')},
            'retrieved_at': item['retrieved_at']}

def released(slug: str) -> dict:
    path = BASE / f'conditions/{slug}.json.gzip'
    manifest = json.loads((BASE / 'manifest.json').read_text())
    if artifact_record(path) != manifest['artifacts'][f'conditions/{slug}.json.gzip']:
        raise ValueError('Changed r19 parent artifact')
    return json.loads(gzip.decompress(path.read_bytes()))

def resolve_life(output: Path) -> list[dict]:
    data = released('historical_life')
    _, etl = acquired('owid_life_etl')
    _, lineage = pinned('owid_life_lineage')
    changed = []
    for r in data['observations']:
        a = r['attributes']
        if a.get('attribution_match') is False:
            if a['candidate_component'] != 'Human Mortality Database' or r['start_year'] >= 1950:
                raise ValueError('Unexpected lineage disagreement requires separate review')
            a['source_component'] = a['candidate_component']
            a['attribution_status'] = 'publisher_declared_component; numeric discrepancy retained'
            a['value_difference'] = round(r['value'] - float(a['lineage_reported_value']), 8)
            a['discrepancy_cause'] = 'Not established; not assumed to be rounding or a revision.'
            a['attribution_decision'] = 'owid-life-attribution-r20-v1'
            r['derivation'] = {'id': 'owid-life-attribution-r20-v1', 'version': '1.0.0',
                'input_ids': [r['id'], 'owid_life_lineage', 'owid_life_etl'],
                'parameters': {'lineage_sha256': lineage['sha256'], 'etl_sha256': etl['sha256'],
                               'join': 'exact compiler entity + year, unique source attribution row'},
                'rationale': 'Publisher explicitly identifies HMD for this row. Source identity does not require the compiler and attribution-sheet values to be identical. Preserve both values and unresolved numeric discrepancy.'}
            changed.append(r['id'])
        elif 'attribution_match' in a:
            a['attribution_status'] = 'publisher_declared_component; value agrees within rounding tolerance'
    if len(changed) != 10: raise ValueError('Expected ten reviewed attribution rows')
    data['transform'] = {'id': 'conditions-historical_life-v2', 'version': '2.0.0', 'parameters': {
        'parent_sha256': artifact_record(BASE/'conditions/historical_life.json.gzip')['sha256'],
        'decision': 'owid-life-attribution-r20-v1', 'changed_attribution_ids': changed,
        'values_changed': 0, 'numeric_disagreements_retained': 10,
        'interpolation': 'none', 'upstream_transform': data['transform']}}
    return [finish(data, output)]

def resolve_nok(output: Path) -> list[dict]:
    # r19 retained the quarantined source rows. The exact polity ID and original
    # workbook metadata identify the reviewed exception, not its ambiguous name.
    import openpyxl
    book = openpyxl.load_workbook(pinned('polaris_data')[0], read_only=True, data_only=True)
    rows = iter(book['Polities'].values); header = next(rows)
    records = [(n, dict(zip(header, row))) for n, row in enumerate(rows, 2)]
    pn, polity = next((n, r) for n, r in records if r['polity_id'] == 'ni_nok_2')
    book.close()
    if (polity['start_year'], polity['end_year']) != (-900, 0): raise ValueError('Nok source interval changed')
    page, page_artifact = acquired('nok_source_page')
    if 'ni_nok_2' not in page.read_text() or '0 CE' not in page.read_text(): raise ValueError('Unverified Nok source page')
    result = []
    for field in ['formal_legal_code', 'judge', 'court', 'food_storage_site']:
        data = released(f'seshat_{field}')
        resolved, remaining = [], []
        for q in data['quarantined_records']:
            r = q['raw']
            if r['polity_id'] != 'ni_nok_2': remaining.append(q); continue
            if r['year_from'] is not None or r['year_to'] is not None: raise ValueError('Unexpected dated Nok trait')
            n = int(q['locator'].rsplit('-', 1)[1]); sid = r['polity_id']
            data['supports'].append({'id': sid, 'label': polity['long_name'], 'kind': 'historical_polity', 'point': None,
                'placement_note': 'Source has no verified capital coordinate; retained in the evidence table.', 'home_nga': polity['homeNGA']})
            data['observations'].append(observation(f'{field}:{n}', sid, -899, None, 'polaris_data', f'Polaris2026.xlsx::{field}::row-{n}',
                end_year_exclusive=2, category=r['value_from'], status='known', temporal_basis='period_summary', evidence_kind='source_inference',
                attributes={**r, 'polity_metadata': polity, 'date_label': '900 BCE–c. era boundary (1 BCE–1 CE)',
                    'date_semantics': 'Polity-period context, approximate endpoint; not continuous annual trait presence or absence.',
                    'endpoint_possible_years': [0, 1], 'original_source_endpoint': 0, 'date_uncertainty': 'Source 0 CE is non-standard; latest plausible boundary used only for browsing.'},
                derivation={'id': 'seshat-nok-era-boundary-v1', 'version': '1.0.0',
                    'input_ids': [f'polaris_data::{field}::{n}', f'polaris_data::Polities::{pn}', 'nok_source_page'],
                    'parameters': {'polity_id': sid, 'source_start': -900, 'source_end': 0, 'endpoint_possible_astronomical_years': [0, 1], 'source_page_sha256': page_artifact['sha256']},
                    'rationale': 'Publisher gives 0 CE. Preserve it and interpret it conservatively as an approximate era boundary, not an exact correction to 1 CE. Undated trait remains a polity-period summary.'}))
            resolved.append(q)
        if len(resolved) != 1: raise ValueError('Expected one reviewed Nok row per trait')
        data['quarantined_records'] = remaining
        data['resolved_date_records'] = resolved
        data['transform'] = {'id': f'conditions-seshat_{field}-v2', 'version': '2.0.0', 'parameters': {
            'parent_sha256': artifact_record(BASE/f'conditions/seshat_{field}.json.gzip')['sha256'],
            'decision': 'seshat-nok-era-boundary-v1', 'interpolation': 'none', 'upstream_transform': data['transform']}}
        result.append(finish(data, output))
    return result

WDI = {
    'child_mortality': ('Under-five mortality', 'deaths before age five per 1,000 live births', 'health', None, 'Live-birth cohort probability; not deaths per total resident population.'),
    'maternal_mortality': ('Maternal mortality', 'maternal deaths per 100,000 live births', 'health', None, 'Maternal mortality ratio, modeled estimate; denominator is live births, not all women or all residents.'),
    'basic_water': ('At least basic drinking water', '% of resident population', 'basic_services', [0,100], 'Improved drinking-water source with collection time no more than 30 minutes; includes safely managed services.'),
    'safe_water': ('Safely managed drinking water', '% of resident population', 'basic_services', [0,100], 'Improved source on premises, available when needed and free from contamination. Do not add to at-least-basic coverage.'),
    'basic_sanitation': ('At least basic sanitation', '% of resident population', 'basic_services', [0,100], 'Improved facilities not shared with other households; includes safely managed services.'),
    'safe_sanitation': ('Safely managed sanitation', '% of resident population', 'basic_services', [0,100], 'Improved unshared facilities with safe disposal or treatment of excreta. Do not add to at-least-basic coverage.'),
}

def health_services(output: Path) -> list[dict]:
    countries = country_supports(); result = []
    for slug, code in INDICATORS.items():
        key = f'wdi_{slug}'
        path, artifact = acquired(key); meta_path, meta_artifact = acquired(key+'_metadata')
        payload = json.loads(path.read_text()); meta = json.loads(meta_path.read_text())[1][0]
        if payload[0]['pages'] != 1 or payload[0]['total'] != len(payload[1]) or meta['id'] != code:
            raise ValueError('Incomplete or incorrect WDI response')
        label, unit, domain, scale, note = WDI[slug]
        s = source(key, 'world_bank_health_services', label+' · WDI', meta['sourceOrganization'],
            'CC BY 4.0, World Bank open-data terms; underlying UN/WHO/UNICEF attribution retained.', f'https://data.worldbank.org/indicator/{code}')
        data = dataset(slug, label, unit, domain, meta['sourceNote']+' '+note, [s], display_domain=scale)
        supports = {}; aggregates = 0
        for n, r in enumerate(payload[1], 1):
            if r['indicator']['id'] != code: raise ValueError('Mixed indicator response')
            sid = r['countryiso3code']
            if sid not in countries: aggregates += 1; continue
            supports[sid] = countries[sid]
            value = r['value']; year = int(r['date'])
            if value is not None and (value < 0 or (scale and value > 100)):
                raise ValueError('WDI value outside definition bounds')
            data['observations'].append(observation(f'{code}:{sid}:{year}',sid,year,value,key,f'{key}.json::data[{n-1}]',
                evidence_kind='source_model' if 'mortality' in slug else 'source_estimate',
                attributes={'source_indicator':code, 'source_country_id':r['country']['id'], 'source_unit':r['unit'],
                    'obs_status':r['obs_status'], 'decimal':r['decimal'], 'dataset_last_updated':payload[0].get('lastupdated'),
                    'denominator_note':note, 'metadata_sha256':meta_artifact['sha256']}))
        data['supports'] = list(supports.values())
        data['transform']['parameters'] = {'source_sha256':artifact['sha256'], 'metadata_sha256':meta_artifact['sha256'],
            'excluded_aggregate_or_unresolved_rows':aggregates, 'country_rule':'Exact ISO3 in pinned WB non-aggregate country reference; no name joins',
            'interpolation':'none; source-modeled annual estimates retained as source estimates', 'denominator':note}
        result.append(finish(data,output))
    return result

def mobility(output: Path) -> list[dict]:
    codes = {0:'Virtually nobody has full freedom',1:'Some have full freedom; most do not',2:'Most have some freedom; sizable exclusions, or everyone only partial freedom',3:'Most have full freedom; small minority excluded',4:'Virtually everyone has full freedom'}
    fields = {f'v2cldmove{sex}_ord': {'label':f'Freedom of domestic movement · {label}', 'codebook_page':page,
        'codes':codes,'meaning':f'Freedom of {label} to move and establish residence within the country, including restrictions from the state and informal practices. Ordinary criminal restrictions and insecurity alone excluded. Separate sex-specific source assessment; no pooled-person score.',
        'domain':'government_institutions','kind':'ordinal','unit':'source category'} for sex,label,page in [('m','men',206),('w','women',207)]}
    return vdem(output,fields)
