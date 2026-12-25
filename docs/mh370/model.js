// The forecast itself. Works in nautical miles along and across the 7th arc; latitudes are degrees south.
// Needs data.js (GUESSES, REPLACED, ARC, SCANS, GRID). Uses live.js (LIVE) when it is there: the search ship and this season's scans.

const CLUES = ['path', 'drift', 'radio', 'other'];
const NOW = typeof LIVE === 'undefined' ? null : LIVE;
const SCAN_KEYS = ['2014-17', '2018', '2025-26'];
if (NOW?.season) { SCANS[NOW.season.key] = NOW.season.cells; SCAN_KEYS.push(NOW.season.key); }
const CONTRACT_KM2 = 7429;                     // seabed left under the contract when this season began
const SEASON_KM2 = Math.max(0, CONTRACT_KM2 - (NOW?.season?.km2 ?? 0));      // and what is left of it now
const CELL_KM2 = 4 * 2 * 1.852 ** 2;
const START = { path: 90, drift: 85, radio: 10, other: 3, glide: 25, sonar: 85 };      // the starting settings, in per cent

// ---------- 1. pool the guesses ----------
const TOP = 8, STEP = 0.2, N = 166, HALF = 70;          // crash latitude 8.0 S, the coast of Java, to 41.0 S; shared error up to 14 degrees either way
const LATS = Array.from({ length: N }, (_, i) => TOP + STEP * i);
const TEAM_ERR = [0.5, 1, 1.5, 2, 2.5, 3, 3.5, 4.5];          // how far a team misses on its own, degrees
const CLUE_ERR = [0.5, 1, 1.5, 2, 2.5, 3, 3.5, 4, 5, 6];      // how far everyone using one clue misses together
const TEAM_PRIOR = 2.5, CLUE_PRIOR = 3.5;
const bell = (x, s) => Math.exp(-0.5 * (x / s) ** 2);
const SLOPE = LATS.map((_, i) => {             // miles of arc per degree of latitude
  const a = Math.max(0, i - 1), b = Math.min(N - 1, i + 1);
  return Math.abs(ARC[b][0] - ARC[a][0]) / (b - a);
});
// How far south the fuel could take it. The plane was still flying northwest at 2:28 am. Turning straight for the arc then, at the best
// height, Boeing's fuel figures have it running dry around 39 S. So the odds fade from 38 S to nothing at 40 S.
const FUEL = [38, 40];
const REACH = SLOPE.map((v, i) => v * Math.min(1, Math.max(0, (FUEL[1] - LATS[i]) / (FUEL[1] - FUEL[0]))));
const SMEAR = CLUE_ERR.map(s => {
  const w = Array.from({ length: 2 * HALF + 1 }, (_, i) => bell((i - HALF) * STEP, s));
  const t = w.reduce((a, b) => a + b);
  return w.map(v => v / t);
});

// Newest guess from each team, as of a date (in years).
function latest(date = 9999) {
  const by = {};
  for (const g of GUESSES) if (g.d <= date) by[g.team] = g;
  return Object.values(by).filter(g => !by[REPLACED[g.team]]);
}
// A team that keeps moving its answer gets less say.
function revision(team, date = 9999) {
  const v = GUESSES.filter(g => g.team === team && g.d <= date).map(g => g.lat);
  let s = 0;
  for (let i = 1; i < v.length; i++) s += (v[i] - v[i - 1]) ** 2;
  return v.length < 2 ? 0 : Math.sqrt(s / (v.length - 1) / 2);
}
// Odds by latitude. Each guess is right-ish with chance "trust", and pure noise otherwise.
// The result also carries how far teams miss on their own (.team) and together (.clue), in degrees, as learned from the guesses.
function pool(trust, date, skip) {
  const use = latest(date).filter(g => g.team !== skip);
  const M = N + 2 * HALF, like = [];
  for (const clue of CLUES) {
    const q = use.filter(g => g.kind === clue), t = trust[clue];
    if (!q.length || !t) continue;
    like.push(TEAM_ERR.map(te => {
      const a = new Float64Array(M).fill(1);
      for (const g of q) {
        const v = g.claim ** 2 + revision(g.team, date) ** 2 + te ** 2;
        const top = t / Math.sqrt(2 * Math.PI * v), noise = (1 - t) / (STEP * (N - 1));
        for (let i = 0; i < M; i++) a[i] *= top * Math.exp(-((g.lat - (TOP + STEP * (i - HALF))) ** 2) / (2 * v)) + noise;
      }
      return a;
    }));
  }
  const post = new Float64Array(N), tot = new Float64Array(N);
  let all = 0, team = 0, shared = 0;
  TEAM_ERR.forEach((te, k) => CLUE_ERR.forEach((ce, j) => {
    tot.fill(bell(te, TEAM_PRIOR) * bell(ce, CLUE_PRIOR));
    const w = SMEAR[j];
    for (const l of like) {
      const a = l[k];
      for (let i = 0; i < N; i++) {
        let s = 0;
        for (let b = 0; b < w.length; b++) s += a[i + b] * w[b];
        tot[i] *= s;
      }
    }
    let mass = 0;
    for (let i = 0; i < N; i++) { post[i] += tot[i]; mass += tot[i] * REACH[i]; }
    all += mass; team += mass * te; shared += mass * ce;
  }));
  let sum = 0;
  for (let i = 0; i < N; i++) sum += post[i] *= REACH[i];
  for (let i = 0; i < N; i++) post[i] /= sum;
  return Object.assign(post, { team: team / all, clue: shared / all });
}
// The latitude below which a share p of the odds lies (0 = northern end).
function quantile(post, p) {
  let c = 0;
  for (let i = 0; i < N; i++) {
    if (c + post[i] >= p) return LATS[i] - STEP / 2 + STEP * (p - c) / post[i];
    c += post[i];
  }
  return LATS[N - 1];
}

