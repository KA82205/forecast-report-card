"""python -m unittest discover tests

Everything runs on the sites' files as they stood on December 24, 2026 (feeds.json.gz) and on made-up results (world.py). Nothing is read from
the network.
"""
import datetime as dt, glob, json, os, re, shutil, subprocess, sys, tempfile, unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path[:0] = [ROOT, HERE]
import update as U, world as W                                                                                   # noqa: E402
from report import feeds as F, grade as G, mark as M, practice as P, results as R, wiki_house as WH              # noqa: E402

BOX = tempfile.mkdtemp(); SITES = W.sites(os.path.join(BOX, 'sites')); READ = F.folder(SITES)
quiet = lambda *a: None


def tearDownModule():
    shutil.rmtree(BOX, ignore_errors=True)


class Scale(unittest.TestCase):
    def test_every_cut_off_earns_its_letter(self):
        for name, s in G.SCALE.items():
            self.assertEqual(len(s['cuts']), 12, name); cuts = [c for c in s['cuts'] if c is not None]
            self.assertEqual(cuts, sorted(cuts, reverse=bool(s.get('more'))), name)
            for l, c in zip(G.LETTERS, s['cuts']):
                if c is not None: self.assertEqual(G.letter(name, c), l, (name, c))
            worse = cuts[-1] - 1 if s.get('more') else cuts[-1] + 1
            self.assertEqual(G.letter(name, worse), 'F', name)

    def test_marked_as_shown(self):
        self.assertEqual(G.letter('vote', 0.54), 'A+')             # shown as 0.5
        self.assertEqual(G.letter('vote', 0.55), 'A')              # shown as 0.6
        self.assertEqual(G.letter('chance', 49.5), 'C')            # shown as 50
        self.assertEqual(G.letter('chance', 49.4), 'C-')
        self.assertEqual([M.r1(v) for v in (2.25, -2.25, 1.04999, -0.04)], [2.3, -2.3, 1.0, 0.0])

    def test_the_wrong_winner_is_never_better_than_a_d_plus(self):
        self.assertEqual(G.letter_one('state', 0.1, True), 'A+'); self.assertEqual(G.letter_one('state', 0.1, False), 'D+')
        self.assertEqual(G.letter_one('race', 13, False), 'F'); self.assertEqual(G.letter_one('race', 10.04, False), 'D+'); self.assertEqual(G.letter_one('race', 10.6, False), 'D')

    def test_averages(self):
        self.assertEqual(G.average(['A+', 'F']), ('C+', 2.15)); self.assertEqual(G.average(['A', 'A-']), ('A', 3.85)); self.assertEqual(G.average(['A', 'B']), ('A-', 3.5)); self.assertIsNone(G.average([]))

    def test_copying_the_last_election_averages_a_c_minus(self):
        """The yardstick the grading page gives: last time's winner, vote and map, on the map's new count of electoral votes."""
        T = F.table(READ('the-margin', 'data/results.csv')); year = lambda y: [r for r in T if r['year'] == str(y)]; k = lambda r: r['state'].replace('-', '')
        real = {y: t[1] for y, t in P.margin_president(READ).items()}; won = {2004: 'R', **P.WINNER}; got = []
        for y in P.YEARS:
            old = {k(r): float(r['dem2']) for r in year(y - 4)}
            a = {'call': won[y - 4], 'vote': float(year(y - 4)[0]['nat2']), 'ev': sum(float(r['ev']) for r in year(y) if old[k(r)] > 50), 'places': {s: {'said': v} for s, v in old.items()}}
            got.append(M.mark('president', a, real[y])['points'])
        mean = sum(got) / len(got); self.assertEqual(min(G.LETTERS, key=lambda l: abs(G.POINTS[l] - mean)), 'C-', mean)


