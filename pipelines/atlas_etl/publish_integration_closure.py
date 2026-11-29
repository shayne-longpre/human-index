"""Publish immutable r20; retain all parent artifacts and version changed products."""
from __future__ import annotations
import argparse
import copy
import json
import shutil
import tempfile
from pathlib import Path
from .conditions import closure, clio, equinox, closure_hierarchy, hyde_urban
from .acquire_integration_closure import LOCK
from .catalog import validate_release_manifest
from .core import artifact_record, sha256, write_json

RELEASE_ID='atlas-mvp-2026-11-28-r20'
BASE=closure.BASE
DERIVED=Path('data/derived/integration-closure')

def derive(output: Path) -> list:
    return closure.resolve_life(output)+closure.resolve_nok(output)+closure.health_services(output)+closure.mobility(output)+equinox.derive(output)+clio.derive(output)+hyde_urban.derive(output)

def publish(derived: Path, output: Path, catalog: list) -> dict:
    if output.exists():raise ValueError('Release exists; refusing mutation')
    manifest=json.loads((BASE/'manifest.json').read_text())
    for name,record in manifest['artifacts'].items():
        if artifact_record(BASE/name)!=record:raise ValueError(f'Changed parent artifact: {name}')
    tree=closure_hierarchy.build(manifest,catalog)
    parent=Path(tempfile.mkdtemp(prefix='.closure-',dir=output.parent));stage=parent/RELEASE_ID
    catalog=copy.deepcopy(catalog)
    try:
        shutil.copytree(BASE,stage);new={}
        metrics={m['id']:m for m in manifest['metrics']};conditions={c['metric_id']:c for c in manifest['condition_evidence']}
        taxonomy={'health':'health_and_survival','economics':'economic_activity','rights':'government_institutions','basic_services':'infrastructure_access','population':'population_and_settlement','religious_context':'religion_policy','conflict':'government_institutions'}
        for c in catalog:
            for original_path,record in c['artifacts'].items():
                filename=Path(original_path).name
                if artifact_record(derived/filename)!=record:raise ValueError('Derived catalog/artifact mismatch')
                name=f'conditions/r20/{filename}';target=stage/name
                target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(derived/filename,target);new[name]=record
            for field in ['data_file','download_file']:c[field]=f'conditions/r20/{Path(c[field]).name}'
            for files in c.get('year_files',{}).values():
                for field in ['data_file','download_file']:files[field]=f'conditions/r20/{Path(files[field]).name}'
            conditions[c['metric_id']]={k:v for k,v in c.items() if k!='artifacts'}
            metrics[c['metric_id']]={'id':c['metric_id'],'label':c['label'],'taxonomy_ids':[taxonomy[c['domain']]],
                'source_release_ids':list(dict.fromkeys(s['registry_id'] for s in c['sources'])),'indicator':c['metric_id'],'aggregation_kind':'context_fact','unit':c['unit'],
                'definition':c['definition'],'available_years':c['available_years'],'temporal_policy':'valid_interval','category_labels':c['category_labels'],
                'data_file':c['data_file'],'download_file':c['download_file'],'population_universe_id':None,
                'support_type':'Source statistical territories, coding units and sampled polities; explicit reference markers only',
                'display_scale':{'transform':'categorical' if c['category_labels'] else 'linear',**({'fixed_domain':c['display_domain']} if c['display_domain'] else {}),'scale_version':'condition-evidence-v1'},
                'safe_summary':'Source-record coverage, not a population aggregate or score.',
                'prohibited_interpretations':['No annual backfill from period summaries','No automatic proxy-to-rights or nutrition conversion','No aggregation across overlapping or incompatible supports']}
            if c.get('year_files'):
                metrics[c['metric_id']]['support_type']='Aligned one-degree source-model count bins; no political-geography allocation'
                metrics[c['metric_id']]['display_scale'].update(transform='log1p',scale_version='condition-grid-log1p-v1')
        manifest['metrics']=list(metrics.values());manifest['condition_evidence']=list(conditions.values());manifest['research_hierarchy']=tree
        current={s['id'] for s in manifest['source_releases']}
        for c in catalog:
            for s in c['sources']:
                if s['registry_id'] not in current:
                    manifest['source_releases'].append({'id':s['registry_id'],'publisher':s['label'],'license':s['license'],'retrieved_on':'2026-11-28'});current.add(s['registry_id'])
                citation={'label':s['label'],'url':s['url'],'license':s['license']}
                if citation not in manifest['citations']:manifest['citations'].append(citation)
        write_json(stage/'research-hierarchy-v3.json',tree);new['research-hierarchy-v3.json']=artifact_record(stage/'research-hierarchy-v3.json')
        write_json(stage/'integration-closure-acquisition.json',json.loads(LOCK.read_text()));new['integration-closure-acquisition.json']=artifact_record(stage/'integration-closure-acquisition.json')
        write_json(stage/'hyde-urban-acquisition.json',json.loads(hyde_urban.LOCK.read_text()));new['hyde-urban-acquisition.json']=artifact_record(stage/'hyde-urban-acquisition.json')
        report={'schema_version':'1.0.0','release_id':RELEASE_ID,'parent_release':manifest['release_id'],
            'datasets_added':len([c for c in catalog if c['metric_id'] not in {x['metric_id'] for x in json.loads((BASE/'manifest.json').read_text())['condition_evidence']}]),
            'datasets_revised':5,'nok_date_rows_resolved':4,'life_attributions_resolved':10,'life_numeric_discrepancies_retained':10,
            'equinox_source_cell_interpretations':5,
            'products':[{'metric_id':c['metric_id'],'coverage':c['coverage']} for c in catalog]}
        write_json(stage/'integration-closure-report.json',report);new['integration-closure-report.json']=artifact_record(stage/'integration-closure-report.json')
        manifest['artifacts'].update(new)
        manifest['transformations'].append({'id':'integration-closure-r20','version':'1.0.0',
            'input_artifact_ids':sorted({s['id'] for c in catalog for s in c['sources']}|{a['id'] for a in json.loads(LOCK.read_text())['artifacts']}),
            'parameters':{'parent_manifest_sha256':sha256(BASE/'manifest.json'),'acquisition_lock_sha256':sha256(LOCK),
                'date_decision':'seshat-nok-era-boundary-v1','attribution_decision':'owid-life-attribution-r20-v1',
                'interpolation':'none; source-year estimates and explicitly labeled polity-period context',
                'geography':'Independent source supports; reference markers never become population-allocation geometries'},
            'validation':report,'output_artifacts':new})
        manifest['limitations']=[x for x in manifest['limitations'] if not x.startswith('r19 extends sampled historical evidence')]
        manifest['limitations'].append('r20 resolves four Nok dates as approximate era-boundary period context and ten OWID source attributions while retaining ten numeric discrepancies. Five Equinox cells have explicit interpretation decisions; source alternatives remain uncertain. HYDE urban counts are model estimates, not observed city populations. No universal ancient observations, composite index or unreviewed geographic assignments are introduced.')
        manifest['release_id']=RELEASE_ID;manifest['published_on']='2026-11-28'
        validate_release_manifest(manifest,{x for t in manifest['transformations'] for x in t['input_artifact_ids']})
        write_json(stage/'manifest.json',manifest)
        from .index_readiness import audit
        readiness=audit(stage)
        write_json(stage/'index-readiness.json',readiness)
        manifest['artifacts']['index-readiness.json']=artifact_record(stage/'index-readiness.json')
        manifest['transformations'].append({'id':'index-readiness-r20-v1','version':'1.0.0',
            'input_artifact_ids':['world_bank_population'],
            'parameters':{'input_artifacts':readiness['input_artifacts'],'purpose':'Exact shared-year availability screen; no composite scores or denominator aggregation'},
            'output_artifacts':{'index-readiness.json':manifest['artifacts']['index-readiness.json']}})
        validate_release_manifest(manifest,{x for t in manifest['transformations'] for x in t['input_artifact_ids']})
        write_json(stage/'manifest.json',manifest);stage.replace(output)
        write_json(Path('data/registry/research-hierarchy-v3.json'),tree)
        write_json(Path('data/review/index-readiness-r20.json'),readiness)
    finally:shutil.rmtree(parent)
    return report

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--derive-only',action='store_true');p.add_argument('--reuse-derived',action='store_true');a=p.parse_args()
    if a.reuse_derived:catalog=json.loads((DERIVED/'catalog.json').read_text())
    else:catalog=derive(DERIVED)
    write_json(DERIVED/'catalog.json',catalog)
    print(json.dumps({'datasets':len(catalog)} if a.derive_only else publish(DERIVED,BASE.parent/RELEASE_ID,catalog)))
if __name__=='__main__':main()
