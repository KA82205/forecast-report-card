"""The practice tests: each site's own back-tests on past elections, put in the shape mark.py takes and marked on the same scale
as the real thing. Every number is the site's own, read from what it publishes, so the two never disagree.

They are practice, not a record. The methods were chosen in 2026 by people who knew how these elections came out. Two of them hold
real forecasts: Tipping Point's 2020 and 2024 average what the authors of its two models published before those elections.

Race by race, the Senate and House tests are data/practice/senate_races.csv and house_districts.csv: The Margin's own back-test run
again (senate/site_data.py and house/simulate.py in its repository) with every race written out. They come to the same races called and
the same average miss as its Back-tests tab. If that test is ever remade and they no longer do (agree() below), the grade goes by the
tab's totals and the list of races is left out, until the two files are remade too.
"""
import csv, json, os

from . import feeds as F, mark as M

HERE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'data', 'practice')
YEARS = [2008, 2012, 2016, 2020, 2024]
WINNER = {2008: 'D', 2012: 'D', 2016: 'R', 2020: 'D', 2024: 'R'}


def rows(name):
    with open(os.path.join(HERE, name), encoding='utf-8') as f: return list(csv.DictReader(f))


def num(v):
    return None if v in (None, '', 'nan') else float(v)


def agree(rows_, b, right, miss=None):
    """Whether the race-by-race file adds up to the totals the site publishes: the same races, as many called and the same average miss."""
    n, k = len(rows_), sum(right(r) for r in rows_)
    return n > 0 and (n, k) == (b['races'], b['called']) and (not miss or abs(sum(map(miss, rows_)) / n - b['avg_miss']) < 0.11)


def margin_president(read):
    """The last day before each election, from the back-test tables."""
    T = [r for r in F.table(read('the-margin', 'data/backtest.csv')) if int(r['days']) == 1]; S = F.table(read('the-margin', 'data/backtest_states.csv')); out = {}
    for r in T:
        y = int(r['year']); w = WINNER[y]; p = 100 * float(r['p_winner']); st = [s for s in S if int(s['year']) == y]
        d = p if w == 'D' else 100 * float(r['p_dem'])
        a = {'chance': {'D': round(d, 2), 'R': round(p if w == 'R' else 100 - d, 2)}, 'vote': float(r['national']), 'ev': int(round(float(r['ev_median']))),
             'ev_range': [float(r['ev_lo']), float(r['ev_hi'])], 'places': {s['state'].replace('-', ''): {'said': float(s['mean']), 'p': 100 * float(s['p_dem']), 'lo': float(s['lo']), 'hi': float(s['hi'])} for s in st}}
        out[y] = (a, {'winner': w, 'vote': float(r['national_actual']), 'ev': int(r['ev_actual']),
                      'places': {s['state'].replace('-', ''): {'was': round(float(s['actual']), 2), 'won': 'D' if float(s['actual']) > 50 else 'R'} for s in st}})
    return out


