"""Replay the GFEJ01 endgame as a spatial combat model using a native map capture."""
from collections import Counter
from dataclasses import dataclass, field, replace
from functools import lru_cache
from heapq import heappop, heappush
from random import Random
import struct

from boss_balance_probe import MAGIC, Fighter, equip, exchange, hit_chance, opponent
from boss_campaign_probe import prepare
from fe9_boss_audit import Gcz, files, inspect, metadata, unpack
from boss_tuning import rom

BOSS = ('PID_ASHNARD', 'PID_ASHNARD2')
RELEASE_TURN = 10
RELEASE_POSITIONS = {(23, 24), (39, 24), (36, 23), (26, 23), (30, 23),
                     (32, 23), (31, 24), (30, 25), (32, 25)}
BLESSED_ATTACKERS = {'Ike', 'Ena', 'Giffca'}
WEAPONS = {
    'Gatrie': ('IID_SILVERLANCE', 'IID_SLENDERSPEAR', 'IID_DRAGONRANCE'),
    'Oscar': ('IID_SILVERLANCE', 'IID_HANDSPEAR', 'IID_DRAGONRANCE'),
    'Boyd': ('IID_SILVERAXE', 'IID_TOMAHAWK', 'IID_BEASTAXE', 'IID_HAMMER'),
    'Mia': ('IID_SILVERSWORD', 'IID_ARMORKILLER'),
    'Soren': ('IID_ELTHUNDER', 'IID_THORON', 'IID_BLIZZARD'),
    'Shinon': ('IID_SILVERBOW', 'IID_LONGBOW'),
    'Haar': ('IID_SILVERAXE', 'IID_TOMAHAWK', 'IID_BEASTAXE'),
    'Geoffrey': ('IID_SILVERLANCE', 'IID_SLENDERSPEAR', 'IID_DRAGONRANCE'),
}
JOBS = {'Mist': 'JID_VALKYRIE/F', 'Elincia': 'JID_FALCONKNIGHT_E/F',
        'Reyson': 'JID_BIRD_HE_W', 'Ena': 'JID_REDDRAGON/F', 'Giffca': 'JID_LION'}
SUPPORT = {'Mist', 'Elincia', 'Reyson'}
SILENCED_ELEMENTS = MAGIC | {'light'}
LANES = {
    'Ike': (21, 43), 'Gatrie': (17, 43), 'Oscar': (21, 45), 'Soren': (20, 46),
    'Boyd': (23, 46), 'Mia': (18, 46), 'Shinon': (21, 47), 'Stefan': (17, 46),
    'Haar': (24, 44), 'Geoffrey': (23, 45), 'Ena': (21, 44), 'Mist': (18, 47),
    'Elincia': (20, 47), 'Reyson': (19, 47),
}
DIRS = ((-1, 0, 1), (1, 0, 2), (0, 1, 4), (0, -1, 8))
NO_WEAPON = {'type': '', 'damage_type': '', 'weight': 0, 'might': 0,
             'hit': 0, 'crit': 0, 'traits': (), 'range': (0, 0), 'bonus': (0,) * 8}


def distance(a, b):
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def offset(p, x, y):
    return (p[0] + x, p[1] + y)


def data(difficulty):
    disc = Gcz(rom.WIDE)
    try:
        entries = {n: (o, s) for n, o, s in files(disc)}
        raw = disc.read(*entries['FE8Data.bin'])
        sec, ref, _ = metadata(raw)
        jobs = {}
        start = sec['JobData']
        for i in range(struct.unpack_from('>I', raw, start)[0]):
            p = start + 4 + i * 100
            jobs[ref(p)] = tuple(raw[p + k] for k in (62, 66, 61))
        start = sec['ItemData']
        weapons = {}
        for i in range(struct.unpack_from('>I', raw, start)[0]):
            p = start + 4 + i * 96
            weapons[ref(p)] = {
                'type': ref(p + 12), 'damage_type': ref(p + 16),
                'traits': tuple(ref(p + k) for k in range(24, 56, 4) if ref(p + k)),
                'might': raw[p + 67], 'hit': raw[p + 68], 'weight': raw[p + 69],
                'crit': raw[p + 70], 'range': tuple(raw[p + 71:p + 73]),
                'uses': raw[p + 66], 'bonus': struct.unpack_from('>8b', raw, p + 75),
            }
        skills = {raw[p + 24]: name for name, p in sec.items() if name.startswith('SID_')}
        chunks = unpack(disc.read(*entries['zmap/bmap31/dispos.cmp']))
        d = chunks[f'dispos_{difficulty}.bin']
        tables, ref, _ = metadata(d)
        records = {}
        for group in ('first', 'boss', 'z01'):
            p = tables[f'bmap31_{group}_{difficulty}']
            rows = []
            for i in range(d[p]):
                o = p + 4 + i * 108
                rows.append({'pid': ref(o), 'class': ref(o + 4),
                             'items': [ref(o + j) for j in range(12, 44, 4) if ref(o + j)],
                             'level': d[o + 96], 'move_ai': ref(o + 80), 'heal_ai': ref(o + 84),
                             'attack_order': ref(o + 76), 'priority': struct.unpack_from('b', d, o + 99)[0],
                             'mind_type': ref(o + 88),
                             'xy': tuple(d[o + 92:o + 94]), 'dest': tuple(d[o + 94:o + 96])})
            records[group] = rows
        return jobs, weapons, skills, records
    finally:
        disc.f.close()


@dataclass(eq=False)
class Unit:
    name: str
    side: int
    pos: tuple
    fighter: Fighter
    move: int
    terrain: int
    weight: int
    weapons: dict
    equipped: str = ''
    movement: str = ''
    items: dict = field(default_factory=dict)
    health: int = field(init=False)
    stun: int = 0
    sleep: int = 0
    silence: int = 0
    spent: bool = False
    attack_order: str = ''
    deployment_priority: int = 0
    mind_type: str = ''

    def __post_init__(self):
        self.health = self.fighter.stats[0]

    @property
    def maximum(self):
        return self.fighter.stats[0]

    def combatant(self, weapon=None, tile=None):
        w = self.weapons.get(self.equipped if weapon is None else weapon, (NO_WEAPON, -1))[0]
        stats = equip(self.fighter.stats, w)
        if self.silence and w['damage_type'] in SILENCED_ELEMENTS:
            w = NO_WEAPON
        avoid = self.fighter.avoid_bonus
        if tile and self.terrain != 9:
            stats = (*stats[:6], stats[6] + tile[1], stats[7])
            avoid += tile[0]
        return replace(self.fighter, stats=stats, weapon=w, avoid_bonus=avoid)


