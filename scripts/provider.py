"""Refresh small, validated series and publish a credential-free health receipt."""
from datetime import date, datetime, timezone, timedelta
from pathlib import Path
import base64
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
    for credentials, (filename, collect) in providers.items():
        names = (credentials,) if isinstance(credentials, str) else credentials
        path = root / filename
        last = json.loads(path.read_text())['captured'] if path.exists() else None
        values = [env.get(name, '').strip() for name in names]
        status = 'missing'
        if all(values):
            try:
                sample = collect(*values, clock.date())
                if not sample.get('rows'):
                    raise ValueError('no validated observations')
                payload = json.dumps(dict(sample, captured=checked), allow_nan=False, separators=(',', ':'))
                if any(value in payload for value in values):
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
        for key, value in zip(names, values):
            result = 'pending' if status == 'missing' and value else status
            if result != 'ok':
                print(f'::error::{key} check failed ({result}). Keeping any previously validated data.')
            else:
                print(f'Validated {key} · {len(sample["rows"])} records')
            receipt.append(dict(key=key, status=result, checkedAt=checked, lastSuccessAt=last))
    (root / 'api-health.json').write_text(json.dumps(receipt, indent=2)+'\n')
    return receipt

STATION = '12.209.0'


def river(secret, today):
    first = date(today.year-2, 1, 1)
    query = urlencode(dict(StationId=STATION, Parameter='1001', ResolutionTime='1440',
                           ReferenceTime=f'{first}/{today}'))
    reply = fetch('https://hydapi.nve.no/api/v1/Observations?'+query, {'X-API-Key':secret})
    series, = reply['data']
    # HydAPI does not always repeat the requested ResolutionTime in its series wrapper.
    # Require daily resolution if given and reject sub-daily duplicates below.
    parameter = series.get('parameterId', series.get('parameter'))
    if (series['stationId'] != STATION or str(parameter) != '1001'
            or series['unit'] not in ('m³/s', 'm3/s', 'm^3/s')
            or int(series.get('resolutionTime', 1440)) != 1440):
        print('Matched station, discharge, units, resolution',
              series.get('stationId') == STATION, str(parameter) == '1001',
              series.get('unit') in ('m³/s','m3/s','m^3/s'), str(series.get('resolutionTime')) == '1440')
        raise ValueError('unexpected station, unit or aggregation')
    rows = {}
    skipped = {'discharge': 0, 'correction': 0, 'quality': 0}
    for item in series['observations']:
        label = item['time'][:10]
        when = date.fromisoformat(label)
        if not first <= when < today or item['value'] is None:
            continue
        if label in rows:
            raise ValueError('duplicate date')
        # The API sometimes encodes numeric flags as strings. Keep only documented codes.
        def code(key):
            raw = item[key]
            return int(raw) if isinstance(raw, str) and raw.isdecimal() else raw
        quality, correction = code('quality'), code('correction')
        if correction not in range(15):
            skipped['correction'] += 1
            continue
        if quality is not None and quality not in range(4):
            skipped['quality'] += 1
            continue
        try:
            value = number(item['value'], 0, 100000)
        except ValueError:
            skipped['discharge'] += 1
            continue
        rows[label] = [label, value, quality, correction]
    print('Excluded NVE records', skipped)
    if not rows:
        for attr in ('quality', 'correction', 'value'):
            print('Column types', attr, sorted({type(item[attr]).__name__ for item in series['observations']}))
    if len(rows) < (today-first).days * .9 or date.fromisoformat(max(rows)) < today-timedelta(days=10):
        raise ValueError('incomplete or stale series')
    return dict(station=STATION, parameter=1001, start=first.isoformat(),
                endExclusive=today.isoformat(), rows=sorted(rows.values()))


NSW_KEYS = ('NSW_WATER_API_KEY', 'NSW_WATER_API_SECRET')
NSW_GATEWAY = 'https://api.onegov.nsw.gov.au'
NSW_DAMS = NSW_GATEWAY + '/waternsw-waterinsights/v1/dams'
NSW_NAMES = ('Carcoar', 'Wyangala', 'Burrendong', 'Burrinjuck', 'Copeton', 'Keepit',
             'Split Rock', 'Glenbawn', 'Chaffey', 'Pindari', 'Windamere', 'Blowering')


def nsw(key, secret, today):
    # WaterInsights labels each monthly observation with the first of the month.
    # Exclude the month still in progress, even if the endpoint returns a value.
    end = today.replace(day=1)
    start = end.replace(year=end.year-2)
    last = (end-timedelta(days=1)).replace(day=1)
    query = urlencode({'from': start, 'to': last})
    basic = base64.b64encode(f'{key}:{secret}'.encode()).decode()
    auth = fetch(NSW_GATEWAY + '/oauth/client_credential/accesstoken?grant_type=client_credentials',
                 {'Authorization': 'Basic '+basic})
    token = auth.get('access_token')
    if not isinstance(token, str) or not token or any(ch.isspace() for ch in token):
        raise SourceError('rejected' if auth.get('error') else 'invalid')
    headers = {'apikey': key, 'Authorization': 'Bearer '+token}
    directory = fetch(NSW_DAMS, headers)['dams']
    dams, rows = [], []
    for name in NSW_NAMES:
        matches = [d for d in directory
                   if d['dam_name'].lower().strip().removesuffix(' dam') == name.lower()]
        if not matches:
            continue
        if len(matches) != 1:
            print('WaterNSW directory match count for', name, len(matches))
            raise ValueError('missing or ambiguous dam')
        dam = matches[0]
        identity = str(dam['dam_id'])
        if not (identity.isascii() and identity.isdigit() and len(identity) == 6):
            raise ValueError('unexpected dam id')
        capacity = number(dam['full_volume'], 1, 10_000_000)
        dams.append(dict(id=identity, name=name+' Dam', capacityML=capacity))
        reply = fetch(f'{NSW_DAMS}/{identity}/resources?{query}', headers)
        series, = reply['dams']
        if str(series['dam_id']) != identity:
            raise ValueError('wrong dam')
        dates = set()
        for record in series['resources']:
            when = date.fromisoformat(record['date'])
            if when.day != 1 or when in dates or not start <= when < end:
                raise ValueError('unexpected or duplicate month')
            dates.add(when)
            volume, percent = record['storage_volume'], record['percentage_full']
            if volume is not None:
                volume = number(volume, 0, capacity*2)
            if percent is not None:
                percent = number(percent, 0, 200)
            if volume is not None or percent is not None:
                rows.append([identity, when.isoformat(), volume, percent])
        for field in (2, 3):
            dates_with_values = [r[1] for r in rows if r[0] == identity and r[field] is not None]
            if len(dates_with_values) < 22 or max(dates_with_values) < (last-timedelta(days=31)).isoformat():
                print('WaterNSW coverage check failed for', name, len(dates_with_values), 'months')
                raise ValueError('incomplete or stale series')
        if len(dams) == 3:
            break
    if len(dams) != 3 or len({dam['id'] for dam in dams}) != len(dams):
        raise ValueError('duplicate dam')
    data = dict(source='https://api.nsw.gov.au/Product/Index/26', credit='© State of New South Wales through WaterNSW',
                start=start.isoformat(), endExclusive=end.isoformat(), dams=dams, rows=sorted(rows))
    if token in json.dumps(data):
        raise ValueError('reflected credential')
    return data


PROVIDERS = {'NVE_HYDAPI_KEY': ('nve.json', river), NSW_KEYS: ('nsw.json', nsw)}
if __name__ == '__main__':
    refresh(ROOT / 'web', PROVIDERS, datetime.now(timezone.utc), os.environ)