def tipping_point(read):
    """The Archive tab's figures: the average of the two models, state by state."""
    A = F.script(read('tipping-point', 'docs/archive.js'), 'ARCHIVE')['years']; B = F.script(read('tipping-point', 'docs/backtest2024.js'), 'BACKTEST_2024'); out = {}
    for y, Y in A.items():
        n = Y['nat']['bt']; p, t = 100 * n['pDemWin'], 100 * n.get('pTie', 0)
        a = {'chance': {'D': round(p, 2), 'R': round(100 - p - t, 2), 'tie': round(t, 2)}, 'vote': n['fc'], 'ev': n['demEV'],
             'places': {s: {'said': q['bt']['fc'], 'p': 100 * q['bt']['pDem'], 'lo': q['bt']['lo'], 'hi': q['bt']['hi']} for s, q in Y['states'].items() if 'bt' in q},
             'parts': {k: {'vote': Y['nat'][m]['fc'], 'places': {s: {'said': q[m]['fc']} for s, q in Y['states'].items() if m in q}} for k, m in F.PARTS.items()}}
        real = Y.get('wholeEV') or Y['realEV']
        out[int(y)] = (a, {'winner': WINNER[int(y)], 'vote': Y['natActual'], 'ev': real['dem'],
                           'places': {s: {'was': q['share'], 'won': 'D' if q['share'] > 50 else 'R'} for s, q in Y['states'].items()}})
    n = B['national']; p, t = 100 * n['pDemWin'], 100 * n.get('pTie', 0); R = {r['state'].replace('-', ''): r for r in F.table(read('the-margin', 'data/results.csv')) if r['year'] == '2024'}
    a = {'chance': {'D': round(p, 2), 'R': round(100 - p - t, 2), 'tie': round(t, 2)}, 'vote': n['fc'], 'ev': n['demEV'],
         'places': {s: {'said': q['fc'], 'p': 100 * q['pDem'], 'lo': q['lo'], 'hi': q['hi']} for s, q in B['states'].items()},
         'parts': {'approval': {'vote': n['enns'], 'places': {s: {'said': round(2 * q['fc'] - q['desart'], 2)} for s, q in B['states'].items() if q['desart'] is not None}},      # the file gives the average and one half of it
                   'long': {'vote': n['desart'], 'places': {s: {'said': q['desart']} for s, q in B['states'].items() if q['desart'] is not None}}}}
    out[2024] = (a, {'winner': 'R', 'vote': float(R['PA']['nat2']), 'ev': 226, 'places': {s: {'was': round(float(R[s]['dem2']), 2), 'won': 'D' if float(R[s]['dem2']) > 50 else 'R'} for s in a['places'] if s in R}})
    return out


def misery(read):
    """The call at the time, on the figures out by each Election Day."""
    D = json.loads(read('misery-and-momentum', 'docs/data/forecast_2028.json')); out = {}; other = {'D': 'R', 'R': 'D'}
    for r in D['rows']:
        w = r['party'] if r['won'] else other[r['party']]
        out[r['year']] = ({'call': r['party'] if r['pre_call'] else other[r['party']]}, {'winner': w})
    return out


def two_pillars(read):
    """The estimate right before each vote."""
    S = json.loads(read('two-pillars', 'docs/data.json'))['look_back']['sets']; s = next(x for x in S if x['when'] == 'Right before'); out = {}
    for y, party, p, vote, was, won, ev, ev_was in s['lines']:
        d = party == 'D'; f = lambda v, of=100: v if d else round(of - v, 1)
        out[y] = ({'chance': {'D': f(100 * p), 'R': round(100 - f(100 * p), 1)}, 'vote': f(vote), 'ev': f(ev, 538)},
                  {'winner': 'D' if won == d else 'R', 'vote': f(was), 'ev': f(ev_was, 538)})
    return out


def margin_senate(read):
    B = json.loads(read('the-margin', 'docs/api/senate.json'))['backtests']['by_year']; R = rows('senate_races.csv'); out = {}
    for b in (x for x in B if x['days'] == 1):
        p = 100 * b['p_dem_control']; q = [r for r in R if int(r['year']) == b['year']]; key = lambda r: r['state'] + ('*' if r['special'] == 'True' else '')
        if not agree(q, b, lambda r: (float(r['p']) > 0.5) == (float(r['result']) > 0), lambda r: abs(float(r['margin']) - float(r['result']))): q = []
        out[b['year']] = ({'chance': {'D': round(p, 1), 'R': round(100 - p, 1)}, 'seats': b['caucus_mean'], 'seats_range': [b['caucus_low'], b['caucus_high']],
                           'places': {key(r): {'said': float(r['margin']), 'p': 100 * float(r['p'])} for r in q}},
                          {'winner': 'D' if b['dem_won_control'] else 'R', 'seats': b['caucus_actual'], 'places': {key(r): {'was': float(r['result']), 'won': 'D' if float(r['result']) > 0 else 'R'} for r in q}},
                          {'right': b['called'], 'of': b['races'], 'miss': b['avg_miss']})
    return out


