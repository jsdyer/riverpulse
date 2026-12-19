const $ = selector => document.querySelector(selector);
const date = value => new Date(value);
const isoDay = value => date(value).toISOString().slice(0, 10);
const short = value => date(value).toLocaleDateString('en-GB', { day:'numeric', month:'short', timeZone:'UTC' });
const stamp = value => date(value).toISOString().slice(0, 16).replace('T', ' ') + ' UTC';
const format = (n, precision = 1) => Number.isFinite(n)
  ? n.toLocaleString('en-CA', {maximumFractionDigits:precision}) : '—';
const paired = row => Number.isFinite(row[1]) && Number.isFinite(row[2]);

function add(parent, tag, text, props = {}) {
  const node = Object.assign(document.createElement(tag), {textContent:text}, props);
  parent.append(node);
  return node;
}

async function read(file) {
  try {
    const response = await fetch('../' + file, {cache:'no-cache'});
    if (response.ok) return await response.json();
  } catch { /* A missing file must never appear as an empty successful check. */ }
  return null;
}

const messages = {
  missing:'credential missing', rejected:'credential rejected', quota:'request limit reached',
  upstream:'provider unavailable', invalid:'response failed validation', pending:'check pending'
};

async function load(sources) {
  const [checks, ...samples] = await Promise.all([read('api-health.json'), ...sources.map(s => read(s.file))]);
  const health = $('#health');
  health.replaceChildren();
  return sources.map(({file, label, key, valid}, i) => {
    const snapshot = samples[i];
    const usable = snapshot && Number.isFinite(Date.parse(snapshot.captured))
      && Array.isArray(snapshot.rows) && snapshot.rows.length && valid(snapshot);
    const check = Array.isArray(checks) && checks.find(item => item.key === key);
    let info = messages[check?.status] || 'check unavailable';
    const checkTime = Date.parse(check?.checkedAt);
    if (check?.status === 'ok' && Number.isFinite(checkTime)) {
      info = Date.now() - checkTime > 40 * 3600000 ? 'check overdue'
        : check.lastSuccessAt !== snapshot?.captured ? 'capture and check do not match' : '';
    }
    const timed = info && Number.isFinite(checkTime) ? ' · checked ' + stamp(checkTime) : '';
    const retained = usable ? ' · saved ' + stamp(snapshot.captured) : ' · no validated file available';
    add(health, 'p', label + (info ? ' · ' + info : '') + timed + retained,
        {className:info || !usable ? 'error' : ''});
    if (!usable) return null;
    add($('#downloads'), 'a', label + ' data (JSON)', {href:'../' + file, download:file});
    $('#downloads').append('  ');
    return snapshot;
  });
}

