"""A made-up 2027 and 2028 for the tests and for rehearsals: results drawn around the forecasts of December 24, 2026, written out as Wikipedia
pages in the layouts the readers meet (the 2024 presidential table, the 2025 governors' table, the 2026 Senate box and House tables).

    python tests/world.py FOLDER 2028-11-20         a rehearsal in FOLDER: every day that matters up to that one is played through

The sites' files as they stood on December 24, 2026 (December 28 for Second Chance, which is newer) are in tests/feeds.json.gz.
"""
import gzip, json, os, random, sys

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, ROOT)
from report import feeds as F, wiki_house as WH                      # noqa: E402
from report.results import EV                                        # noqa: E402

PARTY = {'D': 'Democratic', 'R': 'Republican'}


def sites(folder):
    """The six sites' files, unpacked."""
    with gzip.open(os.path.join(HERE, 'feeds.json.gz'), 'rt', encoding='utf-8') as f: files = json.load(f)
    for p, text in files.items():
        p = os.path.join(folder, p); os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, 'w', encoding='utf-8') as f: f.write(text)
    return folder


def truth(folder, seed=1):
    """What happened: every race a draw around its forecast, with a miss they all share."""
    r = random.Random(seed); C = F.current(F.folder(folder)); shift = r.gauss(0, 1.2)
    p = {k: min(97, max(3, v['said'] - 0.9 + shift + r.gauss(0, 1.8))) for k, v in C['the-margin/president']['places'].items()}
    for s, ds in (('ME', ('ME1', 'ME2')), ('NE', ('NE1', 'NE2', 'NE3'))): p[s] = sum(p[d] for d in ds) / len(ds)      # a state is its districts together
    out = {'president': p}
    for office, sd in (('senate', 4.5), ('house', 5)): out[office] = {k: v['said'] + 2 * shift + r.gauss(0, sd) for k, v in C[f'the-margin/{office}']['places'].items()}
    for y in (2027, 2028): out[f'governor{y}'] = {k: v['said'] + 2 * shift + r.gauss(0, 6) for k, v in C[f'the-margin/governor/{y}']['places'].items()}
    return out


def votes(margin, n):
    d = round(n * (50 + margin / 2) / 100); return d, n - d


def presidential(p, year=2028, only=None):
    """The table of results by state. only: the places that have been called; the rest have a row and no votes."""
    rows = []; names = {v: k for k, v in WH.STATES.items()}
    for k in sorted(EV):
        n = {'DC': f'[[{year} United States presidential election in the District of Columbia|D.C.]]', 'WA': f'[[{year} United States presidential election in Washington (state)|Washington]]'}.get(k)
        if len(k) == 3: n = "{{abbrlink|%s-%s|%s's %s congressional district}}<ref name=\"BC\" />" % (k[:2], k[2], names[k[:2]], {'1': '1st', '2': '2nd', '3': '3rd'}[k[2]])
        n = n or f'[[{year} United States presidential election in {names[k]}|{names[k]}]]'
        if k in ('ME', 'NE'): n += ' †'
        n += '<ref>{{Cite web |url=https://example.org/results |title=Results |date=December 1, 2028}}</ref>' if len(k) == 2 else ''
        size = 400000 * EV[k] if k not in ('ME', 'NE') else 400000 * (2 if k == 'ME' else 3); d, r = votes(2 * p[k] - 100, size)
        if only is not None and k not in only: rows.append(f'|- \n|style=text-align:center| {n}\n' + '|\n' * 9); continue
        w = d > r; b = lambda v, on: f"'''{v}'''" if on else v
        rows.append(f"|- style=\"background-color:#B0CEFF\"\n|style=text-align:center| {n}\n|{b(f'{r:,}', not w)}\n|{b(f'{100 * r / size:.2f}%', not w)}\n|{EV[k] if not w else '–'}\n|{b(f'{d:,}', w)}\n|{b(f'{100 * d / size:.2f}%', w)}\n|{EV[k] if w else '–'}\n|12,075\n|0.53%\n|–\n|{r - d:,}\n|1.00%\n")
    return ('{{Infobox election\n| election_name = x\n| nominee1 = A\n}}\n==Results==\nText.\n===Results by state===\nFinal reports.<ref name="fec"/>\n{| class="wikitable"\n|+ Legend\n|-\n|colspan="2"| States won\n|-\n| EV || Electoral votes\n|}\n<div style="overflow:auto">\n'
            '{| class="wikitable sortable" style="text-align:right"\n! rowspan=2 {{verth|stp=1|State or<br />district}}\n! colspan="3" rowspan="1" |Vance/Rubio<br />Republican\n! colspan="3" rowspan="1" |Moore/Slotkin<br />Democratic\n'
            '! colspan="3" rowspan="1" |Someone/Else<br />Libertarian\n! colspan="2" rowspan="1" |Margin{{efn|Percentage point difference from the [[2024 United States presidential election|2024 election]].}}\n|-\n' + '!data-sort-type="number"| Votes\n!data-sort-type="number"| %\n!data-sort-type="number" {{verth|stp=1|{{abbr|EV|Electoral votes}}}}\n' * 3
            + '! Votes\n! %\n' + ''.join(rows) + '|-\n!Total\n!style=padding:0|77,302,580\n!style=padding:0|49.80%\n!style=padding:0|312\n!75,017,613\n!48.32%\n!226\n!1\n!1%\n!–\n!1\n!1%\n|}\n</div>\n====Close states====\nText.')