class Board:
    def __init__(self, snapshot):
        x0, y0, x1, y1 = snapshot['box']
        self.params = {int(k): tuple(v) for k, v in snapshot['terrain_parameters'].items()}
        self.tiles = {}
        self.edges = {}
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                self.tiles[x, y] = snapshot['tiles'][y-y0][x-x0]
                self.edges[x, y] = snapshot['edges'][y-y0][x-x0]

    @lru_cache(maxsize=None)
    def links(self, pos, movement):
        result = []
        for dx, dy, flag in DIRS:
            q = offset(pos, dx, dy)
            if q not in self.tiles or not self.edges[pos] & flag and movement != 9:
                continue
            cost = self.params[self.tiles[q]][8 + movement]
            if cost > 0:
                result.append((q, cost))
        return tuple(result)

    def reach(self, unit, occupancy, *, max_move=None):
        budget = unit.move if max_move is None else max_move
        root = unit.pos
        best = {root: 0}
        todo = [(0, root)]
        while todo:
            tally, p = heappop(todo)
            if tally != best[p] or tally == budget:
                continue
            for q, step in self.links(p, unit.terrain):
                block = occupancy.get(q)
                cost = tally + step
                if cost <= budget and cost < best.get(q, budget + 1) and (not block or block.side == unit.side):
                    best[q] = cost
                    heappush(todo, (cost, q))
        return {p: cost for p, cost in best.items() if p == root or p not in occupancy}

    def displacement(self, unit, target, helper, command, occupied):
        if distance(target, helper) != 1 or unit.weight > occupied[helper].weight + 2:
            return None
        if self.tiles[target] == 22 or self.tiles[helper] == 22:
            return None
        def step(start,end,movement):
            return any(offset(start,dx,dy)==end and self.edges[start]&flag
                       for dx,dy,flag in DIRS) and end in dict(self.links(start,movement))
        dx, dy = target[0]-helper[0], target[1]-helper[1]
        if command == 'shove':
            dest = offset(target, dx, dy)
            if dest not in occupied and step(target,dest,unit.terrain):
                return dest, helper
        else:
            retreat = offset(helper, -dx, -dy)
            if (retreat not in occupied and step(target,helper,unit.terrain)
                    and step(helper,retreat,occupied[helper].terrain)):
                return helper, retreat
        return None


@dataclass(frozen=True)
class EnemyPlan:
    action: str
    position: tuple
    weapon: str = ''
    target: Unit | None = None
    damage: int = 0
    hit: int = 0
    crit: int = 0
    score: float = 0


def make_player(audit, weapons, jobs, training, difficulty, *, tuned, kit_ike, vanilla_allies):
    staged = {pid: (team, enemies) for pid, team, enemies in prepare(
        audit, difficulty, expanded=not vanilla_allies, tuned=tuned, training=training)}
    party, _ = staged['PID_BURAISU']
    party['Ena'] = staged[BOSS[0]][0]['Ena']
    base = {name: profile for name, profile in audit['player_progression'].items()}
    units = []
    starts = [(31,44),(28,45),(29,45),(34,46),(36,46),(27,45),(26,46),
              (37,46),(33,45),(35,45),(30,47),(32,47),(31,46),(25,46)]
    # Assign the two compulsory units and front line to selected native formation tiles.
    assignment = ('Ike','Gatrie','Oscar','Boyd','Mia','Soren','Shinon','Stefan',
                  'Haar','Geoffrey','Ena','Mist','Elincia','Reyson')
    manual_classes = {'Ike': 'JID_HERO', 'Gatrie': 'JID_GENERAL', 'Oscar': 'JID_PALADIN_L',
        'Boyd': 'JID_WARRIOR', 'Mia':'JID_SWORDMASTER/F', 'Soren':'JID_SAGE_R_W',
        'Shinon':'JID_SNIPER', 'Stefan':'JID_SWORDMASTER', 'Haar':'JID_DRAGONMASTER',
        'Geoffrey':'JID_PALADIN_L'}
    for name, pos in zip(assignment, starts, strict=True):
        if name in SUPPORT:
            # Support-specific low/mid profiles use staves or dance, with native class moves.
            stats = {'Mist':(32,10,19,15,20,18,10,20), 'Elincia':(36,12,20,18,22,18,13,22),
                     'Reyson':(26,1,10,13,15,17,4,23)}[name]
            if training == 'mid':
                stats = equip(stats, {'bonus': (4,0,2,1,2,0,2,2)})
            fighter = Fighter(stats, NO_WEAPON)
            mount, movement, weight = jobs[JOBS[name]]
            items = {'physic':25,'mend':12,'restore':4} if name != 'Reyson' else {}
            if name == 'Elincia':
                items['recover'] = 9
                items['silence'] = 3
                items['sleep'] = 3
            elif name == 'Mist':
                items['fortify'] = 5
            units.append(Unit(name, 0, pos, fighter, mount, movement, weight, {}, items=items))
            continue
        fighter, _ = party[name]
        move, movement, weight = jobs[JOBS[name] if name in JOBS else manual_classes[name]]
        weight = base[name]['promoted_weight']
        prior = fighter.weapon
        plain = tuple(v-mod for v,mod in zip(fighter.stats, prior['bonus']))
        kit = {}
        for k in WEAPONS.get(name, ()):
            w = weapons[k]
            if k in ('IID_SILVERAXE','IID_SILVERLANCE','IID_SILVERBOW','IID_ELTHUNDER'):
                w = {**w,'might': w['might']+3,'hit': w['hit']+15}
            copies = 2 if k in ('IID_SILVERAXE','IID_SILVERLANCE','IID_SILVERBOW','IID_ELTHUNDER') else 1
            kit[k] = (w, w['uses'] * copies)
        main = next((n for n,w in weapons.items() if w['type']==prior['type'] and
                     all(w[k]==prior[k] for k in ('weight','might','hit','crit','bonus'))), 'primary')
        if main not in kit:
            kit[main] = (prior, -1 if name in ('Ike','Ena') else weapons.get(main, {}).get('uses',25))
        skills = fighter.skills
        if name=='Ike' and not vanilla_allies:
            skills = (skills-{'SID_ANGER'}) | {'SID_PROVOKE'}
            if kit_ike=='resolve':
                skills = (skills-{'SID_SUNMOON'}) | {'SID_ANGER','SID_BLAVE'}
        units.append(Unit(name, 0, pos, replace(fighter, stats=plain, weapon=NO_WEAPON, skills=skills,
                                               laguzguard=name in ('Ike','Haar')), move, movement,
                          weight, kit, main, items={'elixir':2, 'stone':2} if name=='Ena' else {'elixir':2}))
    royal = staged[BOSS[1]][0]['Giffca'][0]
    m,t,w = jobs[JOBS['Giffca']]
    giffca = Unit('Giffca',0,(31,45),royal,m,t,w,{'claw':(royal.weapon,-1)},'claw')
    return units, giffca, staged[BOSS[1]][1][0]


