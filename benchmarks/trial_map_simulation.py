"""Read-only GFEJ01 Trial Map audit and deterministic cohort stress test.

Use a local JSON list of ordinary-save combatants with the fields emitted by
endgame_map_snapshot (including equipped items). No GCI or process writes.
"""
import argparse
from collections import defaultdict
from dataclasses import replace
from pathlib import Path
import json
import random
import struct

from boss_balance_probe import Fighter, equip, hit_chance
from endgame_map_probe import data
from fe9_boss_audit import Gcz, files, metadata, unpack
from boss_tuning import rom
from ranged_swords import SWORDS, item_key
from trial_balance import ROWS, LEVELS, WYVERN_STARTS

NATURAL = {98: 'IID_CROWBEAK', 90: 'IID_TIGERNAIL', 91: 'IID_CATNAIL'}


OPERANDS = {op: 1 if op % 2 else 2 for op in range(1, 0x19)}
OPERANDS.update(zip(range(0x19, 0x1f), (1, 2, 4, 1, 2, 4)))
OPERANDS.update({0x37: 1, 0x38: 3, 0x40: 4, 0x41: 1})
OPERANDS.update({op: 2 for op in range(0x3a, 0x3f)})


def cstring(data, offset):
    return data[offset:data.index(0, offset)].decode('shift_jis')


def section(raw, roots, name, key, stride):
    pos = roots[name]
    return {key(p): p for p in range(pos + 4, pos + 4 + struct.unpack_from('>I', raw, pos)[0] * stride, stride)}


def attributes(raw, pos, offset, signed=False):
    return struct.unpack_from('>8' + ('b' if signed else 'B'), raw, pos + offset)


def weakness(jid):
    flags = set()
    if any(x in jid for x in ('HAWK', 'CROW', 'PEGASUS', 'FALCON', 'DRAGONMASTER', 'WYVERN')):
        flags.add('fly')
    if any(x in jid for x in ('ARMOR', 'GENERAL')):
        flags.add('armor')
    if any(x in jid for x in ('PALADIN', 'SOCIALKNIGHT')):
        flags.add('knight')
    if any(x in jid for x in ('CAT', 'TIGER', 'LION', 'HAWK', 'CROW')):
        flags.add('alize')
    return frozenset(flags)


def waves(script):
    """Decode every Dispos, including C95 branches after early returns."""
    assert script[:4] == b'cmb\0'
    base, table = struct.unpack_from('<II', script, 36)
    scenes = []
    while (scene := struct.unpack_from('<I', script, table)[0]):
        scenes.append(scene)
        table += 4
    scenes.sort()
    for scene, end in zip(scenes, scenes[1:] + [len(script)]):
        pc = struct.unpack_from('<I', script, scene+4)[0]
        turn = struct.unpack_from('<H', script, scene+20)[0] if script[scene+12] == 3 else 0
        prev = None
        while pc < end and (op := script[pc]):
            assert op <= 0x41
            size = OPERANDS.get(op, 0)
            operand = script[pc+1:pc+1+size]
            if op == 0x38 and prev and prev.startswith('trial_'):
                call = cstring(script, base + int.from_bytes(operand[:2], 'big'))
                if call in ('Dispos', 'InstantDispos') and 'mikata' not in prev:
                    yield (0 if call == 'InstantDispos' else turn or -1), prev
            prev = cstring(script, base+int.from_bytes(operand, 'big')) if 0x1c <= op <= 0x1e else None
            pc += size + 1


def load():
    disc = Gcz(rom.WIDE)
    try:
        fst = {n: (a, b) for n, a, b in files(disc)}
        raw = disc.read(*fst['FE8Data.bin'])
        roots, ref, _ = metadata(raw)
        people = section(raw, roots, 'PersonData', ref, 84)
        jobs = section(raw, roots, 'JobData', ref, 100)
        items = section(raw, roots, 'ItemData', ref, 96)
        ids = {k: i for i, k in enumerate(items, 1)}
        deployment, schedule = {}, {}
        for n in range(1, 7):
            chapter = roots['ChapterData'] + 4 + (37+n)*92
            assert raw[chapter+60:chapter+64] == bytes((90+n, 0, 0, 0))
            path = f'zmap/trial_{n:02}/dispos.cmp'
            members = unpack(disc.read(*fst[path]))
            assert set(members) == {'dispos_c.bin'}
            d = members['dispos_c.bin']
            groups, name, _ = metadata(d)
            schedule[n] = list(waves(disc.read(*fst[f'Scripts/C9{n}.cmb'])))
            for group, start in groups.items():
                for i in range(d[start]):
                    a = start+4+108*i
                    if d[a+97] != 1:
                        continue
                    pid, jid = name(a), name(a+4)
                    p, j = people[pid], jobs[jid]
                    job = 1 + (j-roots['JobData']-4)//100
                    person = 1 + (p-roots['PersonData']-4)//84
                    key = (90+n, person, job, tuple(d[a+92:a+96]))
                    kit = [name(a+k) for k in range(12, 28, 4) if name(a+k)]
                    if job in NATURAL:
                        kit = [NATURAL[job]]
                    level = d[a+96]
                    base = [sum(t) for t in zip(attributes(raw,j,68), attributes(raw,p,57,True),
                                                attributes(d,a,67,True))]
                    previous = jobs.get(ref(j+12))
                    pre = attributes(raw,previous,84) if previous and job not in NATURAL else (0,)*8
                    caps = list(attributes(raw,j,76))
                    caps[5] = 40
                    deployment[group, i] = dict(
                        key=key, level=level, base=base, pre=pre, caps=caps, jid=jid,
                        attack_ai=name(a+76), move_ai=name(a+80),
                        job=job, growth=attributes(raw,j,84), kit=kit, iid=ids[kit[0]],
                        drops=d[a+100] & 1, auto=d[a+98] & 1)
        assert list(raw[roots['GameData']+15:roots['GameData']+18]) == [10, 13, 16]
        return deployment, schedule
    finally:
        disc.f.close()


