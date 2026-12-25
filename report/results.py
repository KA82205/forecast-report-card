"""What happened: the results of each election, read from Wikipedia as the votes are counted (CC BY-SA 4.0).

    president   the table of results by state, with the districts of Maine and Nebraska; the national vote is the states added up, and
                the electoral votes go by who carried each place (no faithless electors)
    senate      each race's own page, from the box at the top
    house       the year's overview; where it gives no shares yet, the district's section on its state's page, or its own page
    governor    the year's overview

Each reader gives the shape mark.py takes, plus how much of it is in: {'winner', ..., 'places', 'in': races decided, 'of': all}. Margins
are between the two parties, 100 x (D - R) / (D + R), as The Margin forecasts them. A race that did not end with one of each party
in front gets a winner and no margin.

What a page has wrong, or lays out in a way no reader here knows, can be put right by hand in data/corrections.json (README.md): a race or
state given there is taken as it is.

A result counts as early until seven weeks after the election and until every race has a winner and a count: the runoffs are over then
and the states have certified. After that it is final and is not read again.
"""
import re

from . import wiki_governor as WG, wiki_house as WH

SETTLED_DAYS = 49
EV = dict(AL=9, AK=3, AZ=11, AR=6, CA=54, CO=10, CT=7, DE=3, DC=3, FL=30, GA=16, HI=4, ID=4, IL=19, IN=11, IA=6, KS=6, KY=8, LA=8, ME=2, ME1=1, ME2=1, MD=10, MA=11, MI=15,
          MN=10, MS=6, MO=10, MT=4, NE=2, NE1=1, NE2=1, NE3=1, NV=6, NH=4, NJ=14, NM=5, NY=28, NC=16, ND=3, OH=17, OK=7, OR=8, PA=19, RI=4, SC=9, SD=3, TN=11, TX=40, UT=6,
          VT=3, VA=13, WA=12, WV=4, WI=10, WY=3)                       # 2024 and 2028: both follow the 2020 census
assert sum(EV.values()) == 538


# ------------------------------------------------------------------------------------------------------------ wikitext
def split(s, sep='|'):
    """Split on sep outside [[...]] and {{...}}."""
    out, links, temps, cur, i = [], 0, 0, '', 0
    while i < len(s):
        two = s[i:i + 2]
        if two in ('[[', ']]', '{{', '}}'):
            if two == '[[': links += 1
            elif two == ']]': links = max(0, links - 1)
            elif two == '{{': temps += 1
            else: temps = max(0, temps - 1)
            cur += two; i += 2; continue
        if s.startswith(sep, i) and not links and not temps: out.append(cur); cur = ''; i += len(sep); continue
        cur += s[i]; i += 1
    return out + [cur]


def bare(v):
    """Text without its references, notes and comments."""
    v = re.sub(r'<!--.*?-->', '', v or '', flags=re.S)
    v = re.sub(r'<ref[^>]*/>', '', v); v = re.sub(r'<ref[^>]*>.*?</ref>', '', v, flags=re.S)
    return re.sub(r'\{\{\s*(?:efn|refn|notetag|sfn)[^{}]*(?:\{\{[^{}]*\}\}[^{}]*)*\}\}', '', v, flags=re.I)


def box(text):
    """The page's first election infobox, matched brace for brace."""
    m = re.search(r'\{\{\s*Infobox election', text or '', flags=re.I)
    if not m: return ''
    depth, i = 0, m.start()
    while i < len(text):
        if text.startswith('{{', i): depth += 1; i += 2; continue
        if text.startswith('}}', i):
            depth -= 1; i += 2
            if depth == 0: return bare(text[m.end():i - 2])
            continue
        i += 1
    return bare(text[m.end():])


def field(b, key):
    m = re.search(r'(?:^|\n|\|)\s*' + re.escape(key) + r'\s*=[ \t]*([^\n]*)', b)
    return split(m.group(1))[0].strip() if m else ''


def num(v):
    """The first number in a cell: '1,946,117<br />49.44%' is 1946117."""
    m = re.search(r'\d[\d,]*(?:\.\d+)?', WH.plain(v or ''))
    return float(m.group(0).replace(',', '')) if m else None


