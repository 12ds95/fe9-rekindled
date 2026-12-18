"""Aggregate complete paired benchmark batches, excluding any stale files."""
import argparse
from collections import Counter
import json
from math import ceil
from pathlib import Path
from random import Random
from statistics import mean, median

from enemy_ai_benchmark import ARMS, MAPS, MAX_PHASE_PROBES, STAFF, TILES


def totals(pairs, reference):
    result = {}
    for arm in pairs[0]:
        rows = [pair[arm] for pair in pairs]
        baselines = [pair[reference] for pair in pairs]
        phases = sorted(ns / 1e6 for row in rows for ns in row['phase_ns'])
        counts = Counter()
        for row in rows:
            counts.update(row['decisions'])
        counts['peak_probes'] = max(row['decisions']['peak_probes'] for row in rows)
        if counts['peak_probes'] > MAX_PHASE_PROBES or not phases:
            raise ValueError('Invalid probe budget or empty sample')
        common = [(a, b) for a, b in zip(rows, baselines) if a['cleared'] and b['cleared']]
        losses = [len(a['casualties']) - len(b['casualties']) for a, b in zip(rows, baselines)]
        result[arm] = {
            'n': len(rows), 'stops': dict(Counter(str(a['stop']) for a in rows)),
            'clear': sum(bool(a['cleared']) for a in rows),
            'clear_without_loss': sum(bool(a['cleared']) and not a['casualties'] for a in rows),
            'gained': sum(bool(a['cleared']) and not b['cleared'] for a, b in zip(rows, baselines)),
            'lost': sum(bool(b['cleared']) and not a['cleared'] for a, b in zip(rows, baselines)),
            'common': len(common),
            'turn_delta': mean(a['turns'] - b['turns'] for a, b in common) if common else None,
            'turns_on_clear': sum(a['turns'] for a in rows if a['cleared']),
            'first_losses': sum(len(a.get('first_casualties', [])) for a in rows),
            'losses': sum(len(a['casualties']) for a in rows),
            'loss_up': sum(x > 0 for x in losses), 'loss_down': sum(x < 0 for x in losses),
            'enemy_alive': sum(a['enemy_remaining'] for a in rows),
            'enemy_hp': sum(a.get('enemy_hp', 0) for a in rows),
            'player_hp': sum(a.get('player_hp', 0) for a in rows),
            'player_attacks': sum(a['combat'].get('player', 0) for a in rows),
            'player_heals': sum(a['heals'] for a in rows),
            'enemy_attacks': sum(a['combat'].get('enemy', 0) for a in rows),
            'phase_count': len(phases), 'median_ms': median(phases),
            'p95_ms': phases[ceil(.95 * len(phases)) - 1], 'max_ms': phases[-1],
            'mean_ms': mean(phases), 'decisions': dict(counts),
        }
    return result


def read_pair(path, narrow, labels):
    rows = json.loads(path.read_text())
    if labels is None:
        rows = {'map': rows}
    elif set(rows) != set(labels):
        raise ValueError(f'Unexpected local seeds in {path}')
    expected = set(ARMS if labels is None else ARMS[:3] if narrow else ('local', 'triage', 'attack'))
    if any(set(pair) != expected for pair in rows.values()):
        raise ValueError(f'Incomplete arms in {path}')
    if narrow:
        extra = json.loads((path.parent / 'narrow' / path.name).read_text())
        if labels is None:
            extra = {'map': extra}
        if set(rows) != set(extra) or any(set(pair) != {'narrow'} for pair in extra.values()):
            raise ValueError(f'Incomplete follow-up in {path}')
        for key, pair in rows.items():
            pair.update(extra[key])
    return list(rows.values())


def paired_intervals(pairs, seeds):
    """Resample seed blocks, keeping all layouts and both strategies paired."""
    blocks = []
    for index in range(seeds):
        group = pairs[index::seeds]
        blocks.append((
            sum(p['two']['cleared'] - p['native']['cleared'] for p in group),
            sum(len(p['two']['casualties']) - len(p['native']['casualties']) for p in group),
        ))
    rng = Random(35023)
    clears, casualties = [], []
    for _ in range(10000):
        sample = rng.choices(blocks, k=seeds)
        clears.append(100 * sum(c for c, _ in sample) / len(pairs))
        casualties.append(sum(n for _, n in sample) / len(pairs))
    return {label: [ordered[249], ordered[9749]]
            for label, ordered in (('clear_pp', sorted(clears)), ('losses', sorted(casualties)))}


def summarize(root, first, seeds, local, turns):
    labels = [str(seed) for seed in range(35000, 35000 + local)]
    report = {}
    for case in TILES:
        report[case] = totals(read_pair(root / f'{case}.json', True, labels), 'native')
    for case in STAFF:
        for focus in ('front', 'bishop'):
            label = f'{case}-{focus}'
            report[label] = totals(read_pair(root / f'{label}.json', False, labels), 'local')
    all_maps = []
    for layout in MAPS:
        group = '-'.join(layout)
        pairs = []
        for seed in range(first, first + seeds):
            path = root / f'{group}-{seed}-{turns}.json'
            pairs.extend(read_pair(path, True, None))
        report[group] = totals(pairs, 'native')
        all_maps.extend(pairs)
    report['endgame'] = totals(all_maps, 'native')
    report['two_minus_native_95'] = paired_intervals(all_maps, seeds)
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('--seeds', type=int, default=20)
    parser.add_argument('--first', type=int, default=35023)
    parser.add_argument('--local', type=int, default=256)
    parser.add_argument('--turns', type=int, default=48)
    args = parser.parse_args()
    stats = summarize(args.root, args.first, args.seeds, args.local, args.turns)
    (args.root / 'summary.json').write_text(json.dumps(stats, indent=2, sort_keys=True) + '\n')
