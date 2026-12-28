# Forecast Report Card

Five election forecasts and one search for a missing plane, graded from A+ to F on what really happened.

**Site:** https://ka82205.github.io/forecast-report-card/

| Report card | What gets a letter |
|---|---|
| [The Margin](https://ka82205.github.io/the-margin/) | President: the winner, the national vote, electoral votes, states called, the average miss in a state. Senate and House: control, seats, races called, the average miss in a race. Governors: races won, races called, the average miss |
| [Tipping Point](https://ka82205.github.io/tipping-point/) | The same five marks for president, and each of its two models by itself |
| [Misery and Momentum](https://ka82205.github.io/misery-and-momentum/) | The winner it names. It gives no odds, so it is an A+ or an F |
| [Two Pillars](https://ka82205.github.io/two-pillars/) | The winner, the national vote, electoral votes |
| [Second Chance](https://ka82205.github.io/second-chance/) | The winner, on the odds it gives, and the national vote |
| [MH370 crowd forecast](https://ka82205.github.io/mh370-crowd-forecast/) | How far the best pin was, the odds it gave the spot, whether it was right that a search had or had not missed it, and how many experts it beat |

Every state, race and district gets a letter of its own too.

## What happens when

All times are Eastern.

| When | What |
|---|---|
| Whenever the page is opened | Each site's forecast is read from the site itself and shown in pencil, as it stands there that minute |
| Several times a day | The timed job reads the sites too: for the past grades, the names and the logos, and for a copy of the forecasts to show when a site cannot be reached |
| Midnight as October 9, 2027 begins | Louisiana's governor race locks |
| Midnight as November 2, 2027 begins | Kentucky's and Mississippi's lock |
| Midnight as November 7, 2028 begins | Everything else locks |
| While votes are counted | A test is graded, in pencil, once every race in it is decided |
| Seven weeks after Election Day (December 26, 2028) | If every result is in, the grades go up in red marker and nothing is read again |
| The day MH370 is found | See "By hand" |

**A locked answer** is what the site said at that midnight. It is read from the version of that site's repository that stood then, so it does not matter when the timed job runs. It is written to `data/answers/final.json` once and never changed.

## The grades

The scale is in `report/grade.py` and on the site under "How the grades work". It was set on December 24, 2026, before any of these elections. For a sense of it: copying the last election's winner, vote and map averages a C− from 2008 to 2024 (a test works that out again).

- A forecast that gives odds is marked on the odds it gave to what happened. 50% is a C.
- One state or race cannot do better than a D+ if the wrong winner was picked.
- The report cards are not a ranking: The Margin is marked on every state, seat and race, Misery and Momentum on the winner alone.
- Every average is a plain one. The 2027 governors get a grade of their own that stays out of the 2028 card.
- Every number is the one on the forecast's own site, worked out and rounded the way its page does it.
- Numbers are marked as the page shows them, so a miss of 1.04, shown as 1.0, counts as 1.0. A miss is worked out before rounding, as on the sites, so it can look a tenth away from the gap between the two numbers beside it.

**Final grades are the ones that count**: what a forecast said before the vote, against what happened.

**Past grades are not a record.** They mark each site's own back-tests: today's methods on past elections, chosen by people who knew how those came out. The one exception is Tipping Point in 2020 and 2024, which averages forecasts its models' authors published before the vote.

## By hand

Two things can be put in by hand. Each is a small file in `data/`; the next run picks it up.

**The plane is found**: `data/found.json`. Degrees south and east, and the day it was found. The forecast is put back to how it stood before that day and graded.

```json
{"lat": 34.2, "lon": 93.8, "date": "2027-03-01", "source": "https://..."}
```

Whether a search had already covered the place is worked out from the seabed right there. If the finders say otherwise, add `"scanned": true` or `"scanned": false`.

**A result is missing or wrong**: `data/corrections.json`. Results come from Wikipedia. If a page is laid out in a way the readers do not know, give the race here and it is taken as it is. `was` is the Democrats' share of the two-party vote for a state in the presidential race, and Democrat minus Republican in points for every other race.

```json
{"2028": {"senate": {"places": {"KS": {"was": -8.1, "won": "R"}}},
          "president": {"places": {"ME2": {"was": 46.2, "won": "R"}}, "vote": 51.2}}}
```

If something has been out of reach for three days, `data/trouble.json` says what, and a run fails once a week so that GitHub sends an email.

## What is where

- `docs/` is the site: plain HTML, CSS and JavaScript, no build step. `app.js` puts `data.json` on paper, `live.js` puts what the sites say this minute over it, `marks.js` draws the letters, `plane.js` runs the MH370 site's own model in the browser and grades it.
- `update.py` does everything on the timer. `report/feeds.py` reads the sites (the same way as `docs/live.js`; a test holds the two together), `report/practice.py` their back-tests, `report/results.py` the results, and `report/mark.py` marks one against the other.
- `data/answers/` holds the forecasts: the latest, a dated copy each month (each week in the last hundred days), and the final ones. The dated copies are for "If the test had been earlier".
- The past grades of The Margin's Senate and House forecasts go race by race through the lists it keeps in `data/senate/backtest_races.csv` and `data/house/backtest_districts.csv`. If a list does not add up to the totals on its Back-tests tab, the grade goes by the totals and the list is left out.
- `docs/mh370/` is a copy of the MH370 forecast's own data and model, for when the page cannot get them from that site. A new copy goes up only if it still runs here (`report/plane_check.js`).
- Written here by hand: the one-line descriptions, the grading scale and its wording.

**If one of the sites changes** what a number on its front page or record page stands for, or how it is rounded, change it in `report/feeds.py` and `docs/live.js` (forecasts) or `report/practice.py` (past tests) as well. `tests/match.py` opens the report card and the sites in a browser and compares every number they share. It runs once a week (`.github/workflows/match.yml`), and that run fails, so that GitHub sends an email, only if a number is different.

## Run it

Python 3.12 with nothing to install, and Node for the MH370 check.

```
python update.py                                   # what the timer runs
python -m unittest discover tests                  # the tests, off the network
python tests/match.py -v                           # the published pages side by side in Chrome (pip install playwright)
python tests/world.py /tmp/rehearsal 2028-11-20    # play 2027 and 2028 through with made-up results
python -m http.server -d docs                      # look at the site
```

## Credits

Results: Wikipedia, CC BY-SA 4.0. Scanned seabed and the 7th arc: [MH370 Open Search Map](https://github.com/lilani-dk/mh370-open-search-map), CC BY 4.0, which builds on Geoscience Australia data © the Governments of Australia, Malaysia and the People's Republic of China. Coastline: Natural Earth. Type: TeX Gyre Schola, Handlee and Permanent Marker, with their licenses in `docs/fonts/`.
