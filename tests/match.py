"""Opens the report card and the six sites in a browser, as a visitor would, and compares every number that they share.

    pip install playwright
    python tests/match.py                                the published pages, in the Chrome this computer has
    python tests/match.py --sites FOLDER --card docs     copies on disk: FOLDER/<repository>/docs for each site
        -v                                               lists every comparison
        --tries 3                                        looks again ten minutes later, twice, before a difference counts: a new version of a
                                                         page takes some minutes to reach everybody

.github/workflows/match.yml runs it once a week. A number that is different is a failure. A page on which a number cannot be found any more is
not: it is listed, and what to look for on it is to be brought up to date here.
"""
import argparse, mimetypes, pathlib, re, sys, time

from playwright.sync_api import sync_playwright

HOST = 'https://ka82205.github.io/'; PARTY = {'D': 'Democrats', 'R': 'Republicans'}; N = r'\d+(?:\.\d+)?'; DATE = r'[A-Z][a-z]+\.? \d+, \d{4}'
num = lambda s: re.search(N, s)[0]
short = lambda s: re.sub(r'^([A-Z][a-z]{2})[a-z]*\.?', r'\1', s)                                    # "December 25, 2026" and "Dec. 25, 2026" are the same day
ahead = lambda d, r, end='': f'{PARTY["D"]} {d}{end}' if float(d) >= float(r) else f'{PARTY["R"]} {r}{end}'
chance = lambda d, r=None: (lambda r: 'A dead heat' if int(d) == int(r) else f'{PARTY["D"]}, {d}% chance' if int(d) > int(r) else f'{PARTY["R"]}, {r}% chance')(100 - int(d) if r is None else r)
names = lambda s: sorted(re.split(r', | and ', s))


class Browser:
    def __init__(self, pw, sites, card):
        self.sites, self.card = sites, card; self.b = pw.chromium.launch(**({} if sites else {'channel': 'chrome'}))
        self.ctx = self.b.new_context(viewport={'width': 1366, 'height': 900}, timezone_id='America/New_York')
        if sites: self.ctx.route('**/*', self.serve)

    def serve(self, route):
        url = re.split('[#?]', route.request.url)[0]
        if not url.startswith(HOST): return route.abort()
        repo, _, rest = url[len(HOST):].partition('/'); p = (self.card if repo == 'forecast-report-card' else self.sites / repo / 'docs') / (rest or 'index.html')
        route.fulfill(status=200, body=p.read_bytes(), headers={'content-type': mimetypes.guess_type(p.name)[0] or 'text/plain'}) if p.is_file() else route.fulfill(status=404, body='')

    def open(self, path, wait=3000):
        p = self.ctx.new_page(); p.goto(HOST + path); p.wait_for_timeout(wait); return p


text = lambda p, sel='body': ' '.join(p.inner_text(sel).split())
texts = lambda p, sel: [' '.join(e.inner_text().split()) for e in p.query_selector_all(sel)]
cells = lambda p, sel: [[' '.join(c.split()) for c in row] for row in p.evaluate('s => [...document.querySelectorAll(s)].map(r => [...r.children].map(c => c.innerText))', sel)]


def turn(p, to, wait=1500):
    p.evaluate('h => { location.hash = h; }', to); p.wait_for_timeout(wait)


def press(p, sel, says, wait=700):
    """Presses the last visible button or link with these words: a page's own tabs stand below the site's."""
    [e for e in p.query_selector_all(sel) if ' '.join(e.inner_text().split()) == says and e.is_visible()][-1].click(); p.wait_for_timeout(wait)


