// Use exact reported daily means before rounding. The value is a flow rate,
// not water depth. Omit weeks with flags, duplicate dates or missing days.
export function matchingStarts(series) {
  const byDate = new Map();
  for (const s of series) {
    if (s.kind !== 'daily') continue;
    for (const o of s.observations) {
      const day = Date.parse(o.at + 'T00:00:00Z');
      if (!Number.isFinite(day) || new Date(day).toISOString().slice(0,10) !== o.at) continue;
      const ok = Number.isFinite(o.discharge) && o.discharge > 0 && !o.dischargeSymbol;
      byDate.set(day, ok && !byDate.has(day) ? {...o, series:s} : null);
    }
  }
  const groups = new Map(), pairs = [];
  for (const day of [...byDate.keys()].sort((a,b) => a-b)) {
    const span = Array.from({length:4}, (_,i) => byDate.get(day+i*86400000));
    if (!span.every(Boolean)) continue;
    const value = span[0].discharge;
    const matches = groups.get(value) || [];
    for (const left of matches) {
      if (left[3].at >= span[0].at) continue;
      const a = left[3].discharge, b = span[3].discharge;
      if (a !== b) pairs.push({runs:[left,span], factor:Math.max(a,b)/Math.min(a,b),
        key:left[0].at+'.'+span[0].at});
    }
    matches.push(span);
    groups.set(value,matches);
  }
  return pairs.sort((a,b) => b.factor-a.factor || a.key.localeCompare(b.key));
}
