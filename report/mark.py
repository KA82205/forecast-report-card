"""Marks one forecast of one election against what happened.

A forecast ("answer") and a result have the same shape whoever made them, so a practice test from 2016 and the real test of
2028 go through the same code. Everything is counted from the Democratic side, only because one side has to be the plus side:

    president   answer {'chance': {'D', 'R', 'tie'}, 'vote', 'vote_range', 'ev', 'ev_range', 'places': {state: {'said', 'p', 'lo', 'hi'}}}
                result {'winner', 'vote', 'ev', 'places': {state: {'was', 'won'}}}
                shares are the Democrats' part of the two-party vote, in per cent
    senate      answer {'chance', 'seats', 'seats_range', 'places': {race: {'said', 'p', 'lo', 'hi'}}}
    house       result {'winner', 'seats', 'places': {race: {'was', 'won'}}}
    governor    'said' and 'was' are margins, Democrat minus Republican, in points; 'was' is None for a race that was not
                between the two parties, which then counts as called or missed but not toward the average miss
    a call      answer {'call': 'D' or 'R'}: a forecast that names a winner and gives no odds is simply right or wrong
    parts       answer {'parts': {name: answer}}: the models a forecast averages, each marked on its own beside it

mark() returns {'lines': [...], 'grade', 'points', 'places': {...}, 'wrong': [...], 'ranges': {...}}. A line is one mark: its measure ('m',
a name in grade.SCALE), what was said, what happened, how far off and the letter ('g').
"""
import math
from decimal import ROUND_HALF_UP, Decimal

from . import grade as G

STATES50 = ('AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT '
            'VA WA WV WI WY').split()


def side(p):
    """The side a Democratic chance or share of p per cent favors; None for an exact tie."""
    return 'D' if p > 50 else 'R' if p < 50 else None


def r1(v):
    """To one decimal as a web page prints it (JavaScript's toFixed): the nearest to the number as the computer holds it, a true half away from nought."""
    return None if v is None else float(Decimal(v).quantize(Decimal('0.1'), ROUND_HALF_UP)) + 0.0


def _chance(m, a, won):
    """The mark for a chance: how much of it was on the side that won. The side named is the likelier one."""
    c = a['chance']; ahead = 'D' if c['D'] > c['R'] else 'R' if c['R'] > c['D'] else None
    return {'m': 'chance', 'about': m, 'side': ahead, 'p': max(c['D'], c['R']), 'won': won, 'got': c[won], 'right': ahead == won, 'g': G.letter('chance', c[won])}


def _miss(m, said, was, whole=False):
    """A miss. Votes and seats are whole numbers. Shares of the vote are told apart before either is rounded, as the sites do it, so the miss can be
    a tenth away from the gap between the two numbers printed; a gap of 0.05 that the computer holds as a hair less counts as 0.1."""
    if whole: said, was = (int(math.floor(v + 0.5)) for v in (said, was))
    off = abs(said - was) if whole else r1(abs(said - was) + 1e-9)
    return {'m': m, 'said': said, 'was': was, 'off': off, 'g': G.letter(m, off)}


def _inside(rng, was, whole=False):
    f = (lambda v: int(math.floor(v + 0.5))) if whole else r1
    return None if not rng or was is None or rng[0] is None else {'lo': f(rng[0]), 'hi': f(rng[1]), 'in': bool(rng[0] - 1e-9 <= was <= rng[1] + 1e-9)}


def _places(kind, answer, result, only=None):
    """Every state or race on its own: said, was, off, its letter and whether the right side was picked."""
    out = {}
    for k, w in (result.get('places') or {}).items():
        a = (answer.get('places') or {}).get(k)
        if not a or (only and k not in only) or w.get('won') not in ('D', 'R', 'I'): continue
        p = a.get('p'); pick = side(p if p is not None and p != 50 else (a['said'] if kind == 'state' else 50 + a['said'] / 2))
        was = w.get('was'); right = pick == ('D' if w['won'] == 'I' else w['won'])
        q = {'said': a['said'], 'was': was, 'won': w['won'], 'p': r1(p), 'right': right}
        if was is not None:
            q['off'] = r1(abs(q['said'] - q['was'])); q['g'] = G.letter_one(kind, q['off'], right)
            if a.get('lo') is not None: q['in'] = bool(a['lo'] - 1e-9 <= was <= a['hi'] + 1e-9)
        out[k] = q
    return out