class Marking(unittest.TestCase):
    def test_a_president_by_hand(self):
        said = {s: {'said': 55.0 if i < 25 else 45.0, 'p': 90 if i < 25 else 10, 'lo': 53, 'hi': 57} if i < 25 else {'said': 45.0, 'p': 10, 'lo': 43, 'hi': 47} for i, s in enumerate(M.STATES50)}
        was = {s: {'was': 54.0 if i < 24 else 46.0, 'won': 'D' if i < 24 else 'R'} for i, s in enumerate(M.STATES50)}
        m = M.mark('president', {'chance': {'D': 70, 'R': 30}, 'vote': 51.0, 'ev': 280, 'places': said}, {'winner': 'R', 'vote': 49.8, 'ev': 260, 'places': was})
        L = {l['m']: l for l in m['lines']}
        self.assertEqual((L['chance']['side'], L['chance']['right'], L['chance']['got'], L['chance']['g']), ('D', False, 30, 'D'))
        self.assertEqual((L['vote']['off'], L['vote']['g']), (1.2, 'B+')); self.assertEqual((L['ev']['off'], L['ev']['g']), (20, 'A'))
        self.assertEqual((L['states']['right'], L['states']['g']), (49, 'A')); self.assertEqual(m['wrong'], [M.STATES50[24]])
        self.assertEqual((L['state_miss']['off'], L['state_miss']['g']), (1.2, 'A+'))                    # 49 misses of 1 and one of 9: 1.16
        self.assertEqual(m['inside'], [49, 50]); self.assertEqual(m['grade'], G.average(['D', 'B+', 'A', 'A', 'A+'])[0])

    def test_shown_numbers_subtract(self):
        l = M._miss('vote', 51.84, 51.36); self.assertEqual((l['said'], l['was'], l['off']), (51.8, 51.4, 0.4))

    def test_a_race_without_one_of_each_party(self):
        m = M.mark('senate', {'places': {'NE': {'said': -4, 'p': 40}, 'KS': {'said': -9, 'p': 12}}}, {'places': {'NE': {'was': None, 'won': 'I'}, 'KS': {'was': -11.0, 'won': 'R'}}})
        self.assertEqual({l['m']: l.get('right', l.get('off')) for l in m['lines']}, {'races': 1, 'race_miss': 2.0}); self.assertEqual(m['wrong'], ['NE'])

    def test_an_uncounted_winner_is_not_a_wrong_call(self):
        self.assertEqual(M.mark('president', {'call': 'D'}, {'winner': None, 'places': {}})['lines'], [])


class Practice(unittest.TestCase):
    def test_the_grades(self):
        """The letters on the page on December 24, 2026. A change here means the scale, the marking or a site's own test changed."""
        T = P.tests(READ, say=self.fail); got = {k: ' '.join(m['grade'] for m in t.values()) for k, t in T.items()}
        self.assertEqual(got, {'the-margin/president': 'A- A- C+ B+ B', 'the-margin/senate': 'A- B- B- A- B-', 'the-margin/house': 'B B B A- C+', 'the-margin/governor': 'B+ B- B+ B B+',
                               'tipping-point/president': 'B+ A- C+ B A', 'misery-and-momentum/president': 'A+ A+ A+ A+ F', 'two-pillars/president': 'A A B+ A A+'})
        self.assertEqual({y: [q['grade'] for q in m['parts'].values()] for y, m in T['tipping-point/president'].items()}, {'2008': ['C', 'B-'], '2012': ['C+', 'B-'], '2016': ['B-', 'B-'], '2020': ['C', 'B-'], '2024': ['A+', 'A']})

    def test_a_race_file_that_no_longer_matches_the_site_gives_way_to_its_totals(self):
        real = P.rows; full = P.tests(READ, say=self.fail)
        with mock.patch.object(P, 'rows', lambda n: real(n)[1:]): T = P.tests(READ, say=self.fail)          # one race short, of the first year in each file
        for k, y in (('the-margin/senate', '2018'), ('the-margin/house', '2018')):
            a, b = full[k][y], T[k][y]; self.assertTrue(a['places']); self.assertFalse(b['places']); self.assertEqual([l['g'] for l in b['lines']], [l['g'] for l in a['lines'] if office_has(k, l['m'])])
            self.assertEqual({x: m['grade'] for x, m in T[k].items() if x != y}, {x: m['grade'] for x, m in full[k].items() if x != y})