def margin_house(read):
    B = json.loads(read('the-margin', 'data/house/backtest.json')); R = rows('house_districts.csv'); out = {}; day1 = lambda q: [x for x in q if x['days'] == 1]
    for b in day1(B['rows']) + [dict(x, year=int(y)) for y, t in B.get('tests', {}).items() for x in day1(t['rows'])]:
        y = b['year']; p = 100 * b['p_majority']; q = [r for r in R if int(r['year']) == y]
        if not agree(q, b, lambda r: (float(r['p']) > 0.5) == (r['winner'] == 'D')): q = []
        a = {'chance': {'D': round(p, 1), 'R': round(100 - p, 1)}, 'seats': b['seats_mid'], 'seats_range': [b['low80'], b['high80']],
             'places': {f"{r['state']}-{'AL' if r['district'] == '0' else r['district']}": {'said': float(r['margin']), 'p': 100 * float(r['p'])} for r in q}}
        w = {'winner': 'D' if b['actual'] >= 218 else 'R', 'seats': int(b['actual']),
             'places': {f"{r['state']}-{'AL' if r['district'] == '0' else r['district']}": {'was': num(r['result']), 'won': r['winner']} for r in q}}
        out[y] = (a, w, {'right': b['called'], 'of': b['races']})
    return out


def margin_governor(read):
    B = json.loads(read('the-margin', 'data/governor/backtest.json')); out = {}
    sets = [(r['year'], r, B['races']) for r in B['rows'] if r['days'] == 1] + [(int(y), next(x for x in t['rows'] if x['days'] == 1), t['races']) for y, t in B.get('tests', {}).items()]
    for y, b, races in sets:
        q = [r for r in races if r['year'] == y and r['days'] == 1]
        out[y] = ({'seats': b['dem_won_mean'], 'seats_range': [b['dem_won_low'], b['dem_won_high']], 'places': {r['state']: {'said': r['margin'], 'p': 100 * r['p_dem']} for r in q}},
                  {'seats': b['dem_won'], 'places': {r['state']: {'was': r['result'], 'won': 'D' if r['won'] else 'R'} for r in q}}, {'right': b['called'], 'of': b['races']})
    return out


TESTS = {'the-margin/president': margin_president, 'the-margin/senate': margin_senate, 'the-margin/house': margin_house, 'the-margin/governor': margin_governor,
         'tipping-point/president': tipping_point, 'misery-and-momentum/president': misery, 'two-pillars/president': two_pillars}


def tests(read, keep=5, last=None, say=print):
    """{'the-margin/president': {2008: marked, ...}}: the last five elections of each kind, marked. One whose site cannot be read stays as it was."""
    from . import grade as G
    out = dict(last or {})
    for k, f in TESTS.items():
        try:
            office = k.split('/')[1]; got = {}
            for y, t in sorted(f(read).items())[-keep:]:
                m = M.mark(office, t[0], t[1])
                if len(t) > 2 and not m['places']:                   # totals only, as The Margin gives its 2026 House test
                    n, name = t[2], 'districts' if office == 'house' else 'races'; m['lines'].append({'m': name, 'right': n['right'], 'of': n['of'], 'g': G.letter(name, 100 * n['right'] / n['of'])})
                    if n.get('miss') is not None: m['lines'].append({'m': 'race_miss', 'off': M.r1(n['miss']), 'g': G.letter('race_miss', n['miss'])})
                    m['grade'], m['points'] = G.average([l['g'] for l in m['lines']])
                got[str(y)] = m
            F.need(len(got) == keep, f'{len(got)} elections'); out[k] = got
        except (F.Bad, KeyError, TypeError, ValueError, StopIteration) as e: say(f'::warning::practice {k}: kept as it was ({type(e).__name__}: {e})')
    return out
