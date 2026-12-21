"""C96 sensitivity study with local clear-file actors and measured terrain.

The tactics are a reproducible approximation. They are not FE9's AI. Input is
a JSON player list and the box/tiles/edges/terrain_parameters snapshot used
by endgame_map_probe. Keep the raw inputs in the local runtime directory.
"""
import argparse
from collections import Counter
from dataclasses import dataclass, field, replace
from functools import lru_cache
import json
from pathlib import Path
from random import Random
from statistics import median

from laguz_strike_rules import GATES, BONUSES
from endgame_map_probe import Board, distance, data
from trial_map_simulation import (Fighter, cohorts, equip, equipment, hit_chance as native_hit, load,
                                  party, plan, weakness, Gcz, rom, files, metadata, section)

# Native C96 starting squares. Replace the heron by Soren in the NW pair.
LAYOUT = dict(IKE=(31,29), NASIR=(25,37), ERINCIA_QUEEN=(25,36), MIST=(33,38),
              OSCAR=(26,28), LOFA=(41,30), SENERIO=(27,21), JANAFF=(27,22),
              KILROY=(38,21), BOLE=(26,30), JILL=(41,28), LETHE=(34,37), NEPENEE=(38,22))
# Move the fragile mages to the west. Use a mounted healer at the NE edge.
DEFENSE = dict(LAYOUT, MIST=LAYOUT['OSCAR'], OSCAR=LAYOUT['MIST'],
               BOLE=LAYOUT['SENERIO'], SENERIO=LAYOUT['BOLE'],
               KILROY=LAYOUT['ERINCIA_QUEEN'], ERINCIA_QUEEN=LAYOUT['KILROY'])
HEALERS = {'ERINCIA_QUEEN', 'MIST', 'KILROY'}
ORDERS = ['JANAFF','BOLE','NEPENEE','JILL','LETHE','OSCAR','SENERIO','LOFA','IKE']
# First melee contact and support fire. Recheck reach, equipment, occupancy and
# survival before each action. A failed first strike leaves the target available.
OPENING = {
    'JANAFF': [((28,21),(29,21)), ((28,22),(29,22))],
    'BOLE': [((29,20),(29,21)), ((28,22),(29,22))],
    'NEPENEE': [((37,22),(36,23))],
    'JILL': [((38,29),(36,29))],
    'LETHE': [((31,36),(31,35)), ((31,36),(32,36))],
    'OSCAR': [((32,37),(32,36))],
    'SENERIO': [((27,31),(29,31))],
    'KILROY': [((24,36),(27,35)), ((25,35),(27,35))],
    'NASIR': [((26,35),(27,35)), ((27,36),(28,36))],
}
# Alternative formation for the same 13 units. Let the Sniper soften
# the southern Warrior before Lethe and put a Paladin on the eastern ship.
COVER = dict(DEFENSE, LOFA=DEFENSE['OSCAR'], OSCAR=DEFENSE['LOFA'])
SCREEN = dict(OPENING,LOFA=[((33,38),(32,36))], OSCAR=[((40,30),(38,30))],
              KILROY=[((24,38),(27,35))], SENERIO=[((26,29),(29,31))])
# Do not assume a two-tile attack through either of these observed gaps.
UNAVAILABLE = {((31,29),(31,31)), ((27,21),(29,21))}
GUARDS = dict(NEPENEE=(36,21), SENERIO=(29,23), JANAFF=(25,21), JILL=(33,23),
              LOFA=(35,29), LETHE=(31,35), NASIR=(26,35), OSCAR=(27,27),
              BOLE=(30,30), IKE=(31,29))
LAGUZ = {'NASIR', 'JANAFF', 'LETHE'}
STAVES = {'IID_SLEEP', 'IID_SILENCE'}
STRIKE = {'NASIR':'IID_WHITEBREATH','JANAFF':'IID_HAWKBEAK','LETHE':'IID_CATNAIL'}


RINGS = {'JANAFF': {'IID_FE9P_FLYING_HUNTRING'},
         'LETHE': {'IID_FE9P_LETHE_HUNTRING','IID_FE9P_HUNTRING'},
         'NASIR': {'IID_FE9P_HUNTRING'}}