// The 8-in-10 range the pool had set for the next guess, just before guess g came out: [north, south].
// It is where the plane could be, blurred by how far teams miss.
function rangeBefore(g, trust) {
  const post = pool(trust, g.d - 0.001), sd = Math.hypot(post.team, post.clue, g.claim), y = [];
  let all = 0;
  for (let v = 0; v <= 500; v++) {
    let s = 0;
    for (let i = 0; i < N; i++) s += post[i] * bell(v / 10 - LATS[i], sd);
    y.push(s); all += s;
  }
  const at = p => { let c = 0; return y.findIndex(s => (c += s / all) >= p) / 10; };
  return [at(0.1), at(0.9)];
}

// ---------- 2. lay the odds over the seabed and cross off the scans ----------
const ROWS = GRID.rows, COLS = GRID.cols, CELLS = ROWS * COLS;
const latAt = s => {                           // latitude south at s miles along the arc (s grows northward)
  let lo = 0, hi = ARC.length - 1;             // ARC runs north to south, so its first column falls
  if (s >= ARC[0][0]) return TOP;
  if (s <= ARC[hi][0]) return TOP + STEP * hi;
  while (hi - lo > 1) { const m = (lo + hi) >> 1; ARC[m][0] > s ? lo = m : hi = m; }
  return TOP + STEP * (lo + (ARC[lo][0] - s) / (ARC[lo][0] - ARC[hi][0]));
};
const lonAt = la => {                          // longitude of the arc at a latitude south
  const f = Math.min(Math.max((la - TOP) / STEP, 0), ARC.length - 1), i = Math.min(Math.floor(f), ARC.length - 2);
  return ARC[i][1] + (ARC[i + 1][1] - ARC[i][1]) * (f - i);
};
const milesAt = la => {
  const f = Math.min(Math.max((la - TOP) / STEP, 0), ARC.length - 1), i = Math.min(Math.floor(f), ARC.length - 2);
  return ARC[i][0] + (ARC[i + 1][0] - ARC[i][0]) * (f - i);
};
const ROW_LAT = Float64Array.from({ length: ROWS }, (_, r) => latAt(GRID.s0 + 4 * r + 2));
const COL_X = Float64Array.from({ length: COLS }, (_, c) => 2 * c - (COLS - 1));     // miles from the arc, + is southeast
const COVER = Object.fromEntries(SCAN_KEYS.map(k => {
  const a = new Float32Array(CELLS);
  let i = 0;
  for (const [, v, n] of SCANS[k].matchAll(/([A-J])([0-9a-z]+)/g)) {
    const e = i + parseInt(n, 36), f = (v.charCodeAt(0) - 65) / 9;
    while (i < e) a[i++] = f;
  }
  return [k, a];
}));
// How far from the arc it could end up: a dive lands close by, a glide can go far and mostly onward to the southeast.
function spread(glide) {
  const a = COL_X.map(x => bell(x, 12)), b = COL_X.map(x => bell(x, 45) * (x > 0 ? 0.8 : 0.2));
  const sa = a.reduce((p, q) => p + q), sb = b.reduce((p, q) => p + q);
  return a.map((v, i) => (1 - glide) * v / sa + glide * b[i] / sb);
}
// sonar = chance that a scan from 2018 on spots a wreck it passes over; the first search misses a third as often.
// scans = how many searches to cross off; 3 or more means all of them.
function forecast(post, { glide, sonar, scans = 3 }) {
  const hit = SCAN_KEYS.map((_, n) => n ? sonar : 1 - (1 - sonar) / 3), used = scans < 3 ? SCAN_KEYS.slice(0, scans) : SCAN_KEYS, kern = spread(glide);
  const along = ROW_LAT.map(la => {
    const f = Math.min(Math.max((la - TOP) / STEP, 0), N - 1), i = Math.min(Math.floor(f), N - 2);
    const p = post[i] / SLOPE[i], q = post[i + 1] / SLOPE[i + 1];
    return p + (q - p) * (f - i);
  });
  const norm = along.reduce((a, b) => a + b);
  const odds = new Float64Array(CELLS), fresh = new Float64Array(CELLS), missed = new Float64Array(CELLS), seen = new Float32Array(CELLS);
  let left = 0;
  for (let r = 0, i = 0; r < ROWS; r++) for (let c = 0; c < COLS; c++, i++) {
    let v = along[r] / norm * kern[c], s = 0;
    used.forEach((k, n) => { const f = COVER[k][i]; v *= 1 - hit[n] * f; if (f > s) s = f; });
    odds[i] = v; seen[i] = s; left += v;
  }
  const byRow = new Float64Array(ROWS), zone = [];
  let unscanned = 0;
  for (let r = 0, i = 0; r < ROWS; r++) for (let c = 0; c < COLS; c++, i++) {
    odds[i] /= left; fresh[i] = odds[i] * (1 - seen[i]); missed[i] = odds[i] - fresh[i]; byRow[r] += odds[i]; unscanned += fresh[i];
    const room = 1 - seen[i];
    if (room > 0.02 && ROW_LAT[r] >= 33 && ROW_LAT[r] <= 36 && Math.abs(COL_X[c]) <= 45) zone.push([odds[i], room]);
  }
  const at = p => {                            // latitude with a share p of the odds south of it
    let c = 0;
    for (let r = 0; r < ROWS; r++) {
      const n = c + byRow[r];
      if (n >= p) return r && byRow[r] ? ROW_LAT[r - 1] + (ROW_LAT[r] - ROW_LAT[r - 1]) * (p - c) / byRow[r] : ROW_LAT[r];
      c = n;
    }
    return ROW_LAT[ROWS - 1];
  };
  // The rest of this season: take the best unscanned seabed in the zone until the contract's area runs out.
  zone.sort((a, b) => b[0] - a[0]);
  let area = 0, season = 0;
  for (const [o, room] of zone) { area += room * CELL_KM2; if (area > SEASON_KM2) break; season += o * room; }
  return { odds, fresh, missed, seen, survive: left, middle: at(0.5), north: at(0.9), south: at(0.1), unscanned, season: season * sonar };
}
// The boxes that hold the most of a field (the never-scanned odds, or those a scan could have missed): 24 by 16 nautical miles (44 by 30 km), no overlaps.
function bestBoxes(field, n = 5, h = 6, w = 8) {
  const W = COLS + 1, sum = new Float64Array((ROWS + 1) * W), all = new Float64Array(CELLS), out = [];
  for (let r = 0; r < ROWS; r++) for (let c = 0, line = 0; c < COLS; c++) {
    line += field[r * COLS + c];
    sum[(r + 1) * W + c + 1] = sum[r * W + c + 1] + line;
  }
  for (let r = 0; r + h <= ROWS; r++) for (let c = 0; c + w <= COLS; c++)
    all[r * COLS + c] = sum[(r + h) * W + c + w] - sum[r * W + c + w] - sum[(r + h) * W + c] + sum[r * W + c];
  for (let k = 0; k < n; k++) {
    let top = -1, i = 0;
    for (let j = 0; j < CELLS; j++) if (all[j] > top) { top = all[j]; i = j; }
    const R = Math.floor(i / COLS), C = i % COLS;
    out.push({ row: R, col: C, h, w, share: top, x: 2 * (C + w / 2) - COLS, s: GRID.s0 + 4 * (R + h / 2) });
    for (let r = Math.max(0, R - h + 1); r < Math.min(ROWS, R + h); r++) all.fill(-1, r * COLS + Math.max(0, C - w + 1), r * COLS + Math.min(COLS, C + w));
  }
  return out;
}

// ---------- 3. positions ----------
// Point x nautical miles off the arc (+ = southeast) at s miles along it: [south, east].
function place(s, x) {
  const la = latAt(s), lo = lonAt(la), up = latAt(s + 6), dn = latAt(s - 6), rad = Math.PI / 180;
  const brg = Math.atan2((lonAt(up) - lonAt(dn)) * Math.cos(la * rad), dn - up) + Math.PI / 2;
  const d = x / 3440.065, p = -la * rad;
  const p2 = Math.asin(Math.sin(p) * Math.cos(d) + Math.cos(p) * Math.sin(d) * Math.cos(brg));
  const l2 = lo * rad + Math.atan2(Math.sin(brg) * Math.sin(d) * Math.cos(p), Math.cos(d) - Math.sin(p) * Math.sin(p2));
  return [-p2 / rad, l2 / rad];
}