def make_enemies(snapshot, db, difficulty):
    jobs, weapons, skills, records = db
    deployment = {(d['pid'], d['xy']):d for d in records['first'] + records['boss']}
    enemies = []
    native = snapshot['armies']['1']
    expected = 1 if difficulty == 'h' else 2
    if snapshot.get('difficulty', 2) != expected:
        raise ValueError('Snapshot difficulty does not match the deployment')
    for i, n in enumerate(native):
        pid, jid = n['pid'], n['jid']
        pos = tuple(n['xy'])
        d = deployment.pop((pid,pos), None)
        if d is None:
            matched = [k for k,v in deployment.items() if k[0]==pid and
                       v['class']==jid and
                       v['items']==[item[0] for item in n['items']]]
            assert len(matched)==1, (pid, pos, matched)
            d = deployment.pop(matched[0])
        known = frozenset(skills.get(32*j+bit,'') for j,w in enumerate(n['skills']) for bit in range(32) if w>>bit&1)
        weakness = set()
        if 'SID_FLY' in known: weakness.add('fly')
        if jid.startswith('JID_GENERAL'): weakness.add('armor')
        if jid.startswith('JID_PALADIN'): weakness.add('knight')
        if any(x in jid for x in ('TIGER','CAT','DRAGON')) and 'SID_LYCANTHROPE' in known:
            weakness.add('alize')
        kit, items = {}, {}
        for key, uses, _ in n['items']:
            w = weapons[key]
            if w['type'] in ('sword','lance','axe','bow','fang','wind','flame','thunder','light'):
                kit[key]=(w,-1 if 'infinity' in w['traits'] else uses)
            else:
                items[key]=uses
        name = pid if pid in (*BOSS,'PID_BURAISU') else f'{pid}:{i}'
        fighter = Fighter(tuple(n['stats']),NO_WEAPON,known,effectiveness=frozenset(weakness))
        enemies.append(Unit(name,1,pos,fighter,n['move'],n['movetype'],jobs[jid][2],kit,
                            next(iter(kit),''), d['move_ai'], items,
                            attack_order=d['attack_order'], deployment_priority=d['priority'],
                            mind_type=d['mind_type']))
    reserves = []
    for i,d in enumerate(records['z01']):
        move,terrain,weight=jobs[d['class']]
        # Generic reinforcement growth is approximated from the matching native promoted soldiers.
        matches = [n for n in native if n['jid']==d['class']]
        if not matches:
            matches = [n for n in native if n['movetype']==terrain]
        near = min(matches,key=lambda n:abs(n['level']-d['level']))
        stats = near['stats']
        fighter=Fighter(tuple(stats),NO_WEAPON,frozenset(),effectiveness=frozenset({'fly'} if terrain==9 else ()))
        kit={k:(weapons[k],weapons[k]['uses']) for k in d['items'] if weapons[k]['type']!='rod'}
        items={k:weapons[k]['uses'] for k in d['items'] if weapons[k]['type']=='rod'}
        reserves.append(Unit(f"reinforcement:{i}",1,d['dest'],fighter,move,terrain,weight,kit,
                             next(iter(kit),''),d['move_ai'],items,
                             attack_order=d['attack_order'], deployment_priority=d['priority'],
                             mind_type=d['mind_type']))
    return enemies,reserves


