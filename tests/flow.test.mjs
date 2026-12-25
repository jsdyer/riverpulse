import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {matchingStarts} from '../web/flow-pairs.mjs';

test('replay the precise daily means from the published Nicomekl capture',()=>{
  const receipt=JSON.parse(readFileSync(new URL('../web/data/captures/20261225T164929Z-9dd44b6c.json',import.meta.url)));
  const station=receipt.stations.find(e=>e.station.id==='08MH155');
  const pairs=matchingStarts(station.series);
  assert.equal(pairs.length,291);
  assert.equal(pairs[0].key,'2024-08-26.2024-10-16');
  assert.deepEqual(pairs[0].runs.map(r=>r.map(o=>+o.discharge.toPrecision(3))),
    [[1.23,3.89,0.757,0.401],[1.23,0.915,1.82,41.3]]);
  assert.equal(Math.round(pairs[0].factor),103);
});
test('matching uses real dates, raw equality and complete unflagged distinct spans',()=>{
  const rows=[1,3,4,5,1,6,7,8].map((discharge,i)=>({discharge,at:'2024-03-0'+(i+1)}));
  const match=observations=>matchingStarts([{kind:'daily',observations}]);
  assert.equal(match(rows.toReversed()).length,1);
  for(const fix of [{discharge:1.000001},{discharge:0},{discharge:null},{dischargeSymbol:'Estimated'},{at:'2024-02-30'}]){
    assert.deepEqual(match(rows.with(0,{...rows[0],...fix})),[]);
  }
  assert.deepEqual(match([...rows,rows[2]]),[]);
  assert.deepEqual(match(rows.filter((_,i)=>i!==2)),[]);
  assert.deepEqual(match(rows.slice(0,7).with(3,{...rows[3],discharge:1})),[]);
  assert.deepEqual(matchingStarts([{kind:'realtime',observations:rows}]),[]);
});