def plan(unit, diff, variant):
    ch, person, job, coords = unit['key']
    inc, sid, replacement, strike = 0, 0, 0, 0
    if diff and variant != 'base':
        inc = LEVELS.get((ch, unit['level']), (0, 0))[diff-1]
        if ch == 96 and diff == 2 and unit['level'] == 15 and coords[:2] in WYVERN_STARTS:
            inc = 1
        strike = 3 if job in (90, 91) or (job == 98 and diff == 2 and unit['level'] >= 16) else 0
        for c, minimum, p, j, pos, skill, old, new in ROWS:
            if diff >= minimum and (c, p, j, pos) == unit['key']:
                assert not old or (old == unit['iid'] and not unit['drops'])
                sid, replacement = skill, new
        if variant == 'uniform':
            inc = 2 if diff == 1 else 3
            strike = 6 if job in NATURAL else 0
    return min(20, unit['level']+inc), sid, replacement, strike


def stats(u, diff, level):
    # 8003c9b4 rolls each growth subtotal at a multiplier of 90..109%.
    return tuple(max(0, min(cap, base + int((level*g+(10+3*diff)*p)*.00995)))
                 for base, g, p, cap in zip(u['base'], u['growth'], u['pre'], u['caps']))


def equipment():
    _, w, skills, _ = data('m')
    by_id = {}
    for k, sword in enumerate(SWORDS, 195):
        w[item_key(sword)] = dict(w[sword.source], range=(1,2), might=sword.might,
                                  weight=sword.weight, hit=sword.hit)
        by_id[k] = item_key(sword)
    by_id.update({24:'IID_SILVERLANCE', 37:'IID_SILVERAXE'})
    return w, skills, by_id


