"""Availability audit for a proposed index; deliberately computes no composite score."""
from __future__ import annotations
import argparse
import gzip
import json
from pathlib import Path
from .core import artifact_record, write_json

def audit(root: Path) -> dict:
    manifest=json.loads((root/'manifest.json').read_text()); inputs={}
    def read(filename):
        path=root/filename
        if artifact_record(path)!=manifest['artifacts'][filename]:raise ValueError('Unverified readiness input')
        inputs[filename]=manifest['artifacts'][filename]
        return json.loads(gzip.decompress(path.read_bytes()) if filename.endswith('.gzip') else path.read_text())
    population=read('population.json')
    pop={(r['code'],r['year']):r['value'] for r in population['observations'] if r['status']=='known' and r['value'] is not None}
    series={}
    def core(key,filename,value_key):
        d=read(filename)
        series[key]={(r['code'],r['year']) for r in d['observations'] if r['status']=='known' and r.get(value_key) is not None}
    core('life_expectancy','core-signals/life-expectancy-historical-bands.json','value_years')
    core('electricity','electricity.json','value_percent')
    core('poverty','core-signals/poverty_headcount_3usd.json','value')
    core('inequality','core-signals/welfare_gini.json','value')
    gdp=read(next(d['data_file'] for d in manifest['economic_evidence']['datasets'] if d['id']=='wdi-ny-gdp-pcap-pp-kd'))
    series['gdp_ppp']={(r[0],r[1]) for r in gdp['observations'] if r[2] is not None}
    excluded=set(json.loads(Path('data/decisions/core-signal-geography-v1.json').read_text())['vdem']['excluded_text_ids'])
    for slug in ['child_mortality','maternal_mortality','basic_water','safe_water','basic_sanitation','safe_sanitation','child_stunting','undernourishment','v2cltort_ord','v2mecenefm_ord','v2clrelig_ord','v2clslavem_ord','v2clslavef_ord','v2cldmovem_ord','v2cldmovew_ord']:
        d=read(next(c['data_file'] for c in manifest['condition_evidence'] if c['metric_id']=='condition:'+slug))
        supports={s['id']:s.get('source_text_id',s['id']) for s in d['supports']}
        series[slug]={(supports[r['support_id']],r['start_year']) for r in d['observations']
            if r['status']=='known' and (r['value'] is not None or (r.get('lower') is not None and r.get('upper') is not None))
            and r['temporal_basis']=='source_year' and supports[r['support_id']] not in excluded}
    baskets={
        'health_and_services':['life_expectancy','child_mortality','basic_water','basic_sanitation','electricity'],
        'material_health_rights_screen':['life_expectancy','gdp_ppp','basic_water','basic_sanitation','electricity','child_stunting','v2cltort_ord','v2mecenefm_ord','v2clrelig_ord','v2clslavem_ord','v2clslavef_ord','v2cldmovem_ord','v2cldmovew_ord'],
        'same_year_survey_screen':['life_expectancy','gdp_ppp','poverty','inequality','child_stunting','v2cltort_ord'],
    }
    rows=[]
    for year in range(2012,2025):
        universe={code for code,y in pop if y==year};denominator=sum(pop[(code,year)] for code in universe)
        def coverage(keys):
            ids=sorted(code for code in universe if all((code,year) in series[k] for k in keys))
            n=sum(pop[(code,year)] for code in ids)
            return {'source_units':len(ids),'resident_population_in_units_with_values':n,
                    'resident_population_share_percent':round(100*n/denominator,4) if denominator else None,'source_unit_ids':ids}
        rows.append({'year':year,'universe_source_units':len(universe),'universe_resident_population':denominator,
                     'measures':{k:coverage([k]) for k in series},'baskets':{k:coverage(v) for k,v in baskets.items()}})
    return {'schema_version':'1.0.0','id':'human-progress-readiness-r20-v1','release_id':manifest['release_id'],
        'status':'availability_screen_not_index_or_aggregation_authorization',
        'population_universe':'Pinned World Bank nonaggregate territories with source-year total population; not a complete individual-level sampling universe.',
        'interpretation':'Resident population in territories with source records. This is not mortality-birth coverage, under-five coverage, rights-holder coverage or a population-weighted index. Source support equivalence still needs review.',
        'temporal_rule':'Exact shared source years only; no survey carry-forward, interpolation or cross-release splice',
        'rights_rule':'Exact source text IDs; exclude known support conflicts from the reviewed crosswalk; no pre-2012 compatibility assumption',
        'baskets':baskets,'years':rows,'input_artifacts':inputs,
        'missing_gates':['versioned normalization and weights','index-specific geographic/support eligibility decisions','correct denominator and subgroup coverage contracts','uncertainty and missing-weight rules','validated cross-era evidence models','regional/population breakdown and sensitivity UI']}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--release',type=Path,required=True);p.add_argument('--output',type=Path,default=Path('data/review/index-readiness-r20.json'));a=p.parse_args()
    r=audit(a.release);write_json(a.output,r)
    print(json.dumps({str(y['year']):{k:{a:b for a,b in v.items() if a!='source_unit_ids'} for k,v in y['baskets'].items()} for y in r['years'] if y['year'] in [2012,2019,2020,2023,2024]}))
if __name__=='__main__':main()
