"""Paired offline FE9 scheduling and staff experiments. No live game input.

Run from the repository root with PYTHONPATH=tools:patches:rom and FE9_ROM
pointing to the verified Chinese V1.2 GCZ. Use --seeds 0 for local tactics.
The map suite also needs private native-hard.json and native-maniac.json
captures under FE9_MAP_ROOT (default runtime/endgame-map).
Run once with --output runtime/ai and again with the same output and --narrow.
Then run python benchmarks/enemy_ai_summary.py runtime/ai.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from itertools import product
import json
from pathlib import Path
from time import process_time_ns

from boss_balance_probe import hit_chance
from enemy_ai_benefit import MAPS, Study, Tactical, fixture, tactical_board
from endgame_map_probe import BOSS, EnemyPlan, data, distance

# Change only scheduling for the first three arms. Staff arms share local scheduling.
ARMS = ('native', 'local', 'two', 'triage', 'attack')
HEALS = ('IID_RESERVE', 'IID_REBLOW', 'IID_LIVE', 'IID_RELIVE', 'IID_RECOVER')
STATUS = ('IID_SLEEP', 'IID_SILENCE')
ROD_ONLY = 'SEQ_ALLUNITROD100'
MAX_PHASE_PROBES = 8
MAX_DECISION_PROBES = 2
WINDOW = 8


def probability(hit):
    """P(floor((r1+r2)/2) < hit), r1,r2 uniform integers in [0,99]."""
    if hit <= 50:
        return hit * (2 * hit + 1) / 10000
    miss = 100 - hit
    return 1 - miss * (2 * miss - 1) / 10000


def action_value(damage, hp):
    return min(damage, hp) + 20 * (damage >= hp > 0)


def pair_value(first, alternatives):
    """Forecast the second actor after a hit or miss, reusing legal root attacks."""
    chance = probability(first.hit)
    hp = first.target.health
    value = chance * action_value(first.damage, hp)
    for landed, weight in ((False, 1 - chance), (True, chance)):
        if not weight:
            continue
        best = 0
        for choice in alternatives:
            if choice.position == first.position:
                continue
            remaining = choice.target.health
            if landed and choice.target is first.target:
                remaining -= first.damage
            if remaining > 0:
                best = max(best, probability(choice.hit) * action_value(choice.damage, remaining))
        value += weight * best
    return value


def healing(u, key, target):
    base = 20 if key == 'IID_RELIVE' else 10
    capacity = target.maximum if key == 'IID_RECOVER' else u.fighter.stats[2] + base
    return min(target.maximum - target.health, capacity)


def status_hit(u, plan):
    return min(100, max(0, 65 + 2*u.fighter.stats[2] - 3*plan.target.fighter.stats[7]
                        - distance(plan.position, plan.target.pos)))


class Benchmark:
    def start_study(self, seed, policy):
        super().start_study(seed, policy)
        self.phase_times = []
        self.probes = 0
        self.yielded = set()
        self.options = {}
        self.staff_choices = {}
        self.staff_events = []

    def enemy_phase(self):
        self.probes = 0
        self.yielded.clear()
        start = process_time_ns()
        super().enemy_phase()
        self.phase_times.append(process_time_ns() - start)
        self.decisions['peak_probes'] = max(self.decisions['peak_probes'], self.probes)
        self.options.clear()
        self.staff_choices.clear()

    def staff_carrier(self, u):
        return not u.silence and any(u.items.get(k) for k in (*HEALS, 'IID_REST', *STATUS))

    def enemy_cells(self, u, occupancy):
        self.decisions['paths'] += 1
        return super().enemy_cells(u, occupancy)

    def attacks(self, u, allies, cells):
        moves = list(self.enemy_attacks(u, allies, cells))
        self.decisions['previews'] += len(moves)
        self.options[u] = moves
        return max(moves, key=lambda p: p.score, default=None)

    def pick_enemy_attack(self, u, allies, cells, *, prefer_damage):
        return self.attacks(u, allies, cells)

    def recipients(self, u, plan):
        if plan.weapon != 'IID_RESERVE':
            return [plan.target]
        return [v for v in self.living(self.enemies) if v is not u and v.health < v.maximum
                and distance(plan.position, v.pos) <= u.fighter.stats[2] // 2]

    def staff_options(self, u, allies, cells):
        friends = [v for v in self.living(self.enemies) if v is not u]
        reach = max(1, u.fighter.stats[2] // 2)
        for key in (*HEALS, 'IID_REST', *STATUS):
            if not u.items.get(key):
                continue
            if key in STATUS:
                targets = [v for v in allies if not v.sleep and (key == 'IID_SLEEP' or
                           (not v.silence and (v.name in ('Soren', 'Mist', 'Elincia') or
                            any(w['damage_type'] in ('flame', 'thunder', 'wind', 'rod', 'light')
                                for w, uses in v.weapons.values() if uses))))]
                targets.sort(key=lambda v: (v.fighter.stats[7], distance(u.pos, v.pos), v.name))
                action = 'status'
            elif key == 'IID_REST':
                targets = [v for v in friends if v.sleep or v.silence]
                action = 'restore'
            else:
                threshold = 18 if key in HEALS[:2] else 12
                targets = [v for v in friends if v.maximum - v.health >= threshold]
                targets.sort(key=lambda v: (v.name in BOSS, v.maximum - v.health), reverse=True)
                action = 'heal'
            radius = reach if key in (*HEALS[:2], *STATUS) else 1
            for target in targets:
                pos = min((p for p in cells if 0 < distance(p, target.pos) <= radius),
                          key=cells.get, default=None)
                if pos is not None:
                    yield EnemyPlan(action, pos, key, target)
                    break

    def choose_staff(self, u, options, attack):
        heal = next((p for p in options if p.action == 'heal'), None)
        restore = next((p for p in options if p.action == 'restore'), None)
        status = next((p for p in options if p.action == 'status'), None)
        default = heal or restore or status or attack
        if self.policy == 'attack' and attack and attack.damage and attack.hit:
            return attack
        if self.policy != 'triage':
            return default
        if restore and restore.target.sleep:
            return restore
        if heal:
            group = self.recipients(u, heal)
            if any(v.name in BOSS or v.health * 3 <= v.maximum for v in group):
                return heal
            if heal.weapon == 'IID_RESERVE' and sum(healing(u, heal.weapon, v) for v in group) >= 35:
                return heal
        if attack and attack.hit >= 70 and not attack.target.fighter.skills & {'SID_PRAY', 'SID_AMBUSH'}:
            first = hit_chance(self.fighter(u, attack.weapon, attack.position), self.fighter(attack.target),
                               u.health, attack.target.health, distance(attack.position, attack.target.pos))[2]
            if first >= attack.target.health:
                return attack
        if status and status_hit(u, status) >= 60:
            return status
        return default

    def plan(self, unit, allies, occupancy):
        self.options[unit] = []
        self.staff_choices.pop(unit, None)
        if not self.staff_carrier(unit) and unit.attack_order != ROD_ONLY:
            return super().plan(unit, allies, occupancy)
        self.decisions['plans'] += 1
        cells = self.enemy_cells(unit, occupancy)
        options = list(self.staff_options(unit, allies, cells)) if not unit.silence else []
        attack = None
        if unit.attack_order != ROD_ONLY:
            attack = self.attacks(unit, allies, cells)
        chosen = self.choose_staff(unit, options, attack)
        self.staff_choices[unit] = (options, attack)
        if chosen or unit.movement == 'SEQ_NOMOVE' or unit.attack_order == ROD_ONLY:
            return chosen
        # These fixtures have no unassigned mobile staff-only approach script.
        return self.enemy_plan(unit, allies, occupancy)

    def contest(self, unit, plan, queue, allies, occupancy, get_plan):
        if (self.policy == 'native' or not self.ordinary(unit) or plan.action != 'attack'
                or plan.position == unit.pos or unit in self.yielded
                or (self.policy == 'narrow' and plan.damage > 1)
                or (self.policy not in ('two', 'narrow') and plan.damage > 0)):
            return None, None
        best_gain = 0
        best = (None, None)
        remaining = min(MAX_DECISION_PROBES, MAX_PHASE_PROBES - self.probes)
        # Only root candidates may contend. A probe is a full additional actor plan.
        for other in queue[1:WINDOW+1]:
            if not remaining:
                break
            if (not self.ordinary(other) or other.stun or other.sleep or not other.health
                    or other.deployment_priority != unit.deployment_priority
                    or distance(other.pos, plan.position) > other.move):
                continue
            if not any(uses and any(w['range'][0] <= distance(plan.position, t.pos) <= w['range'][1]
                                    for t in allies) for w, uses in other.weapons.values()):
                continue
            remaining -= 1
            self.probes += 1
            self.decisions['probes'] += 1
            challenger = get_plan(other)
            if not challenger or challenger.action != 'attack':
                continue
            choices = [p for p in self.options[other] if p.damage and p.hit]
            shared = [p for p in choices if p.position == plan.position and p.target is plan.target]
            if not shared:
                continue
            if self.policy == 'two':
                forward = pair_value(plan, choices)
                self.decisions['pairs'] += 1
                for candidate in shared:
                    gain = pair_value(candidate, self.options[unit]) - forward
                    if gain > best_gain + 1e-8:
                        best_gain, best = gain, (other, candidate)
            elif all(p.position == plan.position for p in choices):
                candidate = max(shared, key=self.threat)
                if plan.damage and candidate.damage < candidate.target.health:
                    continue
                gain = probability(candidate.hit) * action_value(candidate.damage, candidate.target.health)
                if gain > best_gain:
                    best_gain, best = gain, (other, candidate)
        if best[0]:
            self.yielded.add(unit)
            self.decisions['positive_swaps'] += plan.damage > 0
        return best

    def execute_enemy_plan(self, u, plan):
        options, attack = self.staff_choices.get(u, ([], None))
        if any(p.action == 'heal' for p in options):
            if attack and attack.damage and attack.hit:
                self.decisions['heal_vs_attack'] += 1
            if any(p.action == 'status' for p in options):
                self.decisions['heal_vs_status'] += 1
            if plan.action != 'heal':
                self.decisions['skipped_heals'] += 1
        if self.staff_carrier(u) and plan.action == 'attack':
            self.decisions['staff_attacks'] += 1
        if plan.action in ('heal', 'restore', 'status'):
            u.pos = plan.position
            self.decisions[plan.weapon] += 1
            self.staff_events.append((self.turn, u.name, plan.weapon, plan.target.name))
        if plan.action == 'heal':
            u.items[plan.weapon] -= 1
            self.combat_count['enemy_staff'] += 1
            self.decisions['enemy_heal_uses'] += 1
            for v in self.recipients(u, plan):
                amount = healing(u, plan.weapon, v)
                self.decisions['healed_hp'] += amount
                self.decisions['patients'] += 1
                v.health += amount
            return
        super().execute_enemy_plan(u, plan)
        if plan.action == 'status':
            self.decisions['status_landed'] += bool(plan.target.sleep or plan.target.silence)

    def result(self, source):
        return super().result(source) | {'phase_ns': self.phase_times, 'casts': self.staff_events}


class MapStudy(Benchmark, Study):
    pass


class LocalStudy(Benchmark, Tactical):
    pass


TILES = ('chapter20', 'staff_positive', 'alternative_tile', 'all_zero')
STAFF = ('mend', 'physic', 'critical', 'fortify', 'sleep', 'silence', 'restore', 'chip', 'low_hit')


class StaffStudy(LocalStudy):
    """Controlled staff dilemmas. Two enemy phases surround a fixed player response."""
    def __init__(self, case, seed, arm, arsenal):
        super().__init__('all_zero', seed, arm, arsenal)
        self.board = tactical_board({(x, y) for x in range(7) for y in range(6)})
        self.order_at_origin = {}
        self.anchor = (2, 2)
        tome = '' if case in ('sleep', 'silence', 'restore') else 'IID_SHINE'
        items = {'IID_REBLOW': 3}
        if case == 'mend':
            items = {'IID_RELIVE': 3}
        if case == 'fortify':
            items = {'IID_RESERVE': 3}
        if case in ('sleep', 'silence', 'restore'):
            items['IID_REST' if case == 'restore' else 'IID_' + case.upper()] = 3
        skill = 10 if case == 'low_hit' else 23
        priest = self.unit('Bishop', 1, (4, 2), (38, 4, 20, skill, 16, 5, 10, 19), tome,
                           items=items)
        front = self.unit('Soldier', 1, (4, 3), (42, 19, 0, 22, 18, 8, 15, 10), 'IID_STEELLANCE')
        if case in ('physic', 'critical', 'low_hit'):
            front.pos = (3, 4)
        front.health = 10 if case == 'critical' else 23
        self.enemies = [priest, front]
        if case in ('fortify', 'restore'):
            archer = self.unit('Archer', 1, (4, 1), (42, 21, 0, 20, 18, 8, 14, 9),
                               'IID_STEELBOW', speed=1)
            if case == 'restore':
                archer.sleep = 3
            else:
                archer.health = 24
            self.enemies.append(archer)
        mage = self.unit('Soren', 0, (2, 2), (34, 7, 28, 22, 17, 6, 8, 8),
                         'IID_ELWIND', speed=2)
        mage.health = 34 if case in ('chip', 'sleep', 'silence', 'restore') else 15
        self.ike = self.unit('Ike', 0, (3, 3), (42, 23, 0, 21, 19, 8, 17, 15), 'IID_IRONSWORD',
                             speed=2)
        mist = self.unit('Mist', 0, (1, 3), (30, 7, 14, 17, 16, 8, 10, 19),
                         speed=3, items={'mend': 3})
        self.allies = [mage, self.ike, mist]

    def counterattack(self, actor, order):
        cells = self.reach(actor, self.occupied())
        for target in self.living(order):
            options = [p for p in cells if self.damage(actor, target, actor.equipped, p)[0]]
            if options:
                pos = min(options, key=lambda p: (
                    self.can_counter(target, None, distance(p, target.pos)), cells[p], p))
                self.fight(actor, target, actor.equipped, pos)
                return

    def play_interval(self, focus):
        self.turn = 1
        self.enemy_phase()
        first = list(self.casualties)
        self.turn = 2
        for u in self.living(self.allies + self.enemies):
            u.sleep = max(0, u.sleep - 1)
            u.silence = max(0, u.silence - 1)
            u.stun = max(0, u.stun - 1)
        for u in self.living(self.allies):
            if not self.ike.health or not self.living(self.enemies):
                break
            if u.sleep:
                continue
            if u.name == 'Mist':
                self.heal_or_refresh(u)
            else:
                order = self.enemies if focus == 'bishop' else self.enemies[1:] + self.enemies[:1]
                self.counterattack(u, order)
        if self.ike.health and self.living(self.enemies):
            self.enemy_phase()
        result = self.result(dict(cleared=None, stop=None, turns=2, phase=1,
                                  combat=self.combat_count, casualties=self.casualties))
        return result | {'first_casualties': first,
                         'player_hp': sum(u.health for u in self.allies),
                         'enemy_hp': sum(u.health for u in self.enemies)}


@lru_cache(maxsize=1)
def arsenal():
    return data('m')[1]


def local_task(task):
    label, seed, narrow = task
    case, _, focus = label.partition('-')
    arms = ARMS[:3] if case in TILES else ('local', 'triage', 'attack')
    if narrow:
        arms = ('narrow',)
    start = seed % len(arms)
    rows = {}
    for arm in arms[start:] + arms[:start]:
        if case in TILES:
            rows[arm] = LocalStudy(case, seed, arm, arsenal()).play(False)
        else:
            rows[arm] = StaffStudy(case, seed, arm, arsenal()).play_interval(focus)
    return rows


def map_task(task):
    difficulty, training, route, seed, turns, narrow = task
    source = fixture(difficulty)
    rows = {}
    arms = ('narrow',) if narrow else ARMS
    start = seed % len(arms)
    for arm in arms[start:] + arms[:start]:
        game = MapStudy(source, training, seed, arm, difficulty, route)
        rows[arm] = game.result(game.run(turns))
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--seeds', type=int, default=20)
    parser.add_argument('--local', type=int, default=256)
    parser.add_argument('--first', type=int, default=35023)
    parser.add_argument('--turns', type=int, default=48)
    parser.add_argument('--jobs', type=int, default=6)
    parser.add_argument('--narrow', action='store_true', help='Run the 0/1 damage follow-up separately')
    args = parser.parse_args()
    if args.narrow:
        args.output = args.output / 'narrow'
    args.output.mkdir(exist_ok=True, parents=True)
    tasks = [(*layout, seed, args.turns, args.narrow) for seed, layout in product(
        range(args.first, args.first + args.seeds), MAPS)]
    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        cases = list(TILES)
        if not args.narrow:
            cases.extend(f'{case}-{focus}' for case in STAFF for focus in ('front', 'bishop'))
        for case in cases:
            if args.local:
                seeds = range(35000, 35000 + args.local)
                results = pool.map(local_task, product([case], seeds, [args.narrow]), chunksize=16)
                rows = dict(zip(seeds, results, strict=True))
                (args.output / f'{case}.json').write_text(json.dumps(rows))
                print(case, flush=True)
        for task, results in zip(tasks, pool.map(map_task, tasks)):
            name = '-'.join(map(str, task[:-1]))
            (args.output / f'{name}.json').write_text(json.dumps(results))
            print(name, flush=True)


if __name__ == '__main__':
    main()