class Card:
    """The report card's page, test by test: what it says to each question, in pencil and in red."""
    def __init__(self, browser): self.p = browser.open('forecast-report-card/', 5000); self.seen = {}; self.errors = []; self.p.on('pageerror', lambda e: self.errors.append(str(e)))

    def has(self, who, test): turn(self.p, who, 200); return self.p.query_selector(f'.test[data-t="{test}"]') is not None

    def __call__(self, who, test):
        """({question: (answer, correction)}, the whole of its text)"""
        k = f'{who}-{test}'
        if k not in self.seen:
            turn(self.p, k, 200); self.p.evaluate("document.querySelectorAll('#paper details').forEach(d => { d.open = true; })")
            q = self.p.evaluate("[...document.querySelectorAll('#paper > .lines > .line')].map(l => [l.querySelector('b').textContent.trim(), l.querySelector('.hand')?.textContent.trim() || '', l.querySelector('.fix')?.textContent.trim() || ''])")
            self.seen[k] = {a: (b, c) for a, b, c in q}, text(self.p, '#paper')
        return self.seen[k]

    def table(self): return {r[0].replace(' wrong', ''): r[1:] for r in cells(self.p, '#paper .list:not(.halves) tbody tr')}


def margin(b, card, same):
    """The Margin as it stands."""
    p = b.open('the-margin/'); d, r = num(text(p, '#top .dn strong')), num(text(p, '#top .rn strong')); q, all_ = card('the-margin', 'president-2028')
    if 'can still change' in all_:
        same('White House', chance(d, r), q['Who wins the White House?'][0]); same('electoral votes', re.sub(rf'({N}) electoral votes on average for (\w+)', r'\2 \1', texts(p, '#keys > div')[0]), q['Electoral votes'][0])
        same('national vote', re.sub(rf'({N}%) (\w+), share.*', r'\2 \1', texts(p, '#pv > div')[0]), q['National vote'][0]); same('date', re.search(DATE, text(p, '#dateline'))[0], re.search(rf'Answers as of ({DATE})', all_)[1])
    for office, id_ in (('senate', 'sn'), ('house', 'hs')):
        turn(p, office); q, all_ = card('the-margin', f'{office}-2028'); name = office.title()
        if 'can still change' not in all_: continue
        d, r = (num(text(p, f'#{id_}-top .{c} strong')) for c in ('dn', 'rn')); k = texts(p, f'#{id_}-keys > div')[0]; c = int(num(k)); c = c if 'Democrats' in k else 100 - c
        same(f'{name} seats', ahead(d, r), q[f'{name} seats'][0]); same(f'{name} control', chance(c), q[f'Who controls the {name}?'][0]); same(f'{name} date', re.search(DATE, text(p, f'#{id_}-date'))[0], re.search(rf'Answers as of ({DATE})', all_)[1])
    turn(p, 'governors'); rows = [' '.join(r) for r in cells(p, '#gv-t tbody tr') if ', 2027' in r[0]]
    for k, (said, _) in card('the-margin', 'governor-2027')[0].items():
        m = re.fullmatch(r'(.+?)Votes (\w+ \d+)', k)
        if not m: continue                                       # locked, or graded
        r = next(r for r in rows if r.startswith(m[1])); x = re.search(r'\b([DR]) >?(\d+)% ([DR]) <?\d+%', r); same(f'{m[1]} governor', f'{PARTY[x[1]]}, {x[2]}% chance', said.replace('over ', '')); same(f'{m[1]} votes', re.search(r'(\w+ \d+), 2027', r)[1], m[2])


