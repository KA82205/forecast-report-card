"""Reads what the five sites publish and puts every forecast into one shape (mark.py describes it).

read(path) is given by the caller, so the same code runs on the live repositories (web()) and on copies on disk (folder()).
A site that cannot be read, or whose file does not add up, raises Bad; the caller keeps its last good answer.
"""
import csv, datetime as dt, io, json, os, re, time, urllib.request

RAW = 'https://raw.githubusercontent.com/KA82205/{repo}/{ref}/{path}'
COMMITS = 'https://api.github.com/repos/KA82205/{repo}/commits?sha=main&until={when}&per_page=1'
UA = {'User-Agent': 'forecast-report-card (github.com/KA82205/forecast-report-card)'}


class Bad(Exception):
    pass


def fetch(url, what, tries=3):
    err, head = None, dict(UA)
    if 'api.github.com' in url and os.environ.get('GITHUB_TOKEN'): head['Authorization'] = 'Bearer ' + os.environ['GITHUB_TOKEN']
    for n in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=head), timeout=60) as r: return r.read().decode('utf-8')
        except Exception as e:                                   # noqa: BLE001 - tried again, then reported
            err = e; time.sleep(4 * (n + 1))
    raise Bad(f'{what} could not be read ({err})')


def web(repo, path):
    return fetch(RAW.format(repo=repo, ref='main', path=path), f'{repo}/{path}')


