"""Paired offline comparisons of enemy attack-tile yielding and staff scheduling."""
from collections import Counter
from dataclasses import replace
from functools import lru_cache
from hashlib import blake2s
import json
import os
from pathlib import Path
from random import Random

from endgame_map_probe import (
    BOSS, DIRS, NO_WEAPON, Board, Encounter, EnemyPlan, Fighter, Unit,
    data, distance, inspect, offset, rom,
)


POLICIES = ('native', 'zero', 'full')
HEAL_STAVES = ('IID_LIVE', 'IID_RELIVE', 'IID_RECOVER', 'IID_RESTORE', 'IID_REBLOW', 'IID_RESERVE')
STATUS_STAVES = ('IID_SLEEP', 'IID_SILENCE')
MAPS = (('h', 'mid', 'counter'), ('m', 'low', 'counter'), ('m', 'mid', 'counter'),
        ('m', 'high', 'west'), ('h', 'high', 'counter'))
ROOT = Path(__file__).resolve().parents[1]
MAP_ROOT = Path(os.environ.get('FE9_MAP_ROOT', ROOT / 'runtime/endgame-map'))


class Study(Encounter):
    def __init__(self, fixture, training, seed, policy, difficulty, route):
        snapshot, database, audit = fixture
        super().__init__(snapshot, database, audit, training, seed, difficulty=difficulty,
                         kit_ike='aether' if training == 'mid' else 'resolve', route=route)
        for unit in (*self.enemies, *self.reserves):
            for key in tuple(unit.items):
                weapon = database[1][key]
                if weapon['type'] == 'rod' and weapon['might'] > 0 and weapon['range'][0] > 0:
                    unit.weapons[key] = (weapon, unit.items.pop(key))
                    if not unit.equipped:
                        unit.equipped = key
        self.start_study(seed, policy)

    def start_study(self, seed, policy):
        self.seed = seed
        self.policy = policy
        self.decisions = Counter()
        self.draws = Counter()
        self.first_loss = None
        self.boss_turn = None
        self.rout = False
        self.order_at_origin = {}

    def random_for(self, *key):
        occurrence_key = (self.turn, *key)
        self.draws[occurrence_key] += 1
        key_bytes = repr((self.seed, occurrence_key, self.draws[occurrence_key])).encode()
        return Random(blake2s(key_bytes, digest_size=8).digest())

    def fight(self, a, b, key, pos):
        previous = self.rng
        self.rng = self.random_for('combat', a.name, b.name)
        hp = b.health
        try:
            super().fight(a, b, key, pos)
        finally:
            self.rng = previous
        if a.side:
            self.decisions['player_hp_lost_on_enemy_attack'] += hp - b.health
            self.decisions['enemy_initiated_kills'] += b.health == 0
        if self.casualties and self.first_loss is None:
            self.first_loss = self.turn

    def on_stage_end(self):
        super().on_stage_end()
        if self.kills[BOSS[1]] and self.boss_turn is None:
            self.boss_turn = self.turn
            if self.rout:
                self.route = 'rout'

    def objective_complete(self):
        if self.rout:
            return (bool(self.kills[BOSS[1]]) and not self.living(self.enemies) and
                    all(unit in self.enemies for unit in self.reserves))
        return super().objective_complete()

    def hold_line(self, unit, cells, risk):
        if self.route != 'rout':
            return super().hold_line(unit, cells, risk)
        targets = self.living(self.enemies)
        pending = [u.pos for u in self.reserves if u not in self.enemies]
        positions = [u.pos for u in targets] or pending
        return min(cells, key=lambda p: (min((distance(p, q) for q in positions), default=0) +
                                         risk(p) * 0.75 + (3 if p in pending else 0), p))

    def enemy_cells(self, u, occupancy):
        if u.attack_order == 'SEQ_NOMOVEATTACK100':
            return {u.pos: 0}
        if u.movement == 'SEQ_NOMOVE' and u.name not in BOSS and not u.stun:
            return self.board.reach(u, occupancy)
        return super().enemy_cells(u, occupancy)

    def enemy_staff_plan(self, u, allies, *, healing):
        staff = super().enemy_staff_plan(u, allies, healing=healing)
        if staff or not healing or u.silence:
            return staff
        for key in HEAL_STAVES[:4]:
            if not u.items.get(key, 0):
                continue
            for target in self.living(self.enemies):
                if target is u or distance(u.pos, target.pos) != 1:
                    continue
                if key == 'IID_RESTORE':
                    if target.sleep or target.silence:
                        return EnemyPlan('restore', u.pos, key, target)
                elif target.maximum - target.health >= 12:
                    return EnemyPlan('heal', u.pos, key, target)
        return None

    def ordinary(self, unit):
        return unit.name not in BOSS and unit.attack_order in (
            '', 'SEQ_ALLUNITATTACK100', 'SEQ_NOMOVEATTACK100',
        )

    def plan(self, unit, allies, occupancy):
        self.decisions['plans'] += 1
        prefer = self.policy != 'native' and self.ordinary(unit)
        plan = self.enemy_plan(unit, allies, occupancy, prefer_damage=prefer)
        if plan and plan.action == 'move' and unit.movement == 'SEQ_NOMOVE':
            return None
        return plan

    def armed_priority(self, unit):
        if any(uses and weapon['range'][1] >= 2 and
               unit.combatant(key).weapon['type']
               for key, (weapon, uses) in unit.weapons.items()):
            return 400
        return 600 if any(uses and unit.combatant(key).weapon['type']
                          for key, (_, uses) in unit.weapons.items()) else 1200

    def staff_carrier(self, unit):
        return not unit.silence and any(unit.items.get(k, 0) for k in (*HEAL_STAVES, *STATUS_STAVES))

    def phase_order(self, unit, allies):
        threat = round(self.danger(unit.pos, unit, allies))
        return ((128 + unit.deployment_priority) * 65536 +
                (200 if self.staff_carrier(unit) else self.armed_priority(unit)) -
                unit.move - threat)

    def select(self, queue, get_plan, keys, index, idle):
        delayed = []
        for unit in queue:
            plan = get_plan(unit)
            if plan is None:
                idle.append(unit)
                continue
            if (self.policy == 'full' and self.ordinary(unit) and
                    self.staff_carrier(unit) and plan.action == 'attack'):
                tier = 400 if unit.weapons[plan.weapon][0]['range'][1] >= 2 else 600
                delayed.append((keys[unit] - 200 + tier, index[unit], unit, plan))
                continue
            if plan.action in ('heal', 'status', 'restore') or not delayed:
                return unit, plan
            delayed.append((keys[unit], index[unit], unit, plan))
            break
        if delayed:
            _, _, unit, plan = min(delayed)
            return unit, plan
        return None, None

    @staticmethod
    def threat(plan):
        return (plan.damage >= plan.target.health, plan.hit if plan.damage >= plan.target.health else
                min(plan.damage, plan.target.health) * plan.hit / 100)

    def contest(self, unit, plan, queue, allies, occupancy, get_plan):
        if (not self.ordinary(unit) or plan.action != 'attack' or plan.damage or
                unit.pos == plan.position):
            return None, None
        contenders = []
        for other in queue:
            if other is unit or not self.ordinary(other):
                continue
            if other.stun or distance(other.pos, plan.position) > other.move:
                continue
            if not any(uses and other.combatant(key).weapon['type'] and any(
                    weapon['range'][0] <= distance(plan.position, target.pos) <= weapon['range'][1]
                    for target in allies) for key, (weapon, uses) in other.weapons.items()):
                continue
            self.decisions['tile_probes'] += 1
            other_plan = get_plan(other)
            if other_plan and other_plan.action in ('heal', 'status', 'restore', 'item'):
                continue
            cells = self.enemy_cells(other, occupancy)
            if plan.position not in cells:
                continue
            on_tile, elsewhere = None, None
            for attack in self.enemy_attacks(other, allies, cells):
                if not attack.damage or not attack.hit:
                    continue
                if attack.position == plan.position:
                    if on_tile is None or self.threat(attack) > self.threat(on_tile):
                        on_tile = attack
                elif elsewhere is None or self.threat(attack) > self.threat(elsewhere):
                    elsewhere = attack
            if on_tile and (elsewhere is None or (
                    self.threat(on_tile)[0] and self.threat(on_tile) > self.threat(elsewhere)
                    and (not self.threat(elsewhere)[0] or elsewhere.target is on_tile.target))):
                contenders.append((other, on_tile))
        return max(contenders, key=lambda pair: self.threat(pair[1]), default=(None, None))

    def execute_enemy_plan(self, u, plan):
        if plan is None:
            return
        if plan.action == 'restore':
            u.items[plan.weapon] -= 1
            plan.target.sleep = plan.target.silence = 0
            self.decisions['enemy_heal_uses'] += 1
            return
        previous = self.rng
        if plan.action == 'status':
            self.decisions['enemy_status_uses'] += 1
            self.rng = self.random_for('enemy_status', u.name, plan.target.name, plan.weapon)
        if plan.action == 'heal':
            self.decisions['enemy_heal_uses'] += 1
        if plan.action == 'attack' and plan.damage == 0:
            self.decisions['zero_damage_attacks'] += 1
        try:
            super().execute_enemy_plan(u, plan)
        finally:
            self.rng = previous

    def enemy_phase(self):
        allies = self.living(self.allies)
        ready = [unit for unit in self.living(self.enemies) if not unit.sleep]
        keys = {unit: self.phase_order(unit, allies) for unit in ready}
        queue = sorted(ready, key=keys.get)
        index = {unit: i for i, unit in enumerate(queue)}
        for unit in queue:
            if 'SID_TURNREGENE' in unit.fighter.skills:
                unit.health = min(unit.maximum, unit.health + unit.maximum // 10)
        retry = []
        self.execute_queue(queue, keys, index, retry)
        self.execute_queue(retry, keys, index, [])

    def execute_queue(self, queue, keys, index, retry):
        while queue and self.ike.health and not self.objective_complete():
            allies, occupancy = self.living(self.allies), self.occupied()
            if not allies:
                break

            @lru_cache(maxsize=None)
            def get_plan(unit):
                return self.plan(unit, allies, occupancy) if unit.health and not unit.sleep else None

            idle = []
            group = queue if self.policy == 'full' else queue[:1]
            unit, plan = self.select(group, get_plan, keys, index, idle)
            for inactive in idle:
                queue.remove(inactive)
                if inactive.health and not inactive.sleep:
                    retry.append(inactive)
            if unit is None:
                continue
            if self.policy == 'full' and unit is not queue[0]:
                self.decisions['staff_reschedules'] += 1
            other, alternate = self.contest(unit, plan, queue, allies, occupancy, get_plan)
            if other:
                if self.policy == 'native':
                    self.decisions['blocked_attacks'] += 1
                    self.decisions['blocked_lethal_attacks'] += alternate.damage >= alternate.target.health
                else:
                    self.decisions['tile_yields'] += 1
                    self.decisions['yielded_lethal_attacks'] += alternate.damage >= alternate.target.health
                    unit, plan = other, alternate
            self.execute_enemy_plan(unit, plan)
            queue.remove(unit)

    def result(self, source):
        combat = source['combat']
        return {key: source[key] for key in ('cleared', 'stop', 'turns', 'phase', 'casualties')} | {
            'first_loss': self.first_loss, 'combat': combat, 'decisions': dict(self.decisions),
            'boss_turn': self.boss_turn,
            'reached_phase_two': self.phase == 2,
            'heals': sum(combat.get(k, 0) for k in ('physic', 'mend', 'recover', 'fortify', 'restore')),
            'player_items': combat.get('elixir', 0),
            'enemy_remaining': len(self.living(self.enemies)),
        }


@lru_cache(maxsize=2)
def fixture(difficulty):
    label = {'h': 'hard', 'm': 'maniac'}[difficulty]
    raw = json.loads((MAP_ROOT / f'native-{label}.json').read_text())
    return raw, data(difficulty), inspect(rom.WIDE)


def tactical_board(cells):
    min_x, min_y = min(x for x, _ in cells), min(y for _, y in cells)
    max_x, max_y = max(x for x, _ in cells), max(y for _, y in cells)
    snapshot = {'box': [min_x, min_y, max_x, max_y],
                'terrain_parameters': {'0': [0] * 8 + [1] * 16, '1': [0] * 24}}
    grid = [[(x, y) for x in range(min_x, max_x + 1)] for y in range(min_y, max_y + 1)]
    snapshot['tiles'] = [[int(pos not in cells) for pos in row] for row in grid]
    snapshot['edges'] = [[sum(flag for dx, dy, flag in DIRS
                              if pos in cells and offset(pos, dx, dy) in cells)
                          for pos in row] for row in grid]
    return Board(snapshot)


class Tactical(Study):
    def __init__(self, case, seed, policy, arsenal):
        self.boss_fear_bonus = None
        self.turn = 0
        self.phase = 1
        self.ena_form = 0
        self.rng = Random(seed)
        self.kills = Counter()
        self.combat_count = Counter()
        self.log = []
        self.casualties = []
        self.anchor = (16, 14)
        self.route = 'counter'
        self.mistake = ''
        self.royal_day = 0
        self.reserves = []
        self.rescues = []
        self.bad_move = False
        self.boss_pressure = Counter()
        self.vanilla_allies = False
        self.arsenal = arsenal

        base = {(16, 14), (17, 14), (18, 14), (19, 14), (18, 13), (18, 15), (15, 14)}
        reyson = self.unit('Reyson', 0, (16, 14), (23, 1, 15, 16, 20, 0, 3, 25),
                           weakness=frozenset({'fly'}), avoid=15)
        reyson.health = 15
        bishop = self.unit('Bishop', 1, (18, 15), (32, 4, 19, 11, 14, 0, 7, 25),
                           'IID_SHINE', speed=1, items={'IID_RELIVE': 3, 'IID_REBLOW': 3})
        archer = self.unit('Steel Bow', 1, (19, 14), (35, 16, 4, 21, 18, 0, 15, 10),
                            'IID_STEELBOW', speed=1, hit_bonus=12)
        longbow = self.unit('Longbow', 1, (18, 13), (34, 16, 4, 22, 16, 0, 16, 11),
                             'IID_LONGBOW')
        self.allies = [reyson]
        self.enemies = [bishop, longbow, archer]
        urgency = {bishop: 71, longbow: 36, archer: 36}
        if case == 'alternative_tile':
            base |= {(17, 13), (19, 13)}
            archer.move = 3
            self.enemies = [bishop, archer]
        if case == 'alt_target':
            base.add((16, 15))
            self.allies.append(self.unit('Guard', 0, (16, 15), (39, 18, 0, 13, 16, 0, 18, 22),
                                         'IID_HANDSPEAR'))
        if case in ('staff_positive', 'rout_staff'):
            reyson.fighter = replace(reyson.fighter, stats=(*reyson.fighter.stats[:7], 22))
            urgency = {bishop: 35, longbow: 36, archer: 37}
        if case == 'all_zero':
            self.enemies = [bishop]
        if case == 'staff_prefix':
            # The first two staff carriers would attack. The third has a wounded ally in range.
            base |= {(20, 14), (20, 13), (20, 12), (19, 12), (18, 12), (16, 15), (15, 15)}
            player = self.unit('Guard', 0, (16, 15), (30, 19, 0, 22, 17, 5, 11, 4), 'IID_HANDSPEAR')
            first = self.unit('Early staff', 1, (18, 15), (39, 0, 17, 10, 9, 0, 7, 10),
                              'IID_SHINE', items={'IID_RELIVE': 3})
            second = self.unit('Second staff', 1, (18, 14), (39, 0, 15, 10, 8, 0, 7, 10),
                               'IID_SHINE', items={'IID_RELIVE': 3})
            healer = self.unit('Physic', 1, (20, 14), (34, 0, 18, 10, 10, 0, 9, 10),
                               items={'IID_REBLOW': 3})
            longbow.pos = (19, 12)
            longbow.health = 16
            self.allies = [reyson, player]
            self.enemies = [first, second, healer, archer, longbow]
            urgency = {first: 10, second: 9, healer: 8, archer: 75, longbow: 7}
        if case.startswith('rout'):
            base |= {(x, y) for x in range(14, 22) for y in range(12, 17)}
            # Closed southern opening retains the contested two-range tile on turn one.
            base -= {(16, 12), (16, 13), (16, 15), (16, 16), (17, 13), (17, 15), (17, 16), (15, 13), (15, 15)}
            mid = case != 'rout_low'
            reyson.move = 4
            iv = (44, 20, 0, 20, 22, 8, 18, 15) if mid else (40, 19, 0, 18, 20, 7, 16, 13)
            jv = (40, 20, 0, 18, 20, 9, 17, 12) if mid else (36, 17, 0, 16, 18, 7, 15, 10)
            self.allies += [self.unit('Ike', 0, (14, 14), iv, 'IID_SILVERSWORD', speed=5),
                            self.unit('Jill', 0, (15, 14), jv, 'IID_HANDAXE', speed=5,
                                      weakness=frozenset({'fly'})),
                            self.unit('Mist', 0, (14, 15), (29, 9, 16, 16, 18, 10, 7, 14),
                                      speed=5, items={'mend': 12, 'physic': 5})]
            archer.move = 1
            self.enemies += [self.unit('Javelin', 1, (21, 14), (36, 18, 0, 16, 17, 0, 14, 6),
                                       'IID_HANDSPEAR', speed=2),
                             self.unit('Guard', 1, (21, 15), (43, 20, 0, 15, 10, 0, 20, 5),
                                       'IID_STEELLANCE', speed=2)]
        self.board = tactical_board(base)
        self.ike = next((u for u in self.allies if u.name == 'Ike'),
                        self.unit('Observer', 0, (0, 0), (1,) * 8))
        self.start_study(seed, policy)
        self.order_at_origin = urgency

    def phase_order(self, unit, allies):
        if self.turn == 1 and unit in self.order_at_origin:
            tier = 200 if self.staff_carrier(unit) else self.armed_priority(unit)
            return (128 + unit.deployment_priority) * 65536 + tier - self.order_at_origin[unit] - unit.move
        return super().phase_order(unit, allies)

    def hold_line(self, unit, cells, risk):
        targets = self.living(self.enemies)
        return min(cells, key=lambda p: (min(distance(p, u.pos) for u in targets) +
                                         risk(p) * 0.8, p))

    def unit(self, name, side, pos, stats, key='', *, speed=0, items=None,
             weakness=frozenset(), avoid=0, hit_bonus=0):
        kit = {key: (dict(self.arsenal[key], hit=self.arsenal[key]['hit'] + hit_bonus), 25)} if key else {}
        fighter = Fighter(stats, NO_WEAPON, frozenset(), effectiveness=weakness, avoid_bonus=avoid)
        return Unit(name, side, pos, fighter, speed, 0, 10, kit, key, '', items or {})

    def play(self, rout):
        stop = 'turn_limit' if rout else None
        for self.turn in range(1, 19 if rout else 2):
            for unit in self.living(self.allies) + self.living(self.enemies):
                unit.stun = max(0, unit.stun - 1)
                unit.sleep = max(0, unit.sleep - 1)
                unit.silence = max(0, unit.silence - 1)
                unit.spent = False
            if self.turn > 1:
                for unit in self.living(self.allies):
                    if not self.living(self.enemies) or not self.ike.health:
                        break
                    if unit.sleep:
                        continue
                    if unit.name == 'Reyson':
                        cells = self.reach(unit, self.occupied())
                        unit.pos = min(cells, key=lambda p: (
                            self.danger(p, unit, self.living(self.enemies)) + distance(p, (14, 16)), p))
                    elif unit.name != 'Mist' or not self.heal_or_refresh(unit):
                        self.move_or_attack(unit, self.living(self.enemies))
            if not self.living(self.enemies) or not self.ike.health:
                stop = None if self.ike.health else 'ike_fell'
                break
            self.enemy_phase()
            if rout and (not self.ike.health or not self.living(self.enemies)):
                stop = None if self.ike.health else 'ike_fell'
                break
        return self.result({'cleared': stop is None if rout else None, 'stop': stop, 'turns': self.turn,
                            'phase': self.phase, 'combat': self.combat_count, 'casualties': self.casualties})
