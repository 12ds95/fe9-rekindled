"""Check consecutive player-phase RPC rosters against GFEJ01 Trial Map scripts.

Input files contain [map, difficulty, enemies]. Each enemy has a map-unit
address, pidnum, jidnum, level, stats, current_hp, skills, and items as in
endgame_map_snapshot. Supply one local file per turn, starting at turn 1.
Only the aggregate report is suitable for publication.
"""
import argparse
from collections import Counter
import json
from pathlib import Path

from trial_balance import ROWS
from trial_map_simulation import cohorts, equipment, load, plan


def admitted(wave, present):
    """C93 tests ForceGetCount < 78 before each two-unit Dispos."""
    if len(wave) % 2 or present < 0:
        raise ValueError('Invalid C93 group or count')
    return wave[:2 * max(0, (79 - present) // 2)]


def identity(row):
    return row['pidnum'], row['jidnum'], row['level']


def roster(rows):
    by_address = {}
    for row in rows:
        addr = int(row['addr'], 16)
        if not 0x80000000 <= addr < 0x81800000 or addr in by_address:
            raise ValueError('Invalid or duplicate map unit')
        if not (0 < row['current_hp'] <= row['stats'][0]) or not row['items']:
            raise ValueError('Invalid live enemy')
        by_address[addr] = row
    if not by_address:
        raise ValueError('Empty enemy roster')
    return by_address


def check(before, after, wave, diff, weapons, *, capped=False):
    old, new = roster(before), roster(after)
    arrivals = [u for a, u in new.items() if a not in old or identity(u) != identity(old[a])]
    survivors = len(new) - len(arrivals)
    if capped:
        wave = admitted(wave, survivors)
    wanted = Counter()
    observed = Counter()
    for u in wave:
        level, sid, replacement, _ = plan(u, diff, 'tuned')
        if sid:
            raise ValueError('Unexpected elite in a reinforcement group')
        kit = list(u['kit'])
        if replacement:
            kit[0] = weapons[replacement]
        wanted[u['key'][1], u['job'], level, tuple(kit)] += 1
    # Opening-only skills must not leak into repeated groups of the same job.
    elite_skills = {(ch, pid, job, sid) for ch, minimum, pid, job, _, sid, _, _ in ROWS
                    if sid and diff >= minimum}
    chapters = {u['key'][0] for u in wave}
    for row in arrivals:
        for ch, pid, job, sid in elite_skills:
            if (ch in chapters and (pid, job) == identity(row)[:2]
                    and row['skills'][sid//32] & (1 << (sid%32))):
                raise ValueError(f'Unexpected elite skill {sid} on reinforcement')
        if row['current_hp'] != row['stats'][0]:
            raise ValueError('Not a fresh arrival')
        observed[(*identity(row), tuple(k for k, uses, _ in row['items'] if uses))] += 1
    if observed != wanted:
        raise ValueError(f'Unexpected {observed - wanted}, missing {wanted - observed}')
    return dict(before=len(old), left=len(old)-survivors, arrived=len(arrivals), after=len(new))


def audit(snapshots, doors=None):
    if len(snapshots) < 2:
        raise ValueError('Need consecutive player phases')
    units, scripts = load()
    _, _, ids = equipment()
    n, diff, previous = snapshots[0]
    groups = cohorts(n, scripts[n], units)
    if diff not in (0, 1, 2) or len(roster(previous)) != len(groups[0]):
        raise ValueError('Invalid opening roster')
    doors = doors or {}
    if any(n != 5 or k not in range(2, len(snapshots)+1) or not isinstance(v, str)
           or v not in groups for k, v in doors.items()):
        raise ValueError('Invalid door branch')
    results = []
    for turn, (chapter, difficulty, current) in enumerate(snapshots[1:], 2):
        if (chapter, difficulty) != (n, diff):
            raise ValueError('Map or difficulty changed')
        wave = groups.get(doors.get(turn, turn), [])
        counts = check(previous, current, wave, diff, ids, capped=n == 3)
        results.append(dict(turn=turn, **counts))
        previous = current
    if not any(r['arrived'] for r in results):
        raise ValueError('No wave observed')
    return dict(map=n, difficulty=diff, turns=results)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('files', nargs='+', type=Path)
    parser.add_argument('--door', nargs=2, action='append', metavar=('TURN', 'GROUP'), default=[])
    args = parser.parse_args()
    print(json.dumps(audit([json.loads(f.read_text()) for f in args.files],
                           {int(t): g for t, g in args.door}), indent=2))
