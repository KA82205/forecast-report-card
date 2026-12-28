"""Keeps the report card up to date. Run about twice an hour by .github/workflows/update.yml.

    1. Reads each site's forecast as it stands and keeps it (data/answers/latest.json, and a dated copy each month, each week in the last
       hundred days), with what the site calls itself and its logo. The page also reads the forecasts by itself when it opens (docs/live.js), so
       it does not wait for this.
    2. Pencils down: what a site's forecast said at midnight Eastern, as an election day begins, becomes its final answer
       (data/answers/final.json). It is taken from the history of that site's repository, so it does not matter when this runs, or from the
       last copy kept here if that cannot be read. It is written once and never changed.
    3. After an election, reads the results as they are counted (report/results.py) and marks every final answer (report/mark.py).
       Marks are early until every race is decided and seven weeks have passed; then they are final and nothing is read again.
    4. Copies the MH370 forecast (docs/mh370/), which the page runs itself. Once data/found.json says where the plane was found, the copy
       from before that day is put back and stays.
    5. Marks the practice tests again from the sites' own back-tests, and writes everything the page shows to docs/data.json.

    python update.py                      what the timed job runs
    python update.py --from FOLDER        read copies of the sites' repositories in FOLDER instead of the live ones
    python update.py --now 2028-11-20T12:00Z --out FOLDER --pages FILE.json
                                          a rehearsal: another day, written to another folder, results from saved pages
"""
import argparse, datetime as dt, glob, json, os, shutil, subprocess, sys, tempfile
from zoneinfo import ZoneInfo

from report import feeds as F, grade as G, mark as M, practice as P, results as R

HERE = os.path.dirname(os.path.abspath(__file__))
EASTERN = ZoneInfo('America/New_York')
ELECTION = '2028-11-07'
EARLIER = {('the-margin/governor/2027', 'LA'): '2027-10-09'}          # Louisiana votes in October, for when The Margin no longer says so: it moves on to a second round on November 20 if one is needed
STUDENTS = ['the-margin', 'tipping-point', 'misery-and-momentum', 'two-pillars', 'second-chance']
# how many marks a full test has, so a half-counted election is not given a grade
MARKS = {'the-margin/president': 5, 'the-margin/senate': 4, 'the-margin/house': 4, 'the-margin/governor': 3, 'tipping-point/president': 5,
         'misery-and-momentum/president': 1, 'two-pillars/president': 3, 'second-chance/president': 1}
MOSTLY_IN = 0.9


def load(path, default=None):
    try:
        with open(path, encoding='utf-8') as f: return json.load(f)
    except FileNotFoundError: return default


def save(path, obj, **kw):
    """Writes only when something changed; says whether it did."""
    text = json.dumps(obj, ensure_ascii=False, sort_keys=False, **(kw or {'indent': 1})) + '\n'
    try:
        with open(path, encoding='utf-8') as f:
            if f.read() == text: return False
    except FileNotFoundError: os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f: f.write(text)
    os.replace(tmp, path); return True


def midnight(day):
    return dt.datetime.combine(dt.date.fromisoformat(day), dt.time(), EASTERN)


# ------------------------------------------------------------------------------------------------------------ the answers
def lock(final, asof, now, today):
    """Locks every answer whose election day has begun: what that forecast said at midnight as the day began, which asof(moment) gives as
    (answers, when they were read, the version of each site). The governors lock race by race, since Louisiana votes a month before the others."""
    done, due = [], []
    for key, a in today.items():
        day = a.get('election', ELECTION)
        if '/governor/' in key: due += [(midnight(v.get('day') or EARLIER.get((key, s)) or day), key, s) for s, v in a['places'].items() if s not in (final.get(key) or {'places': {}})['places']]
        elif key not in final: due.append((midnight(day), key, None))
    for at in sorted({d[0] for d in due if now >= d[0]}):
        answers, read, commits = asof(at)
        for _, key, s in (d for d in due if d[0] == at):
            a = answers.get(key) or today[key]; stamp = {'locked': at.isoformat(), 'kept': read, 'late': dt.datetime.fromisoformat(read) > at, 'commit': commits.get(key.split('/')[0])}
            if s is None: final[key] = dict(a, **stamp); done.append(key); continue
            f = final.setdefault(key, {'election': a['election'], 'places': {}}); f['places'][s] = dict(a['places'].get(s) or today[key]['places'][s], **stamp); done.append(f'{key} {s}')
            if set(today[key]['places']) <= set(f['places']): f['seats'] = F.whole(sum(v['p'] for v in f['places'].values()) / 100); f['as_of'] = a['as_of']
    return done