def margin_tests(b, card, same):
    """The Margin's Back-tests tab."""
    p = b.open('the-margin/'); turn(p, 'backtests'); half = lambda s: 50.0 if s == 'even' else 50 + float(s[2:]) / 2 * (1 if s[0] == 'D' else -1)
    for y, fav, won, fc, was, off, ev, _, res, ev_off in (r for r in cells(p, '#bt tr') if r[0].isdigit()):
        if not card.has('the-margin', f'president-{y}'): continue
        q, _ = card('the-margin', f'president-{y}'); d, r = ev.split(' to '); a, z = re.match(r'(\d+) to (\d+)', res).groups(); side = int(d) >= 269; vote, gap = q['National vote']; miss = re.search(rf'Off by ({N})', gap)
        same(f'{y} chance', fav + ' chance', q['Who wins the White House?'][0]); same(f'{y} electoral votes', (ahead(d, r), a if side else z, ev_off), (q['Electoral votes'][0], *re.search(r'got (\d+)\. Off by (\d+)', q['Electoral votes'][1]).groups()))
        same(f'{y} outside its range', '(outside)' in res, 'outside its range' in q['Electoral votes'][1]); said = float(num(vote)); said = 100 - said if vote.startswith('Rep') else said
        # the tab gives margins and the card shares of the vote: half as much, within what rounding hides
        near = lambda theirs, mine: theirs if abs(theirs - mine) < 0.0751 else mine; theirs = (half(fc), float(off) / 2); same(f'{y} national vote and miss, its margins halved', theirs, (near(theirs[0], said), near(theirs[1], float(miss[1] if miss else 0))))
        press(p, 'button, a, label', y, 300); x = re.search(r'States it called wrong on the last day: ([^.]+)\.', text(p, '#yr')); z = re.search(r'Missed ([^.]+)\.', q['States called right'][1]); same(f'{y} states called wrong', [n for n in names(x[1]) if 'district' not in n.lower()] if x else [], names(z[1]) if z else [])
    for tab, office in (('Senate', 'senate'), ('House', 'house'), ('Governors', 'governor')):
        press(p, 'button, a', tab, 1200); id_ = office[0]; last = [r for r in cells(p, f'#{id_}b-26 tbody tr') if r[0] == 'The last day'] if office != 'senate' else []
        rows = cells(p, f'#{id_}b-year tbody tr') + [['2026', *(r[1:5] + ['', r[5]] if office == 'house' else r[1:])] for r in last]
        for r in rows:
            y = r[0]
            if not card.has('the-margin', f'{office}-{y}'): continue
            q, _ = card('the-margin', f'{office}-{y}'); whole = lambda v: int(float(v) + 0.5)
            if office == 'governor':
                called, miss, wins, _, was = r[1:6]; n = int(called.split(' of ')[1]); d, w = whole(wins), int(num(was)); side = d >= n / 2; mine = q['Races won']; got = re.search(r'won (\d+)', mine[1])
                same(f'governors {y}', (f'{PARTY["D" if side else "R"]} {d if side else n - d}', str(w if side else n - w), called, miss), (mine[0], got[1] if got else num(mine[0]), re.search(r'\d+ of \d+', q['Races called right'][1])[0], num(q['Average miss in a race'][1])))
                continue
            (called, miss, seats, _, was, c), of = (r[1:7], 100) if office == 'senate' else ((r[6], None, r[1], r[2], r[3], r[4]), 435); d, w = whole(seats), int(num(was)); side = d >= (50 if of == 100 else 218); mine = q[f'{tab} seats']; got = re.search(r'got (\d+)', mine[1])
            same(f'{tab} {y}', (chance(num(c)), f'{PARTY["D" if side else "R"]} {d if side else of - d}', str(w if side else of - w), called), (q[f'Who controls the {tab}?'][0], mine[0], got[1] if got else num(mine[0]), re.sub(r'(\d+) of (?:the )?(\d+).*', r'\1 of \2', q['Races called right' if miss else 'Districts called right'][1])))
            if miss: same(f'{tab} {y} average miss', miss, num(q['Average miss in a race'][1]))
        if office == 'senate':
            for y, who in re.findall(r'(20\d\d): ([^;.]+)', text(p, '#sb-year-cap')):
                if card.has('the-margin', f'senate-{y}'): same(f'Senate {y} races called wrong', names(who), names(re.search(r'Missed ([^.]+)\.', card('the-margin', f'senate-{y}')[0]['Races called right'][1])[1]))