def office_has(key, measure):
    """The Margin's Senate totals give the average miss; its House totals do not."""
    return key != 'the-margin/house' or measure != 'race_miss'


class Reading(unittest.TestCase):
    """The readers of Wikipedia's pages: made-up pages back to the numbers they were made from, and pieces of real ones."""
    @classmethod
    def setUpClass(cls):
        cls.T = W.truth(SITES); cls.C = F.current(READ); pages = W.pages(cls.T); cls.get = staticmethod(lambda ts: {t: {'text': pages[t]} for t in ts if t in pages})

    def near(self, got, truth, half=0):
        """The same races, the numbers to the decimal the page prints, and the winner by which side of half they are on."""
        self.assertEqual(set(got), set(truth))
        for k, v in got.items():
            if v['was'] is not None: self.assertAlmostEqual(v['was'], truth[k], delta=0.11, msg=k)
            self.assertEqual(v['won'], 'D' if truth[k] > half else 'R', k)

    def test_president(self):
        r = R.president(2028, self.get); self.near(r['places'], self.T['president'], 50); self.assertEqual((r['in'], r['of']), (56, 56))
        self.assertEqual(r['ev'], sum(R.EV[k] for k, v in self.T['president'].items() if v > 50)); self.assertTrue(R.complete('president', r)); self.assertEqual(r['winner'], 'D' if r['ev'] >= 270 else 'R')

    def test_senate(self):
        a = self.C['the-margin/senate']; r = R.senate(2028, self.get, a, 'D'); self.near(r['places'], self.T['senate']); self.assertTrue(R.complete('senate', r))
        self.assertEqual(r['seats'], a['not_up'] + sum(v > 0 for v in self.T['senate'].values()))

    def test_house(self):
        r = R.house(2028, self.get); self.near(r['places'], self.T['house']); self.assertEqual(r['seats'], sum(v > 0 for v in self.T['house'].values()))
        alone = {k for k, v in self.T['house'].items() if abs(v) > 60}; self.assertEqual({k for k, v in r['places'].items() if v['was'] is None}, alone)

    def test_governors(self):
        for y in (2027, 2028):
            r = R.governor(y, self.get, self.C[f'the-margin/governor/{y}']); self.near(r['places'], self.T[f'governor{y}']); self.assertTrue(R.complete('governor', r))

    def test_a_senate_page_as_it_was_after_the_2026_election(self):
        page = """{{Infobox election
| election_name = 2026 United States Senate election in Maine
| nominee1 = '''[[Troy Jackson]]''' <!-- a note -->(replaced [[Graham Platner]])<!-- another -->
| party1 = Democratic Party (United States)
| popular_vote1 = '''379,629'''
| percentage1 = '''52.82%'''
| nominee2 = [[Susan Collins]]
| party2 = Republican Party (United States)
| popular_vote2 = 338,596
| percentage2 = 47.11%
| title = U.S. senator
| after_election = [[Troy Jackson]]
| after_party = [[Democratic Party (United States)|Democratic]]
}}"""
        self.assertEqual(R.race(page, 'Troy Jackson'), {'was': 5.71, 'won': 'D'}); self.assertIsNone(R.race(page.replace('| after_election = [[Troy Jackson]]', '| after_election = TBD')))
        ran = page.replace('Democratic Party (United States)', 'Independent (United States)', 1).replace('[[Democratic Party (United States)|Democratic]]', '[[Independent (United States)|Independent]]')
        self.assertEqual(R.race(ran, 'Troy Jackson'), {'was': 5.71, 'won': 'D'})                   # an independent the forecast has on the Democratic side

    def test_a_runoff_decides(self):
        page = """{{Infobox election
| nominee1 = [[Ann Lee]]
| party1 = Democratic Party (United States)
| 1blank = First round
| 1data1 = 1,000,000<br />49.00%
| 2blank = Runoff
| 2data1 = 900,000<br />45.00%
| nominee2 = '''[[Bo Ray]]'''
| party2 = Republican Party (United States)
| 1data2 = 980,000<br />48.00%
| 2data2 = '''1,100,000<br />55.00%'''
| after_election = [[Bo Ray]]
| after_party = Republican Party (United States)
}}"""
        self.assertEqual(R.race(page), {'was': -10.0, 'won': 'R'})

    def test_the_governors_table_as_it_was_after_the_2025_elections(self):
        page = """== Race summary ==
{| class="wikitable sortable"
!State
!Governor
!Party
!First<br />elected
!Status
!Candidates
|-
! [[2025 New Jersey gubernatorial election|New Jersey]]
| {{sortname|Phil|Murphy}}
| {{party shading/Text/Democratic}}
| [[2017 New Jersey gubernatorial election|2017]]
| {{Party shading/Democratic/Hold}} | Incumbent term-limited.<br />Democratic hold.
| nowrap | {{Plainlist|
* {{party stripe|Democratic Party (US)}}{{Aye}} '''[[Mikie Sherrill]]''' (Democratic) 56.9%
* {{party stripe|Republican Party (US)}}[[Jack Ciattarelli]] (Republican) 42.5%
* {{party stripe|Libertarian Party (US)}}Vic Kaplan (Libertarian) 0.4%
}}
|-
! [[2025 Virginia gubernatorial election|Virginia]]
| {{sortname|Glenn|Youngkin}}
| {{party shading/Text/Republican}}
| [[2021 Virginia gubernatorial election|2021]]
| {{Party shading/Democratic/Gain}} | Incumbent term-limited.<br />Democratic gain.
| nowrap | {{Plainlist|
* {{party stripe|Democratic Party (US)}}{{Aye}} '''[[Abigail Spanberger]]''' (Democratic) 57.6%
* {{party stripe|Republican Party (US)}}[[Winsome Earle-Sears]] (Republican) 42.2%
}}
|}
"""
        r = R.governor(2025, lambda ts: {t: {'text': page} for t in ts}, {'places': {'NJ': {}, 'VA': {}}})
        self.assertEqual(r['places'], {'NJ': {'was': 14.49, 'won': 'D'}, 'VA': {'was': 15.43, 'won': 'D'}}); self.assertEqual((r['in'], r['seats']), (2, 2))

    def test_a_correction_by_hand_is_taken_as_it_is(self):
        a = self.C['the-margin/senate']; r = R.senate(2028, self.get, a, 'D', {'places': {'KS': {'was': 3.0, 'won': 'D'}}}); self.assertEqual(r['places']['KS'], {'was': 3.0, 'won': 'D'})
        r = R.president(2028, self.get, {'places': {'ME2': {'was': 46.2, 'won': 'R'}}, 'vote': 51.2}); self.assertEqual((r['vote'], r['places']['ME2']['was'], r['in']), (51.2, 46.2, 56))
        self.assertIsNone(R.president(2028, lambda ts: {}, None))

    def test_fewer_decided_than_before_is_not_believed(self):
        said = []; half = W.pages(self.T, 0.5); get = lambda ts: {t: {'text': half[t]} for t in ts if t in half}; A = {k: v for k, v in self.C.items() if k != 'the-margin/governor/2027'}
        full = R.read(2028, A, self.get, quiet); again = R.read(2028, A, get, said.append, full); self.assertEqual(again, full); self.assertEqual(len([s for s in said if 'warning' in s]), 4)


