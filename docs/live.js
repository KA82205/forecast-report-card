// What every forecast says right now, read straight from its own site. data.json is written by a timed job, which can come hours late; the sites
// share this page's address, so the page asks them itself when it opens and when it is come back to. The reading is the one in report/feeds.py
// (tests/live_check.js holds the two to the same answers): the numbers on the site's own page, worked out and rounded as it does it.
// A site that cannot be read, or whose file does not add up, stays as data.json has it.
const LIVE = (() => {
  const need = (ok, why) => { if (!ok) throw new Error(why); };
  const num = v => { need(Number.isFinite(v), `not a number: ${v}`); return v; }, whole = v => Math.round(num(v));
  const pct = p => { need(p >= -1e-9 && p <= 1 + 1e-9, `a chance of ${p}`); return 100 * p; };
  const sure = p => Math.min(99, Math.max(1, whole(pct(p))));          // never nought or a hundred: how The Margin's Senate and House pages show a chance
  const seats = (d, D, n) => ({ as_of: d.as_of, chance: { D, R: 100 - D }, seats: whole(n), seats_range: [d.summary.low80, d.summary.high80] });
  // the object that a data file such as nowcast.js gives to window.NAME
  function script(text, name) { const i = text.indexOf('window.' + name); need(i >= 0, `no window.${name}`); const s = text.slice(text.indexOf('=', i) + 1).trim(); return s.startsWith('null') ? null : JSON.parse(s.slice(0, s.lastIndexOf('}') + 1)); }

  // for each subject: the files of its site, and what they say, as in data.json's "now"
  const SITES = {
    'the-margin/president': [['the-margin/api/forecast.json'], t => {
      // the chance of winning outright, out of the simulations that are not a tie, and the average vote and electoral votes
      const d = JSON.parse(t), p = d.p_dem, r = d.p_rep, sum = p + r + (d.p_tie || 0); need(sum > 0.98 && sum < 1.02, 'the chances do not add up');
      const D = whole(100 * (p / (p + r))), n = d.national_from_states || { mean: d.national, lo: d.national_lo, hi: d.national_hi };
      return { as_of: d.as_of, chance: { D, R: 100 - D }, vote: num(n.mean), vote_range: [num(n.lo), num(n.hi)], ev: whole(d.ev_mean), ev_range: [Math.trunc(d.ev_lo), Math.trunc(d.ev_hi)] };
    }],
    'the-margin/senate': [['the-margin/api/senate.json'], t => { const d = JSON.parse(t); need(d.races.length >= 30 && d.races.length <= 40, `${d.races.length} Senate races`); return seats(d, sure(d.summary.p_dem_control), d.summary.dem_caucus_mean); }],
    'the-margin/house': [['the-margin/api/house.json'], t => { const d = JSON.parse(t); need(d.districts.length === 435, `${d.districts.length} House districts`); const p = d.summary.p_dem_majority; return seats(d, p >= 0.5 ? sure(p) : 100 - sure(1 - p), d.summary.dem_seats_mean); }],
    'the-margin/governor': [['the-margin/api/governor.json'], t => {          // by year, and race by race: [margin, chance, not locked, day]
      const d = JSON.parse(t), out = {}; need(d.races.length, 'no governor races');
      for (const y of new Set(d.races.map(r => r.year))) {
        const races = d.races.filter(r => r.year === y), places = Object.fromEntries(races.map(r => [r.state + (r.special ? '*' : ''), [num(r.margin), pct(r.p_dem), 0, r.election]]));
        out[y] = { as_of: d.as_of, seats: whole(Object.values(places).reduce((s, p) => s + p[1], 0) / 100), places };
      }
      return out;
    }],
    'tipping-point/president': [['tipping-point/forecast.js', 'tipping-point/nowcast.js'], (f, n) => {
      const said = (d, final) => {
        const s = d.summary, D = whole(pct(s.pDemWin)), tie = whole(pct(s.pTie || 0)), a = { as_of: final ? d.updated || d.published : d.as_of, chance: { D, R: 100 - D - tie, tie }, vote: num(s.demPopular), ev: Math.trunc(num(s.demEvPoint)), final };
        need(a.vote > 0 && a.vote < 100, `a vote of ${a.vote}`); const M = d.models || {};
        if (M.enns && M.desart) a.parts = { approval: num(M.enns.demPopular), long: num(M.desart.demPopular) };
        return a;
      };
      const F = script(f, 'FORECAST'), today = said(script(n, 'NOWCAST'), false); return F ? { ...said(F, true), before: today } : today;          // which of the two its site shows goes by the clock: merge()
    }],
    'misery-and-momentum/president': [['misery-and-momentum/data/forecast_2028.json'], t => { const d = JSON.parse(t), made = d.official?.made, call = (made || d).call; need(call === 'D' || call === 'R', 'no call'); return { as_of: d.day, call, final: !!made, due: d.official.at }; }],
    'two-pillars/president': [['two-pillars/data.json'], t => { const d = JSON.parse(t), c = d.chance; need(c.D + c.R === 100, 'the chances do not add up'); return { as_of: d.date, chance: { D: c.D, R: c.R }, vote: num(d.vote.D), ev: whole(d.votes.D) }; }],
    'second-chance/president': [['second-chance/data.json'], t => { const d = JSON.parse(t), c = d.chance; need(c.D + c.R === 100, 'the chances do not add up'); return { as_of: d.date, chance: { D: c.D, R: c.R }, vote: num(d.vote.D) }; }]
  };

  // {'the-margin/president': answer, ...} for every site that could be read. get(address) gives a file's text.
  async function all(get) {
    const keys = Object.keys(SITES), got = await Promise.allSettled(keys.map(async k => { const [files, read] = SITES[k]; const a = read(...await Promise.all(files.map(f => get('../' + f)))); need(/^20\d\d-\d\d-\d\d/.test(a.as_of || Object.values(a)[0].as_of), 'no date'); return a; }));
    got.forEach((g, i) => { if (g.status === 'rejected') console.warn(`${keys[i]}: the saved answer is shown (${g.reason?.message || g.reason})`); });
    return Object.fromEntries(keys.flatMap((k, i) => got[i].status === 'fulfilled' ? [[k, got[i].value]] : []));
  }

  // Midnight in Washington as a day begins: when its answers lock.
  const midnight = day => { const t = Date.parse(day + 'T05:00Z'); return +new Date(t).toLocaleString('en-US', { timeZone: 'America/New_York', hour: 'numeric', hourCycle: 'h23' }) === 0 ? t : t - 36e5; };

  // Puts the answers into data.json's place for them. One that is locked, or whose election day has begun, is never touched.
  function merge(D, answers, now = Date.now()) {
    const open = now < midnight(D.election);
    for (const [key, got] of Object.entries(answers)) {
      const [who, office] = key.split('/'), S = D.students[who].subjects[office], { before, ...last } = got, a = before && now < midnight(S.now.due) + 9 * 36e5 ? before : last;          // Tipping Point shows its final forecast from nine in the morning on the day it is due
      if (office !== 'governor') { if (open && !S.now.locked) S.now = { ...(S.now.due && !a.due ? { due: S.now.due } : {}), ...a, locked: false }; continue; }
      for (const [y, b] of Object.entries(a)) {
        const was = S.now[y]; if (!was || was.locked) continue;
        const places = { ...was.places }; let some = false;
        for (const [k, [said, p, , date]] of Object.entries(b.places)) { const old = places[k]?.[3], on = old && old < date ? old : date; if (!places[k]?.[2] && now < midnight(on)) { places[k] = [said, p, 0, on]; some = true; } }          // a race that moved on to a second round locked before its first
        if (some) S.now[y] = { ...was, as_of: b.as_of, seats: b.seats, places };
      }
    }
    return D;
  }
  return { all, merge, midnight, SITES };
})();
if (typeof module !== 'undefined') module.exports = LIVE;
