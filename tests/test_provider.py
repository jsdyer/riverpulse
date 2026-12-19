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