def person(v):
    return re.sub(r'\s*\(replaced[^)]*\)', '', WH.plain(v)).strip(" '") or None


def rows_of(table):
    """A wikitable as rows of cells, each cell's content without its attributes."""
    out = []
    for chunk in re.split(r'\n\|-[^\n]*', table):
        cells = []
        for line in chunk.split('\n'):
            line = line.rstrip()
            if not line or line.startswith(('{|', '|}', '|+')): continue
            if line[0] in '|!': cells += split(line[1:], '!!' if line[0] == '!' else '||')
            elif cells: cells[-1] += '\n' + line
        got = []
        for c in cells:
            p = split(c)
            got.append('|'.join(p[1:]) if len(p) > 1 and ('=' in p[0] or not p[0].strip()) else c)
        if got: out.append(got)
    return out


# ----------------------------------------------------------------------------------------------------------- president
def place(cell):
    """The state or district a row of the table is about: 'AL', 'DC', 'ME1'; None for the header and the total."""
    m = re.search(r'\b(ME|NE)-?0?([123])\b', cell) or re.search(r"\b(Maine|Nebraska)'s (\d)", cell)
    if m: return {'Maine': 'ME', 'Nebraska': 'NE'}.get(m.group(1), m.group(1)) + m.group(2)
    n = re.sub(r'[†*‡§]+', '', WH.plain(cell)).strip()
    return 'DC' if n in ('D.C.', 'District of Columbia', 'Washington, D.C.') else WH.STATES.get(n)


def president(year, get, fix=None):
    title = f'{year} United States presidential election'; text = (get([title]).get(title) or {}).get('text', '')
    m = re.search(r'\n=+\s*Results by state\s*=+', text); out, d_all, r_all = {}, 0, 0
    if not m and not (fix or {}).get('places'): return None
    for t in re.finditer(r'\n\{\|.*?\n\|\}', bare(text[m.end():m.end() + 400000]) if m else '', flags=re.S):
        rows = rows_of(t.group(0)); head = [WH.plain(c) for c in rows[0]] if rows else []
        if len(rows) < 30: continue
        # after the state's name each ticket has three columns, votes, share and electoral votes, in the order of the header
        tickets = [('D' if re.search(r'\bDemocratic\b', h) else 'R' if re.search(r'\bRepublican\b', h) else None) for h in head[1:]]
        if 'D' not in tickets or 'R' not in tickets: continue
        di, ri = 1 + 3 * tickets.index('D'), 1 + 3 * tickets.index('R')
        for r in rows[1:]:
            k = place(r[0]); n = lambda i: num(r[i]) if i < len(r) else None
            if not k or k in out: continue
            d, p, de, re_ = n(di), n(ri), n(di + 2), n(ri + 2); won = 'D' if de and not re_ else 'R' if re_ and not de else None
            if not (d and p): continue
            out[k] = {'was': round(100 * d / (d + p), 2), 'won': won}
            if len(k) == 2: d_all += d; r_all += p
        break
    counted = len([k for k in out if len(k) == 2]) == 51                  # every state's votes are in the table
    out.update((fix or {}).get('places') or {}); done = [k for k, v in out.items() if v['won']]
    res = {'places': {k: out[k] for k in done}, 'in': len(done), 'of': 56, 'winner': None, 'vote': None, 'ev': None}
    ev = {s: sum(EV[k] for k in done if out[k]['won'] == s) for s in 'DR'}
    if max(ev.values()) >= 270: res['winner'] = max(ev, key=ev.get)
    elif sum(ev.values()) == 538: res['winner'] = 'tie'
    if sum(ev.values()) == 538: res['ev'] = ev['D']
    if counted: res['vote'] = round(100 * d_all / (d_all + r_all), 2)
    res.update({k: v for k, v in (fix or {}).items() if k in ('vote', 'ev', 'winner')}); return res


# -------------------------------------------------------------------------------------------------------------- senate
def rounds(b):
    """Which column of the box decides: a runoff, or the last ranked-choice round, where there was one."""
    labels = {k: WH.plain(field(b, f'{k}blank')).lower() for k in range(1, 5) if field(b, f'{k}blank')}
    last = [k for k, v in labels.items() if re.search(r'runoff|two-round|final|second round', v)]
    return max(last) if last else (1 if labels else 0)