def small(a):
    """An answer for the dated copies: the numbers that get marked, without the ranges."""
    out = {k: v for k, v in a.items() if k not in ('places', 'pillars', 'parts')}
    if 'places' in a: out['places'] = {k: [v['said'], v['p']] for k, v in a['places'].items()}
    return out


def big(a):
    out = dict(a)
    if 'places' in a: out['places'] = {k: {'said': v[0], 'p': v[1]} for k, v in a['places'].items()}
    return out


def due_copy(folder, today, days_left):
    """Is it time for another dated copy? The first run of each month; every week in the last hundred days."""
    have = sorted(os.path.basename(p)[:10] for p in glob.glob(os.path.join(folder, '2*.json')))
    if not have: return True
    last = dt.date.fromisoformat(have[-1])
    if today <= last: return False
    return (today - last).days >= 7 if 0 <= days_left <= 100 else (today.year, today.month) != (last.year, last.month)


# -------------------------------------------------------------------------------------------------------------- the marks
def office_of(key):
    return key.split('/')[1]


def real_tests(final, results, folder):
    """{key: marked} for every locked answer with results: 'status' is counting (too little is in for a grade), early or final."""
    out = {}
    copies = {os.path.basename(p)[:10]: p for p in glob.glob(os.path.join(folder, '2*.json'))}
    for key, a in final.items():
        year = (a.get('election') or ELECTION)[:4]; office = office_of(key); res = (results.get(year) or {}); r = res.get(office)
        if not r: continue
        m = M.mark(office, a, r); full = MARKS['/'.join(key.split('/')[:2])]
        ready = len(m['lines']) == full and r['in'] >= MOSTLY_IN * r['of'] if office != 'president' else len(m['lines']) == full
        m.update(status=(res.get('status') if ready else 'counting'), read=res.get('read'), count=[r['in'], r['of']], said=answer(a), kept=a.get('kept'))
        if not ready: m['grade'] = m['points'] = None
        else:
            day = dt.date.fromisoformat(a.get('election') or ELECTION); before = []
            for back, name in ((730, 'Two years before'), (365, 'One year before'), (182, 'Six months before'), (91, 'Three months before'), (30, 'One month before')):
                near = min(copies, key=lambda d: abs((day - dt.date.fromisoformat(d)).days - back), default=None)
                if not near or abs((day - dt.date.fromisoformat(near)).days - back) > max(20, back * 0.12): continue
                b = load(copies[near]).get(key)
                if b: q = M.mark(office, big(b), r); before.append({'when': name, 'day': near, 'grade': q['grade'], 'points': q['points'], 'said': answer(b)})
            m['before'] = before
        out[key] = m
    return out


def answer(a):
    """What a forecast says, for the page."""
    out = {k: a[k] for k in ('as_of', 'chance', 'call', 'vote', 'vote_range', 'ev', 'ev_range', 'seats', 'seats_range', 'final', 'due') if a.get(k) is not None}
    if a.get('parts'): out['parts'] = {k: q['vote'] for k, q in a['parts'].items()}
    return out


def compact(m, office, everything):
    """A marked test for the page: each place as [said, was, off, letter, right]. The House's practice tests keep only the districts called wrong."""
    q = {k: v for k, v in m.items() if k != 'places'}
    keep = m['places'] if everything or office != 'house' else {k: v for k, v in m['places'].items() if not v['right']}
    q['places'] = {k: [v['said'], v['was'], v.get('off'), v.get('g'), int(v['right'])] for k, v in sorted(keep.items())}
    return q