def senate(margins, year=2028, only=None):
    out = {}
    for k, m in margins.items():
        d, r = votes(m, 2000000); done = only is None or k in only; w = 'D' if d > r else 'R'
        t = f"{year} United States Senate {'special election' if k.endswith('*') else 'election'} in {WH.NAMES[k[:2]]}"
        b = lambda v, on: f"'''{v}'''" if on and done else v
        out[t] = ('{{Short description|none}}\n{{Infobox election\n| election_name = x\n| type = presidential\n| turnout = 65.7% ({{decrease}}10.1 [[Percentage point|pp]])<ref>{{Cite web |date=November 11 |title=Numbers {{!}} Council |url=https://x.org}}</ref>\n'
                  f"| image1 = x.jpg\n| nominee1 = {b('[[Dee Person]]', w == 'D')} <!-- a note -->(replaced [[Someone Else]])\n| party1 = Democratic Party (United States)\n" + (f"| popular_vote1 = {b(f'{d:,}', w == 'D')}\n| percentage1 = {100 * d / 2e6:.2f}%\n" if done else '')
                  + f"| nominee2 = {b('[[Ray Person]]', w == 'R')}\n| party2 = Republican Party (United States)\n" + (f"| popular_vote2 = {r:,}\n| percentage2 = {100 * r / 2e6:.2f}%\n" if done else '')
                  + '| map_image = {{switcher\n| [[File:x.svg|280px]]\n| County results}}\n| title = U.S. senator\n| before_election = [[Ray Person]]\n| before_party = Republican Party (United States)\n'
                  + (f"| after_election = [[{'Dee' if w == 'D' else 'Ray'} Person]]\n| after_party = [[{PARTY[w]} Party (United States)|{PARTY[w]}]]\n" if done else '| after_election = TBD\n') + '}}\nText.')
    return out


def cell(m, done, alone=None):
    if alone: return '{{plainlist}}\n*{{Party stripe|%s Party (US)}}{{Aye}} \'\'\'[[Only One]]\'\'\' (%s) 100%%\n{{endplainlist}}' % (PARTY[alone], PARTY[alone])
    s = {'D': 50 + m / 2, 'R': 50 - m / 2}; w = 'D' if m > 0 else 'R'
    row = lambda p: f"*{{{{Party stripe|{PARTY[p]} Party (US)}}}}" + ("{{Aye}} '''[[%s Person]]'''" % {'D': 'Dee', 'R': 'Ray'}[p] if done and p == w else '[[%s Person]]' % {'D': 'Dee', 'R': 'Ray'}[p]) + f' ({PARTY[p]})' + (f' {s[p]:.1f}%' if done else '')
    return '{{plainlist}}\n' + row(w) + '\n' + row('R' if w == 'D' else 'D') + '\n{{endplainlist}}'


def house(margins, year=2028, only=None, alone=()):
    by = {}
    for k, m in margins.items(): by.setdefault(k[:2], []).append((0 if k.endswith('AL') else int(k[3:]), k, m))
    text = 'Intro.\n'
    for st in sorted(by, key=lambda s: WH.NAMES[s]):
        text += f'\n=={WH.NAMES[st]}==\n{{| class="wikitable"\n! District\n! Candidates\n'
        for d, k, m in sorted(by[st]):
            text += f"|-\n!{{{{ushr|{st}|{d or 'AL'}|X}}}}\n|{{{{shading PVI|R|3}}}}\n|{{{{sortname|Ray|Person}}}}\n|{{{{Party shading/Republican}}}} |Republican\n|2020\n|Incumbent re-elected.\n|{cell(m, only is None or k in only, 'D' if k in alone and m > 0 else 'R' if k in alone else None)}\n"
        text += '|}\n'
    return {f'{year} United States House of Representatives elections': text}


