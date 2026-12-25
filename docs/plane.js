// The MH370 report card. It runs the crowd forecast's own data, model and live file, read from its site when the card is opened, so every number
// here is the one that site gives. If they cannot be read, or no longer work with this page, the copy in mh370/ is used: update.py tries it before
// it puts it there. Until the plane is found people can try a spot; once it is, data.json carries the place and only the copy counts, which then
// stops at the day before.
const PLANE = (() => {
  const { mark, cross } = MARKS, RAD = Math.PI / 180, NEAR = 25;       // miles that count as the spot, as on the forecast's own pin map
  let F, D, was = null, ARC, GRID, LAND, CLUES, SCAN_KEYS, START, TOP, STEP, ROWS, COLS, CELLS, ROW_LAT, COL_X, COVER, latest, pool, lonAt, forecast, bestBoxes, place;
  const miles = ([a, b], [c, d]) => 7917.5 * Math.asin(Math.sqrt(Math.sin((c - a) * RAD / 2) ** 2 + Math.cos(a * RAD) * Math.cos(c * RAD) * Math.sin((d - b) * RAD / 2) ** 2));
  const oneIn = p => p < 1e-4 ? 'under 1 in 10,000' : `1 in ${(1 / p < 100 ? Math.round(1 / p) : Number((1 / p).toPrecision(2))).toLocaleString('en')}`;
  const spot = ([la, lo]) => `${la.toFixed(1)}°S, ${lo.toFixed(1)}°E`;
  function letter(m, v) { const s = D.scale[m], x = s.whole ? Math.round(v) : Math.round(v * 10 + 1e-6) / 10, i = s.cuts.findIndex(c => c != null && (s.more ? x >= c : x <= c)); return i < 0 ? 'F' : D.letters[i]; }

  let loading, using = '';
  const ready = d => { D = d; return loading ||= setup().catch(e => { loading = null; throw e; }); };
  const texts = base => Promise.all(['data', 'live', 'model'].map(async f => { const r = await fetch(`${base}${f}.js`, { cache: 'no-cache', signal: AbortSignal.timeout(9000) }); if (!r.ok) throw new Error(`${f}.js: ${r.status}`); return r.text(); }));
  // Reads the forecast; true if it is another one than before.
  async function setup() {
    if (!D.mh370) try { const t = await texts('../mh370-crowd-forecast/'), key = t.join('\n'); if (key === using) return false; use(t); using = key; return true; } catch (e) { console.warn(`MH370: the saved copy is shown (${e.message})`); if (using) return false; }
    use(await texts('mh370/')); return true;
  }
  function use(t) {
    ({ ARC, GRID, LAND, CLUES, SCAN_KEYS, START, TOP, STEP, ROWS, COLS, CELLS, ROW_LAT, COL_X, COVER, latest, pool, lonAt, forecast, bestBoxes, place } = new Function(`${t.join('\n;\n')}\n;return { ARC, GRID, LAND, CLUES, SCAN_KEYS, START, TOP, STEP, ROWS, COLS, CELLS, ROW_LAT, COL_X, COVER, latest, pool, lonAt, forecast, bestBoxes, place };`)());
    work(); const [la, lo] = F.best;
    if (!(la > 8 && la < 45 && lo > 80 && lo < 115 && F.top > 0.001 && F.top < 1 && F.fresh > 0 && F.fresh < 1 && F.experts.length >= 5)) throw new Error('the forecast does not add up here');
  }
  // For a page that has been open for a while: true if the site has a new forecast.
  const again = async d => { D = d; await loading; return (loading = setup().catch(() => false)); };
  function work() {
    const f = forecast(pool(Object.fromEntries(CLUES.map(c => [c, START[c] / 100]))), { glide: START.glide / 100, sonar: START.sonar / 100 });
    const best = bestBoxes(f.fresh, 1)[0], again = bestBoxes(f.missed, 1)[0], lons = ROW_LAT.map(lonAt), tx = [], ty = [];
    for (let r = 0; r < ROWS; r++) { const a = Math.max(0, r - 1), b = Math.min(ROWS - 1, r + 1), x = (lons[b] - lons[a]) * Math.cos(ROW_LAT[r] * RAD), y = ROW_LAT[b] - ROW_LAT[a], n = Math.hypot(x, y); tx[r] = x / n; ty[r] = y / n; }
    // the grid cell a place falls in, as decimals: [row, column]
    const cell = (la, lo) => {
      let near = 1e9, R = 0;
      for (let r = 0; r < ROWS; r++) { const x = (lo - lons[r]) * Math.cos((la + ROW_LAT[r]) / 2 * RAD), y = la - ROW_LAT[r], q = x * x + y * y; if (q < near) { near = q; R = r; } }
      const x = (lo - lons[R]) * Math.cos((la + ROW_LAT[R]) / 2 * RAD) * 60, y = (la - ROW_LAT[R]) * 60;
      return [R + 0.5 + (x * tx[R] + y * ty[R]) / 4, COLS / 2 + (y * tx[R] - x * ty[R]) / 2];
    };
    // the odds within 25 miles, and how much of the seabed within 5 miles had been scanned, by season
    const around = (r, c) => {
      const reach = NEAR / 1.15078, by = SCAN_KEYS.map(() => 0); let odds = 0, missed = 0, all = 0, seen = 0;
      for (let i = Math.max(0, Math.floor(r - reach / 4)); i < Math.min(ROWS, r + reach / 4); i++) for (let j = Math.max(0, Math.floor(c - reach / 2)); j < Math.min(COLS, c + reach / 2); j++) {
        const q = Math.hypot((i + 0.5 - r) * 4, (j + 0.5 - c) * 2), k = i * COLS + j;
        if (q <= reach) { odds += f.odds[k]; missed += f.missed[k]; }
        if (q <= 5) { all++; seen += f.seen[k]; SCAN_KEYS.forEach((key, n) => { by[n] += COVER[key][k]; }); }
      }
      return { odds, missed, seen: all ? seen / all : 0, years: SCAN_KEYS.filter((_, n) => by[n] > 0.15 * all).map(k => k.replace('-', '–')) };
    };
    const experts = latest().map(g => ({ who: g.who, at: g.at || [g.lat, lonAt(g.lat)] }));
    F = { f, cell, around, experts, best: place(best.s, best.x), again: place(again.s, again.x), top: around(best.row + best.h / 2, best.col + best.w / 2).odds, fresh: f.unscanned };
  }

  // The four marks for a place. Whether it had been scanned goes by the seabed right there, unless the finders say so.
  function marks(at, scanned) {
    const a = F.around(...F.cell(...at)), far = miles(at, F.best), seen = scanned ?? a.seen > 0.5, called = seen ? 1 - F.fresh : F.fresh;
    const by = F.experts.map(e => ({ ...e, d: miles(e.at, at) })).sort((x, y) => x.d - y.d), beat = by.filter(e => e.d > far).length, share = 100 * a.odds / F.top;
    const m = [
      { q: 'How close was our best pin?', fix: far < 1 ? 'Right on it.' : `${Math.round(far).toLocaleString('en')} miles away.`, g: letter('pin_miles', far) },
      { q: 'What odds did we give the spot?', fix: `${oneIn(a.odds).replace(/^u/, 'U')} that it was within ${NEAR} miles of there.`, g: letter('pin_odds', share) },
      seen ? { q: 'Did a search already miss it?', fix: `Yes${a.years.length ? `, in ${a.years.join(' and ')}` : ''}. We gave ${Math.round(100 * called)}% to a search having missed it, and ${oneIn(a.missed)} to one missing it right there.`, g: letter('chance', 100 * called) }
        : { q: 'Did a search already miss it?', fix: `No, nobody had scanned there. We gave that ${Math.round(100 * called)}%.`, g: letter('chance', 100 * called) },
      { q: 'Did our pin beat the experts?', fix: `Closer than ${beat} of ${by.length}. The closest was ${by[0].who.replace(/ \(.*\)/, '')}, ${by[0].d < 1 ? 'right on it' : `${Math.round(by[0].d)} miles off`}.`, g: letter('experts', 100 * beat / by.length) }];
    const p = m.reduce((s, x) => s + D.points[x.g], 0) / m.length;
    return { m, g: D.letters.reduce((x, y) => Math.abs(D.points[y] - p) < Math.abs(D.points[x] - p) - 1e-9 ? y : x) };
  }
  const answers = () => [
    ['How close was our best pin?', `Our pin is at ${spot(F.best)}.`], ['What odds did we give the spot?', `${oneIn(F.top)} within ${NEAR} miles of our pin.`],
    ['Did a search already miss it?', `${Math.round(100 * F.fresh)}% that nobody has scanned there, ${100 - Math.round(100 * F.fresh)}% that a search missed it.`], ['Did our pin beat the experts?', `${F.experts.length} of them have a guess in.`]];

  // ---------- the map, in pencil ----------
  const yOf = la => -Math.log(Math.tan(Math.PI / 4 - la * RAD / 2)) / RAD, laOf = y => (Math.PI / 2 - 2 * Math.atan(Math.exp(-y * RAD))) / RAD;
  function view(box) { const W = box.clientWidth, H = box.clientHeight, k = H / (yOf(43.2) - yOf(6.2)), lon0 = 100.6 - W / k / 2; return { W, H, k, X: lo => (lo - lon0) * k, Y: la => (yOf(la) - yOf(6.2)) * k, la: y => laOf(y / k + yOf(6.2)), lo: x => x / k + lon0 }; }
  function sea(box) {
    const V = view(box); if (!V.W || !V.H) return;
    const cv = box.querySelector('canvas'), z = Math.min(2, devicePixelRatio || 1), cx = cv.getContext('2d'); cv.width = V.W * z; cv.height = V.H * z; cx.scale(z, z);
    const top = Math.max(...F.f.odds), w = Math.max(1.1, 0.075 * V.k), pencil = getComputedStyle(document.documentElement).getPropertyValue('--pencil');
    cx.fillStyle = pencil;
    // the odds as pencil shading: the darker, the likelier
    for (let r = 0; r < ROWS; r += 2) for (let c = 0; c < COLS; c += 2) {
      const i = r * COLS + c, o = Math.max(F.f.odds[i], F.f.odds[Math.min(CELLS - 1, i + COLS)]) / top; if (o < 0.03) continue;
      const [la, lo] = place(GRID.s0 + 4 * r + 4, COL_X[c]); cx.globalAlpha = 0.7 * o ** 0.62; cx.fillRect(V.X(lo) - w, V.Y(la) - w, 2 * w, 2 * w);
    }
    cx.globalAlpha = 1; draw(box, V);
  }
  function draw(box, V) {
    const { X, Y, W } = V, small = W < 400, P = ([la, lo]) => `${X(lo).toFixed(1)},${Y(la).toFixed(1)}`, line = (d, o) => `<path d="${d}" fill="none" stroke="var(--pencil)" stroke-linecap="round" stroke-linejoin="round" ${o}/>`;
    const land = LAND.map(r => 'M' + r.map(([lo, la]) => P([-la, lo])).join('L') + 'Z').join(''), words = (x, y, t, o = '') => `<text x="${x.toFixed(1)}" y="${y.toFixed(1)}" ${o}>${t}</text>`, end = 'text-anchor="end"';
    const arc = 'M' + ARC.map(([, lo], i) => P([TOP + STEP * i, lo])).join('L'), [bx, by] = [X(F.best[1]), Y(F.best[0])];
    let g = `<defs><pattern id="hatch" width="7" height="7" patternUnits="userSpaceOnUse" patternTransform="rotate(38)"><path d="M0 0V7" stroke="var(--pencil)" stroke-width="1" stroke-opacity=".5"/></pattern></defs>`;
    g += `<path d="${land}" fill="url(#hatch)" stroke="var(--pencil)" stroke-width="1.6" stroke-linejoin="round"/>` + line(arc, 'stroke-width="1.5" stroke-dasharray="6 6" stroke-opacity=".8"');
    g += F.experts.map(e => `<circle cx="${X(e.at[1]).toFixed(1)}" cy="${Y(e.at[0]).toFixed(1)}" r="${small ? 2.6 : 3.4}" fill="var(--paper)" stroke="var(--pencil)" stroke-width="1.6"/>`).join('');
    g += `<g transform="translate(${(bx - 9).toFixed(1)} ${(by - 10.5).toFixed(1)}) scale(.18)" stroke="var(--pencil)" fill="none" stroke-linecap="round">${cross('pin', 20)}</g>`;
    const dodge = was && Math.abs(Y(was[0]) - by) < 50 && X(was[1]) < bx && bx - X(was[1]) < 100;       // the label goes to the other side when the red cross would sit on it
    g += (dodge ? words(bx + 14, by + 16, 'Our pin') : words(bx - 20, by - 3, 'Our pin', end)) + words(W - 7, Y(27), 'Australia', end) + words(X(107), Y(9.4), 'Java', end) + words(X(lonAt(17.5)) - 14, Y(17.5), 'Its last signal came', `${end} style="font-size:15.5px"`) + words(X(lonAt(17.5)) - 14, Y(17.5) + 18, 'from this line', `${end} style="font-size:15.5px"`);
    if (was) { const x = X(was[1]), y = Y(was[0]); g += `<path class="found" d="M${bx.toFixed(1)},${by.toFixed(1)}L${x.toFixed(1)},${y.toFixed(1)}" stroke-width="2.5" stroke-dasharray="1 7"/><g class="found" transform="translate(${(x - 13).toFixed(1)} ${(y - 15).toFixed(1)}) scale(.26)">${cross('found', 24)}</g>`; }
    box.querySelector('svg').setAttribute('viewBox', `0 0 ${V.W} ${V.H}`); box.querySelector('svg').innerHTML = g;
  }

  const onLand = (la, lo) => LAND.some(r => { let on = false; for (let i = 0, j = r.length - 1; i < r.length; j = i++) { const [x, y] = r[i], [u, v] = r[j]; if (y > -la !== v > -la && lo < (u - x) * (-la - y) / (v - y) + x) on = !on; } return on; });
  const line = ([q, said, fix], g) => `<div class="line"><div><b>${q}</b>${said ? `<span class="hand">${said}</span>` : ''}${fix ? `<span class="fix">${fix}</span>` : ''}</div>${g ? mark(g, q) : CARD.blank}</div>`;

  async function show(sheet, d, keep) {
    await ready(d);
    const real = d.mh370;
    was = real ? [real.lat, real.lon] : keep ? was : null;
    sheet.innerHTML = `<header class="top"><h2><img src="logos/mh370.svg" alt="">${CARD.esc(d.names?.mh370 || 'MH370 crowd forecast')}</h2><div class="overall" id="p-all"></div>
      <p>Pools the experts’ guesses of where the plane went down into one map of odds. <a class="site" href="https://ka82205.github.io/mh370-crowd-forecast/">See the site</a></p></header>
      <div class="search"><div><div class="sea" id="sea" ${real ? '' : 'tabindex="0" role="application" aria-label="Map of the ocean west of Australia. Tap a spot, or use the arrow keys, to see the grades if the plane turned up there."'}><canvas></canvas><svg aria-hidden="true"></svg></div>
        <p class="small" style="margin-top:9px">Darker means likelier. The circles are the experts’ guesses.${real ? '' : ' <span id="p-tip" role="status"></span>'}</p>${real ? '' : '<button type="button" class="act" id="p-clear" hidden>Clear the map</button>'}</div>
      <div><h3 id="p-head"></h3><div class="lines" id="p-lines" style="margin-top:8px" aria-live="polite"></div></div></div>
      <p class="small" style="margin-top:18px">${real ? `Graded on the forecast as it stood on ${new Date(real.forecast + 'T12:00Z').toLocaleDateString('en-US', { month: 'long', day: 'numeric', year: 'numeric', timeZone: 'UTC' })}, before the plane was found.${real.source ? ` <a href="${CARD.esc(real.source)}">Where it was found</a>` : ''}` : 'When the plane is found, the grades go by the forecast from the day before. Nothing is changed after the fact.'} Scanned areas are from the <a href="https://github.com/lilani-dk/mh370-open-search-map">MH370 Open Search Map</a>, CC BY 4.0.</p>`;
    const $ = id => document.getElementById(id), box = $('sea');
    const fill = () => {
      const r = was && marks(was, real?.scanned);
      $('p-all').innerHTML = r ? mark(r.g, 'plane', { ring: true, write: true }) + (real ? 'Final grade' : 'If it were there') : '<span class="blank" style="display:block;width:92px;height:92px;margin:2px auto 8px"></span>Not found yet';
      if (!real) $('p-tip').textContent = 'Tap a spot to see the grades if the plane turned up there.';
      $('p-head').textContent = was ? real ? `Found at ${spot(was)}` : `If it turned up at ${spot(was)}` : 'Its answers so far';
      $('p-lines').innerHTML = (r ? r.m.map(x => line([x.q, '', x.fix], x.g)) : answers().map(x => line(x))).join('');
      if ($('p-clear')) $('p-clear').hidden = !was;
      sea(box);
    };
    fill();
    new ResizeObserver(() => box.isConnected && sea(box)).observe(box);
    if (real) return;
    const put = (la, lo) => { la = Math.min(42.6, Math.max(7.6, la)); lo = Math.min(120, Math.max(80, lo)); if (onLand(la, lo)) { $('p-tip').textContent = 'That’s dry land. Try the ocean.'; return; } was = [la, lo]; fill(); };
    box.addEventListener('click', e => { const b = box.getBoundingClientRect(), V = view(box); put(V.la(e.clientY - b.top), V.lo(e.clientX - b.left)); });
    box.addEventListener('keydown', e => { const m = { ArrowUp: [-1, 0], ArrowDown: [1, 0], ArrowLeft: [0, -1], ArrowRight: [0, 1] }[e.key], [la, lo] = was || [32, 97]; if (m) { e.preventDefault(); put(la + m[0] * 0.5, lo + m[1] * 0.5); } });
    $('p-clear').addEventListener('click', () => { was = null; fill(); });
  }
  return { show, ready, again, marks, get F() { return F; }, test(d, t) { D = d; use(t); return F; } };       // test: report/plane_check.js
})();