function render({rows, labels, summary, compare, peak, title, tick, notes, precision, unit}) {
  const panel = $('#panel'), slider = $('#cursor'), svg = $('#trace');
  const heading = $('#columns'), body = $('tbody');
  panel.hidden = false;
  const pairs = rows.filter(paired);
  $('#coverage').textContent = pairs.length + ' paired · ' + rows.length + ' calendar slots';
  slider.max = rows.length - 1;

  heading.replaceChildren();
  body.replaceChildren();
  for (const label of ['Date', ...labels.map(label => label + ' (' + unit + ')'), summary.name, 'Quality and correction'].filter(Boolean)) {
    add(heading, 'th', label, {scope:'col'});
  }
  function difference(row) { return paired(row) ? summary.text(row) : '—'; }
  for (const row of rows) {
    const tr = add(body, 'tr', '');
    for (const field of [title(row), format(row[1], precision), format(row[2], precision), difference(row)]) {
      add(tr, 'td', field);
    }
    add(tr, 'td', notes(row));
  }

  const values = rows.flatMap(r => r.slice(1,3)).filter(Number.isFinite);
  const low = Math.floor(Math.min(0, ...values)), high = Math.max(low + 1, Math.ceil(Math.max(0, ...values)));
  function point(tag, props, text = '') {
    const node = document.createElementNS('http://www.w3.org/2000/svg', tag);
    Object.entries(props).forEach(([k,v]) => node.setAttribute(k,v));
    node.textContent = text;
    svg.append(node);
    return node;
  }
  const x = i => 46 + (svg.clientWidth - 54) * i / (rows.length-1);
  const y = value => 10 + (svg.clientHeight - 20) * (high - value) / (high - low);
  function plot() {
    svg.replaceChildren();
    for (let i=0; i<=4; i++) {
      const value = low + (high - low) * i/4;
      point('line', {x1:46, x2:svg.clientWidth - 8, y1:y(value), y2:y(value)});
      point('text', {x:39, y:y(value)+4, 'text-anchor':'end'}, format(value, high > 100 ? 0 : 1));
    }
    for (let line=1; line<=2; line++) {
      let d='', connected=false;
      rows.forEach((row, i) => {
        if (Number.isFinite(row[line])) {
          const pos = x(i) + ',' + y(row[line]);
          d += (connected ? 'L' : 'M') + pos;
          if (!connected) d += 'l0.01,0';
          connected = true;
        } else connected = false;
      });
      point('path', {class:'s'+(line-1), d});
    }
    const axis = $('#axis');
    axis.replaceChildren();
    const steps = svg.clientWidth < 470 ? 2 : 4;
    for (let i=0; i<=steps; i++) add(axis, 'span', tick(rows[Math.round((rows.length-1)*i/steps)]));
    mark(Number(slider.value));
  }

  function mark(i) {
    svg.querySelectorAll('.marker').forEach(item => item.remove());
    point('line', {class:'marker', x1:x(i), x2:x(i), y1:0, y2:svg.clientHeight, style:'stroke:var(--ink);stroke-dasharray:3 4'});
    for (const line of [1,2]) {
      const value = rows[i][line];
      if (Number.isFinite(value)) point('circle', {class:'marker s'+(line-1), cx:x(i), cy:y(value), r:5});
    }
  }

  function select(i) {
    slider.value = Math.min(rows.length-1, Math.max(0,i));
    i = Number(slider.value);
    const row = rows[i], when = title(row);
    $('#when').textContent = when;
    const cards = $('#values');
    cards.replaceChildren();
    const numbers = labels.map((label, line) => Number.isFinite(row[line+1])
      ? format(row[line+1],precision) + ' ' + unit : 'No reading');
    numbers.push(difference(row));
    [...labels, summary.name].forEach((name, j) => add(add(cards, 'div', name), 'strong', numbers[j]));
    slider.setAttribute('aria-valuetext', [when, ...numbers].join(' · '));
    $('#notes').textContent = notes(row);
    $('#back').disabled = !i;
    $('#forward').disabled = i === rows.length - 1;
    mark(i);
  }

  const jump = (button, score) => {
    const picks = rows.filter(row => Number.isFinite(score(row)));
    button.disabled = !picks.length;
    if (picks.length) {
      const best = picks.reduce((a,b) => score(a) >= score(b) ? a : b);
      button.onclick = () => select(rows.indexOf(best));
    }
  };
  jump($('#peak'),peak);
  jump($('#compare'),compare);
  $('#latest').disabled = !pairs.length;
  const last = pairs.length ? rows.indexOf(pairs.at(-1)) : rows.findLastIndex(row => row.slice(1,3).some(Number.isFinite));
  $('#latest').onclick = () => select(last);
  $('#back').onclick = () => select(Number(slider.value)-1);
  $('#forward').onclick = () => select(Number(slider.value)+1);
  slider.oninput = () => select(Number(slider.value));
  svg.onclick = event => select(Math.round((event.clientX - svg.getBoundingClientRect().left - 46)
    * (rows.length-1)/(svg.clientWidth-54)));
  window.onresize = plot;
  select(last);
  plot();
}

const [file] = await load([{
  label:'NVE', key:'NVE_HYDAPI_KEY', file:'nve.json', valid:s => s.station === '12.209.0' && s.parameter === 1001
}]);
if (file) {
  const lookup = new Map(file.rows.map(([d,...rest]) => [d,rest]));
  const years = [...new Set(file.rows.map(row => row[0].slice(0,4)))].sort().reverse();
  const selectors = [$('#yearA'), $('#yearB')];
  selectors.forEach((select, j) => {
    for (const year of years) add(select, 'option', year);
    select.value = years[j];
    select.onchange = () => {
      if (selectors[1-j].value === select.value) selectors[1-j].value = years.find(y => y !== select.value);
      draw();
    };
  });
  function draw() {
    const labels = selectors.map(s => s.value);
    // Use a leap calendar to keep March through December aligned.
    const rows = Array.from({length:366}, (_,i) => {
      const day = isoDay(Date.UTC(2000,0,i+1));
      const [a,b] = labels.map(year => lookup.get(year+day.slice(4)));
      return [day, a?.[0], b?.[0], a, b];
    });
    function note(item, year) {
      if (!item) return year + ' · no reading';
      const quality = ['unknown','unchecked','primary check','secondary check'][item[1]] ?? 'unknown';
      const correction = ['unchanged','manual or ice correction','interpolated','model or other series'][item[2]] ?? 'correction ' + item[2];
      return year + ' · ' + quality + ', ' + correction;
    }
    $('#peak').textContent = 'Peak in ' + labels[0];
    $('#compare').textContent = 'Peak in ' + labels[1];
    render({
      rows, labels, precision:3, unit:'m³/s',
      title:row => short(row[0]), tick:row => short(row[0]),
      peak:row => row[1], compare:row => row[2],
      notes:row => note(row[3],labels[0]) + ' / ' + note(row[4],labels[1]),
      summary:{name:'Flow gap', text:row => format(Math.abs(row[1]-row[2]),3) + ' m³/s'}
    });
  }
  draw();
}
