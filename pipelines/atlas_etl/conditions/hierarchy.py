"""One versioned research tree, including the previous roadmap; exact product bindings drive progress."""
from __future__ import annotations
import copy
import json
from pathlib import Path

# High-level concepts absorb old presentation variants; source-specific products remain distinct.
ALIASES = {
 'real_output_per_person': 'gdp_per_person', 'household_consumption_per_person': 'household_consumption',
 'poverty_incidence_and_gap': 'poverty', 'income_consumption_inequality': 'inequality',
 'modern_life_expectancy': 'life_expectancy', 'historical_life_expectancy': 'life_expectancy',
 'child_mortality': 'child_survival', 'electricity_access': 'electricity', 'drinking_water_access': 'water',
 'sanitation_access': 'sanitation', 'adult_voting_eligibility': 'statutory_suffrage',
 'government_religion_policy': 'religion_policy', 'conflict_events_and_fatalities': 'conflict_events',
 'conflict_year_status': 'conflict_occurrence', 'legal_status_and_civic_protections': 'group_legal_status',
}
PARENTS = {
 'population_over_time': ('population','demography'), 'political_borders_and_names': ('geography','boundaries'),
 'historical_cities': ('population','settlement_context'), 'economics_over_time': ('economics','economic_context'),
 'health_and_survival': ('health','survival'), 'infrastructure_access': ('basic_services','services'),
 'institutions_and_governance': ('rights','institutional_context'), 'religion_and_policy': ('religious_context','affiliation'),
 'conflict_and_security': ('conflict','violence'), 'land_use_and_settlement': ('population','land_use_context'),
}
CONDITIONS = {
 'life_expectancy': ['historical_life'], 'stunting': ['child_stunting'], 'wasting': ['child_wasting'],
 'undernourishment': ['undernourishment'], 'food_insecurity': ['food_insecurity'],
 'skeletal_stress': ['skeletal_stature'], 'ancient_diet': ['dietary_carbon','dietary_nitrogen'],
 'freedom_from_torture': ['v2cltort_ord'], 'class_civil_liberties': ['v2clacjust_ord'], 'media_censorship': ['v2mecenefm_ord'],
 'religious_freedom': ['v2clrelig_ord'], 'freedom_from_servitude': ['v2clslavem_ord','v2clslavef_ord'],
 'access_to_justice': ['v2clacjstm_ord','v2clacjstw_ord'], 'public_expression': ['v2cldiscm_ord','v2cldiscw_ord'],
 'formal_justice_institutions': ['seshat_formal_legal_code','seshat_judge','seshat_court'],
 'communal_food_storage': ['seshat_food_storage_site'], 'human_sacrifice': ['seshat_human_sacrifice'],
}
# Source-native tables are bound by their exact reviewed IDs, never inferred from publisher availability.
TABLES = {
 'gdp_per_person': ['maddison-gdppc-2011-international-dollars','wdi-ny-gdp-pcap-pp-kd'],
 'household_consumption': ['wdi-ne-con-prvt-pc-kd'], 'poverty': ['pip-headcount-2021-ppp','wdi-si-pov-dday'],
 'poverty_depth': ['pip-poverty-gap-2021-ppp'], 'inequality': ['pip-gini-2021-ppp','wdi-si-pov-gini','pip-decile1-2021-ppp','pip-decile10-2021-ppp'],
 'total_real_output': ['wdi-ny-gdp-mktp-kd','pwt11-rgdpe','pwt11-rgdpo'],
 'productivity_and_inputs': ['pwt11-ctfp','pwt11-cn','pwt11-avh'],
 'employment_conditions': ['wdi-sl-uem-totl-zs','pwt11-emp','pwt11-labsh'],
 'inflation_and_prices': ['wdi-fp-cpi-totl-zg'], 'external_trade': ['wdi-ne-trd-gnfs-zs'],
 'investment_and_public_demand': ['wdi-ne-gdi-totl-zs','wdi-ne-con-govt-zs'],
 'economic_sector_composition': ['wdi-nv-agr-totl-zs','wdi-nv-ind-manf-zs','wdi-nv-srv-totl-zs'],
 'legislature_structure': ['vdem16-v2lgbicam'],
}
FEATURES = {'population_by_area','historical_polity_boundaries','modern_display_basemap','dated_political_place_names',
 'ancient_city_population','modern_city_population_points','ancient_place_identification','conflict_events','conflict_occurrence','organized_violence_country_year'}


