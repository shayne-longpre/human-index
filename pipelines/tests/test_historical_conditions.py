"""Scientific boundary cases, using synthetic records only for validation tests."""
import gzip
import json
import tempfile
import unittest
from pathlib import Path
from pipelines.atlas_etl.conditions.common import astronomical, dataset, finish, number, observation

class HistoricalConditionsTests(unittest.TestCase):
    def test_historical_dates_do_not_invent_year_zero(self):
        self.assertEqual(astronomical(-10000), -9999)
        self.assertEqual(astronomical(-1), 0)
        with self.assertRaises(ValueError): astronomical(0)
        self.assertIsNone(number('-'))
        self.assertEqual(number('0'),0)
        with self.assertRaises(ValueError): number('nan')
    def test_compression_is_deterministic_and_bounds_are_checked(self):
        data=dataset('fixture','Synthetic test fixture','years','health','TEST ONLY', [{'id':'test'}])
        data['supports']=[{'id':'test'}]
        data['observations']=[observation('test','test',-9999,None,'test','fixture',lower=20,upper=30,status='known')]
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)
            a=finish(data,path); b=finish(data,path)
            self.assertEqual(a['artifacts'],b['artifacts'])
            decoded=json.loads(gzip.decompress((path/'fixture.json.gzip').read_bytes()))
            self.assertIsNone(decoded['observations'][0]['value'])
            data['observations'][0]['lower']=40
            with self.assertRaises(ValueError): finish(data,path)
