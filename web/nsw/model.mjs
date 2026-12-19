const dateAt = (start, offset) => {
  const date = new Date(start);
  date.setUTCMonth(date.getUTCMonth() + offset);
  return date.toISOString().slice(0,10);
};
const finite = Number.isFinite;

export function compare(sample, mode) {
  if (!['percent', 'volume'].includes(mode)
      || !finite(Date.parse(sample.captured))
      || !/^\d{4}-\d\d-01$/.test(sample.start)
      || sample.endExclusive !== dateAt(sample.start, 24)
      || sample.endExclusive > sample.captured.slice(0, 10)
      || sample.dams.length !== 3 || !sample.rows.length || sample.rows.length > 72) {
    throw Error('Invalid monthly coverage');
  }
  const values = new Map();
  for (const {id, name, capacityML} of sample.dams) {
    if (values.has(id) || !/^\d{6}$/.test(id) || !name || !finite(capacityML) || capacityML <= 0) {
      throw Error('Invalid dam');
    }
    values.set(id, new Map());
  }
  const dates = Array.from({length:24}, (_, i) => dateAt(sample.start, i));
  for (const [id, month, volume, percent] of sample.rows) {
    const series = values.get(id);
    if (!series || series.has(month) || !dates.includes(month)
        || ![volume,percent].every(n => n === null || (finite(n) && n >= 0))) {
      throw Error('Unexpected month or measurement');
    }
    series.set(month, {volume,percent});
  }
  const months = dates.slice(12).map((date, i) => ({date, prior:dates[i]}));
  const sites = sample.dams.map(dam => {
    const rows = values.get(dam.id);
    const pairs = months.map(({date, prior}) => {
      const before = rows.get(prior)?.[mode] ?? null;
      const after = rows.get(date)?.[mode] ?? null;
      const change = finite(after) && finite(before) ? after - before : null;
      return {before, after, change};
    });
    if (!pairs.some(p => finite(p.change))) throw Error('No paired data');
    return {...dam, pairs};
  });
  const all = sites.flatMap(site => site.pairs);
  const max = Math.max(mode === 'percent' ? 100 : 1, ...all.flatMap(p => [p.before,p.after]).filter(finite));
  const latest = months.findLastIndex((_, i) => sites.every(site => finite(site.pairs[i].change)));
  return {sites, months, max, latest};
}

const messages = {
  missing:'missing credential', rejected:'credential rejected', invalid:'data validation failed',
  quota:'request limit reached', upstream:'provider unavailable', pending:'check pending'
};

export function status(checks, captured, now = Date.now()) {
  if (!Array.isArray(checks)) return 'Check unavailable';
  const keys = ['NSW_WATER_API_KEY', 'NSW_WATER_API_SECRET'];
  const pair = keys.map(key => checks.find(c => c?.key === key));
  const gone = pair.find(c => c?.status === 'missing');
  if (gone) return 'Missing credential · ' + gone.key;
  if (pair.some(c => !c || !Number.isFinite(Date.parse(c.checkedAt)))) return 'Check unavailable';
  const [a, b] = pair;
  if (a.checkedAt !== b.checkedAt || a.status !== b.status || a.lastSuccessAt !== b.lastSuccessAt) {
    return 'Checks disagree';
  }
  if (a.status !== 'ok') return messages[a.status] || 'Check unavailable';
  if (a.checkedAt !== captured || a.lastSuccessAt !== captured) return 'Check and capture disagree';
  const age = now - Date.parse(captured);
  if (age < -3600000) return 'Check time is in the future';
  return age > 40 * 3600000 ? 'Check overdue' : '';
}