def web_at(when):
    """The sites' files as they stood at a moment (an aware datetime), from the history of their repositories. read.commits says which
    version of each site that was."""
    commits = {}; stamp = when.astimezone(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    def read(repo, path):
        if repo not in commits:
            try: commits[repo] = json.loads(fetch(COMMITS.format(repo=repo, when=stamp), f'the history of {repo}'))[0]['sha']
            except (ValueError, LookupError, TypeError) as e: raise Bad(f'the history of {repo} could not be read ({e})')
        return fetch(RAW.format(repo=repo, ref=commits[repo], path=path), f'{repo}/{path} at {stamp}')
    read.commits = commits
    return read


def folder(root):
    def read(repo, path):
        try:
            with open(os.path.join(root, repo, path), encoding='utf-8') as f: return f.read()
        except OSError as e: raise Bad(f'{repo}/{path}: {e}')
    return read


def script(text, name):
    """The object a data file such as nowcast.js gives to window.NAME."""
    m = re.search(r'window\.' + name + r'\s*=\s*', text)
    if not m: raise Bad(f'no window.{name} in the file')
    try: return json.JSONDecoder().raw_decode(text, m.end())[0]
    except ValueError as e: raise Bad(f'window.{name} could not be read ({e})')


def table(text):
    return list(csv.DictReader(io.StringIO(text)))


def need(ok, why):
    if not ok: raise Bad(why)


def pct(p):
    need(isinstance(p, (int, float)) and -1e-9 <= p <= 1 + 1e-9, f'a chance outside 0 to 1: {p}')
    return round(100 * p, 2)


def _states(rows, key, said, p, lo=None, hi=None):
    out = {}
    for s in rows:
        v = {'said': round(float(s[said]), 2), 'p': pct(s[p])}
        need(0 < v['said'] < 100, f'{s[key]}: a share of {v["said"]}')
        if lo and s.get(lo) is not None: v['lo'], v['hi'] = round(float(s[lo]), 2), round(float(s[hi]), 2)
        out[s[key].replace('-', '')] = v
    need(len(out) >= 51, f'only {len(out)} states')
    return out


# ------------------------------------------------------------------------------------------------ the forecasts as they stand
def margin_president(read):
    d = json.loads(read('the-margin', 'docs/api/forecast.json'))
    a = {'as_of': d['as_of'], 'chance': {'D': pct(d['p_dem']), 'R': pct(d['p_rep']), 'tie': pct(d.get('p_tie') or 0)}, 'vote': round(d['national'], 2),
         'vote_range': [round(d['national_lo'], 2), round(d['national_hi'], 2)], 'ev': int(round(d['ev_median'])), 'ev_range': [int(d['ev_lo']), int(d['ev_hi'])],
         'places': _states(d['states'], 'state', 'mean', 'p_dem', 'lo', 'hi')}
    need(98 < sum(a['chance'].values()) < 102, 'the chances do not add up')
    return a


def _races(rows, key, names=False):
    out = {}
    for r in rows:
        v = out[key(r)] = {'said': round(float(r['margin']), 2), 'p': pct(r['p_dem']), 'lo': r.get('low80'), 'hi': r.get('high80')}
        if names and r.get('dem'): v['dem'] = r['dem']                  # who is on the Democratic side, which can be an independent
    return out


def margin_senate(read):
    d = json.loads(read('the-margin', 'docs/api/senate.json')); s = d['summary']; p = pct(s['p_dem_control'])
    a = {'as_of': d['as_of'], 'election': d['election'], 'chance': {'D': p, 'R': round(100 - p, 2)}, 'seats': int(round(s['dem_caucus_median'])), 'seats_range': [s['low80'], s['high80']],
         'not_up': d['chamber_now']['dem_not_up'], 'places': _races(d['races'], lambda r: r['state'] + ('*' if r['special'] else ''), names=True)}
    need(30 <= len(a['places']) <= 40, f'{len(a["places"])} Senate races')
    return a


def margin_house(read):
    d = json.loads(read('the-margin', 'docs/api/house.json')); s = d['summary']; p = pct(s['p_dem_majority'])
    a = {'as_of': d['as_of'], 'election': d['election'], 'chance': {'D': p, 'R': round(100 - p, 2)}, 'seats': int(round(s['dem_seats_median'])), 'seats_range': [s['low80'], s['high80']],
         'places': _races(d['districts'], lambda r: f"{r['state']}-{r['district'] or 'AL'}")}
    need(len(a['places']) == 435, f'{len(a["places"])} House districts')
    return a


def margin_governor(read):
    """The governors' races, by election year: {2027: answer, 2028: answer}. 'seats' is how many of that year's races the Democrats
    are expected to win, the chances added up."""
    d = json.loads(read('the-margin', 'docs/api/governor.json')); out = {}
    for y in sorted({r['year'] for r in d['races']}):
        rows = [r for r in d['races'] if r['year'] == y]; key = lambda r: r['state'] + ('*' if r['special'] else ''); pl = _races(rows, key); last = max(r['election'] for r in rows)
        for r in rows:
            if r['election'] != last: pl[key(r)]['day'] = r['election']
        out[y] = {'as_of': d['as_of'], 'election': last, 'seats': int(round(sum(v['p'] for v in pl.values()) / 100)), 'places': pl}
    need(out, 'no governor races')
    return out


def tipping_point(read):
    """The final forecast (forecast.js, empty until it is posted on August 6, 2028) and until then the Nowcast. 'parts' is what each of the
    two models it averages says on its own."""
    final = script(read('tipping-point', 'docs/forecast.js'), 'FORECAST'); d = final or script(read('tipping-point', 'docs/nowcast.js'), 'NOWCAST')
    s = d['summary']; p, t = pct(s['pDemWin']), pct(s.get('pTie') or 0)
    a = {'as_of': (d.get('updated') or d['published']) if final else d['as_of'], 'chance': {'D': p, 'R': round(100 - p - t, 2), 'tie': t}, 'vote': round(s['demPopular'], 2),
         'ev': int(s['demEvPoint']), 'places': _states(d['states'], 'abbr', 'demShare', 'pDem'), 'final': bool(final)}
    parts = {k: {'vote': round(d['models'][m]['demPopular'], 2), 'places': {r['abbr'].replace('-', ''): {'said': round(r[m], 2)} for r in d['states'] if r.get(m) is not None}}
             for k, m in PARTS.items() if (d.get('models') or {}).get(m)}
    if len(parts) == 2 and all(len(q['places']) >= 51 for q in parts.values()): a['parts'] = parts
    return a


def misery(read):
    d = json.loads(read('misery-and-momentum', 'docs/data/forecast_2028.json')); made = (d.get('official') or {}).get('made')
    call = (made or d).get('call'); need(call in ('D', 'R'), 'no call')
    return {'as_of': d['day'], 'call': call, 'final': bool(made)}


def two_pillars(read):
    d = json.loads(read('two-pillars', 'docs/data.json')); c = d['chance']; need(c['D'] + c['R'] == 100, 'the chances do not add up'); p = d['pillars']
    return {'as_of': d['date'], 'chance': {'D': float(c['D']), 'R': float(c['R'])}, 'vote': d['vote']['D'], 'ev': d['votes']['D'],
            'pillars': {k: {'chance': round(100 * p[k]['chance'], 1), 'known': p[k]['known']} for k in ('party', 'jobs')}}


PARTS = {'approval': 'enns', 'long': 'desart'}          # Tipping Point's two models, by the names its files give them
CURRENT = {'the-margin/president': margin_president, 'the-margin/senate': margin_senate, 'the-margin/house': margin_house,
           'tipping-point/president': tipping_point, 'misery-and-momentum/president': misery, 'two-pillars/president': two_pillars}


def current(read, last=None, say=print):
    """Every forecast as it stands today: {'the-margin/president': answer, ..., 'the-margin/governor/2028': answer}. One that cannot
    be read keeps its last good answer."""
    out = dict(last or {})
    for k, f in CURRENT.items():
        try: out[k] = f(read)
        except (Bad, KeyError, TypeError, ValueError, StopIteration) as e: say(f'::warning::{k}: kept the last answer ({type(e).__name__}: {e})')
    try:
        for y, a in margin_governor(read).items(): out[f'the-margin/governor/{y}'] = a
    except (Bad, KeyError, TypeError, ValueError) as e: say(f'::warning::the-margin/governor: kept the last answer ({type(e).__name__}: {e})')
    return out