def page(now, answers, final, practice, real, mh370, names):
    students = {}
    for s in STUDENTS:
        subjects = {}
        for key in MARKS:
            who, office = key.split('/')
            if who != s: continue
            now_ = {k: v for k, v in answers.items() if '/'.join(k.split('/')[:2]) == key}
            sub = {'practice': {y: compact(m, office, False) for y, m in practice.get(key, {}).items()},
                   'real': {(final[k].get('election') or ELECTION)[:4]: compact(m, office, True) for k, m in real.items() if '/'.join(k.split('/')[:2]) == key}}
            if office == 'governor':
                sub['now'] = {}
                for k, a in now_.items():                                        # a race that is locked shows its locked answer, and the third number says so; the fourth is its day
                    f = (final.get(k) or {}).get('places', {}); every = {**a['places'], **f}; all_in = 'seats' in (final.get(k) or {})
                    sub['now'][k.split('/')[2]] = dict(answer(final[k] if all_in else a), locked=all_in, places={x: [v['said'], v['p'], int(x in f), v.get('day') or EARLIER.get((k, x)) or a['election']] for x, v in sorted(every.items())})
            else:
                sub['now'] = dict(answer(final.get(key) or now_[key]), locked=key in final)
            subjects[office] = sub
        pr = [G.average([m['grade'] for m in x['practice'].values()])[1] for x in subjects.values() if x['practice']]
        rl = [m['points'] for x in subjects.values() for y, m in x['real'].items() if y == ELECTION[:4] and m['grade']]
        near = G.nearest
        mean = lambda q: sum(q) / len(q)
        students[s] = {'subjects': subjects, 'practice': [near(mean(pr)), round(mean(pr), 2)] if pr else None,
                       'real': [near(mean(rl)), round(mean(rl), 2)] if rl and len(rl) == len(subjects) else None}
    return {'made': now.astimezone(dt.timezone.utc).strftime('%Y-%m-%dT%H:%MZ'), 'election': ELECTION, 'names': names,
            'letters': G.LETTERS, 'points': G.POINTS, 'scale': G.SCALE, 'scale_one': G.SCALE_ONE, 'students': students, 'mh370': mh370}


def looks(read, out, old, say):
    """{'the-margin': 'The Margin', ..., 'mh370': ...}: what each site calls itself today, and its logo, put in docs/logos/. A site that cannot be
    read keeps the name and the logo it has here."""
    names = {}
    for who in STUDENTS + ['mh370']:
        try: name, logo = F.looks(read, 'mh370-crowd-forecast' if who == 'mh370' else who)
        except F.Bad as e:
            say(f'::warning::the name and logo of {who}: kept as they were ({e})')
            if who in (old or {}): names[who] = old[who]
            continue
        names[who] = name; p = os.path.join(out, 'docs', 'logos', who + '.svg'); os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, 'w', encoding='utf-8') as f: f.write(logo)
    return names


# ------------------------------------------------------------------------------------------------------------------ MH370
def season(live):
    """The part of live.js that moves the odds: what has been scanned this season."""
    i = live.find('"season"'); return live[i:] if i >= 0 else live


def works(files):
    """Whether these files still run on this site's page (report/plane_check.js). The MH370 site changes; the page here must not break with it."""
    with tempfile.TemporaryDirectory() as d:
        for n, text in files.items():
            with open(os.path.join(d, n), 'w', encoding='utf-8') as f: f.write(text)
        try: r = subprocess.run(['node', os.path.join(HERE, 'report', 'plane_check.js'), d], capture_output=True, text=True, timeout=120)
        except FileNotFoundError: return True                                # no Node here; the timed job has it
        if r.returncode: print(r.stderr.strip()[-600:])
        return r.returncode == 0


