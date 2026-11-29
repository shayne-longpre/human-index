"""Regression checks against the published genuine-data slice; no network or raw downloads."""
import gzip
import json
import unittest
from functools import lru_cache
from pathlib import Path
from pipelines.atlas_etl.core import artifact_record

ROOT=Path('apps/web/public/atlas/releases/atlas-mvp-2026-11-28-r20')
PARENT=ROOT.parent/'atlas-mvp-2026-11-28-r19'

@lru_cache
def product(slug):
    return json.loads(gzip.decompress((ROOT/f'conditions/r20/{slug}.json.gzip').read_bytes()))

class IntegrationClosureTests(unittest.TestCase):
    def test_attribution_does_not_rewrite_life_values(self):
        old=json.loads(gzip.decompress((PARENT/'conditions/historical_life.json.gzip').read_bytes()))
        new=product('historical_life')
        self.assertEqual({r['id']:r['value'] for r in old['observations']},{r['id']:r['value'] for r in new['observations']})
        changed=[r for r in new['observations'] if r['attributes'].get('attribution_match') is False]
        self.assertEqual(len(changed),10)
        for r in changed:
            self.assertEqual(r['attributes']['source_component'],'Human Mortality Database')
            self.assertNotEqual(r['value'],r['attributes']['lineage_reported_value'])
            self.assertIn('Not established',r['attributes']['discrepancy_cause'])
            self.assertEqual(len(r['derivation']['parameters']['etl_sha256']),64)

    def test_nok_approximate_boundary_is_period_context(self):
        for slug in ['formal_legal_code','judge','court','food_storage_site']:
            d=product('seshat_'+slug)
            self.assertEqual(d['quarantined_records'],[])
            rows=[r for r in d['observations'] if r['support_id']=='ni_nok_2']
            self.assertEqual(len(rows),1);r=rows[0]
            self.assertEqual((r['start_year'],r['end_year_exclusive']),(-899,2))
            self.assertEqual(r['attributes']['original_source_endpoint'],0)
            self.assertEqual(r['attributes']['endpoint_possible_years'],[0,1])
            self.assertEqual(r['temporal_basis'],'period_summary')
            self.assertEqual(r['evidence_kind'],'source_inference')
            self.assertIn('approximate',r['attributes']['date_semantics'])

    def test_equinox_lists_are_not_intervals_or_midpoints(self):
        d=product('equinox_population');self.assertEqual(d['quarantined_records'],[])
        decisions=[r for r in d['observations'] if r.get('derivation',{}).get('id')=='equinox-reviewed-cells-v1']
        self.assertEqual(len(decisions),5)
        lists=[r for r in decisions if r['attributes'].get('Value.Note')=='list']
        self.assertEqual(len(lists),2)
        for r in lists:
            self.assertIsNone(r['value']);self.assertIsNone(r.get('lower'));self.assertIsNone(r.get('upper'))
            self.assertEqual(r['status'],'uncertain');self.assertIn('source alternatives',r['category'])
        era=next(r for r in decisions if r['attributes'].get('Date.From')=='0CE')
        self.assertIn('c. era boundary',era['attributes']['date_label'])
        self.assertEqual(era['attributes']['Date.From'],'0CE')

    def test_clio_units_codes_and_unresolved_supports(self):
        self.assertEqual(product('clio_population')['unit'],'thousands of inhabitants')
        recruitment=product('clio_recruitment')['observations']
        self.assertTrue(any(r['category']=='0' for r in recruitment))
        self.assertTrue(all(r['status']=='not_applicable' and r['value'] is None for r in recruitment if r['category'] in ['0','-66','-77','-88']))
        conflict=product('clio_internal_conflict')['observations']
        self.assertTrue(any(r['category']=='0' and r['status']=='known' for r in conflict))
        gdp=product('clio_gdp');unplaced=[s for s in gdp['supports'] if s['kind']=='unresolved_statistical_unit']
        self.assertEqual(len(unplaced),135);self.assertTrue(all(s['point'] is None for s in unplaced))
        self.assertEqual(len(gdp['transform']['parameters']['unit_reference']['sha256']),64)

    def test_wdi_missingness_aggregation_and_denominators(self):
        d=product('child_mortality')
        self.assertEqual(len(d['supports']),217)
        self.assertTrue(all(s['id']!='WLD' for s in d['supports']))
        self.assertIn('live-birth',d['transform']['parameters']['denominator'].lower())
        self.assertTrue(any(r['status']=='unknown' and r['value'] is None for r in d['observations']))
        for slug in ['basic_water','safe_water','basic_sanitation','safe_sanitation']:
            self.assertTrue(all(0<=r['value']<=100 for r in product(slug)['observations'] if r['value'] is not None))

    def test_urban_shards_are_verified_and_conserve_counts(self):
        manifest=json.loads((ROOT/'manifest.json').read_text())
        ref=next(c for c in manifest['condition_evidence'] if c['metric_id']=='condition:hyde_urban')
        self.assertEqual(len(ref['year_files']),128)
        self.assertEqual(ref['coverage']['known_values'],2280064)
        audit=json.loads((ROOT/ref['download_file']).read_text())
        self.assertEqual(audit['year_files'],ref['year_files'])
        for year,files in ref['year_files'].items():
            path=ROOT/files['data_file'];self.assertEqual(artifact_record(path),manifest['artifacts'][files['data_file']])
            grid=json.loads(gzip.decompress(path.read_bytes()))
            self.assertEqual(grid['year'],int(year));self.assertEqual(grid['display_domain'],ref['display_domain'])
            self.assertEqual(grid['transform']['parameters']['native_variable'],'urban_population')
            self.assertEqual(len(grid['cells']),17813)
            self.assertTrue(any(v==0 for _,_,v in grid['cells']))
        self.assertLess(max(abs(a['floating_point_residual_people']) for a in audit['years']),.00001)

    def test_parent_release_artifacts_remain_byte_identical(self):
        old=json.loads((PARENT/'manifest.json').read_text());new=json.loads((ROOT/'manifest.json').read_text())
        for name,record in old['artifacts'].items():
            self.assertEqual(new['artifacts'][name],record)
            self.assertEqual(artifact_record(ROOT/name),record)
