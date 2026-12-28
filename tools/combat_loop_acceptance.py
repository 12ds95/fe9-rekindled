"""Verify one isolated map or full battle through the next status command.

Input is a single trace. Each EVENT includes a frame, PC, r3, r4, result=r31,
lr=LR and the sampled HUD words. COST samples contain the two durability
bytes at the post-attempt PC. START and FINISH capture both map units.
"""
import argparse
import ast
from pathlib import Path

from mastery_impact_acceptance import log_receiver_events, require_receiver_hits, require_full_astra

ELITES = {'cat': 41, 'hawk': 45, 'crow': 67, 'tiger': 70, 'ire': 100}
AURAS = {'hawk': 'EID_ANGH1', 'crow': 'EID_ANGH2', 'ire': 'EID_ANGH3'}
IDLE = ('0x8027f65c', '0x8027f66c')


def check(ok, message):
    if not ok:
        raise ValueError(message)


def extract_hits(timeline):
    """Retain side and order, including a real counter or follow-up."""
    hits = []
    for i, (op, _, delta) in enumerate(timeline):
        if op not in (9, 21) or delta == 0:
            continue
        check(delta < 0 and i+1 < len(timeline), 'incomplete damage event')
        result = timeline[i+1][0]
        check(result in (80, 81), 'damage without a normal or critical hit')
        hits.append((int(op == 21), delta, result == 81))
    check(hits, 'no damaging hits')
    return hits


def check_astra_death(timeline, initial_hp):
    """A lethal contact ends the exchange, even when the weapon has uses left."""
    hp = list(initial_hp)
    expected = []
    for i, (op, _, delta) in enumerate(timeline):
        if expected:
            check(op not in (9, 21, 55), 'contact after knockout')
        if op not in (9, 21):
            continue
        target = int(op == 21)
        hp[target] += delta
        check(hp[target] >= 0, 'damage beyond remaining HP')
        if not hp[target]:
            # Contact, normal/critical result, then death of the same unit.
            expected.append((i+2, op+2))
    deaths = [(i, op) for i, (op, _, _) in enumerate(timeline) if op in (11, 23)]
    check(deaths == expected, 'Astra death position or side')


def status_cycle(opened, status, next_cmd, exited):
    script, pc, entered, sample = opened.split(' ', 3)
    check((script, pc) == ('0x8028437c', '0x802843cc'), 'status screen did not open')
    visible, hud, fade = ast.literal_eval(sample)
    check(int(hud, 16) == fade == 0, 'status screen obstructed')
    live, sample = exited.split(' ', 1)
    closed, hud, fade = ast.literal_eval(sample)
    check(live == 'False' and int(hud, 16) == fade == 0, 'status screen did not close')
    owner, sampled = status.split()
    phase, nxt = next_cmd.split()
    check(owner == '0x0' and phase in IDLE, 'HUD or player control')
    check(int(entered) <= visible <= int(sampled) < int(nxt) <= closed, 'status frame order')
    return int(entered), closed


def check_direct_contacts(at, hits):
    """Check a damaging Astra branch with attack motions suppressed."""
    times = [int(r[1]) for r in at(0x80098998)]
    check(times and len(times) == len(hits), 'missing direct receiver')
    # One dispatch starts a round. The same map proc handles all its contacts.
    dispatch = [int(r[1]) for r in at(0x80098340)]
    rounds = [times[i] for i, (side, _, _) in enumerate(hits) if not i or side != hits[i-1][0]]
    check(dispatch == rounds, 'unexpected direct round')
    for pc in (0x80097914, 0x80097C64, 0x80098608, 0x8017BA3C, 0x8017C9D4):
        check([int(r[1]) for r in at(pc)] == times, f'direct contact count or timing at {pc:#x}')
    for pc in (0x80097FEC, 0x80097920, 0x80097CB8, 0x800D31D0):
        check(not at(pc), f'unexpected motion or miss at {pc:#x}')
    # The native contact and sound still run. The direct dispatcher bypasses
    # the attack clip and enters the contact handler with its own link address.
    check(all(0x8179AA00 <= int(r[6].removeprefix('lr='), 16) < 0x8179B000
              for r in at(0x80097914)), 'contact outside quick phase handler')
    check(all(b - a >= 13 for a, b in zip(times, times[1:])), 'overlapping direct hits')
    exits = at(0x80097048)
    check(len(exits) == 1 and int(exits[0][1]) > times[-1], 'invalid direct exit')