def weapon_data(template, flags, table):
    # Native FE9 field weapons use the low 6 bits as a one-based FWEP
    # reference. Use the live slots, not an identically named weapon.
    result = template.copy()
    idx = flags & 63
    if idx:
        if not 1 <= idx <= len(table):
            raise ValueError('Missing forge data')
        bonus, *other = table[idx-1]
        if len(other)!=3 or any(other):
            raise ValueError('This sample only has forged might')
        result['might'] += bonus
    return result


def hit_chance(a, b, hp, other_hp, d):
    hit, crit, *rest = native_hit(a,b,hp,other_hp,d)
    if 'SID_SNIPE' in a.skills:
        hit = min(100,hit*3//2)
    return hit,crit,*rest


@dataclass(eq=False)
class Actor:
    key: str
    side: int
    pos: tuple
    move: int
    terrain: int
    forms: dict
    item: str
    hp: int
    brain: str = ''
    sleep: int = 0
    staff: int = 0
    broken: int = 0
    broken_weapon: str = ""
    roar: int = 0
    shield: int = 0
    elixir: int = 0
    siege: int = 0
    gauge: int | None = None
    half: bool = False
    charm: int = 0
    pursuit: bool = False
    extra: int = 0
    finishes: int = 0
    opening_move: int | None = None
    durability: dict = field(default_factory=dict)
    from_bishop: int = 0
    silence: int = 0
    silence_staff: int = 0
    backup_staff: int = 0

    def start_turn(self):
        # dev174 removed the per-turn drain of manual half form.
        if self.gauge is not None and not self.half:
            self.gauge = max(0,self.gauge-2)
        if 'SID_TURNREGENE' in self.current.skills:
            maximum = self.current.stats[0]
            self.hp = min(maximum,self.hp+maximum//10)

    def spend(self):
        if self.gauge is not None:
            if self.gauge:
                self.gauge -= 1
            elif self.charm:
                self.charm -= 1

    def can_press(self, victim):
        return bool(self.pursuit and self.hp and self.gauge and not self.roar
                    and not self.sleep and not victim.hp)

    @property
    def current(self):
        return self.forms[self.item]


def shifted_classes(team):
    disc = Gcz(rom.WIDE)
    try:
        raw = next(disc.read(a,b) for f,a,b in files(disc) if f == 'FE8Data.bin')
        roots, ref, _ = metadata(raw)
        jobs = section(raw, roots, 'JobData', ref, 100)
        result = {}
        for key in LAGUZ:
            p = jobs[team[key]['jid']]
            j = jobs[ref(p+12)]
            bonus = [a-b for a,b in zip(raw[j+68:j+76], raw[p+68:p+76])]
            result[key] = (ref(p+12), bonus)
        return result
    finally:
        disc.f.close()


def fight(a, b, rng):
    f = [a.current, b.current]
    units = [a, b]
    d = distance(a.pos,b.pos)
    speed = [u.current.power(u.hp)[3] for u in units]
    first = b.gauge != 0 and b.current.in_range(d) and 'SID_AMBUSH' in f[1].skills
    order = [1,0] if first else [0,1]
    if abs(speed[0]-speed[1]) >= 4:
        order.append(int(speed[1]>speed[0]))
    cancel = False
    roll = rng.randrange
    for i in order:
        source, target = units[i], units[1-i]
        if not source.hp or not target.hp:
            break
        if (source.gauge == 0 and (not i or not source.charm)) or not f[i].in_range(d) or source.sleep or source.roar or (i and cancel):
            continue
        if source.silence and f[i].weapon['type'] in ('rod','flame','thunder','wind'):
            continue
        skills = f[i].skills if source.gauge != 0 else frozenset()
        hit, crit, damage, atk, defense, skl = hit_chance(f[i], f[1-i], source.hp, target.hp, d)
        if source.gauge == 0:
            crit = 0
            damage //= 2
        if target.sleep or target.roar:
            hit = 100
        swings = 2 if 'twice' in f[i].weapon['traits'] else 1
        if 'SID_CONTINUATION' in skills and roll(100)<skl:
            swings += 1
        for _ in range(swings):
            if not target.hp:
                break
            if f[i].weapon['range'][0]>=3 and not source.durability:
                if not source.siege:
                    break
                source.siege -= 1
            if source.durability:
                if not source.durability[source.item]:
                    break
                source.durability[source.item] -= 1
            if (roll(100)+roll(100))//2 >= hit:
                continue
            if i==0 and 'SID_DEFENCE' in skills and roll(100)<skl//2:
                cancel = True
            if ('SID_WEAPONDESTROY' in skills and roll(100)<skl
                    and 'heroonly' not in f[1-i].weapon['traits']):
                target.broken_weapon = target.item
                target.broken = min(6, f[1-i].weapon['might']//2)
            sun = 'SID_SUNTRICK' in skills and roll(100)<7*skl//8
            moon = 'SID_MOONTRICK' in skills and roll(100)<3*skl//4
            astra = 'SID_STARTRICK' in skills and roll(100)<skl//2
            penalty = source.broken if source.item == source.broken_weapon else 0
            base = max(0, damage-penalty-target.shield)
            added = min(10,base//2) if moon or sun else 0
            if moon:
                added += max(0,atk-(defense+target.shield)//4-penalty-base)
            if 'SID_SNIPE' in skills and roll(100)<3*skl//5:
                added += max(2,min(5,base//4))
                target.sleep = 5
            strength, _, _, spd, *_ = f[i].power(source.hp)
            if 'SID_SNARL' in skills and roll(100)<max(8,strength//2):
                target.roar = 1
                added += strength//4
            if 'SID_WINGSHIELD' in skills and roll(100)<max(8,spd//2):
                source.shield = 3
                added += spd//4
            for _ in range(5 if astra else 1):
                amount = base * (3 if roll(100)<crit else 1)
                amount = (amount+1)//2 if astra else amount+added
                if sun or 'resire' in f[i].weapon['traits']:
                    source.hp = min(f[i].stats[0], source.hp+min(amount,target.hp))
                if target.gauge != 0 and 'SID_PRAY' in f[1-i].skills and amount>=target.hp and roll(100)<f[1-i].stats[5]:
                    amount //= 2
                target.hp = max(0,target.hp-amount)
                if not target.hp:
                    break

    for u in units:
        u.spend()
        if u.durability and not u.durability[u.item]:
            u.item = next((k for k in u.forms if u.durability[k]),u.item)


class Scenario:
    def __init__(self, team, terrain, loadout):
        self.loadout = loadout
        self.board = Board(terrain)
        self.jobs = data('m')[0]
        self.weapons, self.names, self.ids = equipment()
        self.team = {u['pid'][4:]:u for u in team}
        self.shift = shifted_classes(self.team)
        self.players = party(team,self.weapons,self.names)
        units, schedule = load()
        self.groups = cohorts(6,schedule[6],units)
        assert sum(map(len,self.groups.values())) == 84
        assert len(self.groups[9]) == 16 and len(LAYOUT) == 13
        assert all(p in self.board.tiles for p in LAYOUT.values())

    def ally(self, key, hunt=True, forged=True):
        u = self.team[key]
        supplies = {k:v for k,v,_ in u['items'] if v}
        item = u['items'][0][0]
        if key in LAGUZ:
            job, bonus = self.shift[key]
            move, terrain, _ = self.jobs[job]
            skills = frozenset(self.names[i] for i in self.names if i<128 and
                               u['skills'][i//32] & 1<<(i%32))
            assert item == STRIKE[key]
            w = self.weapons[item].copy()
            gauge = self.loadout['gauge'][key]
            if gauge < 10 or u['level'] < 10:
                raise ValueError('The opening requires three eligible manual transformations')
            half = gauge < 20
            progress = self.loadout['progress'][key]
            w['might'] += BONUSES[sum(progress>=g for g in GATES)]
            if key == 'NASIR':
                w['range'] = (1,2)
            stats = tuple(a+(b//2 if half else b) for a,b in zip(u['stats'],bonus))
            f = Fighter(stats,w,skills,effectiveness=weakness(job))
            boots = int(any(k=='IID_VSHUMAN' and v and flag & 128 for k,v,flag in u['items']))
            if half:
                move = (move+u['move'])//2
            return Actor(key,0,LAYOUT[key],move+boots,terrain,{item:f},item,f.stats[0],
                         gauge=gauge,half=half,charm=supplies.get('IID_FE9P_GUARDCHARM',0),
                         pursuit=bool(hunt and RINGS[key].intersection(supplies)),
                         opening_move=u['move']+boots,elixir=supplies.get('IID_ELIXIR',0))
        f = self.players['PID_'+key]
        forms, uses = {}, {}
        for k,v,flags in u['items']:
            if not v or k not in self.weapons:
                continue
            data = self.weapons[k]
            if data['might'] <= 0 or data['type'] in ('item','acc') or data['range'][0]>=3 and k not in ('IID_PURGE','IID_BLIZZARD','IID_LONGLONGBOW'):
                continue
            w = weapon_data(data,flags if forged else 0,self.loadout['forge'])
            if key=='LOFA':
                w['crit'] += 10
                if 'SID_SNIPE' in f.skills and w['range'][0] <= 2:
                    w['range'] = (w['range'][0],max(3,w['range'][1]))
            # Identical duplicates in this deployment have equal forge bonuses.
            if k in forms and forms[k].weapon!=w:
                raise ValueError('Non-equivalent copies must be tracked separately')
            forms[k] = replace(f,weapon=w)
            uses[k] = uses.get(k,0)+v
        assert item in forms and forms[item].weapon['might']>0
        if item=='IID_RAGNELL':
            uses[item]=999
        return Actor(key,0,LAYOUT[key],u['move'],u['movetype'],forms,item,f.stats[0],
                     staff=supplies.get('IID_RESERVE',supplies.get('IID_REBLOW',0)),
                     backup_staff=supplies.get('IID_REBLOW',0) if 'IID_RESERVE' in supplies else 0,
                     elixir=supplies.get('IID_ELIXIR',0),durability=uses)

    def foe(self, u, turn, diff, variant, seed):
        ch, pid, job, xy = u['key']
        lv, sid, new, _ = plan(u,diff,'base' if variant == 'base' else 'tuned')
        # Explicit variants keep the pre-adjustment army reproducible.
        if variant != "tuned":
            lv = u["level"]
        if variant == 'base':
            sid = new = 0
        if turn and job == 6 and variant != "tuned":
            new = 0
        if diff == 2 and lv == 15:
            if variant == 'dev188':
                lv += 1
            if turn and job == 41 and variant == 'dragon':
                lv += 1
            if turn and job == 6 and variant == 'blade' and xy[2:] == (36,21):
                new = 197
        values = tuple(min(cap,max(0,x+(lv*g+(10+3*diff)*p)*seed.randrange(90,110)//10000))
                       for x,g,p,cap in zip(u['base'],u['growth'],u['pre'],u['caps']))
        kit = [self.ids[new]] if new else u['kit']
        forms = {}
        for item in kit:
            if item in STAVES:
                continue
            w = self.weapons[item].copy()
            w['crit'] += {'JID_SWORDMASTER':15, 'JID_BERSERKER':20,
                          'JID_SNIPER':10}.get(u['jid'],0)
            forms[item] = Fighter(equip(values,w),w,frozenset([self.names[sid]] if sid else []),
                                  effectiveness=weakness(u['jid']))
        move, terrain, _ = self.jobs[u['jid']]
        if u['attack_ai'] == 'SEQ_NOMOVEATTACK100' or u['move_ai']=='SEQ_NOMOVE':
            move = 0
        return Actor(u['jid'],1,xy[2:],move,terrain,forms,next(iter(forms)),values[0],u['move_ai'],
                     staff=3 if 'IID_SLEEP' in kit else 0,
                     silence_staff=3 if 'IID_SILENCE' in kit else 0,
                     siege=sum(f.weapon['uses'] for f in forms.values() if f.weapon['range'][0]>=3))

    @lru_cache(maxsize=None)
    def routes(self, pos, terrain, movement):
        # Used only to displace a blocked reinforcement spawn.
        unit = Actor('',0,pos,movement,terrain,{},'',1)
        return self.board.reach(unit,{})

    def deployment(self, units, turn, diff, variant, seed):
        occupied = {a.pos for a in units if a.hp}
        for u in self.groups.get(turn,()):
            a = self.foe(u,turn,diff,variant,seed)
            if a.pos in occupied:
                possible = self.routes(a.pos,a.terrain,5)
                a.pos = min((p for p in possible if p not in occupied),key=possible.get)
            units.append(a)
            occupied.add(a.pos)

    @lru_cache(maxsize=None)
    def ring(self, pos, lo, hi):
        return tuple(q for q in self.board.tiles if lo<=distance(q,pos)<=hi)

    def act(self, unit, army, rng, priority, opening=False, remaining=None,
            after_bishop=False, support=False, opening_plan=OPENING):
        repeat = remaining is not None
        budget = remaining if repeat else (
            unit.opening_move if opening and unit.opening_move is not None else unit.move)
        enemies = [a for a in army if a.hp and a.side != unit.side]
        occupied = {a.pos:a for a in army if a.hp and a is not unit}
        reach = self.board.reach(unit,occupied,max_move=budget)
        if unit.sleep or unit.roar:
            unit.sleep = max(0,unit.sleep-1)
            unit.roar = 0
            return
        if not repeat:
            unit.shield = max(0,unit.shield-1)
        cautious = unit.key in ('SENERIO','LOFA')
        threats = [(a.pos, 2 if a.key == 'JID_SNIPER' else 1, a.move+
                    max(f.weapon['range'][1] for f in a.forms.values())) for a in enemies] if not unit.side else []
        def risk(p):
            # Conservatively count threats before moving an exposed unit.
            return sum(cost for pos,cost,radius in threats if distance(p,pos)<=radius)

        if unit.gauge == 0:
            unit.pos = min(reach,key=lambda p:(risk(p),reach[p]))
            return
        if unit.silence and not unit.side:
            unit.silence -= 1
            unit.pos = min(reach,key=lambda p:(risk(p),reach[p]))
            return
        if unit.key in HEALERS and not support:
            friends = [a for a in army if a.hp and not a.side and a.hp<a.current.stats[0] and a is not unit]
            radius = unit.current.stats[2]//2
            target = min(friends,key=lambda a:a.hp/a.current.stats[0],default=None)
            if target and target is not unit:
                available = [p for p in reach if distance(p,target.pos)<=radius]
            else:
                available = []
            unit.pos = min(available or reach,key=lambda p:(risk(p),distance(p,(31,29)),reach[p]))
            if (unit.staff or unit.backup_staff) and available:
                for a in friends:
                    if distance(a.pos,unit.pos)<=radius and ((unit.key=='MIST' and unit.staff) or a is target) and a is not unit:
                        a.hp = min(a.current.stats[0],a.hp+10+unit.current.stats[2])
                if unit.staff:
                    unit.staff -= 1
                else:
                    unit.backup_staff -= 1
            return
        if not repeat and not unit.side and unit.elixir and unit.hp*2<unit.current.stats[0]:
            if unit.key!='IKE':
                unit.pos = min(reach,key=lambda p:(risk(p),distance(p,GUARDS[unit.key])))
            unit.hp = unit.current.stats[0]
            unit.elixir -= 1
            return
        if unit.side and (unit.staff or unit.silence_staff):
            targets = [a for a in enemies if not a.sleep and distance(a.pos,unit.pos)<=unit.current.stats[2]//2
                       and (unit.staff or not a.silence and a.key in HEALERS | {'SENERIO'})]
            if targets:
                target = min(targets,key=lambda t:t.current.stats[7]+distance(t.pos,unit.pos))
                # Calibrate near the 36% / 44% observed against Res 21 Ike.
                chance = 40 + 5*(21-target.current.stats[7]) - 3*(distance(target.pos,unit.pos)-5)
                if unit.staff:
                    unit.staff -= 1
                    if rng.randrange(100)<chance:
                        target.sleep = 5
                else:
                    unit.silence_staff -= 1
                    if rng.randrange(100)<chance:
                        target.silence = 5
                return
        guard = GUARDS.get(unit.key,unit.pos if support else None)
        best = None
        for item, f in unit.forms.items():
            lo,hi = f.weapon['range']
            if (lo>=3 and unit.side and not unit.siege) or (unit.durability and not unit.durability[item]):
                continue
            for t in enemies:
                if distance(unit.pos,t.pos) > budget+hi:
                    continue
                choice = None
                if opening and priority:
                    choice = next(((i,p) for i,(p,xy) in enumerate(opening_plan.get(unit.key,()))
                                   if t.pos==xy and p in reach and f.in_range(distance(p,xy))),None)
                if support and choice is None:
                    continue
                if choice is not None:
                    index, pos = choice
                elif unit.key == 'IKE' or (lo>=3 and unit.side):
                    pos = unit.pos
                    if not f.in_range(distance(pos,t.pos)):
                        continue
                else:
                    choices = self.ring(t.pos,lo,hi)
                    pos = min((p for p in choices if p in reach and p not in occupied),
                              key=lambda p: (risk(p) if cautious else 0,
                                             t.current.in_range(distance(p,t.pos)),
                                             distance(p,guard) if guard else reach[p],reach[p]),default=None)
                    if pos is None:
                        continue
                if (pos,t.pos) in UNAVAILABLE:
                    continue
                d = distance(pos,t.pos)
                hit,crit,dmg,*_ = hit_chance(f,t.current,unit.hp,t.hp,d)
                twice = f.power(unit.hp)[3] >= t.current.power(t.hp)[3]+4
                total = dmg * (1+twice) * (2 if 'twice' in f.weapon['traits'] else 1)
                score = (100 if total>=t.hp else 0)+min(t.hp,total)*hit/100+crit/3
                if unit.side:
                    score += 55*bool(t.sleep)+35*('SID_PROVOKE' in t.current.skills)
                    score -= 45*('SID_SHADE' in t.current.skills)
                else:
                    score -= 4*distance(unit.pos,t.pos)+3*distance(pos,guard)
                    if cautious:
                        score -= 25*risk(pos)
                        if lo>=3:
                            score -= 15
                    if priority:
                        score += 300*bool(t.staff)+120*(t.key=='JID_SAGE')
                        if choice is not None:
                            score += 2000 - 600*index + 200*(item==unit.item)
                    if unit.pursuit and total >= t.hp:
                        score += 80
                if not best or score > best[0]:
                    best = (score,t,pos,item)
        if best:
            _,target,unit.pos,unit.item = best
            if repeat:
                unit.extra += 1
                unit.from_bishop += int(after_bishop)
            injured = target.hp < target.current.stats[0]
            fight(unit,target,rng)
            unit.finishes += int(injured and not target.hp)
            spare = budget - reach[unit.pos]
            if unit.can_press(target):
                # Every recursion eliminates one hostile. Never refill movement.
                self.act(unit,army,rng,priority,opening,spare,bool(target.staff),opening_plan=opening_plan)
                return
            if unit.hp and (unit.key in ('OSCAR','JILL') or unit.pursuit):
                occupied = {a.pos:a for a in army if a.hp and a is not unit}
                retreat = self.board.reach(unit,occupied,max_move=spare)
                unit.pos = min(retreat,key=lambda p:(risk(p),distance(p,guard),retreat[p]))
        elif guard or unit.brain == 'SEQ_NEARESTUNITMOVE':
            if not enemies:
                return
            if not guard:
                guard = min(enemies,key=lambda a:distance(unit.pos,a.pos)).pos
            unit.pos = min(reach,key=lambda p:(risk(p) if cautious or repeat else 0,
                                               distance(p,guard),reach[p]))

    def run(self, variant, seed, priority=True, hunt=True, forged=True,
            cooperate=True, diff=2, rearrange=True, cover=False):
        rng = Random(seed)
        growth = Random(seed+10189)
        team = {k:self.ally(k,hunt,forged) for k in LAYOUT}
        if cover and not rearrange:
            raise ValueError('Cover needs the alternative deployment')
        if rearrange:
            for a in team.values():
                a.pos = (COVER if cover else DEFENSE)[a.key]
        army = list(team.values())
        self.deployment(army,0,diff,variant,growth)
        ike, nasir = team['IKE'], team['NASIR']
        deaths = []
        for turn in range(1,11):
            if turn>1:
                self.deployment(army,turn,diff,variant,growth)
                for a in team.values():
                    if a.hp:
                        a.start_turn()
            if nasir.hp:
                for u in team.values():
                    if distance(u.pos,nasir.pos)==1:
                        u.sleep = 0
            chip = turn==1 and cooperate and priority and rearrange
            order = ORDERS.copy()
            if cover and turn == 1:
                order.remove('LOFA')
                order.insert(order.index('LETHE'),'LOFA')
            order += (['KILROY','NASIR'] if chip else ['NASIR','KILROY']) + ['MIST','ERINCIA_QUEEN']
            assert set(order)==set(team) and len(order)==len(team)
            for side in (0,1):
                if side and turn == 1:
                    staff_left = sum(bool(a.staff and a.hp) for a in army[13:])
                    opening_kills = sum(not a.hp for a in army[13:])
                if side:
                    actors = [a for a in army[13:] if a.hp]
                    actors.sort(key=lambda a:(not a.staff,not any(w.weapon['range'][0]>=3
                                                                  for w in a.forms.values())))
                else:
                    actors = [team[k] for k in order]
                for a in actors:
                    if a.hp:
                        prior = a.broken
                        self.act(a,army,rng,priority,turn==1,support=chip and a.key=='KILROY',
                                 opening_plan=SCREEN if cover else OPENING)
                        if prior:
                            a.broken = 0
                        if not ike.hp:
                            break
                if not ike.hp:
                    break
            deaths.append(sum(not a.hp for a in team.values()))
            if turn==1:
                start_extra = sum(a.extra for a in team.values())
                from_staff = sum(a.from_bishop for a in team.values())
                assists = sum(team[k].finishes for k in LAGUZ)
            if not ike.hp:
                break
        kills = sum(not a.hp for a in army[13:])
        return dict(lost=deaths[-1],open_loss=deaths[0],staff=staff_left,held=int(ike.hp>0),
                    opening_kills=opening_kills,kills=kills,perfect=int(not deaths[-1] and kills>=70),
                    safe=int(not deaths[-1]),light=int(deaths[-1]<=2 and ike.hp>0),
                    late=deaths[-1]-deaths[min(1,len(deaths)-1)],
                    extra=sum(a.extra for a in team.values()),start_extra=start_extra,
                    from_staff=from_staff,assists=assists,
                    **{k.lower()+'_loss':int(not a.hp) for k,a in team.items()})


def report(scenario, variant, samples, **options):
    if samples <= 0:
        raise ValueError('At least one ten-turn trial is required')
    totals = Counter()
    losses = []
    for seed in range(samples):
        result = scenario.run(variant,seed+189000,**options)
        totals.update(result)
        losses.append(result['lost'])
    losses.sort()
    return dict(variant=variant, samples=samples, **options,
                median_loss=median(losses),p90_loss=losses[(9*samples-1)//10],
                **{k:round(v/samples,4) for k,v in totals.items()})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('team',type=Path)
    parser.add_argument('terrain',type=Path)
    parser.add_argument('variants',nargs='+',choices=(
        'base','dev188','tuned','guard','blade','dragon'))
    parser.add_argument('--samples',type=int,default=200)
    parser.add_argument('--loadout',type=Path,required=True,
                        help='FWEP bonuses, Strike progress and gauges from the same deployment')
    parser.add_argument('--no-hunt',action='store_true')
    parser.add_argument('--no-forge',action='store_true')
    parser.add_argument('--no-cooperation',action='store_true')
    positions = parser.add_mutually_exclusive_group()
    positions.add_argument('--default-positions', action='store_true')
    positions.add_argument('--cover',action='store_true')
    parser.add_argument('--no-priority',action='store_true')
    parser.add_argument('--diff',type=int,choices=(0,1,2),default=2)
    args = parser.parse_args()
    scenario = Scenario(json.loads(args.team.read_text()),json.loads(args.terrain.read_text()),
                        json.loads(args.loadout.read_text()))
    for variant in args.variants:
        print(json.dumps(report(scenario, variant, args.samples, priority=not args.no_priority,
                                hunt=not args.no_hunt, forged=not args.no_forge,
                                cooperate=not args.no_cooperation,
                                diff=args.diff, rearrange=not args.default_positions,cover=args.cover)),flush=True)
