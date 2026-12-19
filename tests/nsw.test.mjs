import test from 'node:test';
import assert from 'node:assert/strict';
import {compare, status} from '../web/nsw/model.mjs';

const captured = '2026-12-19T07:00:00Z';
const now = Date.parse(captured);
const checks = ['NSW_WATER_API_KEY','NSW_WATER_API_SECRET']
  .map(key => ({key, status:'ok', checkedAt:captured, lastSuccessAt:captured}));
const dams = ['412106','421078','410131'].map(id => ({id, name:'Test ' + id, capacityML:1000}));
function fixture() {
  const rows = dams.flatMap(({id}) => [
    [id, '2024-12-01', 1000, 100],
    [id, '2025-01-01', 700, 70],
    [id, '2025-12-01', 0, 0],
    [id, '2026-01-01', 800, 80],
    [id, '2026-02-01', 600, 60],
  ]);
  return {captured, start:'2024-12-01', endExclusive:'2026-12-01', dams, rows};
}

test('align by calendar month across New Year, keep zero distinct from a missing pair', () => {
  const data = fixture();
  data.rows.reverse();
  const percent = compare(data, 'percent');
  assert.equal(percent.months.length, 12);
  assert.equal(percent.latest, 1);
  assert.deepEqual(percent.months[1], {prior:'2025-01-01', date:'2026-01-01'});
  assert.deepEqual(percent.sites[0].pairs[0], {before:100, after:0, change:-100});
  assert.equal(percent.sites[1].pairs[1].change, 10);
  assert.deepEqual(percent.sites[1].pairs[2], {before:null, after:60, change:null});
  const volume = compare(data, 'volume');
  assert.equal(volume.sites[1].pairs[1].change, 100);
  assert.equal(volume.max, 1000);
  data.rows.find(([id,date]) => id === dams[2].id && date === '2026-01-01')[2] = null;
  assert.equal(compare(data, 'volume').latest, 0);
  assert.equal(compare(data, 'percent').latest, 1);
});

test('reject bad dates, duplicate rows, unknown sites and invalid values', () => {
  for (const row of [
    ['412106','2025-01-01',1000,100], ['410131','2026-12-01',1000,100],
    ['410131','2025-01-02',1000,100], ['999999','2025-02-01',1000,100],
    ['412106','2025-02-01',1000,'100']
  ]) {
    const data = fixture();
    data.rows.push(row);
    assert.throws(() => compare(data, 'volume'));
  }
});

test('both NSW keys must have matching, recent checks and a matching saved copy', () => {
  assert.equal(status(checks, captured, now), '');
  assert.match(status(checks, captured, now+41*3600000), /overdue/);
  assert.match(status(checks, '2026-12-10T00:00:00Z', now), /disagree/);
  assert.match(status([checks[0]], captured, now), /unavailable/);
  assert.match(status(checks.map(c => ({...c,status:'rejected'})), captured, now), /rejected/);
  assert.match(status([{...checks[0], status:'pending'}, {...checks[1],status:'missing'}], captured, now), /NSW_WATER_API_SECRET/);
  assert.match(status([checks[0],{...checks[1],checkedAt:'2026-12-18T07:00:00Z'}], captured, now), /disagree/);
});