def build(catalog: list, manifest: dict) -> dict:
    h = json.loads(Path('data/registry/research-hierarchy-v1.json').read_text())
    h.update(id='human-conditions-hierarchy-v2', version='2.0.0')
    h['index_design']['note'] = 'Evidence → source-specific indicators → research subdomains → possible future domain indices. No composite values are computed. Population, geography and religious affiliation are descriptive context, not better/worse scores.'
    registry = json.loads(Path('data/registry/sources.json').read_text())
    def indicators():
        return {i['id']: i for d in h['domains'] for s in d['subdomains'] for i in s['indicators']}
    def parent(domain, subdomain):
        d = next((d for d in h['domains'] if d['id'] == domain), None)
        if d is None:
            d = {'id': domain, 'label': {'geography':'Historical geography', 'religious_context':'Religious affiliation and context'}[domain], 'role':'context','subdomains':[]}
            h['domains'].append(d)
        s = next((s for s in d['subdomains'] if s['id'] == subdomain), None)
        if s is None:
            s = {'id': subdomain, 'label': subdomain.replace('_',' ').capitalize(), 'indicators':[]}; d['subdomains'].append(s)
        return s['indicators']
    links = {}
    for v in registry['verticals']:
        for old in v['indicators']:
            id = ALIASES.get(old['id'], old['id'])
            existing = indicators().get(id)
            if existing is None:
                existing = copy.deepcopy(old); existing['id'] = id
                parent(*PARENTS[v['id']]).append(existing)
            else:
                existing['source_ids'] = list(dict.fromkeys(existing['source_ids'] + old['source_ids']))
            links.setdefault(id, {}).update({s['source_id']:s for s in v['sources'] if s['source_id'] in old['source_ids']})
    for id,label,d,s in [
        ('ancient_diet','Diet composition from skeletal isotopes','health','nutrition'),
        ('formal_justice_institutions','Legal codes, courts and specialist judges','rights','justice'),
        ('communal_food_storage','Communal food storage','economics','food_access'),
        ('human_sacrifice','Documented human sacrifice','rights','physical_security'),
    ]: parent(d,s).append({'id':id,'label':label,'source_ids':[]})
    indicators()['skeletal_stress']['label'] = 'Adult stature from skeletal samples'
    native = {d['id']:d for k in ['economic_evidence','institutional_evidence'] for d in manifest[k]['datasets']}
    for i in indicators().values():
        products = {}
        def product(sid):
            return products.setdefault(sid, {'source_id':sid,'metric_ids':[], 'dataset_ids':[], 'release_ids':[], 'role':'Source-specific evidence; scope and unknowns retained.'})
        for slug in CONDITIONS.get(i['id'], []):
            c = next(c for c in catalog if c['metric_id'] == f'condition:{slug}')
            for source in c['sources']:
                p = product(source['registry_id']); p['metric_ids'].append(c['metric_id']); p['role'] = c['definition']
        if i.get('metric_id'):
            metric = next(m for m in manifest['metrics'] if m['id'] == i['metric_id'])
            # Exact core metric/source bindings, separate from modern alternate candidates.
            sid = {'population_total':'world_bank_electricity','life_expectancy_at_birth':'world_bank_electricity','gdp_per_capita_constant_2015_usd':'world_bank_economics',
                   'poverty_headcount_3usd':'world_bank_economics','welfare_gini':'world_bank_economics','statutory_suffrage':'vdem','religion_policy':'vdem','access_to_electricity':'world_bank_electricity'}[metric['id']]
            product(sid)['metric_ids'].append(metric['id'])
        for did in TABLES.get(i['id'], [i['dataset_id']] if i.get('dataset_id') else []):
            ref = native[did]
            sid = next((sid for sid, link in links.get(i['id'],{}).items() if ref['source_release_id'] in link['release_ids']), None)
            if sid is None: sid = 'vdem' if did.startswith('vdem') else 'world_bank_pip' if did.startswith('pip') else 'world_bank_economics'
            product(sid)['dataset_ids'].append(did)
        for sid, link in links.get(i['id'],{}).items():
            p = product(sid)
            if i['id'] in FEATURES or (i['id'] in ('employment_conditions','productivity_and_inputs') and sid == 'ilostat_direct_labor'):
                p['release_ids'] = link['release_ids']
            p['role'] = link['role'] if not p['metric_ids'] else p['role']
            if sid == 'seshat': p['role'] = 'Older Equinox selection; selected variables, dates and support still need review. Separate from the published Polaris features.'
            if 'acquired' in link: p['acquired'] = link['acquired']
        for sid in i['source_ids']: product(sid)
        i['source_ids'] = list(products)
        i['products'] = list(products.values())
        i['synthesis'] = 'Retain source units, dated supports and missing states. Compare compatible measures; no automatic blending, cross-era calibration or index calculation.'
        if i['id'] in CONDITIONS:
            i['gap_note'] = 'Published records cover sampled places and periods only. Unobserved places/years remain unknown; proxies are not converted into rights, hunger or longevity values.'
        else:
            i['gap_note'] = 'Completion refers to the selected products, not complete world coverage. Expand each source for the remaining acquisition or integration work.'
    return h