def plane(read, out, today, say):
    """Copies the MH370 site's data, model and live file, which the page runs when it cannot get them from the site itself. A dated copy is kept
    whenever the scans or the forecast change, so that once the plane is found the forecast from before that day can be put back. The ship moving
    changes neither, so the copy waits for the next thing that does."""
    keep, show = os.path.join(out, 'data', 'mh370'), os.path.join(out, 'docs', 'mh370'); names = ('data.js', 'model.js', 'live.js')
    found = load(os.path.join(out, 'data', 'found.json')); os.makedirs(show, exist_ok=True)
    days = sorted(os.path.basename(p) for p in glob.glob(os.path.join(keep, '2*')) if os.path.isdir(p))
    if found:
        before = [d for d in days if d < found['date']] or days[:1]
        F.need(before, 'no copy of the MH370 forecast to go back to')
        for n in names: shutil.copyfile(os.path.join(keep, before[-1], n), os.path.join(show, n))
        return dict(found, forecast=before[-1])
    try:
        new = {n: read('mh370-crowd-forecast', 'docs/' + n) for n in names}
        F.need('const GUESSES=' in new['data.js'] and 'function forecast(' in new['model.js'] and 'const LIVE=' in new['live.js'], 'the files do not look right')
        F.need(works(new), 'it no longer runs on this page: report/plane_check.js says why')
    except F.Bad as e: say(f'::warning::MH370: kept the last copy ({e})'); return None
    def differs(folder):
        """Whether a copy would give other odds than the site does now, or is not there."""
        old = {}
        for n in names:
            try:
                with open(os.path.join(folder, n), encoding='utf-8') as f: old[n] = f.read()
            except FileNotFoundError: return True
        return any(old[n] != new[n] for n in names[:2]) or season(old['live.js']) != season(new['live.js'])
    for d in ([] if days and not differs(os.path.join(keep, days[-1])) else [os.path.join(keep, str(today))]) + ([show] if differs(show) else []):
        os.makedirs(d, exist_ok=True)
        for n in names:
            with open(os.path.join(d, n), 'w', encoding='utf-8') as f: f.write(new[n])
    return None


# -------------------------------------------------------------------------------------------------------------------- run
def trouble(path, warnings, today):
    """Keeps how long each thing has been out of reach (data/trouble.json). True, at most once a week, when one has been for three days."""
    was = load(path, {}); names = sorted({w[len('::warning::'):].split(':')[0] for w in warnings})
    since = {n: (was.get('since') or {}).get(n, str(today)) for n in names}; told = was.get('told')
    old = any((today - dt.date.fromisoformat(d)).days >= 3 for d in since.values()); alert = old and (not told or (today - dt.date.fromisoformat(told)).days >= 7)
    now = {'since': since, **({'told': str(today) if alert else told} if old else {})}
    if now != was and (was or names): save(path, now)
    return alert