def _over(places):
    """The average miss, toward which side it leaned, and how many results fell inside their ranges."""
    q = [x for x in places.values() if x.get('was') is not None]
    if not q: return None
    lean = sum(x['said'] - x['was'] for x in q) / len(q)
    rng = [x for x in q if 'in' in x]
    return {'n': len(q), 'miss': sum(abs(x['said'] - x['was']) for x in q) / len(q), 'lean': r1(lean), 'in': sum(x['in'] for x in rng) if rng else None, 'of': len(rng) or None}


def mark(office, answer, result):
    lines, places, ranges, extra = [], {}, {}, {}
    if 'call' in answer and result.get('winner') in ('D', 'R'):
        ok = answer['call'] == result['winner']
        lines.append({'m': 'call', 'about': 'president', 'side': answer['call'], 'won': result['winner'], 'right': ok, 'g': 'A+' if ok else 'F'})
    if answer.get('chance') and result.get('winner') in ('D', 'R'):
        lines.append(_chance(office, answer, result['winner']))
    if office == 'president':
        if answer.get('vote') is not None and result.get('vote') is not None:
            lines.append(_miss('vote', answer['vote'], result['vote'])); ranges['vote'] = _inside(answer.get('vote_range'), result['vote'])
        if answer.get('ev') is not None and result.get('ev') is not None:
            lines.append(_miss('ev', answer['ev'], result['ev'], True)); ranges['ev'] = _inside(answer.get('ev_range'), result['ev'], True)
        places = _places('state', answer, result); st = {k: v for k, v in places.items() if k in STATES50}
        if len(st) == 50:
            right = sum(v['right'] for v in st.values()); o = _over(st)
            lines.append({'m': 'states', 'right': right, 'of': 50, 'g': G.letter('states', 2 * right)})
            lines.append({'m': 'state_miss', 'off': r1(o['miss']), 'g': G.letter('state_miss', r1(o['miss']))}); extra = o
    else:
        if answer.get('seats') is not None and result.get('seats') is not None:
            lines.append(_miss('house_seats' if office == 'house' else 'seats', answer['seats'], result['seats'], True)); ranges['seats'] = _inside(answer.get('seats_range'), result['seats'], True)
        places = _places('race', answer, result)
        if office == 'house': places = {k: v for k, v in places.items() if v['was'] is not None}      # only districts both parties ran in
        if places:
            right, n = sum(v['right'] for v in places.values()), len(places); o = _over(places); m = 'districts' if office == 'house' else 'races'
            lines.append({'m': m, 'right': right, 'of': n, 'g': G.letter(m, 100 * right / n)})
            if o:
                k = 'governor_miss' if office == 'governor' else 'race_miss'
                lines.append({'m': k, 'off': r1(o['miss']), 'g': G.letter(k, r1(o['miss']))}); extra = o
    got = G.average([l['g'] for l in lines])
    out = {'lines': lines, 'grade': got[0] if got else None, 'points': got[1] if got else None, 'places': places,
           'wrong': sorted(k for k, v in places.items() if not v['right']), 'ranges': {k: v for k, v in ranges.items() if v}}
    if extra: out['lean'] = extra['lean']; out['inside'] = [extra['in'], extra['of']] if extra['of'] else None
    if answer.get('parts'):                                              # the models inside a forecast, on what every one of them gives: the vote and the states
        out['parts'] = {k: {q: v for q, v in mark(office, a, result).items() if q in ('lines', 'grade', 'points', 'wrong', 'lean')} for k, a in answer['parts'].items()}
    return out