def tipping_point(b, card, same):
    """Tipping Point as it stands."""
    p = b.open('tipping-point/'); home = text(p); q, all_ = card('tipping-point', 'president-2028')
    if 'can still change' not in all_ and 'final forecast' not in all_: return
    x = re.search(r'(\d+) in 100 Democrat wins in 100 Republican wins (\d+)', home); same('White House', chance(x[1], x[2]), q['Who wins the White House?'][0]); x = re.search(rf'NATIONAL TWO-PARTY VOTE ({N})% Democratic, ({N})% Republican', home); same('national vote', 'Even, 50.0% each' if x[1] == '50.0' else ahead(x[1], x[2], '%'), q['National vote'][0])
    x = re.search(r'ELECTORAL VOTES (\d+) Democratic –(\d+) Republican', home); same('electoral votes', ahead(x[1], x[2]), q['Electoral votes'][0]); x = re.search(rf'(?:Updated|Published) ({DATE})', home); same('date', short(x[1]), short(re.search(rf'Answers as of ({DATE})', all_)[1]))
    x = re.search(rf'due ({DATE})', home)
    if x: same('final forecast due', short(x[1]), short(re.search(rf'comes out on ({DATE})', all_)[1]))
    turn(p, 'models'); same('its two models', re.findall(rf'({N})% Expected Democratic vote', text(p))[:2], [v if w == 'Democrats' else f'{100 - float(v):.1f}' for w, v in re.findall(rf'(Democrats|Republicans) ({N})%', all_.split('The two models')[1])[:2]])


def tipping_point_tests(b, card, same):
    """Tipping Point's Archive tab."""
    p = b.open('tipping-point/#archive')
    for y in [e.get_attribute('data-year24') for e in p.query_selector_all('[data-year24]')]:
        if not card.has('tipping-point', f'president-{y}'): continue
        p.click(f'[data-year24="{y}"]'); p.wait_for_timeout(400); q, all_ = card('tipping-point', f'president-{y}'); mine = card.table(); halves = re.findall(rf'by (?:Enns and colleagues|DeSart) ({N}) (\d+) ({N})', all_)
        for i in range(len(p.query_selector_all('[data-src24]'))):
            p.query_selector_all('[data-src24]')[i].click(); p.wait_for_timeout(300); f = text(p, '#figs-2024'); right, miss, nat, inside = re.match(rf'(\d+)/50 States called .*?({N}) pts Average state miss ({N}) pts National miss.*?(\d+)/50', f).groups()
            if i: same(f'{y} {("approval", "long-range")[i - 1]} model: national miss, states, state miss', (nat, right, miss), halves[i - 1]); continue
            vote, gap = q['National vote']; side = not vote.startswith('Rep'); turn_ = lambda v: v if side else f'{100 - float(v):.1f}'; fc, was = [e.inner_text().strip() for e in p.query_selector_all('#rows-2024 .nat .n')][1:3]; off = re.search(rf'Off by ({N})', gap)
            same(f'{y} national vote, result and miss', (turn_(fc), turn_(was), nat), (num(vote), re.search(rf'got ({N})%', gap)[1], off[1] if off else '0.0')); won = re.search(r'win chance (\S+)', text(p, '#insp-2024'))[1]; c = q['Who wins the White House?']; same(f'{y} chance of the winner', won, (re.search(r'gave them (\d+%)', c[1]) or re.search(r'(\d+%)', c[0]))[1])
            x = re.search(r'ELECTORAL VOTES (\d+) Democratic –(\d+) Republican', text(p)); same(f'{y} electoral votes', ahead(x[1], x[2]), q['Electoral votes'][0]); same(f'{y} states, average miss, inside the range', (right, miss, inside), (num(q['States called right'][1]), num(q['Average miss in a state'][1]), re.search(r'in (\d+) of 50 states', all_)[1]))
            dem = lambda s: float(s[2:-1]) if s[0] == 'D' else round(100 - float(s[2:-1]), 1)
            for row in p.query_selector_all('#rows-2024 .st-row[data-a]:not([data-a=""])'):
                name = row.get_attribute('aria-label').replace('District of Columbia', 'Washington DC'); _, a, w, e = (c.inner_text().strip() for c in row.query_selector_all('.n')); m = mine.get(name)
                same(f'{y} {name}, result and miss', (float(a), float(w), e.lstrip('+−')), m and (dem(m[0]), dem(m[1]), m[2]))


