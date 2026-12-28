"""Reads what the six sites publish and puts every forecast into one shape (mark.py describes it). The page reads the forecasts as they stand
in the same way by itself (docs/live.js); tests/live_check.js holds the two to the same answers.

A number here is the number on the site's own page: the same field, worked out and rounded the same way. A site that shows the average of its
simulations is read for the average, not the middle one; one that leaves ties out of its chances is read without them. A number the page prints
with a decimal is kept as the site gives it and rounded once, when it is printed (mark.r1).

read(path) is given by the caller, so the same code runs on the live repositories (web()) and on copies on disk (folder()).
A site that cannot be read, or whose file does not add up, raises Bad; the caller keeps its last good answer.
"""
import csv, datetime as dt, html, io, json, math, os, re, time, urllib.error, urllib.request
from zoneinfo import ZoneInfo

RAW = 'https://raw.githubusercontent.com/KA82205/{repo}/{ref}/{path}'
API = 'https://api.github.com/repos/KA82205/{repo}/contents/{path}?ref={ref}'
COMMITS = 'https://api.github.com/repos/KA82205/{repo}/commits?sha=main&until={when}&per_page=1'
UA = {'User-Agent': 'forecast-report-card (github.com/KA82205/forecast-report-card)'}


class Bad(Exception):
    pass


def fetch(url, what, tries=3):
    err, head = None, dict(UA)
    if 'api.github.com' in url and os.environ.get('GITHUB_TOKEN'): head['Authorization'] = 'Bearer ' + os.environ['GITHUB_TOKEN']
    if '/contents/' in url: head['Accept'] = 'application/vnd.github.raw+json'          # the file itself
    for n in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=head), timeout=60) as r: return r.read().decode('utf-8')
        except Exception as e:                                   # noqa: BLE001 - tried again, then reported
            err = e
            if isinstance(e, urllib.error.HTTPError) and e.code == 404: break
            time.sleep(4 * (n + 1))
    raise Bad(f'{what} could not be read ({err})')


def file(repo, ref, path, what):
    """One file of a site's repository: from GitHub's file server, or by way of its API when that server has a bad minute."""
    try: return fetch(RAW.format(repo=repo, ref=ref, path=path), what)
    except Bad as first:
        try: return fetch(API.format(repo=repo, ref=ref, path=path), what)
        except Bad: raise first


def web(repo, path):
    return file(repo, 'main', path, f'{repo}/{path}')