def race(text, dem=None, special=False):
    """One race from its page: {'was': margin or None, 'won'}, or None before it is decided. dem is the name the forecast has on the
    Democratic side: an independent the Democrats back is counted there."""
    b = box(text)
    if not b: return None
    labels = {k: WH.plain(field(b, f'{k}blank')).lower() for k in range(1, 5) if field(b, f'{k}blank')}
    both = next((k for k, v in labels.items() if ('special' in v) == bool(special)), None) if any('regular' in v or 'special' in v for v in labels.values()) else None
    k = both or rounds(b); noms = []
    for i in range(1, 9):
        name = person(field(b, f'nominee{i}') or field(b, f'candidate{i}'))
        if not name: continue
        votes = num(field(b, f'{k}data{i}')) if k else None
        noms.append({'name': name, 'party': WH.party_code(field(b, f'party{i}')), 'votes': votes if votes is not None else num(field(b, f'popular_vote{i}'))})
    after, ap = person(field(b, 'after_election')), WH.party_code(field(b, 'after_party'))
    if not after or re.search(r'\bTBD\b|to be determined|undecided|runoff', after, re.I): return None
    same = lambda a, c: bool(a and c) and WG.same_person(a, c)
    d = next((x for x in noms if x['party'] == 'I' and same(x['name'], dem)), None) or next((x for x in noms if x['party'] == 'D'), None)
    r = next((x for x in noms if x['party'] == 'R'), None)
    if d is None and r is not None: d = next((x for x in noms if x['party'] == 'I'), None)       # no Democrat ran: the independent against the Republican
    won = 'D' if d and same(after, d['name']) else ap if ap in ('D', 'R') else 'I' if ap else None
    if won is None: return None
    was = None
    if d and r and d['votes'] and r['votes']:
        top = sorted((x['votes'] or 0 for x in noms), reverse=True)[:2]
        if min(d['votes'], r['votes']) >= top[-1]: was = round(100 * (d['votes'] - r['votes']) / (d['votes'] + r['votes']), 2)
    return {'was': was, 'won': won}


def senate(year, get, answer, president_party=None, fix=None):
    """answer is the forecast being marked: it says which races there are, who is on the Democratic side and how many Democratic
    seats were not up."""
    title = lambda k: f"{year} United States Senate {'special election' if k.endswith('*') else 'election'} in {WH.NAMES[k[:2]]}"
    P = get([title(k) for k in answer['places']]); out = {}
    for k, a in answer['places'].items():
        t = (P.get(title(k)) or {}).get('text')
        got = race(t, a.get('dem'), k.endswith('*')) if t else None
        if got: out[k] = got
    out.update((fix or {}).get('places') or {}); n = len(answer['places']); res = {'places': out, 'in': len(out), 'of': n, 'winner': None, 'seats': None}
    if len(out) == n and answer.get('not_up') is not None:
        s = answer['not_up'] + sum(v['won'] == 'D' for v in out.values()); res['seats'] = s
        res['winner'] = 'D' if s > 50 else 'R' if s < 50 else president_party
    return res


# --------------------------------------------------------------------------------------------------------------- house
def district(cell, section):
    """A district from the overview's candidates cell and, where that has no shares, its election box."""
    gen = [c for c in cell if c['round'] == 'general']; run = [c for c in cell if c['round'] == 'runoff']
    gbox, rbox = WH.general_box(section) if section else (None, None)
    total = lambda cs, p, k: sum(c[k] for c in cs if c['party'] == p and c[k] is not None) if any(c['party'] == p and c[k] is not None for c in cs) else None
    d, r = total(run or gen, 'D', 'share'), total(run or gen, 'R', 'share')
    for b in (rbox, gbox):
        if (d is None or r is None) and b: d, r = total(b['candidates'], 'D', 'votes'), total(b['candidates'], 'R', 'votes')
    won = [c['party'] for c in (run or gen) if c['won']]
    for b in (rbox, gbox):
        if not won and b: won = [c['party'] for c in b['candidates'] if c['won']]
    if not won: return None
    return {'was': round(100 * (d - r) / (d + r), 2) if d and r else None, 'won': won[0]}