def misery(b, card, same):
    """Misery and Momentum: the call, and its record."""
    p = b.open('misery-and-momentum/'); home = text(p); q, all_ = card('misery-and-momentum', 'president-2028')
    if 'can still change' in all_:
        same('the call', re.search(r'(Democrats|Republicans) (?:are )?favored for 2028', home)[1], q['Who wins the White House?'][0]); same('date', short(re.search(r'Updated ([A-Z][a-z]+\.? \d+)', home)[1]), short(re.search(rf'Answers as of ({DATE})', all_)[1]).split(',')[0]); same('official call due', short(re.search(rf'Official call ({DATE})', home)[1]), short(re.search(rf'official call on ({DATE})', all_)[1]))
    turn(p, 'record')
    for y, said, _, won in re.findall(r'\b(20\d\d) ([DR]) (?:Democrat|Republican) (\w+) (?:\d )?([DR]) (?:Democrat|Republican)', text(p)):
        if card.has('misery-and-momentum', f'president-{y}'): same(f'{y}', (PARTY[said], 'Right.' if said == won else f'{PARTY[won]} won.'), card('misery-and-momentum', f'president-{y}')[0]['Who wins the White House?'])


def two_pillars(b, card, same):
    """Two Pillars: the chance, the vote, and its look back right before each vote."""
    p = b.open('two-pillars/'); home = text(p); q, all_ = card('two-pillars', 'president-2028')
    if 'can still change' in all_:
        x = re.search(r'(Democrats|Republicans) have an? (\d+)% chance of winning the White House in 2028, and \w+ have (\d+)%', home); d, r = (x[2], x[3]) if x[1] == 'Democrats' else (x[3], x[2]); who = re.search(r'Leaning (Democratic|Republican)', home); same('White House', chance(d, r), q['Who wins the White House?'][0])
        x = re.search(rf'({N}%) of the vote (\d+) electoral votes', home); who = PARTY[who[1][0]] if who else q['National vote'][0].split(' ')[0]; same('vote and electoral votes', (f'{who} {x[1]}', f'{who} {x[2]}'), (q['National vote'][0], q['Electoral votes'][0])); same('date', re.search(rf'As of ({DATE})', home)[1], re.search(rf'Answers as of ({DATE})', all_)[1])
    p = b.open('two-pillars/methodology.html'); press(p, 'button, label, [role=tab], [role=radio]', 'Right before')
    for y, a, av, w, wv, off in re.findall(rf'(\d{{4}})\. Estimate: (\w+) ({N})%\. Result: (\w+) ({N})%\. Missed by ({N})', text(p)):
        if card.has('two-pillars', f'president-{y}'): vote, gap = card('two-pillars', f'president-{y}')[0]['National vote']; same(f'{y} vote, result and miss', (f'{a} {av}%', wv if a == w else f'{100 - float(wv):.1f}', off), (vote, *re.search(rf'got ({N})%\. Off by ({N})', gap).groups()))


def second_chance(b, card, same):
    """Second Chance: the chance, the vote, and in its methodology what it would have said right before each past election."""
    p = b.open('second-chance/'); q, all_ = card('second-chance', 'president-2028'); home = text(p)
    if 'can still change' in all_:
        x = re.search(r'(\d) ?(\d) ?% chance (Democrats|Republicans) win the White House (?:Democrats|Republicans) (\d+)%', home); top = x[1] + x[2]; same('White House', chance(*((top, x[4]) if x[3] == 'Democrats' else (x[4], top))), q['Who wins the White House?'][0])
        x = re.search(rf'Popular vote (Democrats|Republicans) ?({N}%)', home); same('national vote', f'{x[1]} {x[2]}', q['National vote'][0])
    p = b.open('second-chance/methodology.html')
    for y, call, won, vote, was, off in cells(p, '.asif tbody tr'):
        if not card.has('second-chance', f'president-{y}'): continue
        mine = card('second-chance', f'president-{y}')[0]; who, gap = mine['Who wins the White House?'], mine['National vote'][1]; w, v = re.match(rf'(\w+) ({N})%', was).groups(); x = re.search(rf'got ({N})%\. Off by ({N})', gap); exact = 'Exactly right' in gap
        same(f'{y}', (f'{call} chance', won.split()[-1]), (who[0], re.search(r'(Democrats|Republicans) won', who[1])[1]))
        same(f'{y} vote, result and miss', (vote, v if vote.startswith(w) else f'{100 - float(v):.1f}', off), (mine['National vote'][0], *(x.groups() if x else (num(mine['National vote'][0]), '0.0' if exact else 'not found'))))