class Encounter:
    def __init__(self, snapshot, database, audit, training, seed, *, difficulty='m', mistake='',
                 tuned=True, kit_ike='aether', route='counter', force_pin=False, vanilla_allies=False,
                 boss_fear_bonus=None):
        self.board = Board(snapshot)
        self.allies, self.royal, self.second = make_player(
            audit, database[1], database[0], training, difficulty, tuned=tuned,
            kit_ike=kit_ike, vanilla_allies=vanilla_allies)
        self.enemies, self.reserves = make_enemies(snapshot, database, difficulty)
        if not tuned:
            vanilla = {row['pid']: row for row in audit['bosses']}
            for unit in self.enemies:
                if unit.name in vanilla:
                    row = vanilla[unit.name]
                    original = opponent(row, row['deployments'][difficulty], database[1],
                                        False, unit.equipped, False)
                    stats = tuple(value-bonus for value,bonus in zip(original.stats, original.weapon['bonus']))
                    unit.fighter = replace(unit.fighter, stats=stats, skills=original.skills)
                    unit.health=unit.maximum
        self.rng = Random(seed)
        self.mistake = mistake
        self.route = route
        self.vanilla_allies = vanilla_allies
        self.force_pin = force_pin
        self.pin_applied = False
        self.turn = 0
        self.phase = 1
        self.boss_fear_bonus = boss_fear_bonus
        self.royal_day = 0
        self.ena_form = 0
        self.log = []
        self.rescues = []
        self.casualties = []
        self.kills = Counter()
        self.combat_count = Counter()
        self.boss_pressure = Counter()
        self.bad_move = False
        self.anchor = (20, 46)
        self.ike = self.allies[0]
        if route == 'solo':
            elincia = next(u for u in self.allies if u.name == 'Elincia')
            self.allies = [self.ike, elincia]
            caps = audit['player_progression']['Ike']['promoted_caps']
            self.ike.fighter = replace(self.ike.fighter,
                stats=tuple(value if i in (2, 5, 7) else caps[i]
                            for i, value in enumerate(self.ike.fighter.stats)),
                skills=(self.ike.fighter.skills - {'SID_PROVOKE', 'SID_SUNMOON'}) | {'SID_ANGER', 'SID_BLAVE'},
                laguzguard=False)
            self.ike.health = self.ike.maximum
            self.ike.items = {'elixir': 12}
            elincia.items = {'elixir': 3}
        self.fear_sources = [u for u in self.allies + self.enemies if 'SID_HORROR' in u.fighter.skills]
        self.board.links.cache_clear()

    def living(self, group):
        return [u for u in group if u.health > 0]

    def occupied(self):
        occupancy = {u.pos: u for u in (*self.allies, *self.enemies) if u.health > 0}
        assert len(occupancy)==sum(u.health>0 for u in (*self.allies,*self.enemies))
        return occupancy

    def active_boss(self):
        return next((u for u in self.enemies if u.health>0 and u.name in BOSS),None)

    def tile(self, pos):
        return self.board.params[self.board.tiles[pos]]

    def fighter(self, unit, weapon=None, position=None):
        pos = position or unit.pos
        fighter = unit.combatant(weapon, self.tile(pos))
        if self.boss_fear_bonus is not None:
            # 801a5e68 sums active hostile faction auras at Manhattan distance 1–3.
            penalty = sum(5 + (self.boss_fear_bonus if source.name in BOSS else 0)
                          for source in self.fear_sources
                          if source.health > 0 and source.side != unit.side and 1 in (source.side, unit.side)
                          and 1 <= distance(pos, source.pos) <= 3)
            fighter = replace(fighter, fear_penalty=penalty)
        if unit.side:
            return fighter
        friends = {'Ike': {'Oscar':30, 'Soren':5}, 'Oscar': {'Ike':30}, 'Soren': {'Ike':5}}.get(unit.name,{})
        support=sum(friends.get(u.name,0) for u in self.living(self.allies) if distance(u.pos,pos)<=3)
        return replace(fighter,avoid_bonus=fighter.avoid_bonus+support)

    def fight(self, a, b, key, pos):
        a.pos = pos
        a.equipped = key
        a_f = self.fighter(a)
        b_f = self.fighter(b)
        if b.name in BOSS and a.side==0 and a.name not in BLESSED_ATTACKERS:
            a_f = replace(a_f,weapon=NO_WEAPON)
        if a.name in BOSS and b.side==0 and b.name not in BLESSED_ATTACKERS:
            b_f = replace(b_f,weapon=NO_WEAPON)
        if (a.name=='Ena' or b.name=='Ena') and not self.ena_form:
            if a.name=='Ena': a_f=replace(a_f,weapon=NO_WEAPON)
            else: b_f=replace(b_f,weapon=NO_WEAPON)
        hp = [a.health,b.health]
        stun = [a.stun,b.stun]
        step = distance(a.pos, b.pos)
        chances = {}
        if self.boss_fear_bonus is not None and (a.name in BOSS or b.name in BOSS):
            ally_index = 0 if a.side == 0 else 1
            ally_f, boss_f = (b_f, a_f) if ally_index else (a_f, b_f)
            if ally_f.in_range(step):
                hit, crit, *_ = hit_chance(ally_f, boss_f, hp[ally_index], hp[1 - ally_index], step)
                chances = {'ally_hit': hit, 'ally_crit': crit, 'distance': step}
        exchange((a_f,b_f),hp,0,step,self.rng,stun)
        self.combat_count['player' if a.side==0 else 'enemy'] += 1
        if a.name in BOSS or b.name in BOSS:
            self.boss_pressure[f'phase{self.phase}_exchanges'] += 1
            ally = a if a.side == 0 else b
            self.log.append({'event':'boss_exchange','turn':self.turn,'phase':self.phase,
                             'ally':ally.name,'initiator':a.name,'tile':ally.pos,
                             'ally_survived':hp[0 if a.side == 0 else 1]>0,
                             'boss_survived':hp[1 if a.side == 0 else 0]>0, **chances})
        for i,u in enumerate((a,b)):
            if u.stun!=2 and stun[i]==2:
                self.log.append({'turn':self.turn,'event':'impact','target':u.name,'tile':u.pos})
            if hp[i]==0:
                if u.side==0:
                    self.casualties.append(u.name)
                    self.log.append({'turn':self.turn,'event':'loss','name':u.name,'tile':u.pos})
                else:
                    self.kills[u.name if u.name in BOSS else 'others']+=1
            u.health,u.stun=hp[i],stun[i]
            if u.equipped in u.weapons and (i==0 or (a_f,b_f)[i].in_range(distance(a.pos,b.pos))):
                w,uses=u.weapons[u.equipped]
                if uses>0:
                    u.weapons[u.equipped]=(w,uses-1)
                    if uses==1: u.equipped=''

    def on_stage_end(self):
        if self.phase==1 and self.kills[BOSS[0]]:
            first = next(u for u in self.enemies if u.name==BOSS[0])
            kit={first.equipped:(self.second.weapon,-1)}
            fighter=replace(self.second,stats=tuple(a-b for a,b in zip(self.second.stats,self.second.weapon['bonus'])),weapon=NO_WEAPON)
            new=Unit(BOSS[1],1,first.pos,fighter,first.move,first.terrain,first.weight,
                     kit,first.equipped,'SEQ_NEARESTUNITMOVE')
            self.enemies.append(new)
            if 'SID_HORROR' in new.fighter.skills:
                self.fear_sources.append(new)
            self.phase=2
            self.royal_day=self.turn+1
            self.log.append({'event':'phase_two','turn':self.turn,'tile':new.pos,
                             'hostiles':len(self.living(self.enemies))-1,
                             'ike_hp':next(u.health for u in self.allies if u.name=='Ike'),
                             'staff':sum(u.items.get('physic',0) for u in self.living(self.allies))})

    def can_counter(self, target, weapon, step):
        return target.combatant(weapon).in_range(step)

    def damage(self, a, b, weapon, pos, b_weapon=None):
        a_f = self.fighter(a, weapon, pos)
        b_f = self.fighter(b, b_weapon)
        step = distance(pos,b.pos)
        if not a_f.in_range(step):
            return 0, 0, 0
        hit,crit,amount,*_ = hit_chance(a_f,b_f,a.health,b.health,step)
        if a_f.power(a.health)[3]>=b_f.power(b.health)[3]+4: amount*=2
        if 'twice' in a_f.weapon['traits']: amount*=2
        if b.name in BOSS and a.side==0 and a.name not in BLESSED_ATTACKERS: amount=0
        return amount, hit, crit

    def danger(self, pos, actor, targets):
        # Rank threat by potential exposure rather than look ahead through the RNG.
        values=[]
        defender=self.fighter(actor,position=pos)
        speed=defender.power(actor.health)[3]
        for enemy in targets:
            step=distance(pos,enemy.pos)
            weapon=enemy.combatant()
            if not weapon.weapon['type'] or enemy.sleep:continue
            move=0 if enemy.stun or 'NOMOVE' in enemy.movement else enemy.move
            if enemy.name==BOSS[0] and self.turn<RELEASE_TURN:
                move=0
            lo,hi=weapon.weapon['range']
            if step > hi+move or step<lo and not move:
                continue
            hit,crit,amount,*_=hit_chance(weapon,defender,
                                         enemy.health,actor.health,max(lo,min(hi,step)))
            if weapon.power(enemy.health)[3]>=speed+4:
                amount*=2
            values.append(amount*(hit/100)*(1 if step<=hi else .42)+amount*crit/260)
        big=sorted(values,reverse=True)
        return sum(big[:2])+sum(big[2:5])*.32

    def reach(self,u,occupancy):
        return self.board.reach(u,occupancy,max_move=0 if u.stun else None)

    def rescue(self, actor, boss, *, execute=True):
        occupancy=self.occupied()
        candidates=[]
        for helper in self.living(self.allies):
            if helper is actor or helper.name in SUPPORT or helper.spent or helper.stun or helper.sleep or helper.terrain in (7,8,9):
                continue
            if actor.weight>helper.weight+2 or distance(helper.pos,actor.pos)>helper.move+1:
                continue
            neighbors={offset(actor.pos, dx,dy) for dx,dy,_ in DIRS}
            for q in self.reach(helper,occupancy).keys() & neighbors:
                occ=occupancy.copy()
                del occ[helper.pos]
                occ[q]=helper
                for command in ('shove',) if self.vanilla_allies else ('shove','pull'):
                    endpoints=self.board.displacement(actor,actor.pos,q,command,occ)
                    if endpoints and distance(endpoints[0],boss.pos)>distance(actor.pos,boss.pos):
                        candidates.append((distance(endpoints[0],boss.pos),helper.name,command,q,endpoints,helper))
        if not candidates or not execute:
            return candidates
        step,_,command,q,(target,retreat),helper=max(candidates,key=lambda x:x[:5])
        before = actor.pos
        actor.pos,helper.pos=target,retreat
        helper.spent=True
        boss_cells=self.reach(boss,self.occupied())
        weapon=boss.combatant()
        can_follow=any(weapon.in_range(distance(p,target)) for p in boss_cells)
        self.rescues.append({'turn':self.turn,'target':actor.name,'helper':helper.name,'command':command,
                             'before':before,'stand':q,'after':target,'helper_after':retreat,
                             'boss':boss.pos,'outside_current_range':step>weapon.weapon['range'][1],
                             'boss_can_reach_after_moving':can_follow,'options':len(candidates)})
        return candidates

    def finish_action(self, unit, cost, targets):
        if not unit.health or unit.stun or unit.terrain not in (7, 8, 9):
            return
        cells = self.board.reach(unit, self.occupied(), max_move=unit.move-cost)
        if self.route == 'solo' and unit.name == 'Elincia':
            aim = (47, 47)
        else:
            aim = LANES.get(unit.name, self.anchor)
        unit.pos = min(cells, key=lambda q: (self.danger(q,unit,targets)*1.7 + distance(q,aim)*1.15, q))

    def hold_line(self, unit, cells, risk):
        if self.route == 'solo':
            if unit.name != 'Ike':
                preferred = (47, 47)
            else:
                boss = self.active_boss()
                preferred = (27, 32) if self.turn < RELEASE_TURN else boss.pos
            return min(cells, key=lambda p: (distance(p,preferred)*(2.2 if unit.name=='Ike' else 1)
                                             + risk(p)*(0.38 if unit.name=='Ike' else 4.5), p))
        if unit.name == 'Giffca':
            boss = self.active_boss()
            return min(cells, key=lambda p: (distance(boss.pos,p)*2+risk(p), p))
        aim = LANES.get(unit.name, self.anchor)
        if unit.name in ('Oscar','Soren') and self.ike.health:
            aim = self.ike.pos
        if unit.name == 'Ike':
            boss = self.active_boss()
            if self.turn < RELEASE_TURN:
                aim = (22, 37)
            elif self.phase == 2 and self.royal.health and self.royal in self.allies and unit.health < unit.maximum*.64:
                return min(cells, key=lambda p: (risk(p)*2 + distance(p,self.anchor)*.65, p))
            elif boss and distance(unit.pos,boss.pos)<=12:
                aim = boss.pos
        def score(p):
            terrain = self.tile(p) if unit.terrain!=9 else (0,0)
            return (risk(p)*(3.4 if unit.name in SUPPORT else .86)
                    +distance(p,aim)*(1.9 if unit.name=='Ike' else 1.55)
                    -terrain[0]*.055-terrain[1]*.4,p)
        return min(cells, key=score)

    def move_or_attack(self,u,targets):
        occupancy=self.occupied()
        cells=self.reach(u,occupancy)
        boss=self.active_boss()
        threats=tuple(sorted(targets,key=lambda v:distance(u.pos,v.pos))[:24])
        real=[v for v in targets if distance(u.pos,v.pos)<=u.move+10]
        scored=[]
        if u.name=='Ena' and not self.ena_form and u.items['stone'] and boss and self.turn>=8 and distance(u.pos,boss.pos)<=u.move+8:
            self.ena_form=5
            u.items['stone']-=1
            u.spent=True
            return
        attacks = self.turn>1 and u.name not in SUPPORT and (u.name!='Ena' or self.ena_form)
        # One distance-distance memo per decision. Terrain and other units
        # can change after this actor has spent its action.
        danger={}
        def risk(p):
            if p not in danger:danger[p]=self.danger(p,u,threats)
            return danger[p]
        if attacks:
            for k,(w,uses) in u.weapons.items():
                if uses==0:continue
                lo,hi=w['range']
                for enemy in real:
                    if enemy.name in BOSS and u.name not in BLESSED_ATTACKERS: continue
                    for p,cost in cells.items():
                        step=distance(p,enemy.pos)
                        if not lo<=step<=hi:continue
                        amount,hit,_=self.damage(u,enemy,k,p)
                        if amount<=0:continue
                        possible=amount>=enemy.health
                        retaliation=0
                        if self.can_counter(enemy,None,step):
                            u_f=self.fighter(u,k,p)
                            e_f=self.fighter(enemy)
                            h,c,dmg,*_=hit_chance(e_f,u_f,enemy.health,u.health,step)
                            if e_f.power(enemy.health)[3]>=u_f.power(u.health)[3]+4: dmg*=2
                            if 'twice' in e_f.weapon['traits']: dmg*=2
                            if dmg>=u.health and (u.name=='Ike' or not (possible and hit>=90)):continue
                            retaliation=dmg*h/100*(.25 if possible else 1)+dmg*c/110
                        exposure=risk(p)
                        survival = .93 if u.name=='Ike' else 1.28
                        if retaliation+exposure>=u.health*survival and (u.name=='Ike' or enemy.name not in BOSS):
                            continue
                        score=min(amount,enemy.health)*hit/100 + (17*hit/100 if possible else 0)
                        score+=4 if enemy.terrain==9 else 0
                        score-=retaliation*.40 + exposure*.58+cost*.08
                        if self.turn<RELEASE_TURN and self.route!='solo':
                            score-=distance(p,LANES.get(u.name,self.anchor))*2.8
                        if self.route=='counter' and u.name not in ('Ike','Giffca'):
                            score-=distance(p,LANES.get(u.name,self.anchor))*1.25
                        if u.name in ('Oscar','Soren'):
                            score-=max(0,distance(p,self.ike.pos)-3)*2.8
                        if enemy.name in BOSS:
                            score+=11 if u.name in ('Ike','Giffca') else 7
                        scored.append((score,p,k,enemy,cost))
        if scored:
            score,p,k,e,cost=max(scored,key=lambda row:row[0])
            if score>1:
                self.fight(u,e,k,p)
                u.spent=True
                self.finish_action(u,cost,threats)
                self.on_stage_end()
                return
        if u.items.get('elixir',0) and u.health < u.maximum*(.68 if u.name=='Ike' and self.phase==2 else .55):
            u.pos=min(cells,key=lambda p:(risk(p),distance(p,self.anchor)))
            u.health=u.maximum
            u.items['elixir']-=1
            self.combat_count['elixir']+=1
            u.spent=True
            return
        if self.route!='west':
            u.pos=self.hold_line(u,cells,risk)
            u.spent=True
            return
        # While the moving waves are active, keep the healers behind the
        # line. Go forward for the remaining fixed-position threats later.
        if u.name=='Oscar' and self.ike.health:
            aim=self.ike.pos
        elif self.turn<=11 or len(targets)>20:
            aim=LANES.get(u.name,self.anchor)
        else:
            focal=min(targets,key=lambda e:distance(e.pos,u.pos),default=None)
            aim=focal.pos if focal and u.name not in SUPPORT else self.anchor
        u.pos=min(cells,key=lambda p:(risk(p)*(2 if u.name in SUPPORT else .7)
                                     - min(12,distance(p,self.anchor))*.15
                                     +distance(p,aim)*1.35, distance(p,aim),p))
        if self.turn==1:
            u.pos=min(cells,key=lambda p:(distance(p,aim)*3+risk(p)*.38,p))
        u.spent=True

    def heal_or_refresh(self,u):
        if u.silence:
            return False
        cells=self.reach(u,self.occupied())
        teammates=[v for v in self.living(self.allies) if v is not u]
        enemy=self.living(self.enemies)
        close=sorted(enemy,key=lambda v:distance(u.pos,v.pos))[:18]
        options=[]
        if u.name=='Reyson':
            for v in teammates:
                if v.spent and v.name not in SUPPORT and not v.sleep and v.health>v.maximum*.32:
                    for p in cells:
                        if distance(p,v.pos)==1:
                            value=6+max(0,11-min((distance(v.pos,w.pos) for w in close),default=11))
                            options.append((value-self.danger(p,u,close)*1.1,p,v,'refresh',0))
        else:
            for v in teammates:
                critical=(v.name=='Ike')
                for k,uses in u.items.items():
                    if not uses or k in ('sleep','silence','fortify'):continue
                    if k=='restore':
                        if not (v.sleep or v.silence): continue
                        reach,amount=1,0
                    else:
                        reach= max(1,u.fighter.stats[2]//2) if k=='physic' else 1
                        amount=min(v.maximum-v.health,u.fighter.stats[2]+10 if k!='recover' else v.maximum)
                        if amount<6:continue
                    for p in cells:
                        if 0<distance(p,v.pos)<=reach:
                            value=amount+(52 if critical and amount else 0)+ (35 if k=='restore' else 0)
                            if critical and k=='mend' and 'SID_BLAVE' in v.fighter.skills and v.health<=v.maximum//2:
                                value-=18
                            value+= (v.maximum-v.health)*.22+(4 if k!='physic' else 0)
                            risk=self.danger(p,u,close)
                            if risk>u.health*1.2:continue
                            options.append((value-risk*1.25,p,v,k,amount))
            if u.items.get('fortify'):
                for p in cells:
                    wounded = [v for v in teammates if distance(p,v.pos)<=u.fighter.stats[2]//2 and v.maximum-v.health>=6]
                    if len(wounded)>=3:
                        value=sum(min(v.maximum-v.health,u.fighter.stats[2]+10) for v in wounded)
                        options.append((value-self.danger(p,u,close)*1.25,p,wounded,'fortify',0))
            for k in ('silence','sleep'):
                if not u.items.get(k):continue
                for v in close:
                    if v.sleep or v.name in BOSS:continue
                    if k=='silence' and not any(w['damage_type'] in ('flame','wind','thunder','rod','light') for w,_ in v.weapons.values()):
                        continue
                    if k=='sleep' and v.terrain not in (8,9,13):continue
                    for p in cells:
                        if distance(p,v.pos)<=u.fighter.stats[2]//2:
                            v_score=22 if any(w['range'][1]>3 for w,_ in v.weapons.values()) else 11
                            score=v_score-self.danger(p,u,close)*1.3
                            options.append((score,p,v,k,0))
        if not options:return False
        score,p,v,k,amount=max(options,key=lambda row:row[0])
        if score<=1:return False
        if (self.phase==2 and self.mistake in ('miss_heal','misposition_healer') and not self.bad_move and
                v is self.ike and k in ('recover','mend','physic')):
            reach = max(1,u.fighter.stats[2]//2) if u.items.get('physic') else 1
            wrong = (u.pos if self.mistake=='miss_heal' else
                     min((q for q in cells if q != u.pos and distance(q,v.pos)>reach),
                         key=lambda q: (distance(q,p),self.danger(q,u,close),q),default=None))
            if wrong is not None:
                before = u.pos
                u.pos = wrong
                self.bad_move = True
                u.spent = True
                self.log.append({'event':'missed_heal','turn':self.turn,'helper':u.name,
                                 'from':before,'tile':wrong,'intended':p,'target':v.name})
                return True
        u.pos=p
        u.spent=True
        self.combat_count[k]+=1
        if k=='refresh':
            v.spent=False
        elif k in ('silence','sleep'):
            u.items[k]-=1
            if self.rng.randrange(100)<max(0,65+u.fighter.stats[2]*2-v.fighter.stats[7]*3-distance(u.pos,v.pos)):
                if k=='sleep': v.sleep=3
                else: v.silence=3
        elif k=='fortify':
            u.items[k]-=1
            for ally in v:
                ally.health=min(ally.maximum,ally.health+u.fighter.stats[2]+10)
        else:
            u.items[k]-=1
            v.health+=amount
            if k=='restore':
                v.sleep=0
                v.silence=0
        self.finish_action(u,cells[p],close)
        return True

    def enemy_cells(self, u, occupancy):
        if u.stun or 'NOMOVE' in u.movement or (u.name==BOSS[0] and self.turn<RELEASE_TURN):
            return {u.pos:0}
        return self.board.reach(u, occupancy)

    def enemy_staff_plan(self, u, allies, *, healing):
        if u.silence:
            return None
        if healing:
            key = next((k for k in ('IID_RESERVE','IID_REBLOW') if u.items.get(k,0)), None)
            if not key:
                return None
            wounded = [v for v in self.living(self.enemies)
                       if v is not u and v.maximum-v.health>=18
                       and distance(u.pos,v.pos)<=max(1,u.fighter.stats[2]//2)]
            if wounded:
                target = max(wounded,key=lambda v:(v.name in BOSS,v.maximum-v.health))
                return EnemyPlan('heal', u.pos, key, target)
            return None
        key = next((k for k in ('IID_SLEEP','IID_SILENCE') if u.items.get(k,0)), None)
        if not key:
            return None
        reach = max(1,u.fighter.stats[2]//2)
        opponents = [v for v in allies if not v.sleep and not (key=='IID_SILENCE' and v.silence)
                     and distance(u.pos,v.pos)<=reach
                     and (key=='IID_SLEEP' or v.name in SUPPORT or v.name=='Soren')]
        if opponents:
            target = min(opponents,key=lambda v:(v.fighter.stats[7],distance(u.pos,v.pos),v.name))
            return EnemyPlan('status', u.pos, key, target)
        return None

    def enemy_attacks(self, u, allies, cells):
        for k,(w,uses) in u.weapons.items():
            if uses==0 or (u.silence and w['damage_type'] in SILENCED_ELEMENTS):
                continue
            lo,hi=w['range']
            for v in allies:
                if distance(u.pos,v.pos)>u.move+hi:continue
                for p,cost in cells.items():
                    step = distance(p,v.pos)
                    if not lo<=step<=hi:continue
                    amount,hit,crit=self.damage(u,v,k,p)
                    weight=min(amount,v.health)*hit/100+crit*.22
                    if not self.can_counter(v,None,step): weight+=12
                    if amount>=v.health:weight+=20*hit/100
                    if u.name in BOSS and v.name=='Ike':weight+=4
                    if amount and 'SID_PROVOKE' in v.fighter.skills:weight+=44
                    if amount and 'SID_SHADE' in v.fighter.skills:weight-=28
                    yield EnemyPlan('attack', p, k, v, amount, hit, crit, weight-cost*.03)

    def pick_enemy_attack(self, u, allies, cells, *, prefer_damage):
        return max(self.enemy_attacks(u, allies, cells),
                   key=lambda plan: (prefer_damage and plan.damage>0, plan.score), default=None)

    def enemy_plan(self, u, allies, occupancy, *, prefer_damage=False):
        if u.name==BOSS[0] and self.turn<RELEASE_TURN and not any(distance(u.pos,v.pos)<=2 for v in allies):
            return None
        support = self.enemy_staff_plan(u, allies, healing=True)
        if support:
            return support
        if u.health < u.maximum*.43:
            key=next((k for k in ('IID_ELIXIR','IID_VULNERARY') if u.items.get(k,0)),None)
            if key:
                return EnemyPlan('item', u.pos, key)
        support = self.enemy_staff_plan(u, allies, healing=False)
        if support:
            return support
        cells = self.enemy_cells(u, occupancy)
        attack = self.pick_enemy_attack(u, allies, cells, prefer_damage=prefer_damage)
        if attack:
            return attack
        approach={'SEQ_ATTACKRANGEMOVE':0, 'SEQ_ATTACK1.5RANGEMOVE':u.move//2,
                  'SEQ_ATTACK2RANGEMOVE':u.move}.get(u.movement)
        if approach is not None:
            weapon_range=max((w['range'][1] for w,uses in u.weapons.values() if uses), default=1)
            if min(distance(p,v.pos) for p in cells for v in allies)>weapon_range+approach:
                return None
        if len(cells)>1:
            pos=min(cells,key=lambda p:(min(distance(p,v.pos) for v in allies),distance(p,self.anchor),p))
            return EnemyPlan('move', pos)
        return None

    def execute_enemy_plan(self, u, plan):
        if plan is None:
            return
        if plan.action == 'attack':
            self.fight(u,plan.target,plan.weapon,plan.position)
            self.on_stage_end()
            return
        if plan.action == 'move':
            u.pos = plan.position
            return
        u.items[plan.weapon] -= 1
        if plan.action == 'item':
            u.health=min(u.maximum,u.health+(u.maximum if plan.weapon=='IID_ELIXIR' else 10))
        elif plan.action == 'heal':
            target = plan.target
            target.health=min(target.maximum,target.health+u.fighter.stats[2]+10)
            self.combat_count['enemy_staff']+=1
        else:
            target = plan.target
            chance = max(0,65+u.fighter.stats[2]*2-target.fighter.stats[7]*3-distance(u.pos,target.pos))
            if self.rng.randrange(100)<chance:
                if plan.weapon=='IID_SLEEP': target.sleep=3
                else: target.silence=3
                self.combat_count['enemy_status']+=1

    def enemy_action(self, u):
        self.execute_enemy_plan(u, self.enemy_plan(u, self.living(self.allies), self.occupied()))

    def enemy_phase(self):
        for u in self.living(self.enemies):
            if u.health==0 or u.sleep:continue
            if 'SID_TURNREGENE' in u.fighter.skills:
                u.health=min(u.maximum,u.health+u.maximum//10)
            self.enemy_action(u)
            if self.ike.health==0 or self.kills[BOSS[1]]:break

    def reinforcements(self):
        if self.turn==RELEASE_TURN:
            for u in self.living(self.enemies):
                if u.pos in RELEASE_POSITIONS or u.name==BOSS[0]:
                    u.movement='SEQ_NEARESTUNITMOVE'
        if self.turn>=RELEASE_TURN and any(u not in self.enemies for u in self.reserves):
            occup=self.occupied()
            arrived=0
            for u in (member for member in self.reserves if member not in self.enemies):
                if u.pos in occup:
                    # Record any blocked origin and defer that actor to the next turn.
                    self.log.append({'event':'spawn_blocked','tile':u.pos,'turn':self.turn})
                else:
                    self.enemies.append(u)
                    occup[u.pos]=u
                    arrived+=1
            if arrived:self.log.append({'event':'enemy_wave','turn':self.turn,'arrived':arrived})
        if self.route!='solo' and self.royal_day and self.turn>=self.royal_day and self.royal not in self.allies:
            occup=self.occupied()
            if self.royal.pos not in occup:
                self.allies.append(self.royal)
                self.log.append({'event':'royal','turn':self.turn,'tile':self.royal.pos})

    def objective_complete(self):
        return bool(self.kills[BOSS[1]])

    def run(self, turns):
        failure='turn_limit'
        for turn in range(1,turns+1):
            self.turn=turn
            for u in self.living(self.allies)+self.living(self.enemies):
                u.stun=max(0,u.stun-1)
                u.sleep=max(0,u.sleep-1)
                u.silence=max(0,u.silence-1)
                u.spent=False
                if 'SID_TURNREGENE' in u.fighter.skills and u.side==0:
                    u.health=min(u.maximum,u.health+u.maximum//10)
            self.ena_form=max(self.ena_form-1,0)
            self.reinforcements()
            if self.objective_complete():
                failure=None
                break
            boss=self.active_boss()
            if boss and self.phase==2:
                if (self.force_pin and not self.pin_applied and distance(self.ike.pos,boss.pos)<=3
                        and not self.ike.stun and self.rescue(self.ike,boss,execute=False)):
                    self.ike.stun=1
                    self.pin_applied=True
                    self.log.append({'event':'controlled_pin','turn':turn,'target':self.ike.name})
                pinned=[u for u in self.living(self.allies) if u.stun]
                for unit in pinned:
                    legal=self.rescue(unit,boss,execute=False)
                    outer=[s for s in legal if s[0]>boss.combatant().weapon['range'][1]]
                    self.log.append({'event':'rescue_window','turn':turn,'target':unit.name,
                                     'tile':unit.pos,'boss':boss.pos,'options':len(legal),
                                     'outside_current_range':len(outer),'commands':sorted({s[2] for s in legal})})
                    if legal and self.mistake=='skip_rescue' and not self.bad_move:
                        self.bad_move=True
                        self.log.append({'event':'missed_rescue','turn':turn,'target':unit.name})
                    elif legal:
                        self.rescue(unit,boss)
            for u in self.living(self.allies):
                if u.name in ('Mist','Elincia') and not u.sleep and any(v.health<v.maximum*.48 for v in self.living(self.allies)):
                    if self.turn>1:self.heal_or_refresh(u)
            for u in self.living(self.allies):
                if u.spent or u.sleep or u.name in SUPPORT:continue
                self.move_or_attack(u,self.living(self.enemies))
                if self.objective_complete() or not self.ike.health:
                    break
            if self.objective_complete():
                failure=None
                break
            if not self.ike.health:
                failure='ike_fell'
                break
            for u in self.living(self.allies):
                if not u.spent and not u.sleep and u.name in SUPPORT:
                    if self.turn==1 or not self.heal_or_refresh(u):
                        self.move_or_attack(u,self.living(self.enemies))
            for u in self.living(self.allies):
                if not u.spent and not u.sleep:
                    self.move_or_attack(u,self.living(self.enemies))
                    if self.objective_complete() or not self.ike.health:
                        break
            if self.objective_complete():
                failure=None
                break
            if self.allies[0].health==0:
                failure='ike_fell'
                break
            self.enemy_phase()
            if self.objective_complete():
                failure=None
                break
            if self.allies[0].health==0:
                failure='ike_fell'
                break
            boss = self.active_boss()
            self.log.append({'event':'turn','turn':turn,'phase':self.phase,'enemies':len(self.living(self.enemies)),
                             'ike_hp':self.allies[0].health,'boss_hp':boss.health if boss else 0,
                             'ike_tile':self.allies[0].pos,'boss_tile':boss.pos if boss else None,
                             'staff':sum(u.items.get('physic',0) for u in self.living(self.allies))})
        return {'cleared':failure is None,'stop':failure,'turns':self.turn,
                'phase':self.phase,'casualties':self.casualties,'kills':self.kills,'combat':self.combat_count,
                'boss_pressure':self.boss_pressure,'missed_rescue':self.bad_move,
                'rescue_actions':self.rescues,'log':self.log}
