"""Conditional stress test for C96. Hold the observed enemy order fixed.

A controlled target cannot counter or evade. This model conditions on seven
normal hits. It does not estimate the probability of the preceding staff hit
or how the AI will divide its attacks between multiple deployed characters.
"""
import argparse
from collections import Counter
from dataclasses import replace
import json
from pathlib import Path

from trial_map_simulation import Fighter, cohorts, equipment, hit_chance, load, party, plan

# Original deployment coordinates, actual weapon used, attack stat.
FOCUS = (
    ((36, 23), 'IID_PURGE', 2),
    ((29, 21), 'IID_PURGE', 2),
    ((31, 31), 'IID_SLENDERSPEAR', 1),
    ((29, 31), 'IID_SILVERBOW', 1),
    ((29, 27), 'IID_SILVERBOW', 1),
    ((36, 27), 'IID_SILVERBOW', 1),
    ((38, 28), 'IID_THUNDERSTORM', 2),
)


def damage_rolls(unit, stat, level, diff, weapon, target):
    """Enumerate the 20 growth multipliers for the relevant attack stat."""
    growth = unit['growth'][stat] * level + unit['pre'][stat] * (10 + 3*diff)
    for factor in range(90, 110):
        values = list(unit['base'])
        values[stat] = min(unit['caps'][stat], values[stat] + growth * factor // 10000)
        actor = Fighter(tuple(values), weapon)
        yield hit_chance(actor, target, values[0], target.stats[0], 3 if stat == 2 else 2)[2]


def pressure(opening, weapons, target, diff, variant):
    by_xy = {u['key'][3][:2]: u for u in opening}
    mass = Counter({0: 1})
    steps = []
    for xy, name, stat in FOCUS:
        u = by_xy[xy]
        if name not in u['kit']:
            raise ValueError(f'Missing weapon {name} at {xy}')
        level, sid, new, _ = plan(u, diff, variant)
        if variant == 'dev188' and diff == 2 and u['level'] == 15:
            level = 16
        if sid or new:
            raise ValueError('Focus case needs a new damage model')
        rolls = Counter(damage_rolls(u, stat, level, diff, weapons[name], target))
        after = Counter()
        for damage, count in rolls.items():
            for previous, weight in mass.items():
                after[previous + damage] += weight * count
        mass = after
        total = sum(mass.values())
        steps.append(dict(hits=len(steps)+1, mean=round(sum(d*c for d,c in mass.items()) / total, 3),
                          lethal=round(100*sum(c for d,c in mass.items() if d >= target.stats[0])/total, 3)))
    return steps


def simulate(team):
    units, schedule = load()
    opening = cohorts(6, schedule[6], units)[0]
    weapons, skills, _ = equipment()
    ike = party(team, weapons, skills)['PID_IKE']
    out = []
    for diff in range(3):
        for variant in ('base', 'dev188', 'tuned'):
            for resistance in (0, 3):
                stats = list(ike.stats)
                stats[7] += resistance
                target = replace(ike, stats=tuple(stats))
                for step in pressure(opening, weapons, target, diff, variant):
                    out.append(dict(difficulty=diff, variant=variant, extra_res=resistance, **step))
    return out


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('team', type=Path)
    args = parser.parse_args()
    print(json.dumps(simulate(json.loads(args.team.read_text())), indent=2))