def party(team, weapons, names):
    """Use the ten equipped Beorc, including staff users and front liners."""
    actors = {}
    for unit in team:
        kit = [k for k, uses, flags in unit['items'] if uses and flags & 128]
        if not kit or kit[0] not in weapons or weapons[kit[0]]['type'] in ('fang', 'acc'):
            continue
        stats = unit['stats']
        for item in kit:
            stats = equip(stats, weapons[item])
        sid = frozenset(names[i] for i in names if i < 128 and unit['skills'][i//32] & (1 << (i%32)))
        traits = weakness(unit['jid'])
        if 'IID_DELPHISHIELD' in kit:
            traits -= {'fly'}
        actors[unit['pid']] = Fighter(stats, weapons[kit[0]], sid, effectiveness=traits,
                                       laguzguard='IID_VSBEAST' in kit)
    return actors


def face(u, diff, variant, weapons, names, by_id):
    lv, sid, new, strike = plan(u, diff, variant)
    values = stats(u, diff, lv)
    kit = [by_id[new]] if new else u['kit']
    key = next((k for k in kit if weapons[k]['range'][0] <= 2), kit[0])
    w = weapons[key].copy()
    w['might'] += strike
    if u['job'] in (6, 15):
        w['crit'] += 15
    return Fighter(equip(values, w), w, frozenset([names[sid]] if sid else []),
                   effectiveness=weakness(u['jid'])), sid


def duel(enemy, hero, life, roll, slowed, sealed):
    # A legal enemy initiation at its longest range up to two. Siege-only
    # casters stay at range. Counterkills can prevent a follow-up.
    foe, sid = enemy
    distance = max(foe.weapon['range'][0], min(2, foe.weapon['range'][1]))
    counter = hero.in_range(distance)
    hp = [foe.stats[0], life]
    speeds = [foe.power(hp[0])[3], hero.power(life)[3]]
    if slowed:
        speeds[1] -= speeds[1] // 4
    first = (1, 0) if counter and 'SID_AMBUSH' in hero.skills else (0, 1)
    attacks = list(first)
    if abs(speeds[0]-speeds[1]) >= 4:
        attacks.append(int(speeds[1] > speeds[0]))
    shatter = 0
    cancelled = False
    for a in attacks:
        if not all(hp) or (a and (sealed or cancelled or not counter)):
            continue
        source, target = (hero, foe) if a else (foe, hero)
        t = 1-a
        hit, crit, damage, atk, defense, skl = hit_chance(source, target, hp[a], hp[t], distance)
        if not a:
            hit = 100 if sealed else hit + (2*(hero.stats[4]-speeds[1]) if slowed else 0)
        count = 2 if 'twice' in source.weapon['traits'] else 1
        if 'SID_CONTINUATION' in source.skills and roll(100) < skl:
            count += 1
        for _ in range(count):
            if not hp[t] or (roll(100)+roll(100))//2 >= hit:
                continue
            amount = max(0, damage - (shatter if a else 0))
            if not a and sid == 52 and roll(100) < skl and 'heroonly' not in hero.weapon['traits']:
                shatter = min(6, hero.weapon['might']//2)
            if not a and sid == 67 and roll(100) < skl//2:
                slowed = True
            if not a and sid == 70 and roll(100) < skl//2:
                sealed = True
            if not a and sid == 44 and roll(100) < skl//2:
                cancelled = True
            if 'SID_MOONTRICK' in source.skills and roll(100) < 3*skl//4:
                amount = max(0, atk-defense//4 - (shatter if a else 0))
            astra = not a and sid == 49 and roll(100) < skl//2
            for _ in range(5 if astra else 1):
                dealt = amount * (3 if roll(100) < crit else 1)
                if astra:
                    dealt = (dealt+1)//2
                if 'resire' in source.weapon['traits']:
                    hp[a] = min(source.stats[0], hp[a]+min(dealt,hp[t]))
                hp[t] = max(0,hp[t]-dealt)
                if not hp[t]:
                    break
    return hp[1], slowed, sealed, counter, speeds[0] >= speeds[1]+4


def cohorts(n, events, units):
    by_turn = defaultdict(list)
    for turn, group in events:
        # All C94 branches set a 15-turn limit. Later scripted waves
        # cannot be reached. Turn 15 itself is included as an upper bound.
        if n == 4 and turn > 15:
            continue
        # C95 is driven by doors. Each branch returns after one Dispos.
        rows = [u for (g, i), u in units.items() if g == group]
        assert rows
        by_turn[turn if turn >= 0 else group].extend(rows)
    return by_turn


def simulate(team, trials=4000, *, maps=range(1, 7)):
    units, schedule = load()
    w, names, ids = equipment()
    actors = party(team, w, names)
    assert len(actors) >= 6
    out = []
    sizes = {}
    for n, events in schedule.items():
        if n not in maps:
            continue
        groups = cohorts(n, events, units)
        sizes[n] = {str(k):len(v) for k,v in groups.items()}
        peak = max((k for k in groups if k), key=lambda k:len(groups[k]))
        for diff in (0,1,2):
            for variant in ('base','uniform','tuned'):
                everyone = [(turn,face(u, diff, variant, w, names, ids))
                            for turn,wave in groups.items() for u in wave]
                selections = {
                    'all': [e for t,e in everyone],
                    'peak': [e for t,e in everyone if t == peak],
                    'opening': [e for t,e in everyone if not t],
                    'waves': [e for t,e in everyone if t],
                }
                # No player kills: C93 checks ForceGetCount < 78 before
                # each two-unit group. The last admitted pair can overshoot.
                if n == 3:
                    selections['no_clear'] = selections['all'][:79]
                if n == 5:
                    # Only count the branches that explicitly set their flag.
                    selections['doors'] = [e for t,e in everyone if not t or
                                            t.endswith(('1_c','4_c','5_c'))]
                if n in (2,4):
                    selections['no_guard'] = selections['all']
                for scenario,pool in selections.items():
                    assert len(pool)>=3
                    pairs = random.Random(18800+n)
                    rng = random.Random()
                    heroes = tuple(actors.values())
                    if scenario == 'no_guard':
                        heroes = tuple(replace(h,laguzguard=False) for h in heroes)
                    total = counter = follow = 0
                    deaths = [0]*3
                    for i in range(trials):
                        hero = heroes[i%len(heroes)]
                        start = life = hero.stats[0]
                        slowed = sealed = False
                        # Preserve the matchups across variants even if
                        # Vantage, a proc or a KO changes RNG consumption.
                        rng.seed(1000000*n+i)
                        for j,e in enumerate(pairs.sample(pool,3)):
                            if life:
                                life, slowed, sealed, can, twice = duel(e,hero,life,rng.randrange,slowed,sealed)
                                if not j:
                                    counter += can
                                    follow += twice
                                    total += start-life
                            deaths[j] += life == 0
                    out.append(dict(map=n, difficulty=diff, variant=variant, pool=scenario, size=len(pool),
                                    damage=round(total/trials,2), **{k:round(100*v/trials,2) for k,v in zip(
                                    ('counter','double','death1','death2','death3'),[counter,follow,*deaths])}))
    return dict(trials=trials, cohort=sorted(actors), waves=sizes, results=out)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('team', type=Path)
    parser.add_argument('--trials', type=int, default=4000)
    parser.add_argument('--map', type=int, choices=range(1, 7), action='append')
    args = parser.parse_args()
    print(json.dumps(simulate(json.loads(args.team.read_text()), args.trials,
                              maps=args.map or range(1, 7)), indent=2))