def governor(margins, year, only=None):
    text = '== Race summary ==\n{| class="wikitable sortable"\n!State\n!Governor\n!Party\n!First<br />elected\n!Status\n!Candidates<ref>{{cite news |title=x |work=[[The New York Times]] |url=https://x.org}}</ref>\n'
    for k, m in sorted(margins.items()):
        done = only is None or k in only
        c = cell(m, done).replace('{{plainlist}}', '{{Plainlist|').replace('{{endplainlist}}', '}}')
        text += f"|-\n! [[{year} {WH.NAMES[k]} gubernatorial election|{WH.NAMES[k]}]]\n| {{{{sortname|Ray|Person}}}}\n| {{{{party shading/Text/Republican}}}}\n| [[{year - 4} {WH.NAMES[k]} gubernatorial election|{year - 4}]]\n" + ("| {{Party shading/Republican/Hold}} | Incumbent term-limited.<br />Republican hold.\n" if done else '| Incumbent term-limited\n') + f'| nowrap | {c}\n'
    return {f'{year} United States gubernatorial elections': text + '|}\n'}


def pages(T, share=1.0, seed=2):
    """Every page, with that share of the races of 2028 decided. 2027's are all in, but for one page a rehearsal can leave out."""
    r = random.Random(seed); some = lambda keys: None if share >= 1 else {k for k in keys if r.random() < share}
    out = {'2028 United States presidential election': presidential(T['president'], only=some(EV))}
    out.update(senate(T['senate'], only=some(T['senate']))); out.update(house(T['house'], only=some(T['house']), alone={k for k in T['house'] if abs(T['house'][k]) > 60}))
    out.update(governor(T['governor2028'], 2028, some(T['governor2028']))); out.update(governor(T['governor2027'], 2027)); return out


def post_final(src):
    """Tipping Point's final forecast, as its updater writes it on August 6, 2028: the Nowcast of that day, in forecast.js. The Nowcast is spoiled
    after that, so that a reader still using it would show."""
    d = F.script(F.folder(src)('tipping-point', 'docs/nowcast.js'), 'NOWCAST'); final = {'published': '2028-08-06', **{k: d[k] for k in ('summary', 'models', 'states')}}
    with open(os.path.join(src, 'tipping-point/docs/forecast.js'), 'w') as f: f.write('// The final 2028 forecast.\nwindow.FORECAST = ' + json.dumps(final) + ';\n')
    d['summary']['demPopular'] = 1
    with open(os.path.join(src, 'tipping-point/docs/nowcast.js'), 'w') as f: f.write('// Generated.\nwindow.NOWCAST = ' + json.dumps(d) + ';\n')


def rehearse(folder, last, seed=1, say=print):
    """Plays the days that matter, in order, up to and including last."""
    import update
    os.makedirs(os.path.join(folder, 'data', 'practice'), exist_ok=True); src = sites(os.path.join(folder, 'sites')); T = truth(src, seed)
    for day, share in [('2026-12-24T17:00Z', 0), ('2027-05-02T17:00Z', 0), ('2027-10-09T12:00Z', 0), ('2027-11-02T13:00Z', 0), ('2027-11-04T13:00Z', 0), ('2027-11-08T13:00Z', 0), ('2027-12-26T13:00Z', 0), ('2028-05-07T13:00Z', 0), ('2028-08-07T13:00Z', 0), ('2028-10-08T13:00Z', 0),
                       ('2028-11-06T22:00Z', 0), ('2028-11-07T14:00Z', 0), ('2028-11-08T13:00Z', 0.6), ('2028-11-20T13:00Z', 1), ('2028-12-28T13:00Z', 1)]:
        if day[:10] > last: break
        if day.startswith('2028-08-07'): post_final(src)
        p = os.path.join(folder, 'pages.json')
        with open(p, 'w') as f: json.dump(pages(T, share) if share or day > '2027-11-03' else {}, f)
        say(f'--- {day}'); update.main(['--from', src, '--now', day, '--out', folder, '--pages', p])
    return T


if __name__ == '__main__':
    rehearse(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else '2028-12-28', int(sys.argv[3]) if len(sys.argv) > 3 else 1)