def tell(**outputs):
    """What the steps after this one in the timed job need to know."""
    if os.environ.get('GITHUB_OUTPUT'):
        with open(os.environ['GITHUB_OUTPUT'], 'a') as f: f.write(''.join(f'{k}={str(v).lower() if isinstance(v, bool) else v}\n' for k, v in outputs.items()))


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument('--from', dest='src'); ap.add_argument('--now'); ap.add_argument('--out', default=HERE); ap.add_argument('--pages')
    o = ap.parse_args(argv); out = o.out; warn = []
    say = lambda s: (print(s), warn.append(s) if s.startswith('::warning') else None)
    now = dt.datetime.fromisoformat(o.now.replace('Z', '+00:00')) if o.now else dt.datetime.now(dt.timezone.utc); today = now.astimezone(EASTERN).date()
    read = F.folder(o.src) if o.src else F.web; A = os.path.join(out, 'data', 'answers'); stamp = now.astimezone(dt.timezone.utc).isoformat(timespec='minutes')

    # 1 and 2: pencils down first, from what was kept before; then today's answers
    kept = load(os.path.join(A, 'latest.json')) or {}; final = load(os.path.join(A, 'final.json'), {})
    current = F.current(read, kept.get('answers'), say, now)
    F.need(set(MARKS) <= {'/'.join(k.split('/')[:2]) for k in current}, 'a site has never been read; nothing to show for it yet')
    def asof(at):
        """The answers as they stood at a moment: from the history of the sites' repositories, or else the last ones kept here before it."""
        last, when = (kept['answers'], kept['read']) if kept else (current, stamp)
        if o.src: return last, when, {}
        then = F.web_at(at); return F.current(then, last, say, at), when if len(then.commits) < len(STUDENTS) else at.isoformat(), then.commits
    # The Margin drops a governor's race once it is decided, so one it listed the last time is still due to be locked
    was = lambda k: ((kept.get('answers') or {}).get(k) or {}).get('places', {})
    done = lock(final, asof, now, {k: dict(a, places={**was(k), **a['places']}) if '/governor/' in k else a for k, a in current.items()})
    if done: save(os.path.join(A, 'final.json'), final); print('Pencils down:', ', '.join(done))
    if current != kept.get('answers'): save(os.path.join(A, 'latest.json'), {'read': stamp, 'answers': current})
    if due_copy(A, today, (dt.date.fromisoformat(ELECTION) - today).days): save(os.path.join(A, f'{today}.json'), {k: small(a) for k, a in current.items()}, separators=(',', ':'))

    # 3: the results
    get = (lambda ts, S=load(o.pages): {t: {'text': S[t]} for t in ts if t in S}) if o.pages else __import__('report.wiki_house', fromlist=['fetch']).fetch
    results, fixes = {}, load(os.path.join(out, 'data', 'corrections.json'), {})
    whole = {k: a for k, a in final.items() if 'places' not in a or '/governor/' not in k or 'seats' in a}       # the governors wait until all of a year's races are locked
    for year in sorted({(a.get('election') or ELECTION)[:4] for a in whole.values()}):
        path = os.path.join(out, 'data', 'results', f'{year}.json'); have = load(path, {})
        mine = {k: a for k, a in whole.items() if (a.get('election') or ELECTION)[:4] == year}
        if have.get('status') != 'final':
            since = (today - max(dt.date.fromisoformat(a.get('election') or ELECTION) for a in mine.values())).days
            got = R.read(int(year), mine, get, say, {k: v for k, v in have.items() if k not in ('status', 'read')}, fixes.get(year), since > 10)
            if got:
                full = all(R.complete(office_of(k), got.get(office_of(k))) for k in mine); settled = since >= R.SETTLED_DAYS
                status = 'final' if full and settled else 'early'
                if status == 'early' and settled: say(f'::warning::{year}: seven weeks have passed and the results are still not complete')
                have = dict(got, status=status, read=stamp if {k: v for k, v in have.items() if k not in ('status', 'read')} != got or status == 'final' else have.get('read')); save(path, have)
        results[year] = have
    real = real_tests(whole, results, A)

    # 4 and 5
    path = os.path.join(out, 'docs', 'data.json'); old = load(path); names = looks(read, out, (old or {}).get('names'), say); found = plane(read, out, today, say)
    prac = P.tests(read, last=load(os.path.join(out, 'data', 'practice', 'marked.json')), say=say)
    F.need(set(prac) == set(MARKS), 'a practice test is missing'); save(os.path.join(out, 'data', 'practice', 'marked.json'), prac, separators=(',', ':'))
    alert = trouble(os.path.join(out, 'data', 'trouble.json'), warn, today)
    D = page(now, current, final, prac, real, found, names)
    if old and {k: v for k, v in old.items() if k != 'made'} == json.loads(json.dumps({k: v for k, v in D.items() if k != 'made'})):
        hours = (now - dt.datetime.fromisoformat(old['made'].replace('Z', '+00:00'))).total_seconds() / 3600
        if hours < 20: print('Nothing new.'); tell(what='nothing new', alert=alert); return 0                   # the date on the page is renewed about once a day
    save(path, D, separators=(',', ':'))
    what = 'pencils down' if done else 'results' if any(m['status'] != 'final' for m in real.values()) else 'forecasts'
    print(f"Updated ({what}). " + '; '.join(f"{s}: practice {x['practice'][0]}, final {x['real'][0] if x['real'] else 'not yet'}" for s, x in D['students'].items()))
    tell(what=what, alert=alert); return 0


if __name__ == '__main__':
    sys.exit(main())