def house(year, get, fix=None):
    ov = WH.overview(year); text = (get([ov]).get(ov) or {}).get('text', '')
    best = {}
    for r in WH.rows(text, year):
        k = (r['state'], r['district']); c = WH.candidates(r['candidates_raw'])
        if k not in best or len(c) > len(best[k]): best[k] = c
    if len(best) < 400: return None
    one = {s for s, d in best if d == 0}
    short = lambda c: not any(x['won'] for x in c) or (any(x['party'] == 'D' for x in c) and any(x['party'] == 'R' for x in c) and any(x['share'] is None for x in c if x['party'] in ('D', 'R')))
    need = sorted({s for (s, d), c in best.items() if short(c)}); P = get([WH.state_title(year, s, s in one) for s in need]) if need else {}
    secs = {s: WH.district_sections((P.get(WH.state_title(year, s, s in one)) or {}).get('text', ''), s, s in one) for s in need}
    th = lambda n: f'{n}{"th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")}'
    own = {(s, d): f"{year} {WH.NAMES[s]}'s {th(d)} congressional district election" for (s, d), c in best.items() if short(c) and d and d not in secs.get(s, {})}
    Q = get(sorted(own.values())) if own else {}; out = {}
    for (s, d), c in best.items():
        got = district(c, secs.get(s, {}).get(d) or (Q.get(own.get((s, d))) or {}).get('text'))
        if got: out[f"{s}-{d or 'AL'}"] = got
    out.update((fix or {}).get('places') or {}); seats = {p: sum(v['won'] == p for v in out.values()) for p in 'DR'}
    return {'places': out, 'in': len(out), 'of': 435, 'winner': 'D' if seats['D'] >= 218 else 'R' if seats['R'] >= 218 else None, 'seats': seats['D'] if len(out) == 435 else None}


# ----------------------------------------------------------------------------------------------------------- governors
def governor(year, get, answer, fix=None):
    ov = WG.overview(year); text = (get([ov]).get(ov) or {}).get('text', ''); out = {}
    for r in WG.races(bare(text), year):
        k = r['state'] + ('*' if r['special'] else '')
        if k not in answer['places']: continue
        got = district(r['candidates'], None)
        if got: out[k] = got
    out.update((fix or {}).get('places') or {}); n = len(answer['places'])
    return {'places': out, 'in': len(out), 'of': n, 'seats': sum(v['won'] == 'D' for v in out.values()) if len(out) == n else None}


# ------------------------------------------------------------------------------------------------------------- together
def read(year, answers, get, say=print, last=None, fix=None, overdue=False):
    """The results for every forecast locked for an election year: {'president': ..., 'senate': ..., 'house': ..., 'governor': ...}. A page
    that cannot be read keeps what was read before. overdue: by now every page should have something."""
    out = dict(last or {}); fix = fix or {}; offices = {k.split('/')[1]: a for k, a in answers.items() if k.startswith('the-margin/')}
    def one(k, f):
        try:
            got = f()
            if got is None or not got['in']: say(f"::{'warning' if overdue else 'notice'}::{year} {k}: no results on the page yet"); return
            if got['in'] < (out.get(k) or {}).get('in', 0): say(f'::warning::{year} {k}: {got["in"]} decided where there were {out[k]["in"]}; kept what was read before'); return
            out[k] = got
        except Exception as e: say(f'::warning::{year} {k}: could not be read ({type(e).__name__}: {e})')      # noqa: BLE001 - one page must not stop the rest
    if any(k.endswith('/president') for k in answers): one('president', lambda: president(year, get, fix.get('president')))
    if 'senate' in offices: one('senate', lambda: senate(year, get, offices['senate'], (out.get('president') or {}).get('winner'), fix.get('senate')))
    if 'house' in offices: one('house', lambda: house(year, get, fix.get('house')))
    if 'governor' in offices: one('governor', lambda: governor(year, get, offices['governor'], fix.get('governor')))
    return out


def complete(office, r):
    """Every race decided and counted."""
    if not r or r['in'] < r['of']: return False
    return r.get('vote') is not None if office == 'president' else r.get('seats') is not None