def validate(lines, *, direct=False):
    lines = list(lines)

    def one(prefix):
        values = [s[len(prefix):].strip() for s in lines if s.startswith(prefix)]
        check(len(values) == 1, f'expected a single {prefix!r} record')
        return values[0]

    name, mode = one('CASE ').split()
    check(mode in ('map', 'full'), 'unknown battle mode')
    full = mode == 'full'
    start, finish = [ast.literal_eval('[' + one(k).replace('] [[', '], [[', 1) + ']')
                     for k in ('START ', 'FINISH ')]
    timeline = ast.literal_eval(one('TIMELINE '))
    for limit, current in ((3, 4), (15, 16)):
        maximum = next((hp for op, _, hp in timeline if op == limit), None)
        if maximum is not None:
            initial = next((hp for op, _, hp in timeline if op == current), None)
            check(initial is not None and 0 < initial <= maximum, 'invalid initial HP')
    hits = extract_hits(timeline)
    critical = [crit for _, _, crit in hits]
    events = [line.split() for line in lines if line.startswith('EVENT ')]
    frames = [int(r[1]) for r in events]
    check(frames and frames == sorted(frames), 'missing or unordered events')
    check(any(critical), 'critical control missing')

    def at(pc):
        return [r for r in events if int(r[2], 16) == pc]

    check(len(at(0x800D0F5C if full else 0x80097048)) == 1, 'missing battle exit')
    if direct:
        phase, player, enemy = map(int, one('DIRECT ').split())
        check(mode == 'map' and phase in (0, 1) and (player, enemy)[phase] == 2,
              'missing direct phase')
        check(name.startswith(('star', 'enemy')), 'direct check requires an Astra case')
        check_direct_contacts(at, hits)
    else:
        check(at(0x800CC030 if full else 0x80097FEC), 'missing animation')
    check(at(0x80052EEC), 'no effect creation')
    check(all(len(r) > 7 and len(r[7]) == 16 for r in events), 'missing HUD samples')
    owners = [int(r[7][8:], 16) for r in events]
    if name in ('enemy1', 'star1'):
        check(not any(owners) and not at(0x817DD260), 'unexpected skill on last use')
    else:
        check(any(owners), 'skill HUD never became active')
    for pc in ([0x801946B0] if full else [0x8017BA3C, 0x8017C9D4]):
        observed = at(pc)
        check([int(row[4], 16) for row in observed] == [delta & 0xffffffff for _, delta, _ in hits],
              f'HP sequence differs at {pc:#x}')
        if not full:
            check([int(r[3], 16) for r in observed] == [0x80310190 + side*20 for side, _, _ in hits],
                  'map HP side differs')
    for side in (0, 1):
        unit, after = start[side][0], finish[side][0]
        check(unit[:2] == after[:2], 'actor changed')
        check(unit[3] == next(v for op, _, v in timeline if op == (4, 16)[side]), 'initial HP')
        check(unit[3] + sum(delta for target, delta, _ in hits if target == side) == after[3], 'final HP')
    notices = [int(row[3], 16) for row in at(0x817DD260)]
    marks = 0
    if name in ELITES:
        sid = ELITES[name]
        mask = bytes.fromhex(start[1][1])[24:40]
        group = 4 * (sid // 32)
        check(int.from_bytes(mask[group:group+4], 'big') & (1 << (sid % 32)), 'enemy lacks skill')
        check(sid in notices, 'no skill notice')
        check(any(op == 9 for op, _, _ in timeline), 'no enemy attack')
        if name == 'cat':
            check(next(op for op, _, _ in timeline if op in (9, 21)) == 9, 'Vantage order')
        else:
            check(any(side == 0 for side, _, _ in hits), 'enemy never hit')
        if name in AURAS:
            key = AURAS[name]
            # In full mode the patched constructor substitutes the skill key
            # *inside* the native EID_K_ANGER call. Map mode calls it directly.
            effects = [r[1] for r in at(0x817D7424 if full else 0x817D6548) if r[-1] == key]
            calls = [r[1] for r in at(0x80052EEC) if r[-1] == ('EID_K_ANGER' if full else key)]
            check(effects and effects == calls, 'aura and constructor frames differ')
        if name == 'tiger':
            key = 'EID_K_ANGER' if full else 'EID_BUCHIKAMASHI'
            check(any(r[-1] == key for r in at(0x80052EEC)), 'missing Roar effect')
        if name in ('hawk', 'crow', 'tiger'):
            side, bits = {'hawk': (1, 0x6300), 'crow': (0, 0x80001), 'tiger': (0, 0x10000)}[name]
            check(int(start[side][0][5], 16) & bits == 0, 'status carried over')
            check(int(finish[side][0][5], 16) & bits == bits, 'status did not apply')
    else:
        side = int(name.startswith('enemy'))
        prefix = 'enemy' if side else 'star'
        check(name.startswith(prefix), 'unknown case')
        uses = int(name[len(prefix):])
        weapon = start[side][0][6][0]
        check(weapon[1] == uses, 'wrong initial durability')
        check_astra_death(timeline, [unit[0][3] for unit in start])
        swings = sum(target != side for target, _, _ in hits)
        marks = sum(op == 55 for op, _, _ in timeline)
        check(swings == min(5, 2*uses-1) or
              (0 < swings < min(5, 2*uses-1) and finish[1-side][0][3] == 0), 'Astra hit count')
        check(marks == (0 if uses == 1 else swings) and notices.count(49) == marks, 'Astra activation')
        costs = [row.split() for row in lines if row.startswith('COST ') and row.split()[2] == '0x801a4778']
        expected = []
        remaining = uses
        used = 0
        for target, _, _ in hits:
            used += target != side
            remaining = uses - (used+1)//2
            expected.append(remaining)
        check([int(r[7+side], 16) for r in costs] == expected, 'durability sequence')
        item = finish[side][0][6][0]
        check((item[1] if item else 0) == remaining, 'settled durability')
    returns = [line.split(' ', 2) for line in lines if line.startswith('RETURN ')]
    check(len(returns) == 2 and returns[0][1] in IDLE, 'missing map return')
    initial, hud, fade = ast.literal_eval(returns[0][2])
    check(int(hud, 16) == fade == 0, 'map obstructed')
    _, returned, when = returns[1]
    check(returned in IDLE, 'not at map idle')
    entered, exited = status_cycle(one('OPEN_STATUS '), one('STATUS '), one('NEXT '), one('AFTER_STATUS '))
    closed = one('CLOSED ')
    check(closed.startswith(f'{name} {mode} ') and closed.endswith(' []'), 'residual effect process')
    frame, owner, opacity = ast.literal_eval(closed.split(' ', 2)[2][:-3])
    check(int(owner, 16) == opacity == 0, 'HUD or fade still visible')
    check(frames[-1] < initial < int(when) < entered < exited <= frame, 'next command did not complete')
    # Every contact must be confirmed independently by the animation
    # driver, the receiver, the effect constructor and the HP callbacks.
    if marks and not direct:
        receivers = at(0x80112380 if full else 0x80098998)
        times = [r[1] for r in receivers]
        check(len(times) == len(hits), 'wrong number of contacts')
        combo = [t for t, (target, _, _) in zip(times, hits) if target != side]
        offsets = [0, 7, 17, 26, 75] if full else [0, 12, 24, 54, 125]
        check([int(t)-int(combo[0]) for t in combo] == offsets[:marks], 'Astra timing')
        check([r[1] for r in at(0x801946B0 if full else 0x8017BA3C)] == times, 'HP frame')
        if full:
            check([r[1] for r in at(0x8005EC88) if int(r[4], 16) == 0] == times,
                  'missing or extra motion contact')
            swords = [int(r[1])+1 for r in at(0x80144E80)
                      if int(r[1]) >= int(combo[0])-1 and 'SWORD_' in r[-1]]
            check(swords == list(map(int, combo)), 'wrong sword swing count or timing')
            damage = [r[1] for r in at(0x80144E80) if r[-1] == 'SFX_BTL_DAMAGE_SPECIAL2']
            sparks = [(r[1], r[-1]) for r in at(0x80052EEC)
                      if r[-1] in ('EID_K_ATTACK', 'EID_K_SP_ATTACK')]
            check(sparks == [(t, 'EID_K_SP_ATTACK' if c else 'EID_K_ATTACK')
                             for t, c in zip(times, critical)], 'wrong full impact')
            death_fx = [int(r[1]) for r in at(0x80052EEC) if r[-1] == 'EID_K_DEATH']
            check(len(death_fx) == int(finish[1-side][0][3] == 0) and
                  all(t > int(times[-1]) for t in death_fx), 'death presentation')
        else:
            check(not at(0x80097920), 'map animation continued after final contact')
            check([r[1] for r in at(0x80097C64)] == times, 'map motion count')
            check([r[1] for r in at(0x80098608)] == times, 'map contact count')
            damage = [r[1] for r in at(0x80144E50) if r[-1] == 'SFX_BMP_DAMAGE_SPECIAL2']
        check(damage == combo, 'Astra sound count or timing')
    if direct and marks:
        times = [r[1] for r in at(0x80098998)]
        combo = [t for t, (target, _, _) in zip(times, hits) if target != side]
        check([r[1] for r in at(0x80144E50) if r[-1] == 'SFX_BMP_DAMAGE_SPECIAL2'] == combo,
              'direct Astra sound count or timing')
    if full and marks:
        require_full_astra(lines, critical)
        clips = at(0x800CC030)
        expected = [(8 if target != side else 1, int(crit)) for target, _, crit in hits]
        if finish[1-side][0][3] == 0:
            expected[-1] = (8, 3)
            check(clips[-1][6] == 'lr=0x800cbfe8', 'missing lethal clip')
        check([(int(r[8][:8], 16), int(r[8][8:], 16)) for r in clips] == expected,
              'wrong Swordmaster animation or critical flag')
        prepared = [r for r in at(0x800CBD80) if r[-1] == 'EID_SP_ATTACK']
        check(len(prepared) == sum(critical), 'critical effect preparation count')
    else:
        require_receiver_hits(mode, log_receiver_events(lines, mode, name), critical)
    if not full:
        impacts = [(r[1], r[-1]) for r in at(0x80052EEC) if r[-1] in ('EID_ATTACK', 'EID_SP_ATTACK')]
        expected = [(r[1], 'EID_SP_ATTACK' if c else 'EID_ATTACK')
                    for r, c in zip(at(0x80098998), critical)]
        check(impacts == expected, 'map impact effects differ')
    return name, mode, hits


def validate_astra_comparison(traces):
    """Six native counters with per-impact sound, response and FX samples."""
    evidence = {}
    setup = None
    for raw in traces:
        rows = list(raw)
        name, mode, hits = validate(rows)
        check(name == 'enemy8' and len(hits) == 6 and hits[0][2], 'missing critical control')
        baseline = [r for r in rows if r.startswith(('START ', 'FORECAST '))]
        check(len(baseline) == 2 and (setup is None or setup == baseline), 'changed combatants')
        setup = baseline
        crits = tuple(c for _, _, c in hits[1:])
        key = mode, crits
        check(key not in evidence, 'duplicate trial')
        events = [row.split() for row in rows if row.startswith('EVENT ')]

        def at(pc):
            return [r for r in events if int(r[2], 16) == pc]

        full = mode == 'full'
        frames = [r[1] for r in at(0x80112380 if full else 0x80098998)][1:]
        expected_offsets = ([0, 7, 17, 26, 75] if full else [0, 12, 24, 54, 125])
        check([int(f)-int(frames[0]) for f in frames] == expected_offsets,
              'native combo hit timing changed')
        if full:
            sounds = [(r[1], r[-1]) for r in at(0x80144E80)
                      if r[1] in frames and r[-1].startswith('SFX_BTL_DAMAGE_')]
            check(sounds == [(f, 'SFX_BTL_DAMAGE_' + s) for f in frames
                             for s in ('SPECIAL2', 'FINISH1', 'SPECIAL1')], 'full sound mismatch')
            camera = [r[1] for r in at(0x800E5158)
                      if r[6] == 'lr=0x800cf304' and (r[4], r[8]) == ('0x0', '0x3c')]
            check(camera == frames, 'full response mismatch')
        else:
            sounds = [r[1] for r in at(0x80144E50) if r[-1] == 'SFX_BMP_DAMAGE_SPECIAL2']
            check(sounds == frames, 'map sound mismatch')
            for pc, field, normal, critical in ((0x8018A8BC, 3, 15, 60), (0x80024A1C, 4, 8, 16)):
                observed = [(r[1], int(r[field], 16)) for r in at(pc) if r[1] in frames]
                check(observed == [(f, critical if c else normal) for f, c in zip(frames, crits)],
                      'map hit response mismatch')
            check([r[1] for r in at(0x8017BC38) if r[1] in frames] ==
                  [f for f, c in zip(frames, crits) if c], 'map critical callback mismatch')
        evidence[key] = tuple(-delta for _, delta, _ in hits[1:])
    patterns = [(False,)*5, (True,)*5, (False, False, True, True, True)]
    check(set(evidence) == {(mode, seq) for seq in patterns for mode in ('map', 'full')},
          'need ordinary, critical and mixed combos in both modes')
    for seq in patterns:
        check(evidence['map', seq] == evidence['full', seq], 'damage differs between modes')
    normal, critical, mixed = [evidence['map', seq] for seq in patterns]
    check(len(set(normal)) == len(set(critical)) == 1 and 0 < normal[0] < critical[0] and
          mixed == normal[:2] + critical[2:], 'inconsistent ordinary and critical damage')
    return normal, critical, mixed


def validate_trade(lines):
    """Chapter 19 two-sword regression, including the counterattack delay."""
    def swords(unit):
        return [(uses, (tag << 8) | owner) for item in unit[6] if item
                for iid, uses, _, tag, owner in [item] if iid == 1]

    def row(expected):
        index, line = next(records, (-1, ''))
        check(line.startswith(expected + ' '), f'expected {expected}, found {line[:40]}')
        return index, line[len(expected)+1:]

    def inventory(step, attacker, partner, active):
        _, raw = row('ITEM ' + step)
        a, p, _, (frame, hud, fade) = ast.literal_eval('[' + raw.replace('] [', '], [') + ']')
        check(a[1] == 'PID_IKE' and p[1] == 'PID_KILROY', 'participants changed')
        check(swords(a) == attacker and swords(p) == partner, step + ' identity or durability')
        check(int(a[5], 16) == active and not int(hud, 16) and not fade, step + ' status')
        frames.append(frame)

    def proc():
        _, raw = row('events')
        events = ast.literal_eval(raw)
        check([v for op, _, v in events if op == 67] == [0], 'expected one Shatter')
        check(events.index((67, 0, 0)) < next(i for i, e in enumerate(events) if e[0] == 9 and e[2] < 0),
              'expected Shatter from a damaging counter')

    def trade_menu(selections):
        _, coords = row('TRADE TARGET')
        check(coords == '(10, 33) (10, 33)', 'trade cursor not on Ike')
        for expected in selections:
            _, value = row('TRADE')
            check(tuple(map(int, value.split())) == expected, 'wrong trade partner or inventory row')

    def end_turn():
        phases = 0
        for _, entry in records:
            if entry.startswith('TURN '):
                check(entry[5:] in IDLE and phases, 'enemy phase missing or no player return')
                return
            fields = entry.split()
            check(fields[0] == 'PHASE' and fields[2] == '1', 'expected enemy phase')
            frames.append(int(fields[1]))
            phases += 1
        raise ValueError('missing player turn')

    def next_command():
        _, opened = row('OPEN_STATUS')
        _, status = row('STATUS')
        _, nxt = row('NEXT')
        _, exited = row('AFTER_STATUS')
        frames.extend(status_cycle(opened, status, nxt, exited))

    prefixes = ('ITEM ', 'events ', 'OPEN_STATUS ', 'STATUS ', 'NEXT 0x', 'AFTER_STATUS ',
                'TRADE ', 'PHASE ', 'TURN ', 'SWORD ', 'FINAL ', 'ROW ', 'BACK ')
    records = ((i, s.strip()) for i, s in enumerate(lines) if s.startswith(prefixes))
    frames = []
    a, b, first, second = (29, 0), (19, 0), (29, 0xB301), (18, 0xB301)
    inventory('starting', [(30, 0), b], [], 0)
    proc()
    inventory('marked', [first, b], [], 2)
    next_command()
    trade_menu([(0, 4, 0), (1, 4, 0), (1, 1, 0), (1, 0, 0), (0, 0, 1), (1, 0, 0)])
    inventory('traded', [b], [first], 2)
    end_turn()
    inventory('returned', [b], [first], 2)
    inventory('before-expiry', [b], [first], 2)
    inventory('expired', [b], [a], 0)
    next_command()
    trade_menu([(0, 0, 0), (1, 1, 1), (1, 1, 0)])
    inventory('received', [b, a], [], 0)
    end_turn()
    inventory('returned', [b, a], [], 0)
    proc()
    next_command()
    inventory('second-proc', [second, a], [], 2)
    end_turn()
    inventory('returned', [second, a], [], 2)
    row('ROW (0,')
    _, weakened = row('SWORD B')
    row('BACK (0,')
    row('ROW (1,')
    _, restored = row('SWORD A')
    power_b, uses_b, foe, slot_b = weakened.split()
    power_a, uses_a, target, slot_a = restored.split()
    check((uses_b, uses_a, foe) == ('18', '29', target), 'different forecast opponents or items')
    check(slot_b.endswith('b301ff') and slot_a.endswith('0000ff'), 'forecast tag or slot')
    check(int(power_a) == int(power_b)+2, 'iron sword forecast must differ by 2')
    _, final = row('FINAL')
    unit, timeline = final.split(' 0 [', 1)
    check(swords(ast.literal_eval(unit)) == [(28, 0), (18, 0)], 'post-combat swords')
    events = ast.literal_eval('[' + timeline)
    check((5, 0, int(power_a)) in events and any(e[0] == 23 for e in events), 'actual strike')
    next_command()
    check(not list(records) and all(i < j for i, j in zip(frames, frames[1:])), 'trace order')
    return int(power_b), int(power_a)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('trace', type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--compare', nargs=5, type=Path, help='five other Astra traces for 3 pairs')
    mode.add_argument('--trade', action='store_true', help='Chapter 19 two-sword trace')
    mode.add_argument('--direct', action='store_true', help='Astra with attack motions suppressed')
    args = parser.parse_args()
    if args.compare:
        print(validate_astra_comparison(p.read_text().splitlines() for p in (args.trace, *args.compare)))
    elif args.direct:
        print(validate(args.trace.read_text().splitlines(), direct=True))
    else:
        print((validate_trade if args.trade else validate)(args.trace.read_text().splitlines()))
