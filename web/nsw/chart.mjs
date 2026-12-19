import {compare, status} from './model.mjs';

const $ = selector => document.querySelector(selector);
const date = (value, month = 'long', year = 'numeric') =>
  new Date(value).toLocaleDateString('en-GB', {month, year:year || undefined, timeZone:'UTC'});
const format = (value, suffix = '') => Number.isFinite(value)
  ? value.toLocaleString('en-CA', {maximumFractionDigits:2}) + suffix : '—';
const stamp = value => new Date(value).toISOString().slice(0,16).replace('T', ' ') + ' UTC';

function add(parent, tag, text, props = {}) {
  const node = Object.assign(document.createElement(tag), {textContent:text, ...props});
  parent.append(node);
  return node;
}

async function read(file) {
  try {
    const response = await fetch('../' + file, {cache:'no-cache'});
    if (response.ok) return await response.json();
  } catch { /* Show an unavailable check or snapshot. */ }
  return null;
}

function render(sample) {
  const models = {percent:compare(sample,'percent'), volume:compare(sample,'volume')};
  const select = $('#month');
  let mode = 'percent';
  let index = models.percent.latest >= 0 ? models.percent.latest : 11;
  const model = () => models[mode];
  const amount = n => format(n, mode === 'percent' ? '%' : ' ML');
  const change = n => n === null ? 'No paired value'
    : (n > 0 ? '+' : '') + format(n, mode === 'percent' ? ' percentage points' : ' ML');

  for (const [i, month] of model().months.entries()) {
    add(select, 'option', date(month.date, 'short'), {value:i});
  }
  const months = model().months;
  const labels = [...months.map(m => m.prior), ...months.map(m => m.date)];
  for (const month of labels.reverse()) {
    for (const dam of sample.dams) {
      const row = sample.rows.find(r => r[0] === dam.id && r[1] === month);
      const tr = add($('tbody'), 'tr', '');
      for (const value of [date(month,'short'), dam.name, format(row?.[2]), format(row?.[3])]) {
        add(tr, 'td', value);
      }
    }
  }

  function choose(i) {
    index = i;
    select.value = String(i);
    const {prior, date:current} = months[i];
    $('#prior').textContent = date(prior);
    $('#current').textContent = date(current);
    $('#back').disabled = i === 0;
    $('#forward').disabled = i === months.length - 1;
    $('#latest').disabled = model().latest < 0;
    const summaries = [];
    model().sites.forEach((site, s) => {
      const card = $('#sites').children[s];
      const pair = site.pairs[i];
      card.querySelector('strong').textContent = amount(pair.after);
      card.querySelector('.selected').textContent = date(current,'short');
      card.querySelector('.change').textContent = change(pair.change);
      card.querySelector('.before').textContent = date(prior,'short') + ' · ' + amount(pair.before);
      card.querySelectorAll('button').forEach((b, j) => b.setAttribute('aria-pressed', String(i === j)));
      summaries.push(site.name.replace(' Dam', '') + ' ' + amount(pair.after));
    });
    $('#comparison').textContent = date(current) + ' · ' + summaries.join(' · ');
  }

  function draw(next) {
    mode = next;
    const {sites, max} = model();
    for (const key of Object.keys(models)) {
      $('#' + key).setAttribute('aria-pressed', String(mode === key));
    }
    $('#scale').textContent = 'Shared scale 0–' + amount(max);
    const cards = $('#sites');
    cards.replaceChildren();
    for (const site of sites) {
      const card = add(cards, 'article', '');
      add(card, 'h2', site.name);
      add(card, 'small', 'ID ' + site.id + ' · ' + format(site.capacityML, ' ML') + ' capacity');
      const value = add(card, 'div', '', {className:'value'});
      add(value, 'strong', '');
      add(value, 'span', '', {className:'selected'});
      add(card, 'div', '', {className:'change'});
      add(card, 'div', '', {className:'before'});
      const chart = add(card, 'div', '', {className:'bars'});
      site.pairs.forEach((pair, j) => {
        const month = months[j];
        const label = date(month.prior) + ' ' + amount(pair.before) + ' · ' + date(month.date) + ' ' + amount(pair.after);
        const button = add(chart, 'button', '', {title:label});
        button.setAttribute('aria-label', site.name + ' · ' + label);
        const bars = add(button, 'span', '', {className:'stems'});
        for (const n of [pair.before, pair.after]) {
          if (n === null) add(bars, 'i', '–', {className:'gap'});
          else add(bars, 'i', '').style.height = (n / max * 100) + '%';
        }
        add(button, 'span', date(month.date, 'narrow', null), {className:'tick'});
        button.onclick = () => choose(j);
      });
    }
    choose(index);
  }
  $('#back').onclick = () => choose(index - 1);
  $('#forward').onclick = () => choose(index + 1);
  $('#latest').onclick = () => choose(model().latest);
  select.onchange = () => choose(Number(select.value));
  $('#percent').onclick = () => draw('percent');
  $('#volume').onclick = () => draw('volume');
  draw(mode);
  $('#panel').hidden = false;
}

const [checks, sample] = await Promise.all([read('api-health.json'), read('nsw.json')]);
const health = $('#health');
const message = status(checks, sample?.captured);
const warning = 'WaterNSW' + (message ? ' · ' + message : '');
try {
  render(sample);
  health.textContent = (message ? warning + ' · Showing saved data from ' : 'WaterNSW · Saved ') +
    stamp(sample.captured) + ' · ' + date(sample.start,'short') + ' to ' +
    date(new Date(Date.parse(sample.endExclusive) - 86400000), 'short');
  if (message) health.className = 'error';
} catch {
  health.textContent = warning + ' · Monthly data unavailable. See the official source below.';
  health.className = 'error';
}
