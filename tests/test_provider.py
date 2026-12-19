from datetime import datetime, timedelta, timezone
from pathlib import Path
import json
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import provider as p

NOW = datetime(2026, 7, 1, tzinfo=timezone.utc)


class Health(unittest.TestCase):
    def test_error_classification(self):
        self.assertEqual([p.classify(i) for i in [401,403,429,400,503]],
                         ['rejected','rejected','quota','invalid','upstream'])

    def test_missing_invalid_rejected_keep_last_and_recover(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            def sample(secret, today):
                if secret == 'blocked-value':
                    raise p.SourceError('rejected')
                return {'rows': [] if secret == 'bad-value' else [1]}
            def attempt(value, date=NOW):
                with patch('builtins.print') as out:
                    receipt = p.refresh(root, {'KEY_NAME':('sample.json',sample)}, date, {'KEY_NAME':value})[0]
                self.assertEqual(set(receipt), {'key','status','checkedAt','lastSuccessAt'})
                if value:
                    self.assertNotIn(value, str(out.call_args_list)+json.dumps(receipt))
                return receipt
            self.assertIsNone(attempt('')['lastSuccessAt'])
            initial = attempt('valid-value')
            captured = (root/'sample.json').read_bytes()
            for value, expected in [('', 'missing'), ('bad-value','invalid'), ('blocked-value','rejected')]:
                result = attempt(value, NOW+timedelta(days=2))
                self.assertEqual(result['status'], expected)
                self.assertEqual(result['lastSuccessAt'],initial['checkedAt'])
                self.assertEqual((root/'sample.json').read_bytes(), captured)
            self.assertEqual(attempt('updated-value',NOW+timedelta(days=3))['status'],'ok')
            self.assertNotEqual((root/'sample.json').read_bytes(), captured)

    def test_rejected_gaps_zero_and_completeness(self):
        rows = [dict(time=(NOW-timedelta(days=i+1)).isoformat(), quality=1, correction=0, value=0) for i in range(905)]
        d = dict(stationId=p.STATION,parameter=1001,resolutionTime=1440,unit='m³/s',observations=rows)
        with patch.object(p,'fetch',return_value={'data':[d]}):
            rows[0]['correction']='16'
            rows[1].update(quality='1',correction='0')
            result = p.river('key',NOW.date())
            self.assertEqual(result['rows'][-1], ['2026-06-29',0,1,0])
            d['resolutionTime'] = 60
            with self.assertRaises(ValueError):
                p.river('key',NOW.date())
            del d['resolutionTime']
            self.assertEqual(p.river('key',NOW.date()),result)
            rows.append(rows[2])
            with self.assertRaises(ValueError):
                p.river('key',NOW.date())
            rows.pop()
            rows.clear()
            with self.assertRaises(ValueError):
                p.river('key',NOW.date())


class WaterNSW(unittest.TestCase):
    def setUp(self):
        self.keys = dict(zip(p.NSW_KEYS, ['fixture-app', 'fixture-password']))
        self.dams = [dict(dam_id=int(identity), dam_name=name+' Dam', full_volume=35800)
                     for identity, name in p.NSW_SITES.items()]
        self.series = [dict(date=f'{2024+(i+6)//12}-{(i+6)%12+1:02d}-01', storage_volume=0, percentage_full=0)
                       for i in range(24)]

    def fetch(self, url, headers):
        if '/oauth/' in url:
            self.assertTrue(headers['Authorization'].startswith('Basic '))
            return {'access_token':'fixture-token'}
        self.assertEqual(headers, {'apikey':'fixture-app', 'Authorization':'Bearer fixture-token'})
        if url == p.NSW_DAMS:
            return {'dams':self.dams}
        self.assertTrue(url.endswith('/resources?from=2024-07-01&to=2026-06-01'))
        return {'dams':[dict(dam_id=url.split('/')[-2], resources=self.series)]}

    def test_complete_months_only_and_retain_valid_sample_on_failure(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            def attempt(env, clock=NOW, response=None):
                with patch('builtins.print') as out, patch.object(p, 'fetch', side_effect=response or self.fetch):
                    health = p.refresh(root, {p.NSW_KEYS:('nsw.json', p.nsw)}, clock, env)
                for secret in [*self.keys.values(), 'fixture-token']:
                    self.assertNotIn(secret, str(out.call_args_list)+json.dumps(health)+(root/'nsw.json').read_text())
                self.assertEqual(health[0]['checkedAt'], health[1]['checkedAt'])
                self.assertEqual([h['lastSuccessAt'] for h in health], ['2026-07-01T00:00:00Z']*2)
                return [h['status'] for h in health]
            self.assertEqual(attempt(self.keys), ['ok', 'ok'])
            initial = (root/'nsw.json').read_bytes()
            self.assertEqual(json.loads(initial)['rows'][-1][1:], ['2026-06-01',0,0])
            for absent in p.NSW_KEYS:
                env = {k:v for k,v in self.keys.items() if k != absent}
                self.assertEqual(attempt(env), ['missing' if k == absent else 'pending' for k in p.NSW_KEYS])
            for state in ('quota','rejected','upstream'):
                self.assertEqual(attempt(self.keys, NOW+timedelta(days=3), p.SourceError(state)), [state]*2)
            for invalid in (self.series[-1], dict(self.series[-1],date='2026-07-01')):
                self.series.append(invalid)
                self.assertEqual(attempt(self.keys), ['invalid']*2)
                self.series.pop()
            self.series.clear()
            self.assertEqual(attempt(self.keys), ['invalid']*2)
            self.assertEqual((root/'nsw.json').read_bytes(), initial)

    def test_site_identity_capacity_and_sparse_months(self):
        def collect():
            with patch.object(p, 'fetch', side_effect=self.fetch):
                return p.nsw(*self.keys.values(), NOW.date())
        self.series[0].update(storage_volume=None, percentage_full=None)
        self.series[1].update(storage_volume=None, percentage_full=1.5)
        data = collect()
        self.assertEqual(len(data['rows']), 69)
        self.assertEqual(data['rows'][0][-2:], [None, 1.5])
        self.series[-1].update(storage_volume=35800, percentage_full=10)
        with self.assertRaises(ValueError):
            collect()
        self.series[-1].update(percentage_full=100)
        self.dams[0]['dam_name'] = 'Other Dam'
        with self.assertRaises(ValueError):
            collect()
        self.dams.pop(0)
        with self.assertRaises(ValueError):
            collect()
