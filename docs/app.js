// The report cards. data.json holds every number and letter (update.py writes it), and live.js puts what the sites say this minute over it; this
// file only puts them on paper. MH370 has its own file, plane.js, because its grades are worked out in the browser.
const CARD = (() => {
  const $ = id => document.getElementById(id), { mark, edge } = MARKS;
  const PARTY = { D: 'Democrats', R: 'Republicans' }, ADJ = { D: 'Democratic', R: 'Republican' };
  const OFFICE = { president: 'President', senate: 'Senate', house: 'House', governor: 'Governors' };
  const STUDENTS = {
    'the-margin': { name: 'The Margin', takes: 'Forecasts the White House, the Senate, the House and governors from polls, past elections and state models.' },
    'tipping-point': { name: 'Tipping Point', takes: 'Averages two published models of the White House race, state by state.', later: d => `Its final forecast comes out on ${d}.`, made: 'This is its final forecast.' },
    'misery-and-momentum': { name: 'Misery and Momentum', takes: 'Names the next president from the primaries and the economy. It gives no odds, so it earns an A+ or an F.', later: d => `It makes its official call on ${d}.`, made: 'This is its official call.' },
    'two-pillars': { name: 'Two Pillars', takes: 'Forecasts the White House from two questions: is the party in power united, and is unemployment steady?' },
    'second-chance': { name: 'Second Chance', takes: 'Asks whether the president’s party tried to replace him, then looks at the economy if he’s running or the midterm if he isn’t. How big those numbers are gives the vote and the chance.' }
  };
  const STATE = Object.fromEntries('AL Alabama,AK Alaska,AZ Arizona,AR Arkansas,CA California,CO Colorado,CT Connecticut,DE Delaware,DC Washington DC,FL Florida,GA Georgia,HI Hawaii,ID Idaho,IL Illinois,IN Indiana,IA Iowa,KS Kansas,KY Kentucky,LA Louisiana,ME Maine,MD Maryland,MA Massachusetts,MI Michigan,MN Minnesota,MS Mississippi,MO Missouri,MT Montana,NE Nebraska,NV Nevada,NH New Hampshire,NJ New Jersey,NM New Mexico,NY New York,NC North Carolina,ND North Dakota,OH Ohio,OK Oklahoma,OR Oregon,PA Pennsylvania,RI Rhode Island,SC South Carolina,SD South Dakota,TN Tennessee,TX Texas,UT Utah,VT Vermont,VA Virginia,WA Washington,WV West Virginia,WI Wisconsin,WY Wyoming'.split(',').map(s => [s.slice(0, 2), s.slice(3)]));
  const TILES = ['AK||||||||||ME', '|||||||||VT|NH', 'WA|ID|MT|ND|MN|IL|WI|MI|NY|RI|MA', 'OR|NV|WY|SD|IA|IN|OH|PA|NJ|CT|', 'CA|UT|CO|NE|MO|KY|WV|VA|MD|DE|', '|AZ|NM|KS|AR|TN|NC|SC|DC||', '|||OK|LA|MS|AL|GA|||', 'HI|||TX|||||FL||'].map(r => r.split('|'));
  let D, now = {}, paperNow = '';
  const called = who => esc(D.names?.[who] || STUDENTS[who].name);          // what the site calls itself

  // ---------- words ----------
  const esc = s => String(s).replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
  const day = (iso, o = { month: 'long', day: 'numeric', year: 'numeric' }) => new Date(iso.length < 11 ? iso + 'T12:00Z' : iso).toLocaleDateString('en-US', { timeZone: iso.length < 11 ? 'UTC' : 'America/New_York', ...o });
  const until = iso => Math.max(0, Math.ceil((LIVE.midnight(iso) - Date.now()) / 864e5));
  const list = a => a.length < 2 ? a.join('') : a.slice(0, -1).join(', ') + ' and ' + a.at(-1);
  const place = k => { const n = STATE[k.slice(0, 2)], x = k.slice(2); return !x ? n : x === '*' ? `${n} (special)` : x[0] === '-' ? `${n} ${x === '-AL' ? 'at large' : x.slice(1)}` : `${n}’s ${['', '1st', '2nd', '3rd'][x]} district`; };
  const pct = p => p >= 99.5 ? 'over 99' : p <= 0.5 ? 'under 1' : Math.round(p), an = g => (/^[AF]/.test(g) ? 'an ' : 'a ') + g;
  const blank = '<span class="blank" role="img" aria-label="Not graded yet"></span>';

  // A line of a test: the question, the answer in pencil and the correction in marker. l is null-graded before the test.
  const WHO = { president: 'Who wins the White House?', senate: 'Who controls the Senate?', house: 'Who controls the House?' };
  const toward = m => Math.abs(m.lean ?? 0) >= 1 ? `, mostly too high for ${PARTY[m.lean > 0 ? 'D' : 'R']}` : '';
  function counted(l, half, all, off, got, range) {            // a number of votes or seats, told from the side the forecast had ahead
    const s = l.said >= half ? 'D' : 'R', of = v => s === 'D' ? v : all - v, said = `${PARTY[s]} ${of(l.said)}`;
    const out = range && !range.in ? ` That’s outside its range of ${[of(range.lo), of(range.hi)].sort((a, b) => a - b).join(' to ')}.` : '';
    return [said, l.was == null ? '' : (l.off ? `They ${got} ${of(l.was)}. Off by ${off(l.off)}.` : 'Exactly right.') + out];
  }
  function line(l, m, office) {
    const n = m.lines?.find(x => x.of)?.of, wrong = (m.wrong || []).filter(k => office !== 'president' || k.length === 2 && k !== 'DC');
    switch (l.m) {
      case 'chance': return [WHO[l.about], l.side ? `${PARTY[l.side]}, ${pct(l.p)}% chance` : 'A dead heat', l.won && `${l.right ? 'Right. ' : ''}${PARTY[l.won]} won${l.about === 'president' ? '' : ' it'}.${l.right ? '' : ` It gave them ${pct(l.got)}%.`}`];
      case 'call': return [WHO.president, PARTY[l.side], l.won && (l.right ? 'Right.' : `${PARTY[l.won]} won.`)];
      case 'vote': { const even = l.said.toFixed(1) === '50.0', s = even || l.said > 50 ? 'D' : 'R', of = v => (s === 'D' ? v : 100 - v).toFixed(1), r = m.ranges?.vote; return ['National vote', even ? 'Even, 50.0% each' : `${PARTY[s]} ${of(l.said)}%`, l.was != null && (l.off ? `${even ? PARTY.D : 'They'} got ${of(l.was)}%. Off by ${l.off.toFixed(1)}.` : 'Exactly right.') + (r && !r.in ? ' That’s outside its range.' : '')]; }
      case 'ev': return ['Electoral votes', ...counted(l, 269, 538, v => v, 'got', m.ranges?.ev)];
      case 'seats': return office === 'governor' ? ['Races won', ...counted(l, n / 2, n, v => v, 'won', m.ranges?.seats)] : ['Senate seats', ...counted(l, 50, 100, v => v, 'got', m.ranges?.seats)];
      case 'house_seats': return ['House seats', ...counted(l, 218, 435, v => v, 'got', m.ranges?.seats)];
      case 'states': return ['States called right', '', `${l.right} of 50.${wrong.length ? ` Missed ${list(wrong.map(place))}.` : ''}`];
      case 'races': return ['Races called right', '', `${l.right} of ${l.of}.${wrong.length ? ` Missed ${list(wrong.map(place))}.` : ''}`];
      case 'districts': return ['Districts called right', '', `${l.right} of the ${l.of} both parties ran in.`];
      case 'state_miss': return ['Average miss in a state', '', `${l.off.toFixed(1)} points${toward(m)}.`];
      default: return ['Average miss in a race', '', `${l.off.toFixed(1)} points${toward(m)}.`];
    }
  }
  // The same lines before the test: what it says now and an empty box.
  function questions(office, a) {
    const q = [];
    if (a.call) q.push({ m: 'call', side: a.call });
    if (a.chance) q.push({ m: 'chance', about: office, side: a.chance.D > a.chance.R ? 'D' : a.chance.R > a.chance.D ? 'R' : null, p: Math.max(a.chance.D, a.chance.R) });
    if (a.vote != null) q.push({ m: 'vote', said: a.vote });
    if (a.ev != null) q.push({ m: 'ev', said: a.ev });
    if (a.seats != null && office !== 'governor') q.push({ m: office === 'house' ? 'house_seats' : 'seats', said: a.seats });
    return q.map(l => line(l, {}, office));
  }
  const favored = p => { const d = Math.round(p); return d === 50 ? 'A dead heat' : `${PARTY[d > 50 ? 'D' : 'R']}, ${pct(d > 50 ? d : 100 - d)}% chance`; };          // one race, from the Democrats' chance
  const headline = (office, a, n) => office === 'governor' ? (a.seats > n / 2 ? `Democrats ${a.seats} of ${n}` : `Republicans ${n - a.seats} of ${n}`) : questions(office, a)[0]?.[1] ?? '';
  const rowOf = ([q, said, fix, sub], g, o) => `<div class="line"><b>${q}${sub ? `<small>${sub}</small>` : ''}</b><div>${said ? `<span class="hand">${said}</span>` : ''}${fix ? `<span class="fix">${fix}</span>` : ''}</div>${g ? mark(g, q, o) : blank}</div>`;

  // ---------- the state letters ----------
  const part = (v, s) => s === 'D' ? v.toFixed(1) : (100 - v.toFixed(1)).toFixed(1);          // a side's part of the vote in a state; the sites print the Democrats', and the two add up to 100
  function told(k, p, office, aloud) {
    const [said, was, off, g, right] = p, name = place(k), end = g ? ` Off by ${off.toFixed(1)}, ${aloud ? MARKS.inWords(g) : an(g)}.` : '';
    if (was == null) return `${name}: it wasn’t one party against the other in the end. It picked the ${right ? 'right' : 'wrong'} side.`;
    if (office === 'president') { const s = said >= 50 ? 'D' : 'R'; return `${name}: it said ${part(said, s)}% ${ADJ[s]}. It was ${part(was, s)}%.${end}${right ? '' : ' Wrong winner.'}`; }
    const by = v => `${PARTY[v >= 0 ? 'D' : 'R']} by ${Math.abs(v).toFixed(1)}`;
    return `${name}: it said ${by(said)}. It was ${by(was)}.${end}${right ? '' : ' Wrong winner.'}`;
  }
  const short = (v, office) => office === 'president' ? `${v >= 50 ? 'D' : 'R'} ${part(v, v >= 50 ? 'D' : 'R')}<i>%</i>` : `${v >= 0 ? 'D' : 'R'} +${Math.abs(v).toFixed(1)}`;
  const tableOf = (P, keys, office, first, o) => `<div class="scroll"><table class="list"><thead><tr><th scope="col">${first}</th><th scope="col">It said</th><th scope="col">Result</th><th scope="col">Off by</th><th scope="col">Grade</th></tr></thead><tbody>${keys.map(k => { const [said, was, off, g, right] = P[k]; return `<tr><td>${place(k)}${right || o?.wrong ? '' : ' <span class="fix">wrong</span>'}</td><td>${short(said, office)}</td><td>${was == null ? 'Not D v R' : short(was, office)}</td><td>${off == null ? '' : off.toFixed(1)}</td><td>${g ? mark(g, k, { ...o, width: 15 }) : ''}</td></tr>`; }).join('')}</tbody></table></div>`;
  function states(m, office, seed, o) {
    const P = m.places || {}, keys = Object.keys(P);
    if (!keys.length) return '';
    const names = keys.slice().sort((a, b) => place(a).localeCompare(place(b), 'en', { numeric: true }));
    if (office === 'house') {
      const all = keys.length > m.wrong.length, wrong = m.wrong.slice().sort((a, b) => (P[b][2] ?? 0) - (P[a][2] ?? 0));
      const pick = all ? `<h3 style="margin-top:26px">Every district</h3><p><label for="which">Pick a state</label> <select id="which">${[...new Set(names.map(k => k.slice(0, 2)))].map(s => `<option value="${s}">${STATE[s]}</option>`).join('')}</select></p><div id="those"></div>` : '';
      return `<div class="states"><h3>The ${wrong.length} districts it called wrong</h3>${tableOf(P, wrong, office, 'District', { ...o, wrong: true })}${pick}</div>`;
    }
    if (keys.length <= 12) return `<div class="states"><h3>Race by race</h3>${tableOf(P, names, office, 'Race', o)}</div>`;          // too few for a map of the country
    const tile = k => { const p = P[k]; return p ? `<button type="button" class="tile${p[4] ? '' : ' wrong'}" data-k="${k}" aria-label="${esc(told(k, p, office, true))}"><span>${k.length > 2 && k[2] !== '*' ? k.slice(0, 2) + '-' + k[2] : k.slice(0, 2)}</span>${p[3] ? mark(p[3], seed + k, { ...o, width: 14 }) : ''}</button>` : k ? `<span class="tile none" aria-hidden="true"><span>${k}</span></span>` : '<span></span>'; };
    const rest = keys.filter(k => k.length > 2);
    return `<div class="states"><h3>State by state</h3><p class="small">Each letter is for how close it came there.${m.wrong.length ? ' A red loop means it picked the wrong winner.' : ''}</p>
      <div class="tiles">${TILES.flat().map(tile).join('')}</div>${rest.length ? `<p class="small" style="margin-top:12px">${office === 'president' ? 'Districts with their own electoral vote' : 'Special elections'}</p><div class="extra">${rest.map(tile).join('')}</div>` : ''}
      <p class="told hand" id="told" role="status">Pick a state to see what it said.</p>
      <details><summary>${office === 'president' ? 'Every state' : 'Every race'} in a table</summary>${tableOf(P, names, office, office === 'president' ? 'State' : 'Race', o)}</details></div>`;
  }

  // ---------- beside a test ----------
  // Tipping Point averages two published models; each is marked by itself on what both of them give, the vote and the states.
  const HALVES = { approval: ['Approval model', 'by Enns and colleagues'], long: ['Long-range model', 'by DeSart'] };
  function halves(m, now, o) {
    const P = m?.lines?.length ? m.parts : null, name = k => `${HALVES[k][0]}<small>${HALVES[k][1]}</small>`;
    if (P) return `<div class="states"><h3>The two models it averages</h3><p class="small">Each one marked by itself on the vote and the states.</p><div class="scroll"><table class="list halves"><thead><tr><th scope="col">Model</th><th scope="col">National miss</th><th scope="col">States right</th><th scope="col">State miss</th><th scope="col">Grade</th></tr></thead><tbody>${Object.keys(HALVES).map(k => { const q = Object.fromEntries(P[k].lines.map(l => [l.m, l])); return `<tr><td>${name(k)}</td><td>${q.vote.off.toFixed(1)}</td><td>${q.states.right}</td><td>${q.state_miss.off.toFixed(1)}</td><td>${mark(P[k].grade, k, { ...o, width: 15 })}</td></tr>`; }).join('')}</tbody></table></div></div>`;
    return now?.parts ? `<div class="states"><h3>The two models it averages</h3><p class="small">Each one will be marked by itself on the vote and the states.</p><div class="lines">${Object.keys(HALVES).map(k => rowOf([HALVES[k][0], line({ m: 'vote', said: now.parts[k] }, {})[1], '', HALVES[k][1]])).join('')}</div></div>` : '';
  }
  function others(who, year) {                                 // what the other report cards say about the same election
    return `<div class="states"><h3>The other forecasts</h3><p class="small">The same election on their report cards.</p><div class="lines">${Object.entries(D.students).filter(([k]) => k !== who).map(([k, s]) => {
      const S = s.subjects.president, m = S.practice[year] || S.real[year], said = m?.lines?.length ? line(m.lines[0], m, 'president')[1] : questions('president', m?.said || S.now)[0][1], o = { pencil: !!S.real[year] && m.status !== 'final' };
      return `<a class="line" href="#${k}-president-${year}"><b><img src="logos/${k}.svg" alt="">${called(k)}</b><div><span class="hand">${said}</span></div>${m?.grade ? mark(m.grade, k + year, o) : blank}</a>`; }).join('')}</div></div>`;
  }

  // ---------- one test ----------
  const LONG = { president: 'presidential election', senate: 'Senate races', house: 'House races', governor: 'governor races' };
  const looked = (who, office, y) => 'A past grade: ' + (who === 'tipping-point' ? (y >= 2020 ? 'the average of the two forecasts its models’ authors published before that election.' : 'both models, run with only the elections before this one.')
    : who === 'misery-and-momentum' ? 'its call on the figures that were out by Election Day.' : who === 'two-pillars' ? 'its estimate right before the vote.' : who === 'second-chance' ? 'its forecast right before the vote, made from only the elections before this one.'
    : office === 'president' ? 'today’s method, run as of the day before the election.' : 'today’s method on the last day, after learning only from other elections.');
  function paper(who, office, year) {
    const S = D.students[who].subjects[office], t = S.practice[year], r = S.real[year], n = office === 'governor' ? S.now[year] : S.now, head = `<h3>The ${year} ${LONG[office]}</h3>`;
    const unit = `<p class="small">Misses are in points of ${office === 'president' ? 'the two-party vote' : 'margin, the gap between the two sides'}. They’re worked out before rounding, so one can look a tenth off.</p>`, others_ = office === 'president' ? others(who, year) : '';
    const missed = m => m.lines.some(l => l.m !== 'call' && l.m !== 'chance') ? unit : '';          // a site that is marked on the winner alone has no misses to explain
    const range = m => m ? `<p class="small">The result fell inside its range in ${m[0]} of ${m[1]} ${{ president: 'states', house: 'districts' }[office] || 'races'}. About ${Math.round(m[1] * (who === 'tipping-point' ? 0.9 : 0.8))} would be right.</p>` : '';
    if (t) {
      return `${head}<p>${looked(who, office, year)}</p><div class="lines">${t.lines.map(l => rowOf(line(l, t, office), l.g)).join('')}</div>${missed(t)}${range(t.inside)}${halves(t)}${office !== 'president' && !Object.keys(t.places).length ? `<p class="small">The Margin gives this test as totals, so there is no list of ${office === 'house' ? 'districts' : 'races'}.</p>` : states(t, office, year)}${others_}`;
    }
    const date = office === 'governor' ? raceDay(n) : D.election, left = until(date);
    if (r && r.status !== 'counting') {
      const o = { pencil: r.status !== 'final' }, word = r.status === 'final' ? 'The final grade. Every result is official, so it can’t change.' : 'The final grade, still in pencil. Every race is decided, but the last votes are being counted. It can change until every result is official.';
      const before = r.before?.length ? `<div class="states"><h3>If the test had been earlier</h3><p class="small">The same results against what it said back then.</p><div class="lines">${r.before.map(b => `<div class="line"><b>${b.when}<small>${day(b.day)}</small></b><div><span class="hand">${headline(office, b.said, r.count[1])}</span></div>${mark(b.grade, b.day, o)}</div>`).join('')}</div></div>` : '';
      return `${head}<p>${word}</p><div class="lines">${r.lines.map(l => rowOf(line(l, r, office), l.g, o)).join('')}</div>${missed(r)}${range(r.inside)}${halves(r, null, o)}${states(r, office, year, o)}${before}${others_}`;
    }
    const a = r?.said || n, locked = r || n.locked, { later, made } = STUDENTS[who];
    const say = r ? `This one is for the final grade. ${r.count[0]} of ${r.count[1]} ${office === 'president' ? 'states and districts' : 'races'} are decided so far. The grade goes up when the rest are in.`
      : locked ? 'This one is for the final grade. Pencils down: these are its answers as they stood at midnight before Election Day.'
      : `This one is for the final grade, and the vote is ${left ? `in ${left.toLocaleString('en')} day${left === 1 ? '' : 's'}` : 'today'}. ${a.final && made ? `${made} It stays in pencil until it locks at midnight before the vote.` : `Its answers are in pencil because they can still change. They lock at midnight before the vote.${later && a.due ? ' ' + later(day(a.due)) : ''}`}`;
    let lines = questions(office, a).map(q => rowOf(q));
    if (office === 'governor') {
      const P = n.places, names = Object.keys(P).sort(), when = k => { const d = day(P[k][3] || date, { month: 'long', day: 'numeric' }); return P[k][2] && !locked ? `Locked. It voted ${d}` : `Votes ${d}`; };
      if (year === '2027') lines = names.map(k => rowOf([STATE[k], favored(P[k][1]), '', when(k)]));
      else lines = [rowOf(['Races won', headline(office, a, names.length), ''])];
    }
    const N = { president: 0, senate: 35, house: 435 }[office];
    if (who === 'the-margin' || who === 'tipping-point') lines.push(...(office === 'president' ? [['States called right', ''], ['Average miss in a state', '']] : year === '2027' ? [] : [[office === 'house' ? 'Districts called right' : 'Races called right', ''], ['Average miss in a race', '']]).map(q => rowOf(q)));
    const each = who !== 'the-margin' && who !== 'tipping-point' ? '' : office === 'president' ? 'All 50 states, DC and the five districts in Maine and Nebraska get a letter of their own too.' : office === 'house' ? `All ${N} districts get a letter of their own too.` : 'Every race gets a letter of its own too.';
    return `${head}<p>${say}</p><div class="lines">${lines.join('')}</div><p class="small">${each} ${n.as_of && !locked ? `Answers as of ${day(n.as_of)}.` : ''}</p>${halves(r, r?.said || n)}${others_}`;
  }

  // the day most of a year's governor races that are still open are held
  const raceDay = n => { const c = {}; for (const p of Object.values(n.places)) if (!p[2]) c[p[3]] = (c[p[3]] || 0) + 1; return Object.keys(c).sort((a, b) => c[b] - c[a] || a.localeCompare(b))[0] || D.election; };

  // ---------- one report card ----------
  function reals(who, office) {                                 // the final grades of a subject: every one has a box, graded or not
    const S = D.students[who].subjects[office]; return office === 'governor' ? Object.keys(S.now).sort() : [D.election.slice(0, 4)];
  }
  function show(who) {
    const S = D.students[who], M = STUDENTS[who], early = S.real && Object.values(S.subjects).some(s => Object.values(s.real).some(r => r.status === 'early')), big = S.real || S.practice;
    const cell = (office, y, m, real) => `<button type="button" class="test" data-t="${office}-${y}" aria-pressed="false" aria-label="${OFFICE[office]} ${y}, ${m?.grade ? MARKS.inWords(m.grade) : 'not graded yet'}"><small>${y}</small>${m?.grade ? mark(m.grade, who + office + y, { pencil: real && m.status !== 'final', width: real && m.status !== 'final' ? 9 : 13 }) : blank}</button>`;
    $('sheet').innerHTML = `<header class="top"><h2><img src="logos/${who}.svg" alt="">${called(who)}</h2>
      <div class="overall">${mark(big[0], who + 'final', { ring: true, write: true, pencil: !!early })}${S.real ? early ? 'Grade so far' : 'Final grade' : 'Past grades'}</div>
      <p>${M.takes} <a class="site" href="https://ka82205.github.io/${who}/">See the site</a></p></header>
       <div class="tests" style="--reals:${Math.max(...Object.keys(S.subjects).map(o => reals(who, o).length))}"><div class="heads" aria-hidden="true"><span>Subject</span><span>Past grades</span><span>Final grades</span></div>
      ${Object.entries(S.subjects).map(([office, s]) => `<div class="subject"><b>${OFFICE[office]}</b><div class="cells"><div class="row">${Object.entries(s.practice).map(([y, m]) => cell(office, y, m)).join('')}</div><div class="real">${reals(who, office).map(y => cell(office, y, s.real[y], true)).join('')}</div></div></div>`).join('')}</div>
      <p class="hush" role="status" id="say"></p><section class="paper" id="paper"></section>`;
    paperNow = '';
  }
  function open(who, test) {
    const [office, year] = test.split('-'), html = paper(who, office, year);
    if (html === paperNow) return;                              // a newer reading that says the same
    $('paper').innerHTML = paperNow = html;
    document.querySelectorAll('.test').forEach(b => b.setAttribute('aria-pressed', b.dataset.t === test));
    const P = (D.students[who].subjects[office].practice[year] || D.students[who].subjects[office].real[year] || {}), which = $('which');
    $('say').textContent = `The ${year} ${LONG[office]}: ${P.grade ? MARKS.inWords(P.grade) : 'not graded yet'}.`;
    if (which) { const go = () => { $('those').innerHTML = tableOf(P.places, Object.keys(P.places).filter(k => k.startsWith(which.value)).sort((a, b) => place(a).localeCompare(place(b), 'en', { numeric: true })), office, 'District', { pencil: P.status !== 'final' }); }; which.addEventListener('change', go); go(); }
  }

  // ---------- how the grades work ----------
  function grading() {
    const say = (v, s) => s.more ? `${v}${/%/.test(s.unit) ? '%' : ''}` : `${v}`, L = D.letters.slice(0, -1);
    const rows = Object.values(D.scale).map(s => `<tr><td>${s.what}<small>${s.who}, in ${s.unit}</small></td>${s.cuts.map(c => `<td>${c == null ? '' : say(c, s)}</td>`).join('')}</tr>`).join('');
    $('sheet').innerHTML = `<header class="top"><h2>How the grades work</h2></header><div class="rules">
      <p><b>Final grades are the ones that count.</b> They mark what a forecast said before the vote against what happened. Past grades run today’s methods on past elections, and those methods were built knowing how the elections came out.</p>
      <p><b>Pencil can change. Red marker can’t.</b> A forecast’s answers are read from its own site every time you open this page, and they stay in pencil until midnight, Eastern time, as Election Day begins. Then they’re locked. Grades go up in pencil once every race is decided, and in red marker once every result is official, about seven weeks after the vote.</p>
      <p><b>The scale was set on December 24, 2026,</b> before any of these elections, and it won’t change. For a sense of it: copying the last election’s winner, vote and map would have averaged a C− since 2008.</p>
      <p><b>A forecast that gives odds is graded on the odds.</b> The more chance it gave to what happened, the better the letter. Exactly 50% is a C.</p>
      <p><b>Averages are plain averages.</b> A subject’s grade is the average of its marks, and a report card’s grade is the average of its subjects. Nothing counts extra. The 2027 governor races get a grade of their own, and it stays out of the 2028 report card.</p>
      <p><b>The report cards aren’t a ranking.</b> The Margin is marked on every state, seat and race. Misery and Momentum is marked on one thing, the winner.</p>
      <p><b>One state or one race can’t beat a D+ if the wrong winner was picked,</b> however close it was.</p>
      <p><b>Misses for president are in points of the two-party vote.</b> For the Senate, the House and governors they’re in points of margin, the gap between the two sides. One point of the vote is two points of margin. They’re worked out before rounding, so one can look a tenth off.</p>
      <h3>What it takes to get each letter</h3>
      <p class="small">Where smaller is better, the number is the biggest miss that still earns the letter. Anything past the D− column is an F.</p>
      <div class="scroll" tabindex="0" role="region" aria-label="The grading scale"><table class="list scale"><thead><tr><th scope="col">Graded on</th>${L.map(g => `<th scope="col">${mark(g, 'key', { width: 15 }).replace('class="mark"', 'class="mark" style="height:24px;margin:auto"')}</th>`).join('')}</tr></thead><tbody>${rows}</tbody></table></div></div>`;
  }

  // ---------- the class list ----------
  function roll() {
    document.querySelectorAll('#roll tr').forEach(tr => {
      const who = tr.querySelector('a').hash.slice(1), S = D.students[who], c = tr.cells;
      if (D.names?.[who]) tr.querySelector('a span').textContent = D.names[who];
      if (!S) return;
      const early = S.real && Object.values(S.subjects).some(s => Object.values(s.real).some(r => r.status === 'early'));
      c[1].innerHTML = mark(S.practice[0], who + 'roll', { width: 13 });
      if (S.real) c[2].innerHTML = mark(S.real[0], who + 'real', { width: early ? 8 : 13, pencil: !!early });
    });
    $('made').textContent = `Checked ${day(D.live || D.made)}`;
    if (D.mh370) plane().then(() => PLANE.ready(D)).then(() => { document.querySelector('#roll a[href="#mh370"]').closest('tr').cells[2].innerHTML = mark(PLANE.marks([D.mh370.lat, D.mh370.lon], D.mh370.scanned).g, 'mh370real', { width: 13 }); }).catch(console.error);
  }

  // ---------- turning pages ----------
  const parse = () => { const h = decodeURIComponent(location.hash.slice(1)), who = Object.keys(STUDENTS).find(s => h === s || h.startsWith(s + '-')); return h === 'mh370' || h === 'grading' ? { who: h } : { who: who || 'the-margin', test: who && h.length > who.length ? h.slice(who.length + 1) : null, plain: !who }; };
  let planeReady;
  const plane = () => planeReady ||= new Promise((ok, no) => { const s = document.createElement('script'); s.src = 'plane.js'; s.onload = ok; s.onerror = no; document.body.append(s); });
  async function turn(e) {
    const { who, test, plain } = parse(), fresh = who !== now.who;
    if (fresh) {
      now.who = who;
      document.querySelectorAll('#roll a, .key a').forEach(a => a.hash === '#' + who ? a.setAttribute('aria-current', 'true') : a.removeAttribute('aria-current'));
      const s = $('sheet'); s.dataset.paper = { 'the-margin': 2, 'tipping-point': 3, 'misery-and-momentum': 4, 'two-pillars': '1b', 'second-chance': '2b', mh370: '3b', grading: '4b' }[who]; fold(s);
      if (who === 'grading') grading();
      else if (who === 'mh370') { s.innerHTML = '<p>Unfolding the map…</p>'; await map(s); }
      else show(who);
      if (e !== 'again' && !plain && matchMedia('(max-width:940px)').matches) $('card').scrollIntoView();
    }
    if (STUDENTS[who]) {
      const first = Object.keys(D.students[who].subjects)[0], ok = test && document.querySelector(`.test[data-t="${CSS.escape(test)}"]`);
      open(who, ok ? test : `${first}-${D.election.slice(0, 4)}`);
    }
  }
  async function map(s, keep) { try { await plane(); if (now.who === 'mh370') await PLANE.show(s, D, keep); } catch (e) { console.error(e); s.innerHTML = '<p>The map could not be loaded. Reload the page to try again.</p>'; } }
  function fold(s) { const p = String(s.dataset.paper); s.style.clipPath = edge(p); s.style.setProperty('--fold', `url(paper/${p[0]}.webp)`); s.style.setProperty('--turn', p[1] ? 'rotate(180deg)' : 'none'); }

  document.querySelectorAll('.sheet').forEach(fold);
  $('sheet').addEventListener('click', e => {
    const t = e.target.closest('.test'), k = e.target.closest('button.tile');
    if (t) { const to = `${now.who}-${t.dataset.t}`; if (location.hash.slice(1) === to) return; location.hash = to; }
    if (k) { const [office, year] = document.querySelector('.test[aria-pressed="true"]').dataset.t.split('-'), S = D.students[now.who].subjects[office], m = S.practice[year] || S.real[year]; document.querySelectorAll('.tile').forEach(x => x.toggleAttribute('aria-pressed', false)); k.setAttribute('aria-pressed', 'true'); $('told').textContent = told(k.dataset.k, m.places[k.dataset.k], office); }
  });

  // ---------- reading ----------
  const get = async url => { const r = await fetch(url, { cache: 'no-cache', signal: AbortSignal.timeout(9000) }); if (!r.ok) throw new Error(`${url}: ${r.status}`); return r.text(); };
  let asked = 0;
  // data.json, and over it what the sites say this minute. They get a moment to answer before anything is shown, so that a number seldom changes
  // under the reader's eyes; one that takes longer is put in when it comes.
  async function read() {
    asked = Date.now();
    const live = LIVE.all(get), text = await get('data.json'), soon = await Promise.race([live, new Promise(ok => setTimeout(ok, 900))]);
    put(JSON.parse(text), soon); if (!soon) put(JSON.parse(text), await live);
  }
  // Everything the page shows apart from the answers in pencil; and those.
  const grades = d => JSON.stringify([d.names, d.mh370, d.scale, Object.values(d.students).map(s => [s.practice, s.real, Object.values(s.subjects).map(x => [x.practice, x.real])])]);
  function put(d, answers) {
    if (answers) { LIVE.merge(d, answers); if (Object.keys(answers).length === Object.keys(LIVE.SITES).length) d.live = new Date().toISOString(); }
    const first = !D, same = !first && grades(d) === grades(D); D = d; roll();
    if (first) { addEventListener('hashchange', turn); return turn(); }
    if (!same) now.who = null;                                  // new grades: the card is written out again
    if (!same || STUDENTS[now.who]) return turn('again');
  }
  read().catch(e => { console.error(e); if (!D) $('sheet').innerHTML = '<p>The grades could not be loaded. Reload the page to try again.</p>'; });
  // a page that was left open asks again when it is come back to
  document.addEventListener('visibilitychange', async () => {
    if (document.hidden || Date.now() - asked < 3e5) return;
    try { await read(); if (planeReady && await PLANE.again(D) && now.who === 'mh370') await map($('sheet'), true); } catch (e) { console.warn(e); }
  });
  return { esc, blank };
})();