class Term(unittest.TestCase):
    """Two years played through: what is locked when, when grades go up, and that nothing locked ever moves."""
    def run_to(self, last, seed=1):
        out = tempfile.mkdtemp(dir=BOX); os.makedirs(os.path.join(out, 'data', 'practice'))
        with mock.patch('builtins.print', quiet): T = W.rehearse(out, last, seed, say=quiet)
        return out, T

    def data(self, out, *p):
        with open(os.path.join(out, *p), encoding='utf-8') as f: return json.load(f)

    def test_louisiana_locks_a_month_before_the_others(self):
        out, _ = self.run_to('2027-10-09'); f = self.data(out, 'data', 'answers', 'final.json'); self.assertEqual({k: sorted(v['places']) for k, v in f.items()}, {'the-margin/governor/2027': ['LA']})
        self.assertEqual(f['the-margin/governor/2027']['places']['LA']['locked'], '2027-10-09T00:00:00-04:00')
        now = self.data(out, 'docs', 'data.json')['students']['the-margin']['subjects']['governor']['now']['2027']; self.assertEqual(({k: v[2] for k, v in now['places'].items()}, now['locked']), ({'KY': 0, 'LA': 1, 'MS': 0}, False))

    def test_louisiana_decided_in_october_or_sent_to_a_runoff(self):
        """The Margin takes a governor's race off its list once somebody has won, and moves Louisiana's to November 20 if nobody has."""
        for how in ('won', 'runoff'):
            out = tempfile.mkdtemp(dir=BOX); src = W.sites(os.path.join(out, 'sites')); p = os.path.join(src, 'the-margin/docs/api/governor.json'); pages = os.path.join(out, 'pages.json')
            def louisiana(day):
                G = self.data(p); G['races'] = [dict(r, election=day) if r['state'] == 'LA' and r['year'] == 2027 else r for r in G['races'] if day or r['state'] != 'LA']
                with open(p, 'w') as f: json.dump(G, f)
            def on(day):
                with mock.patch('builtins.print', quiet): U.main(['--from', src, '--now', day, '--out', out, '--pages', pages])
                return self.data(out, 'docs', 'data.json')['students']['the-margin']['subjects']['governor']
            with open(pages, 'w') as f: json.dump(W.pages(W.truth(src)), f)
            louisiana('2027-10-09'); g = on('2027-10-01T13:00Z'); self.assertEqual([v[2] for v in g['now']['2027']['places'].values()], [0, 0, 0])
            louisiana('2027-11-20' if how == 'runoff' else None); g = on('2027-10-12T13:00Z')
            self.assertEqual({k: v[2] for k, v in g['now']['2027']['places'].items()}, {'KY': 0, 'LA': 1, 'MS': 0}, how); self.assertEqual((g['now']['2027']['locked'], g['real']), (False, {}), how)
            g = on('2027-11-03T13:00Z'); self.assertTrue(g['now']['2027']['locked']); self.assertEqual((g['real']['2027']['status'], g['real']['2027']['count'], len(g['real']['2027']['places'])), ('early', [3, 3], 3), how)
            final = self.data(out, 'data', 'answers', 'final.json')['the-margin/governor/2027']; self.assertEqual({k: v['locked'][:10] for k, v in final['places'].items()}, {'LA': '2027-10-09', 'KY': '2027-11-02', 'MS': '2027-11-02'})
            self.assertEqual(on('2027-12-22T13:00Z')['real']['2027']['status'], 'final', how)

    def test_from_pencil_to_red(self):
        out, T = self.run_to('2028-11-06'); self.assertEqual(list(self.data(out, 'data', 'answers', 'final.json')), ['the-margin/governor/2027'])
        D = self.data(out, 'docs', 'data.json'); self.assertEqual(D['students']['the-margin']['subjects']['governor']['real']['2027']['status'], 'final')
        self.assertTrue(all(s['real'] is None for s in D['students'].values()))
        src = os.path.join(out, 'sites'); pages = os.path.join(out, 'pages.json')
        def on(day, share):
            with open(pages, 'w') as f: json.dump(W.pages(T, share), f)
            with mock.patch('builtins.print', quiet): U.main(['--from', src, '--now', day, '--out', out, '--pages', pages])
            return self.data(out, 'docs', 'data.json')['students']
        # Election Day: a forecast that changed after midnight, before the first run got to it, is not the one that counts
        p = os.path.join(src, 'the-margin/docs/api/forecast.json'); q = self.data(p); q['p_dem'], q['p_rep'] = 0.01, 0.98
        with open(p, 'w') as f: json.dump(q, f)
        S = on('2028-11-07T06:00Z', 0); final = self.data(out, 'data', 'answers', 'final.json'); self.assertEqual(len(final), 8); self.assertTrue(all(not a.get('late') for a in final.values()))
        self.assertGreater(final['the-margin/president']['chance']['D'], 60); self.assertTrue(S['the-margin']['subjects']['president']['now']['locked']); self.assertGreater(S['the-margin']['subjects']['president']['now']['chance']['D'], 60)
        self.assertEqual(final['tipping-point/president']['vote'], 51.16); self.assertTrue(final['tipping-point/president']['final'])
        # the morning after: some races are in, so nothing is graded yet, and nothing locked has moved
        S = on('2028-11-08T13:00Z', 0.6); self.assertEqual(self.data(out, 'data', 'answers', 'final.json'), final)
        self.assertEqual({m['status'] for s in S.values() for o, x in s['subjects'].items() for y, m in x['real'].items() if y == '2028'}, {'counting'}); self.assertTrue(all(s['real'] is None for s in S.values()))
        # all in: early grades; seven weeks on: final ones
        S = on('2028-11-20T13:00Z', 1); self.assertTrue(all(s['real'] for s in S.values())); self.assertEqual(S['the-margin']['subjects']['president']['real']['2028']['status'], 'early')
        self.assertNotEqual(S['the-margin']['subjects']['president']['real']['2028']['lines'][0]['p'], 98)
        S = on('2028-12-27T13:00Z', 1); self.assertEqual({m['status'] for s in S.values() for x in s['subjects'].values() for m in x['real'].values()}, {'final'})
        graded = json.dumps(S); before = S['the-margin']['subjects']['house']['real']['2028']['before']; self.assertEqual([b['when'] for b in before], ['Two years before', 'One year before', 'Six months before', 'Three months before', 'One month before'])
        # a page changed after that is not read again
        with mock.patch.object(R, 'read', side_effect=AssertionError('read again')):
            os.remove(os.path.join(out, 'docs', 'data.json')); S = on('2029-02-01T13:00Z', 0.2)
        self.assertEqual({k: s['real'] for k, s in S.items()}, {k: s['real'] for k, s in json.loads(graded).items()})

    def test_the_answers_are_the_ones_of_midnight(self):
        """The live run reads each site's files from the version of its repository that stood at midnight."""
        asked = []
        def fetch(url, what, tries=3):
            asked.append(url)
            if 'api.github.com' in url: return json.dumps([{'sha': 'c0ffee'}])
            m = re.match(r'https://raw.githubusercontent.com/KA82205/([^/]+)/([^/]+)/(.+)', url); return READ(m.group(1), m.group(3))
        with mock.patch.object(F, 'fetch', fetch):
            read = F.web_at(dt.datetime(2028, 11, 7, tzinfo=U.EASTERN)); C = F.current(read, say=self.fail)
        self.assertEqual(C, F.current(READ)); self.assertEqual(read.commits['two-pillars'], 'c0ffee'); self.assertTrue(any('commits?sha=main&until=2028-11-07T05:00:00Z' in u for u in asked)); self.assertTrue(all('/c0ffee/' in u for u in asked if 'raw.' in u))

    def test_the_plane_is_graded_on_the_day_before(self):
        out = tempfile.mkdtemp(dir=BOX); src = W.sites(os.path.join(out, 'sites')); live = os.path.join(src, 'mh370-crowd-forecast/docs/data.js')
        read = F.folder(src); day = lambda s: dt.date.fromisoformat(s); self.assertIsNone(U.plane(read, out, day('2027-01-01'), self.fail))
        with open(live, encoding='utf-8') as f: old = f.read()
        with open(live, 'w', encoding='utf-8') as f: f.write('// moved to the place it was found\n' + old)
        self.assertIsNone(U.plane(read, out, day('2027-03-03'), self.fail)); self.assertEqual(sorted(os.listdir(os.path.join(out, 'data', 'mh370'))), ['2027-01-01', '2027-03-03'])
        with open(os.path.join(out, 'data', 'found.json'), 'w') as f: json.dump({'lat': 34.9, 'lon': 92.6, 'date': '2027-03-03'}, f)
        self.assertEqual(U.plane(read, out, day('2027-03-05'), self.fail), {'lat': 34.9, 'lon': 92.6, 'date': '2027-03-03', 'forecast': '2027-01-01'})
        with open(os.path.join(out, 'docs', 'mh370', 'data.js'), encoding='utf-8') as f: self.assertEqual(f.read(), old)

    def test_an_mh370_copy_that_would_break_the_page_is_not_put_up(self):
        if not shutil.which('node'): self.skipTest('no Node here')
        out = tempfile.mkdtemp(dir=BOX); src = W.sites(os.path.join(out, 'sites')); p = os.path.join(src, 'mh370-crowd-forecast/docs/model.js'); said = []
        with open(p, encoding='utf-8') as f: text = f.read()
        with open(p, 'w', encoding='utf-8') as f: f.write(text.replace('bestBoxes', 'theBestBoxes'))
        with mock.patch('builtins.print', quiet): U.plane(F.folder(src), out, dt.date(2027, 1, 1), said.append)
        self.assertTrue(said and 'no longer runs' in said[0]); self.assertFalse(os.path.exists(os.path.join(out, 'docs', 'mh370', 'model.js')))

    def test_a_site_out_of_reach_keeps_its_last_answer_and_is_reported(self):
        last = F.current(READ); said = []; down = lambda repo, path: READ(repo, path) if repo != 'two-pillars' else (_ for _ in ()).throw(F.Bad('down')); C = F.current(down, last, said.append)
        self.assertEqual(C, last); self.assertEqual(len(said), 1); p = os.path.join(tempfile.mkdtemp(dir=BOX), 'trouble.json'); d = dt.date(2027, 5, 1)
        self.assertEqual([U.trouble(p, said, d + dt.timedelta(days=n)) for n in (0, 1, 2, 3, 4, 9, 10)], [False, False, False, True, False, False, True]); self.assertFalse(U.trouble(p, [], d + dt.timedelta(days=11))); self.assertEqual(self.data(p), {'since': {}})