def web_at(when):
    """The sites' files as they stood at a moment (an aware datetime), from the history of their repositories. read.commits says which
    version of each site that was."""
    commits = {}; stamp = when.astimezone(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    def read(repo, path):
        if repo not in commits:
            try: commits[repo] = json.loads(fetch(COMMITS.format(repo=repo, when=stamp), f'the history of {repo}'))[0]['sha']
            except (ValueError, LookupError, TypeError) as e: raise Bad(f'the history of {repo} could not be read ({e})')
        return file(repo, commits[repo], path, f'{repo}/{path} at {stamp}')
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
    return 100 * p


def whole(v):
    """To a whole number as the sites' pages do it, with a half going up (JavaScript's Math.round)."""
    return math.floor(v + 0.5)


def sure(p):
    """A chance in whole per cent, never nought or a hundred: how The Margin's Senate and House pages show theirs."""
    return min(99, max(1, whole(pct(p))))


def _states(rows, key, said, p, lo=None, hi=None):
    out = {}
    for s in rows:
        v = {'said': float(s[said]), 'p': pct(s[p])}
        need(0 < v['said'] < 100, f'{s[key]}: a share of {v["said"]}')
        if lo and s.get(lo) is not None: v['lo'], v['hi'] = float(s[lo]), float(s[hi])
        out[s[key].replace('-', '')] = v
    need(len(out) >= 51, f'only {len(out)} states')
    return out


# ------------------------------------------------------------------------------------------------ the forecasts as they stand
def margin_president(read):
    """The Presidency tab: the chance of winning outright, out of the simulations that are not a tie, and the average vote and electoral votes."""
    d = json.loads(read('the-margin', 'docs/api/forecast.json')); p, r = d['p_dem'], d['p_rep']; need(0.98 < p + r + (d.get('p_tie') or 0) < 1.02, 'the chances do not add up')
    D = whole(100 * (p / (p + r))); n = d.get('national_from_states') or {'mean': d['national'], 'lo': d['national_lo'], 'hi': d['national_hi']}
    return {'as_of': d['as_of'], 'chance': {'D': D, 'R': 100 - D}, 'vote': n['mean'], 'vote_range': [n['lo'], n['hi']], 'ev': whole(d['ev_mean']), 'ev_range': [int(d['ev_lo']), int(d['ev_hi'])],
            'places': _states(d['states'], 'state', 'mean', 'p_dem', 'lo', 'hi')}


def _races(rows, key, names=False):
    out = {}
    for r in rows:
        v = out[key(r)] = {'said': float(r['margin']), 'p': pct(r['p_dem']), 'lo': r.get('low80'), 'hi': r.get('high80')}
        if names and r.get('dem'): v['dem'] = r['dem']                  # who is on the Democratic side, which can be an independent
    return out


def margin_senate(read):
    d = json.loads(read('the-margin', 'docs/api/senate.json')); s = d['summary']; D = sure(s['p_dem_control'])
    a = {'as_of': d['as_of'], 'election': d['election'], 'chance': {'D': D, 'R': 100 - D}, 'seats': whole(s['dem_caucus_mean']), 'seats_range': [s['low80'], s['high80']],
         'not_up': d['chamber_now']['dem_not_up'], 'places': _races(d['races'], lambda r: r['state'] + ('*' if r['special'] else ''), names=True)}
    need(30 <= len(a['places']) <= 40, f'{len(a["places"])} Senate races')
    return a


def margin_house(read):
    d = json.loads(read('the-margin', 'docs/api/house.json')); s = d['summary']; p = s['p_dem_majority']; D = sure(p) if p >= 0.5 else 100 - sure(1 - p)          # it gives the chance of the side ahead
    a = {'as_of': d['as_of'], 'election': d['election'], 'chance': {'D': D, 'R': 100 - D}, 'seats': whole(s['dem_seats_mean']), 'seats_range': [s['low80'], s['high80']],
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
        out[y] = {'as_of': d['as_of'], 'election': last, 'seats': whole(sum(v['p'] for v in pl.values()) / 100), 'places': pl}
    need(out, 'no governor races')
    return out


def tipping_point(read, now=None):
    """The final forecast (forecast.js, empty until it is posted) and until then the Nowcast. 'due' is the day the final one comes out: the site shows it
    from nine in the morning, Eastern, so if now is before that it is still the Nowcast. 'parts' is what each of the two models says on its own."""
    due = json.loads(read('tipping-point', 'pipeline/config.json'))['election']['publish_day']; final = script(read('tipping-point', 'docs/forecast.js'), 'FORECAST')
    if now and now < dt.datetime.combine(dt.date.fromisoformat(due), dt.time(9), ZoneInfo('America/New_York')): final = None
    d = final or script(read('tipping-point', 'docs/nowcast.js'), 'NOWCAST'); s = d['summary']; D, tie = whole(pct(s['pDemWin'])), whole(pct(s.get('pTie') or 0))
    a = {'as_of': (d.get('updated') or d['published']) if final else d['as_of'], 'chance': {'D': D, 'R': 100 - D - tie, 'tie': tie}, 'vote': s['demPopular'],
         'ev': int(s['demEvPoint']), 'places': _states(d['states'], 'abbr', 'demShare', 'pDem'), 'final': bool(final), 'due': due}
    need(0 < a['vote'] < 100, f'a vote of {a["vote"]}')
    parts = {k: {'vote': d['models'][m]['demPopular'], 'places': {r['abbr'].replace('-', ''): {'said': r[m]} for r in d['states'] if r.get(m) is not None}}
             for k, m in PARTS.items() if (d.get('models') or {}).get(m)}
    if len(parts) == 2 and all(len(q['places']) >= 51 for q in parts.values()): a['parts'] = parts
    return a


def misery(read):
    """The call as it stands, or the official one once it is made; 'due' is when."""
    d = json.loads(read('misery-and-momentum', 'docs/data/forecast_2028.json')); o = d.get('official') or {}; made = o.get('made')
    call = (made or d).get('call'); need(call in ('D', 'R'), 'no call')
    return {'as_of': d['day'], 'call': call, 'final': bool(made), 'due': o['at']}


def two_pillars(read):
    d = json.loads(read('two-pillars', 'docs/data.json')); c = d['chance']; need(c['D'] + c['R'] == 100, 'the chances do not add up'); p = d['pillars']
    return {'as_of': d['date'], 'chance': {'D': c['D'], 'R': c['R']}, 'vote': d['vote']['D'], 'ev': d['votes']['D'],
            'pillars': {k: {'chance': round(100 * p[k]['chance'], 1), 'known': p[k]['known']} for k in ('party', 'jobs')}}


def second_chance(read):
    d = json.loads(read('second-chance', 'docs/data.json')); c = d['chance']; need(c['D'] + c['R'] == 100, 'the chances do not add up')
    return {'as_of': d['date'], 'chance': {'D': c['D'], 'R': c['R']}, 'vote': d['vote']['D']}


PARTS = {'approval': 'enns', 'long': 'desart'}          # Tipping Point's two models, by the names its files give them
LOGOS = {'the-margin': 'docs/logo.svg', 'tipping-point': 'docs/favicon.svg', 'misery-and-momentum': 'docs/favicon.svg', 'two-pillars': 'docs/favicon.svg', 'second-chance': 'docs/favicon.svg', 'mh370-crowd-forecast': 'docs/favicon.svg'}


def looks(read, repo):
    """(name, logo): what a site calls itself, from its page's title, and its logo as an SVG."""
    m = re.search(r'<title>([^<]+)</title>', read(repo, 'docs/index.html')); name = re.split(r'\s*[:|]\s', html.unescape(m[1]))[0].strip() if m else ''
    need(3 <= len(name) <= 40, f'the page calls itself "{name}"'); logo = read(repo, LOGOS[repo])
    need(logo.lstrip().startswith('<svg') and 'viewBox' in logo and len(logo) < 30000 and not re.search(r'<script|<image|https?://(?!www\.w3\.org)', logo), 'the logo is not a plain drawing')
    return name, logo


CURRENT = {'the-margin/president': margin_president, 'the-margin/senate': margin_senate, 'the-margin/house': margin_house,
           'tipping-point/president': tipping_point, 'misery-and-momentum/president': misery, 'two-pillars/president': two_pillars, 'second-chance/president': second_chance}


def current(read, last=None, say=print, now=None):
    """Every forecast as it stands today: {'the-margin/president': answer, ..., 'the-margin/governor/2028': answer}. One that cannot
    be read keeps its last good answer. now is the time to read them as of, where a site goes by the clock."""
    out = dict(last or {})
    for k, f in CURRENT.items():
        try: out[k] = f(read, now) if f is tipping_point else f(read)
        except (Bad, KeyError, TypeError, ValueError, StopIteration) as e: say(f'::warning::{k}: kept the last answer ({type(e).__name__}: {e})')
    try:
        for y, a in margin_governor(read).items(): out[f'the-margin/governor/{y}'] = a
    except (Bad, KeyError, TypeError, ValueError) as e: say(f'::warning::the-margin/governor: kept the last answer ({type(e).__name__}: {e})')
    return out
