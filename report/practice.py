"""The practice tests: each site's own back-tests on past elections, put in the shape mark.py takes and marked on the same scale
as the real thing. Every number is the one on the site's own record page, worked out and rounded as it is there, so the two never disagree.

They are practice, not a record. The methods were chosen in 2026 by people who knew how these elections came out. Two of them hold
real forecasts: Tipping Point's 2020 and 2024 average what the authors of its two models published before those elections.

Race by race, the Senate and House tests are the lists The Margin writes whenever it remakes them (data/senate/backtest_races.csv and
data/house/backtest_districts.csv). A year whose list is missing, or does not add up to the totals on its Back-tests tab (agree() below),
goes by the totals and has no list of races on the page.
"""
import json

from . import feeds as F, mark as M

FIRST = 2027                                                 # the first election the report card itself grades: a test of that year or a later one is not a past grade
YEARS = [2008, 2012, 2016, 2020, 2024]
WINNER = {2008: 'D', 2012: 'D', 2016: 'R', 2020: 'D', 2024: 'R'}


def num(v):
    return None if v in (None, '', 'nan') else float(v)


def two(p):
    """Both sides' chances in whole per cent, from the Democrats' (0 to 1)."""
    D = F.whole(100 * p); return {'D': D, 'R': 100 - D}


def agree(rows_, b, right, miss=None):
    """Whether the race-by-race file adds up to the totals the site publishes: the same races, as many called and the same average miss."""
    n, k = len(rows_), sum(right(r) for r in rows_)
    return n > 0 and (n, k) == (b['races'], b['called']) and (not miss or abs(sum(map(miss, rows_)) / n - b['avg_miss']) < 0.11)


def margin_president(read):
    """The last day before each election, from the back-test tables. The Back-tests tab has the chances to three decimals and rounds the favorite's."""
    T = [r for r in F.table(read('the-margin', 'data/backtest.csv')) if int(r['days']) == 1]; S = F.table(read('the-margin', 'data/backtest_states.csv')); out = {}
    for r in T:
        y = int(r['year']); p = round(float(r['p_dem']), 3); st = [s for s in S if int(s['year']) == y]
        a = {'chance': two(p) if p >= 0.5 else {'D': 100 - F.whole(100 * (1 - p)), 'R': F.whole(100 * (1 - p))}, 'vote': float(r['national']), 'ev': int(round(float(r['ev_median']))),
             'ev_range': [float(r['ev_lo']), float(r['ev_hi'])], 'places': {s['state'].replace('-', ''): {'said': round(float(s['mean']), 2), 'p': 100 * float(s['p_dem']), 'lo': float(s['lo']), 'hi': float(s['hi'])} for s in st}}
        out[y] = (a, {'winner': WINNER[y], 'vote': float(r['national_actual']), 'ev': int(r['ev_actual']),
                      'places': {s['state'].replace('-', ''): {'was': round(float(s['actual']), 2), 'won': 'D' if float(s['actual']) > 50 else 'R'} for s in st}})
    return out


def tipping_point(read):
    """The Archive tab's figures: the average of the two models, state by state, and each model's own. Maine and Nebraska are counted whole there."""
    A = F.script(read('tipping-point', 'docs/archive.js'), 'ARCHIVE')['years']; out = {}; chance = lambda n: (lambda p, t: {'D': F.whole(100 * p), 'R': F.whole(100 * (1 - p - t))})(n['pDemWin'], n.get('pTie') or 0)
    for y, Y in A.items():
        n = Y['nat']['bt']
        a = {'chance': chance(n), 'vote': n['fc'], 'ev': n['demEV'],
             'places': {s: {'said': q['bt']['fc'], 'p': 100 * q['bt']['pDem'], 'lo': q['bt']['lo'], 'hi': q['bt']['hi']} for s, q in Y['states'].items() if 'bt' in q},
             'parts': {k: {'vote': Y['nat'][m]['fc'], 'places': {s: {'said': q[m]['fc']} for s, q in Y['states'].items() if m in q}} for k, m in F.PARTS.items()}}
        real = Y.get('wholeEV') or Y['realEV']
        out[int(y)] = (a, {'winner': WINNER[int(y)], 'vote': Y['natActual'], 'ev': real['dem'],
                           'places': {s: {'was': q['share'], 'won': 'D' if q['share'] > 50 else 'R'} for s, q in Y['states'].items()}})
    # 2024 is put together on the page, from the average's own file and what the authors of the two models published
    B = F.script(read('tipping-point', 'docs/backtest2024.js'), 'BACKTEST_2024'); n, long = B['national'], B['desartPub']; data = read('tipping-point', 'docs/data.js')
    N, R = F.script(data, 'NATIONAL_2024'), {r['abbr']: r for r in F.script(data, 'RESULTS_2024') if len(r['abbr']) == 2}
    a = {'chance': chance(n), 'vote': n['fc'], 'ev': n['demEV'], 'places': {s: {'said': q['fc'], 'p': 100 * q['pDem'], 'lo': q['lo'], 'hi': q['hi']} for s, q in B['states'].items() if s in R},
         'parts': {'approval': {'vote': N['fc'], 'places': {s: {'said': r['fc']} for s, r in R.items()}}, 'long': {'vote': long['national']['fc'], 'places': {s: {'said': q['fc']} for s, q in long['states'].items() if s in R}}}}
    out[2024] = (a, {'winner': 'R', 'vote': 100 * N['dem'] / (N['dem'] + N['rep']), 'ev': 226, 'places': {s: {'was': r['share'], 'won': 'D' if r['share'] > 50 else 'R'} for s, r in R.items()}})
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
        d = party == 'D'; f = lambda v, of=100: v if d else round(of - v, 1); c = F.whole(100 * p)
        out[y] = ({'chance': {'D': f(c), 'R': 100 - f(c)}, 'vote': f(vote), 'ev': f(ev, 538)},
                  {'winner': 'D' if won == d else 'R', 'vote': f(was), 'ev': f(ev_was, 538)})
    return out


