// The letters. Each is a few strokes of a marker, drawn a little differently every time but always the same way for the same seed.
// A stroke is a start and then groups of three points (two handles and an end), in a box 100 wide and 120 tall.
const MARKS = (() => {
  const STROKES = {
    A: [[[20, 110], [29, 82], [42, 44], [53, 10]], [[52, 12], [62, 42], [73, 78], [86, 109]], [[28, 76], [46, 70], [64, 69], [84, 72]]],
    B: [[[27, 12], [25, 44], [24, 78], [25, 109]], [[17, 15], [58, 2], [84, 22], [68, 42], [58, 53], [42, 56], [29, 57]], [[29, 57], [66, 50], [92, 72], [78, 92], [66, 108], [40, 112], [16, 107]]],
    C: [[[84, 30], [76, 8], [46, 4], [30, 30], [14, 58], [18, 98], [46, 109], [64, 115], [80, 104], [88, 90]]],
    D: [[[28, 12], [26, 44], [25, 80], [26, 109]], [[14, 16], [58, 4], [92, 28], [88, 62], [84, 96], [52, 114], [14, 107]]],
    F: [[[29, 12], [27, 46], [25, 82], [24, 112]], [[24, 14], [44, 11], [64, 8], [87, 9]], [[27, 58], [42, 55], [56, 53], [72, 54]]],
    '+': [[[4, 34], [18, 33], [32, 31], [46, 30]], [[26, 12], [25, 26], [24, 40], [25, 54]]],
    '-': [[[4, 34], [18, 31], [32, 31], [46, 32]]],
    X: [[[14, 14], [36, 42], [62, 78], [88, 106]], [[86, 12], [64, 42], [38, 78], [12, 108]]]
  };
  const SHIFT = { A: 90, B: 92, C: 92, D: 98, F: 84 };
  const RING = 'M150 14C112-28 14-24-14 44C-40 112 44 160 116 140C184 120 188 26 132-6C98-24 48-20 14 2';
  const hash = s => [...String(s)].reduce((h, c) => Math.imul(h ^ c.charCodeAt(0), 16777619) >>> 0, 2166136261);
  const dice = seed => { let s = hash(seed); return () => { s = s + 0x6D2B79F5 | 0; let t = Math.imul(s ^ s >>> 15, 1 | s); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; };
  const draw = (ch, r, dx = 0, k = 1, dy = 0, wild = 5) => STROKES[ch].map(p => {
    const q = p.map(([x, y]) => (dx + k * (x + (r() - 0.5) * wild)).toFixed(1) + ' ' + (dy + k * (y + (r() - 0.5) * wild)).toFixed(1));
    let d = 'M' + q[0];
    for (let i = 1; i < q.length; i += 3) d += 'C' + q.slice(i, i + 3).join(',');
    return d;
  });
  const inWords = g => g[0] + (g[1] === '+' ? ' plus' : g[1] === '-' ? ' minus' : '');
  // The grade g as an SVG. ring: circle it, as a teacher does the final grade. write: draw it stroke by stroke. pencil: it can still change.
  function mark(g, seed = '', { ring = false, write = false, pencil = false, width = pencil ? 7 : 12, label = inWords(g) } = {}) {
    const r = dice(g + seed), W = g[1] ? SHIFT[g[0]] + 48 : 104, paths = draw(g[0], r);
    if (g[1]) paths.push(...draw(g[1], r, SHIFT[g[0]], 0.86, 14));
    const turn = ((r() - 0.5) * 8).toFixed(1), at = ring ? (W - 150) / 2 : 0;
    let n = 0;
    const one = (d, w) => `<path d="${d}" stroke-width="${w.toFixed(1)}"${write ? ` pathLength="1" class="write" style="animation-delay:${(0.16 * n++).toFixed(2)}s"` : ''}/>`;
    const body = `<g transform="rotate(${turn} ${W / 2} 60)">${paths.map(p => one(p, width * (0.93 + r() * 0.14))).join('')}</g>`;
    const loop = ring ? `<g transform="translate(${(at - 2).toFixed(0)} 0)">${one(RING, pencil ? 4 : 7)}</g>` : '';
    const box = ring ? `${at - 44} -36 ${222} 196` : `0 -4 ${W} 126`;
    return `<svg class="mark${pencil ? ' lead' : ''}" viewBox="${box}" role="img" aria-label="${label}">${body}${loop}</svg>`;
  }
  // A cross for a map, and a loop drawn around something.
  const cross = (seed, width = 15) => { const r = dice(seed); return draw('X', r, 0, 1, 0, 8).map(d => `<path d="${d}" stroke-width="${width}"/>`).join(''); };
  // The edge of a sheet that has been balled up: never quite straight. In per cent along the edge and pixels in from it.
  function edge(seed) {
    const r = dice('edge' + seed), out = [], inset = () => (r() < 0.14 ? 2.5 + 4 * r() : 2.6 * r()).toFixed(1) + 'px', side = (n, f) => { for (let i = 0; i < n; i++) out.push(f(((i + 0.15 + 0.7 * r()) / n * 100).toFixed(2) + '%')); };
    const corner = (x, y) => { const a = (3 * r()).toFixed(1) + 'px', b = (3 * r()).toFixed(1) + 'px'; out.push(`${x ? `calc(100% - ${a})` : a} ${y ? `calc(100% - ${b})` : b}`); };
    corner(0, 0); side(15, x => `${x} ${inset()}`); corner(1, 0); side(24, y => `calc(100% - ${inset()}) ${y}`);
    corner(1, 1); side(15, x => `calc(100% - ${x}) calc(100% - ${inset()})`); corner(0, 1); side(24, y => `${inset()} calc(100% - ${y})`);
    return `polygon(${out.join(',')})`;
  }
  return { mark, cross, edge, dice, inWords };
})();
