import {matchingStarts} from './flow-pairs.mjs';
import {safeSource} from './model.mjs';

const $ = id => document.getElementById(id);
const format = new Intl.NumberFormat('en-CA', {maximumSignificantDigits:5});
const date = iso => new Date(iso+'T00:00:00Z').toLocaleDateString('en-CA',
  {timeZone:'UTC',month:'short',day:'numeric',year:'numeric'});
const steps = ['Start','Day 1','Day 2','Day 3'];
const query = new URLSearchParams(location.search);
const [station,first,second,step] = (query.get('flow') || '').split('.');
const requested = query.get('capture') || '';
export const initialFlow = {station, file:requested.startsWith('captures/') ? requested : 'captures/'+requested};
let lastEntry, lastFile, initial = true;

export function flowReplay(entry,file,stationName,openRow) {
  if (entry === lastEntry && file === lastFile) return;
  lastEntry = entry;
  lastFile = file;
  const root = $('flow-replay');
  // Keep this reproducible from the shared archive. Exclude private imports.
  const pairs = entry && file?.startsWith('captures/') ? matchingStarts(entry.series) : [];
  root.hidden = !pairs.length;
  if (!pairs.length) return;
  const selected = initial && station === entry.station.id && file === initialFlow.file
    ? pairs.findIndex(pair=>pair.key===first+'.'+second) : -1;
  initial = false;
  let index = Math.max(0,selected);
  let day = selected >= 0 && /^[0123]$/.test(step) ? Number(step) : 0;
  const controls = $('flow-steps');
  controls.replaceChildren(...steps.map((label,i)=>{
    const button = document.createElement('button');
    button.textContent = label;
    button.onclick = () => {day=i; draw();};
    return button;
  }));
  $('flow-count').textContent = pairs.length.toLocaleString('en-CA')+' matching '+(pairs.length===1?'pair':'pairs');
  $('flow-other').hidden = pairs.length===1;
  $('flow-other').onclick = () => {index=(index+1)%pairs.length;day=0;draw();};
  $('flow-first').onclick = () => {index=day=0;draw();};
  const picker = $('flow-pair');
  picker.replaceChildren(...pairs.map(({runs},i) => new Option(
    (i+1)+' · '+runs.map(run=>date(run[0].at)).join(' / '),String(i))));
  picker.onchange = () => {index=Number(picker.value);day=0;draw();};
  $('flow-place').textContent = stationName+' · '+entry.station.id;
  function draw() {
    picker.value = String(index);
    const pair = pairs[index];
    const visible = pair.runs.map(r => r[day]);
    const values = visible.map(o=>o.discharge);
    const max = Math.max(...values), ratio = max/Math.min(...values);
    $('flow-first').hidden = index===0;
    $('flow-index').textContent = 'Pair '+(index+1)+' of '+pairs.length;
    [...controls.children].forEach((button,i)=>button.setAttribute('aria-pressed',String(i===day)));
    $('flow-next').textContent = ['See the next day →','Go to day 2 →','Go to day 3 →','Back to the start'][day];
    $('flow-next').onclick = () => {day=(day+1)%4;draw();};
    $('flow-readings').replaceChildren(...visible.map((o,i)=>{
      const line = document.createElement('div');
      const stamp = document.createElement('span');
      stamp.textContent = date(o.at);
      const track = document.createElement('div');
      track.className = 'flow-track';
      const water = document.createElement('div');
      water.style.width = (o.discharge/max*100)+'%';
      track.append(water);
      const value = document.createElement('button');
      value.textContent = format.format(o.discharge)+' m³/s';
      value.setAttribute('aria-label',value.textContent+' on '+o.at+' · show observation');
      value.onclick = () => openRow(o);
      const source = document.createElement('a');
      source.href = safeSource(o.series.source);
      source.textContent = 'ECCC';
      source.setAttribute('aria-label','ECCC daily records for '+o.at+' · '+entry.station.id);
      line.append(stamp,track,value,source);
      return line;
    }));
    const leader = values.indexOf(max);
    const factor = Number(ratio.toPrecision(3)).toLocaleString('en-CA',{maximumSignificantDigits:3});
    $('flow-result').textContent = !day ? 'Two days, exactly the same average flow. Which one leads three days later?'
      : ratio === 1 ? 'The two daily averages still match.'
      : ratio < 1.01 ? 'A narrow lead for '+date(visible[leader].at)+'.'
      : 'About '+factor+' times as much water per second'+
        ' on '+date(visible[leader].at)+' as on '+date(visible[1-leader].at)+'.';
    $('flow-dates').textContent = 'Starts on '+pair.runs.map(r=>date(r[0].at)).join(' and ')+'.';
    const link = new URL(location.pathname,location.origin);
    link.searchParams.set('flow',[entry.station.id,pair.key,day].join('.'));
    link.searchParams.set('capture',file.slice('captures/'.length));
    link.hash='flow-replay';
    $('flow-link').href = link.href;
    $('flow-file').href = 'data/'+file;
    $('flow-file').textContent = 'Saved observations · '+file.slice(9,17).replace(/^(....)(..)(..)$/, '$1-$2-$3')+' UTC';
    $('flow-checked').textContent = 'Daily series retrieved '+[...new Set(visible.map(o=>o.series.retrievedAt?.slice(0,10)).filter(Boolean))].join(' and ')+'.';
  }
  draw();
  if (selected>=0 && location.hash==='#flow-replay') root.scrollIntoView();
}
