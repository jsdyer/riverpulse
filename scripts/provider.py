"""Refresh small, validated series and publish a credential-free health receipt."""
from datetime import date, datetime, timezone, timedelta
from pathlib import Path
import json
import math
import os
import urllib.error
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

ROOT = Path(__file__).resolve().parents[1]

class RefuseRedirect(HTTPRedirectHandler):
    # Never follow a redirect with a provider credential.
    def redirect_request(self, *args, **kwargs):
        return None


class SourceError(Exception):
    def __init__(self, status):
        self.status = status


def classify(code):
    if code in (401, 403):
        return 'rejected'
    if code == 429:
        return 'quota'
    return 'upstream' if code >= 500 or code in (408, 425) else 'invalid'


def fetch(url, headers):
    req = Request(url, headers={'User-Agent': 'CoolCode.ca/1.0 public series', 'Accept': 'application/json', **headers})
    try:
        with build_opener(RefuseRedirect).open(req, timeout=35) as response:
            raw = response.read(3_000_001)
    except urllib.error.HTTPError as err:
        print('Provider HTTP status', int(err.code))
        raise SourceError(classify(err.code)) from None
    except (OSError, TimeoutError):
        raise SourceError('upstream') from None
    if len(raw) > 3_000_000:
        raise SourceError('invalid')
    try:
        return json.loads(raw.decode('utf-8-sig'))
    except UnicodeDecodeError:
        return json.loads(raw.decode('latin-1'))


def number(value, low, high):
    if type(value) not in (int, float) or not math.isfinite(value) or not low <= value <= high:
        raise ValueError('out of range')
    return value


def refresh(root, providers, clock, env):
    receipt = []
    checked = clock.isoformat(timespec='seconds').replace('+00:00', 'Z')
    for key, (filename, collect) in providers.items():
        path = root / filename
        last = json.loads(path.read_text())['captured'] if path.exists() else None
        secret = env.get(key, '').strip()
        status = 'missing'
        if secret:
            try:
                sample = collect(secret, clock.date())
                if not sample.get('rows'):
                    raise ValueError('no validated observations')
                payload = json.dumps(dict(sample, captured=checked), allow_nan=False, separators=(',', ':'))
                if secret in payload:
                    raise ValueError('reflected credential')
            except SourceError as error:
                status = error.status
            except Exception as error:
                # Never serialize exception text, the upstream body, URL or headers.
                frame = error.__traceback__
                while frame.tb_next:
                    frame = frame.tb_next
                print('Validation failed', type(error).__name__, 'on line', frame.tb_lineno)
                status = 'invalid'
            else:
                path.write_text(payload+'\n')
                status = 'ok'
                last = checked
        if status != 'ok':
            print(f'::error::{key} check failed ({status}). Keeping any previously validated data.')
        else:
            print(f'Validated {key} · {len(sample["rows"])} records')
        receipt.append(dict(key=key, status=status, checkedAt=checked, lastSuccessAt=last))
    (root / 'api-health.json').write_text(json.dumps(receipt, indent=2)+'\n')
    return receipt

STATION = '12.209.0'


def river(secret, today):
    first = date(today.year-2, 1, 1)
    query = urlencode(dict(StationId=STATION, Parameter='1001', ResolutionTime='1440',
                           ReferenceTime=f'{first}/{today}'))
    reply = fetch('https://hydapi.nve.no/api/v1/Observations?'+query, {'X-API-Key':secret})
    series, = reply['data']
    for field in ('stationId','parameterId','parameter','unit','resolutionTime','resolution','observations','values','parameterUnit'):
        if field in series:
            print('Source column', field, type(series[field]).__name__)
    if series.get('observations'):
        print('Source rows', len(series['observations']))
        for field in ('time','value','correction','quality','correctionCode','qualityCode'):
            if field in series['observations'][0]:
                print('Observation column', field)
    # HydAPI returns parameterId on some versions of the series wrapper.
    parameter = series.get('parameterId', series.get('parameter'))
    if (series['stationId'] != STATION or str(parameter) != '1001'
            or series['unit'] not in ('m³/s', 'm3/s', 'm^3/s') or int(series['resolutionTime']) != 1440):
        print('Matched station, discharge, units, resolution',
              series.get('stationId') == STATION, str(parameter) == '1001',
              series.get('unit') in ('m³/s','m3/s','m^3/s'), str(series.get('resolutionTime')) == '1440')
        raise ValueError('unexpected station, unit or aggregation')
    rows = {}
    for item in series['observations']:
        label = item['time'][:10]
        when = date.fromisoformat(label)
        if not first <= when < today or item['value'] is None or item['correction'] in (15, 16):
            continue
        if label in rows:
            raise ValueError('duplicate date')
        rows[label] = [label, number(item['value'],0,100000), number(item['quality'],0,3),
                       number(item['correction'],0,14)]
    if len(rows) < (today-first).days * .9 or date.fromisoformat(max(rows)) < today-timedelta(days=10):
        raise ValueError('incomplete or stale series')
    return dict(station=STATION, parameter=1001, start=first.isoformat(),
                endExclusive=today.isoformat(), rows=sorted(rows.values()))


PROVIDERS = {'NVE_HYDAPI_KEY': ('nve.json', river)}
if __name__ == '__main__':
    refresh(ROOT / 'web', PROVIDERS, datetime.now(timezone.utc), os.environ)
