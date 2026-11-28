"""Publish sparse historical conditions and the unified research ledger as immutable r19."""
from __future__ import annotations
import argparse
import json
import shutil
import tempfile
from pathlib import Path
from .conditions import life, nutrition, institutions, hierarchy
from .conditions.common import BASE, LOCK, finish
from .core import artifact_record, sha256, write_json
from .catalog import validate_release_manifest

RELEASE_ID = 'atlas-mvp-2026-11-28-r19'

def derive(output: Path) -> list:
    return life.derive(output) + nutrition.derive(output) + institutions.derive(output)

def publish(derived: Path, output: Path, catalog: list) -> dict:
    if output.exists(): raise ValueError('Release already exists; refusing mutation')
    manifest = json.loads((BASE/'manifest.json').read_text())
    for name, record in manifest['artifacts'].items():
        if artifact_record(BASE/name) != record: raise ValueError(f'Changed base artifact: {name}')
    tree = hierarchy.build(catalog,manifest)
    parent = Path(tempfile.mkdtemp(prefix='.conditions-',dir=output.parent))
    stage = parent / RELEASE_ID
    try:
        shutil.copytree(BASE,stage)
        new = {}
        for c in catalog:
            for field in ['data_file','download_file']:
                name = c[field]; (stage/name).parent.mkdir(exist_ok=True)
                shutil.copyfile(derived/Path(name).name,stage/name); new[name]=artifact_record(stage/name)
            manifest['metrics'].append({
                'id':c['metric_id'],'label':c['label'],'taxonomy_ids':['health_and_survival' if c['domain']=='health' else 'economic_activity' if c['domain']=='economics' else 'government_institutions'],
                'source_release_ids':list(dict.fromkeys(s['registry_id'] for s in c['sources'])), 'indicator':c['metric_id'],
                'aggregation_kind':'context_fact','unit':c['unit'],'definition':c['definition'], 'available_years':c['available_years'],
                'temporal_policy':'valid_interval','category_labels':c['category_labels'], 'data_file':c['data_file'],'download_file':c['download_file'],
                'population_universe_id':None,'support_type':'Source-specific samples, coding units or statistical territories; reference markers only',
                'display_scale':{'transform':'categorical' if c['category_labels'] else 'linear', **({'fixed_domain':c['display_domain']} if c['display_domain'] else {}),'scale_version':'condition-evidence-v1'},
                'safe_summary':'Source record coverage only; no population average. Period summaries and approximate sample dates are explicitly labeled.',
                'prohibited_interpretations':['No global estimate from sparse samples','No annual value inferred from a period summary','No automatic conversion of proxies to health, hunger or rights scores'],
            })
        sources={s['registry_id']:s for c in catalog for s in c['sources']}
        current={s['id'] for s in manifest['source_releases']}
        for sid,s in sources.items():
            if sid not in current: manifest['source_releases'].append({'id':sid,'publisher':s['label'],'license':s['license'],'retrieved_on':'2026-11-28'})
            manifest['citations'].append({'label':s['label'],'url':s['url'],'license':s['license']})
        manifest['condition_evidence']=[{k:v for k,v in c.items() if k!='artifacts'} for c in catalog]
        manifest['research_hierarchy']=tree
        write_json(stage/'research-hierarchy-v2.json',tree); new['research-hierarchy-v2.json']=artifact_record(stage/'research-hierarchy-v2.json')
        write_json(stage/'historical-conditions-acquisition.json',json.loads(LOCK.read_text())); new['historical-conditions-acquisition.json']=artifact_record(stage/'historical-conditions-acquisition.json')
        manifest['artifacts'].update(new)
        manifest['transformations'].append({'id':'historical-conditions-r19','version':'1.0.0',
            'input_artifact_ids':[a['id'] for a in json.loads(LOCK.read_text())['artifacts']]+['vdem_v16_country_year_rdata','owid_life_expectancy_csv'],
            'parameters':{'base_manifest_sha256':sha256(BASE/'manifest.json'),'source_lock_sha256':sha256(LOCK),
                'research_plan_inputs': {'hierarchy_v1_sha256':sha256(Path('data/registry/research-hierarchy-v1.json')), 'source_registry_sha256':sha256(Path('data/registry/sources.json'))},
                'publication':'gzip with deterministic mtime 0; original fields and source-row identities retained',
                'temporal_policy':'Exact source years; dated intervals; undated polity context and archaeological period summaries are not annual backfill; 500-year archaeological viewing window',
                'geography':'Source coordinates or explicit reference markers, never territorial allocation',
                'inference':'FAO reporting-floor compatible bounds; source-authored reconstructions and codes retained; no universal ancient imputation'},
            'validation':{'datasets':len(catalog),'known_values':sum(c['coverage']['known_values'] for c in catalog),'source_rows':sum(c['coverage']['source_rows'] for c in catalog)},
            'output_artifacts':new})
        manifest['release_id']=RELEASE_ID; manifest['published_on']='2026-11-28'
        manifest['limitations'].append('r19 extends sampled historical evidence, not universal 10000 BCE–present coverage. Skeletal proxies and formal institutions are not malnutrition or rights scores. Ten OWID compiler-attribution value mismatches remain explicitly unresolved; original compiler values are retained.')
        validate_release_manifest(manifest,{x for t in manifest['transformations'] for x in t['input_artifact_ids']})
        write_json(stage/'manifest.json',manifest)
        stage.replace(output)
    finally: shutil.rmtree(parent)
    return {'release_id':RELEASE_ID,'datasets':len(catalog),'known_values':sum(c['coverage']['known_values'] for c in catalog),'bytes_added':sum(x['bytes'] for x in new.values())}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--derive-only',action='store_true'); parser.add_argument('--reuse-derived',action='store_true')
    args=parser.parse_args(); derived=Path('data/derived/historical-conditions')
    if args.reuse_derived:
        catalog=[finish(json.loads(p.read_text()),derived) for p in sorted(derived.glob('*.json')) if p.name!='catalog.json']
    else: catalog=derive(derived)
    write_json(derived/'catalog.json',catalog)
    print(json.dumps({'datasets':len(catalog)} if args.derive_only else publish(derived,BASE.parent/RELEASE_ID,catalog)))
if __name__=='__main__': main()