class Page(unittest.TestCase):
    def test_the_page_and_its_numbers(self):
        with open(os.path.join(ROOT, 'docs', 'data.json'), encoding='utf-8') as f: D = json.load(f)
        with open(os.path.join(ROOT, 'docs', 'index.html'), encoding='utf-8') as f: html = f.read()
        self.assertEqual(re.findall(r'<tr><th scope="row"><a href="#([\w-]+)">', html), U.STUDENTS + ['mh370'])
        for s in U.STUDENTS: self.assertIn(D['students'][s]['practice'][0], G.LETTERS)
        self.assertEqual(D['scale'], json.loads(json.dumps(G.SCALE)))
        for f in set(re.findall(r'(?:href|src)="(?!https?:|#|mailto:)([^"]+)"', html)): self.assertTrue(os.path.exists(os.path.join(ROOT, 'docs', f)), f)
        with open(os.path.join(ROOT, 'docs', 'style.css'), encoding='utf-8') as f:
            for u in re.findall(r'url\((?!"?data:)"?([^)"]+)"?\)', f.read()): self.assertTrue(os.path.exists(os.path.join(ROOT, 'docs', u)), u)

    def test_the_scripts_read(self):
        if not shutil.which('node'): self.skipTest('no Node here')
        for p in glob.glob(os.path.join(ROOT, 'docs', '*.js')): self.assertEqual(subprocess.run(['node', '--check', p], capture_output=True).returncode, 0, p)


if __name__ == '__main__':
    unittest.main()