def plane(b, card, same):
    """MH370: the pin, the odds that its spot has never been scanned, and how many guesses there are."""
    turn(card.p, 'mh370', 7000); mine = text(card.p, '#sheet'); p = b.open('mh370-crowd-forecast/', 5000); guesses = re.search(r'combined (\d+) expert guesses', text(p))
    press(p, 'button, a, label', 'For nerds', 5000); t = text(p); x = re.search(rf'Best unscanned box ({N})°S ({N})°E', t)
    same('our pin', f'{x[1]}°S, {x[2]}°E', re.search(rf'Our pin is at ({N}°S, {N}°E)', mine)[1]); same('never scanned', re.search(r'(\d+%) chance it lies where nobody has scanned', t)[1], re.search(r'(\d+%) that nobody has scanned there', mine)[1]); same('guesses', guesses[1], re.search(r'(\d+) of them have a guess in', mine)[1])


def called(b, card, same):
    """What each site calls itself."""
    turn(card.p, 'the-margin', 300)
    for repo in ('the-margin', 'tipping-point', 'misery-and-momentum', 'two-pillars', 'second-chance', 'mh370-crowd-forecast'):
        p = b.open(repo + '/', 500); same(repo, re.split(r'\s*[:|]\s', p.title())[0], text(card.p, f'#roll a[href="#{repo.replace("-crowd-forecast", "")}"] span')); p.close()


PARTS = {'The Margin': margin, 'The Margin, back-tests': margin_tests, 'Tipping Point': tipping_point, 'Tipping Point, archive': tipping_point_tests, 'Misery and Momentum': misery, 'Two Pillars': two_pillars, 'Second Chance': second_chance, 'MH370': plane, 'Names': called}


def look(pw, o):
    """Everything compared once: ([(what, the site's, the card's)], [what could not be found])"""
    b = Browser(pw, o.sites, o.card); card = Card(b); rows, lost = [], []
    for name, part in PARTS.items():
        try: part(b, card, lambda what, site, mine: rows.append((f'{name}: {what}', site, mine)))
        except Exception as e: lost.append(f'{name}: {type(e).__name__}: {str(e).splitlines()[0][:200]}')                    # noqa: BLE001 - a page that has changed is listed, and the others are still compared
    if card.errors: rows.append(('The report card: errors on the page', [], card.errors))
    b.b.close(); return rows, lost


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--sites', type=pathlib.Path); ap.add_argument('--card', type=pathlib.Path, default=pathlib.Path(__file__).resolve().parent.parent / 'docs'); ap.add_argument('-v', action='store_true'); ap.add_argument('--tries', type=int, default=1); o = ap.parse_args()
    for n in range(o.tries):
        if n: print('Looking again in ten minutes.', flush=True); time.sleep(600)
        with sync_playwright() as pw: rows, lost = look(pw, o)
        wrong = [r for r in rows if r[1] != r[2]]
        for what, site, mine in rows if o.v else wrong: print('  ' if site == mine else '✗ ', what, '| the site:', site, '| the card:', mine)
        print(f'{len(rows)} compared, {len(wrong)} different, {len(lost)} parts could not be read to the end.', flush=True)
        if not wrong: break
    for l in lost: print(f'::notice::{l}')
    for what, site, mine in wrong: print(f'::error::{what}: its page says {site} and the report card {mine}')
    return 1 if wrong else 0


if __name__ == '__main__':
    sys.exit(main())