def second_chance(read):
    """The chance and the vote it gives each past election right before the vote, going by only the elections before that one."""
    out = {}; other = {'D': 'R', 'R': 'D'}
    for x in json.loads(read('second-chance', 'docs/data.json'))['past']: out[x['year']] = ({'chance': {x['call']: x['chance'], other[x['call']]: 100 - x['chance']}, 'vote': x['vote']}, {'winner': x['won'], 'vote': x['was']})
    return out


def margin_senate(read):
    B = json.loads(read('the-margin', 'docs/api/senate.json'))['backtests']['by_year']; R = F.table(read('the-margin', 'data/senate/backtest_races.csv')); out = {}
    for b in (x for x in B if x['days'] == 1):
        q = [r for r in R if int(r['year']) == b['year']]; key = lambda r: r['state'] + ('*' if r['special'] == 'True' else '')
        off = len(q) > 0 and not agree(q, b, lambda r: (float(r['p']) > 0.5) == (float(r['result']) > 0), lambda r: abs(float(r['margin']) - float(r['result']))); q = [] if off else q
        out[b['year']] = ({'chance': two(b['p_dem_control']), 'seats': b['caucus_mean'], 'seats_range': [b['caucus_low'], b['caucus_high']],
                           'places': {key(r): {'said': float(r['margin']), 'p': 100 * float(r['p'])} for r in q}},
                          {'winner': 'D' if b['dem_won_control'] else 'R', 'seats': b['caucus_actual'], 'places': {key(r): {'was': float(r['result']), 'won': 'D' if float(r['result']) > 0 else 'R'} for r in q}},
                          {'right': b['called'], 'of': b['races'], 'miss': b['avg_miss'], 'off': off})
    return out


def margin_house(read):
    B = json.loads(read('the-margin', 'data/house/backtest.json')); R = F.table(read('the-margin', 'data/house/backtest_districts.csv')); out = {}; day1 = lambda q: [x for x in q if x['days'] == 1]
    for b in day1(B['rows']) + [dict(x, year=int(y)) for y, t in B.get('tests', {}).items() for x in day1(t['rows'])]:
        y = b['year']; q = [r for r in R if int(r['year']) == y]
        off = len(q) > 0 and not agree(q, b, lambda r: (float(r['p']) > 0.5) == (r['winner'] == 'D')); q = [] if off else q
        a = {'chance': two(b['p_majority']), 'seats': b['seats_mid'], 'seats_range': [b['low80'], b['high80']],
             'places': {f"{r['state']}-{'AL' if r['district'] == '0' else r['district']}": {'said': float(r['margin']), 'p': 100 * float(r['p'])} for r in q}}
        w = {'winner': 'D' if b['actual'] >= 218 else 'R', 'seats': int(b['actual']),
             'places': {f"{r['state']}-{'AL' if r['district'] == '0' else r['district']}": {'was': num(r['result']), 'won': r['winner']} for r in q}}
        out[y] = (a, w, {'right': b['called'], 'of': b['races'], 'off': off})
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
         'tipping-point/president': tipping_point, 'misery-and-momentum/president': misery, 'two-pillars/president': two_pillars,
         'second-chance/president': second_chance}


def tests(read, keep=5, last=None, say=print):
    """{'the-margin/president': {2008: marked, ...}}: the last five elections of each kind before the ones graded here, marked. One whose site
    cannot be read stays as it was."""
    from . import grade as G
    out = dict(last or {})
    for k, f in TESTS.items():
        try:
            office = k.split('/')[1]; got = {}
            for y, t in sorted((y, t) for y, t in f(read).items() if y < FIRST)[-keep:]:
                m = M.mark(office, t[0], t[1])
                if len(t) > 2 and t[2].get('off'): say(f'::warning::practice {k} {y}: the list of races does not add up to the totals, so it is left out')
                if len(t) > 2 and not m['places']:                   # totals only, as The Margin gives its 2026 House test
                    n, name = t[2], 'districts' if office == 'house' else 'races'; m['lines'].append({'m': name, 'right': n['right'], 'of': n['of'], 'g': G.letter(name, 100 * n['right'] / n['of'])})
                    if n.get('miss') is not None: m['lines'].append({'m': 'race_miss', 'off': M.r1(n['miss']), 'g': G.letter('race_miss', n['miss'])})
                    m['grade'], m['points'] = G.average([l['g'] for l in m['lines']])
                got[str(y)] = m
            F.need(len(got) == keep, f'{len(got)} elections'); out[k] = got
        except (F.Bad, KeyError, TypeError, ValueError, StopIteration) as e: say(f'::warning::practice {k}: kept as it was ({type(e).__name__}: {e})')
    return out
