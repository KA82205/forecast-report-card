"""The grading scale, and how a forecast is marked against it.

The scale was set on December 24, 2026, before any of the elections it is for. Each measure has twelve cut-offs, one for each
letter from A+ down to D-; anything past the last one is an F. Two yardsticks were used to place them (tests/test_grade.py works
the first one out again):

    copying the last election, map and winner, averages a C- over 2008 to 2024;
    the PollyVote, which averages many forecasts, averages an A- on the national vote with its last forecasts of seven elections.

A subject's grade is the plain average of its marks (A+ = 4.3, A = 4.0, A- = 3.7 ... D- = 0.7, F = 0), put back into the
nearest letter. A student's grade is the average of its subjects. Nothing is weighted and nothing is dropped.
"""
import math

LETTERS = ['A+', 'A', 'A-', 'B+', 'B', 'B-', 'C+', 'C', 'C-', 'D+', 'D', 'D-', 'F']
POINTS = dict(zip(LETTERS, [4.3, 4.0, 3.7, 3.3, 3.0, 2.7, 2.3, 2.0, 1.7, 1.3, 1.0, 0.7, 0.0]))

# more: a bigger number is better (a chance given to what happened, a share called right). Otherwise it is a miss.
# whole: the page shows this one without decimals, so it is marked without them too.
# None: that letter cannot be earned on this measure, because whole states or whole seats jump over it.
SCALE = {
    'chance': {'more': True, 'whole': True, 'cuts': [95, 88, 82, 75, 68, 62, 56, 50, 44, 37, 30, 20],
               'what': 'Chance given to what happened', 'unit': '%', 'who': 'Every winner, and whether MH370 had been searched over'},
    'vote': {'cuts': [0.5, 0.8, 1.0, 1.2, 1.4, 1.6, 1.8, 2.0, 2.3, 2.5, 2.8, 3.0],
             'what': 'Miss on the national vote', 'unit': 'points of vote share', 'who': 'President'},
    'states': {'more': True, 'cuts': [100, 98, None, 96, 94, None, 92, 90, None, None, 88, None],
               'what': 'States called right', 'unit': '% of the 50 states', 'who': 'President'},
    'state_miss': {'cuts': [1.2, 1.5, 1.7, 1.9, 2.1, 2.3, 2.5, 2.7, 2.9, 3.1, 3.3, 3.5],
                   'what': 'Average miss in a state', 'unit': 'points of vote share', 'who': 'President'},
    'ev': {'cuts': [10, 20, 25, 30, 40, 50, 60, 70, 80, 90, 100, 110],
           'what': 'Miss on electoral votes', 'unit': 'electoral votes', 'who': 'President'},
    'seats': {'cuts': [0, 1, None, None, 2, None, None, 3, None, None, 4, None],
              'what': 'Miss on seats won', 'unit': 'seats', 'who': 'Senate and governors'},
    'house_seats': {'cuts': [3, 5, 7, 9, 11, 13, 15, 17, 20, 22, 25, 28],
                    'what': 'Miss on seats won', 'unit': 'seats', 'who': 'House'},
    'races': {'more': True, 'cuts': [99, 97, 95.5, 94, 92.5, 91, 90, 89, 88, 87, 85.5, 84],
              'what': 'Races called right', 'unit': '% of races', 'who': 'Senate and governors'},
    'districts': {'more': True, 'cuts': [98.5, 98, 97, 96.5, 96, 95, 94.5, 94, 93, 92, 91, 90],
                  'what': 'Districts called right', 'unit': '% of districts both parties ran in', 'who': 'House'},
    'race_miss': {'cuts': [3, 3.5, 4, 4.5, 5, 5.5, 6, 6.5, 7, 7.5, 8, 9],
                  'what': 'Average miss in a race', 'unit': 'points of margin', 'who': 'Senate and House'},
    'governor_miss': {'cuts': [4, 5, 5.5, 6, 7, 7.5, 8, 9, 9.5, 10, 11, 12],
                      'what': 'Average miss in a race', 'unit': 'points of margin', 'who': 'Governors'},
    'pin_miles': {'whole': True, 'cuts': [10, 25, 50, 75, 100, 125, 150, 200, 250, 300, 400, 500],
                  'what': 'From our best pin to the plane', 'unit': 'miles', 'who': 'MH370'},
    'pin_odds': {'more': True, 'cuts': [95, 90, 80, 70, 60, 50, 40, 30, 20, 10, 5, 2],
                 'what': 'Odds we gave the spot', 'unit': "% of our best spot's odds", 'who': 'MH370'},
    'experts': {'more': True, 'cuts': [100, 94, 89, 84, 78, 73, 68, 63, 57, 52, 45, 35],
                'what': 'Expert guesses our pin beat', 'unit': '% of the guesses', 'who': 'MH370'},
}
# One state or one race on its own (the letters on the maps). A state is in points of vote share, a race in points of margin.
SCALE_ONE = {
    'state': [0.5, 1.0, 1.4, 1.8, 2.2, 2.6, 3.0, 3.5, 4.0, 4.5, 5.0, 6.0],
    'race': [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12],
}


def letter(measure, value):
    """The letter a value earns. Values are compared as the page shows them, so it never says 1.0 and marks 1.04."""
    s = SCALE[measure]; v = math.floor(value + 0.5) if s.get('whole') else math.floor(10 * value + 0.5 + 1e-9) / 10
    for l, cut in zip(LETTERS, s['cuts']):
        if cut is None: continue
        if (v >= cut) if s.get('more') else (v <= cut): return l
    return 'F'


def letter_one(kind, miss, right):
    """The letter for one state or race: how close it came, and never better than a D+ when it picked the wrong winner."""
    v = math.floor(10 * abs(miss) + 0.5 + 1e-9) / 10
    got = next((l for l, cut in zip(LETTERS, SCALE_ONE[kind]) if v <= cut), 'F')
    return got if right or LETTERS.index(got) >= LETTERS.index('D+') else 'D+'


def nearest(points):
    """The letter closest to a number of points; halfway between two, the better one."""
    return min(LETTERS, key=lambda l: (round(abs(POINTS[l] - points), 9), -POINTS[l]))


def average(letters):
    """(the letter, the points) for a list of letters; None for an empty one."""
    p = [POINTS[l] for l in letters if l]
    return (nearest(sum(p) / len(p)), round(sum(p) / len(p), 2)) if p else None
