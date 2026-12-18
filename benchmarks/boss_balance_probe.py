"""Offline combat and team projections."""
from dataclasses import dataclass

MAGIC = {'flame', 'thunder', 'wind', 'rod', 'dark'}
ADVANTAGE = {('sword', 'axe'), ('axe', 'lance'), ('lance', 'sword'),
             ('flame', 'wind'), ('wind', 'thunder'), ('thunder', 'flame')}
TIERS = ('low', 'mid', 'high')
PROMOTION_LEVEL = (17, 19, 20)
TRAINING_BY_CHAPTER = {21: (5, 9, 14), 22: (6, 10, 15), 24: (7, 12, 17),
                       27: (9, 15, 19), 29: (10, 16, 20), 31: (12, 18, 20)}
ROLES = {
    'Gatrie': ('IID_STEELLANCE', 'IID_SILVERLANCE', 1),
    'Oscar': ('IID_STEELLANCE', 'IID_SILVERLANCE', 1),
    'Boyd': ('IID_STEELAXE', 'IID_SILVERAXE', 1),
    'Mia': ('IID_STEELSWORD', 'IID_SILVERSWORD', 1),
    'Soren': ('IID_ELWIND', 'IID_ELTHUNDER', 2),
}


@dataclass(frozen=True)
class Fighter:
    stats: tuple[int, ...]
    weapon: dict
    skills: frozenset[str] = frozenset()
    aid: int = 0
    elixir: bool = False
    effectiveness: frozenset[str] = frozenset()
    impact_rate_divisor: int = 1
    avoid_bonus: int = 0
    laguzguard: bool = False
    fear_penalty: int | None = None

    def power(self, hp):
        maximum, strength, magic, skill, speed, luck, defense, resistance = self.stats
        if 'SID_BLAVE' in self.skills and hp * 2 <= maximum:
            strength += strength // 2
            skill += skill // 2
            speed += speed // 2
        speed = max(0, speed - max(0, self.weapon['weight'] - strength))
        return strength, magic, skill, speed, luck, defense, resistance

    def in_range(self, distance):
        return self.weapon['range'][0] <= distance <= self.weapon['range'][1]


def cap(value):
    return max(0, min(100, value))


def hit_chance(attacker, defender, hp, other_hp, distance):
    strength, magic, skill, speed, luck, _, _ = attacker.power(hp)
    _, _, _, evade, other_luck, defense, resistance = defender.power(other_hp)
    w = attacker.weapon
    element = w['damage_type']
    if 'magsw' in w['traits'] and distance == 1:
        element = w['type']
    enemy = defender.weapon['damage_type']
    if 'magsw' in defender.weapon['traits'] and distance == 1:
        enemy = defender.weapon['type']
    triangle = int((element, enemy) in ADVANTAGE) - int((enemy, element) in ADVANTAGE)
    magic_attack = element in MAGIC
    effective = any(trait in defender.effectiveness for trait in w['traits'])
    might = w['might'] * (2 if effective else 1)
    attack = (magic if magic_attack else strength) + might + triangle
    normal_damage = max(0, attack - (resistance if magic_attack else defense))
    if defender.laguzguard and element == 'fang':
        normal_damage //= 2
    daunt = attacker.fear_penalty
    if daunt is None:
        daunt = 5 if 'SID_HORROR' in defender.skills else 0
    accuracy = w['hit'] + 2 * skill + luck - (2 * evade + other_luck + defender.avoid_bonus) + triangle * 10 - daunt
    crit = 0 if 'sealcrit' in defender.weapon['traits'] else max(0, skill // 2 + w['crit'] - other_luck - daunt)
    # Native GFEJ01 initializes weapon crit protection before the separate
    # low-HP Wrath addition at 801a4580. Keep this ordering in the stress case.
    if 'SID_ANGER' in attacker.skills and hp * 2 <= attacker.stats[0]:
        crit += 50
    return cap(accuracy), cap(crit), normal_damage, attack, defense, skill


def exchange(fighters, hp, initiator, distance, rng, stun, *, attempts=None):
    a, b = initiator, 1 - initiator
    if not fighters[a].in_range(distance):
        return
    first_speed, second_speed = (fighters[i].power(hp[i])[3] for i in (a, b))
    follow = a if first_speed - second_speed >= 4 else b if second_speed - first_speed >= 4 else None
    guard = False
    opening = (b, a) if 'SID_AMBUSH' in fighters[b].skills and fighters[b].in_range(distance) else (a, b)
    for striker in (*opening, follow):
        if striker is None or not all(hp):
            break
        if not fighters[striker].in_range(distance) or (striker == b and guard):
            continue
        target = 1 - striker
        actor, defender = fighters[striker], fighters[target]
        if attempts is not None:
            attempts[striker] += 1
        hit, crit, amount, attack, defense, skill = hit_chance(actor, defender, hp[striker], hp[target], distance)
        rn = [rng.randrange(100) for _ in range(6)]
        if (rn[0] + rn[1]) // 2 >= hit:
            continue
        critical = rn[2] < crit
        healing = 0
        if rn[3] < skill // 2:
            if 'SID_SUNMOON' in actor.skills and distance == 1:
                healing = amount
                amount += max(0, attack - defense // 2)
                critical = False
            elif 'SID_STARTRICK' in actor.skills:
                amount = (amount // 2) * 5
                critical = False
            elif 'SID_MOONTRICK' in actor.skills and distance == 1:
                amount = max(0, attack - defense // 2)
            elif 'SID_SUNTRICK' in actor.skills:
                healing = amount * (3 if critical else 1)
        if 'SID_CONTINUATION' in actor.skills and rn[5] < skill:
            amount += max(0, hit_chance(actor, defender, hp[striker], hp[target], distance)[2])
        if critical:
            amount *= 3
        if 'resire' in actor.weapon['traits']:
            healing = amount
        if amount >= hp[target] and 'SID_PRAY' in defender.skills and rn[4] < defender.stats[5]:
            amount = hp[target] - 1
        hp[striker] = min(actor.stats[0], hp[striker] + min(healing, hp[target]))
        hp[target] = max(0, hp[target] - amount)
        if ('SID_IMPACT' in actor.skills and hp[target] and rn[3] < skill // 2 // actor.impact_rate_divisor
                and not defender.skills.intersection(('SID_BOSS', 'SID_FINAL', 'SID_WEAK_A', 'SID_HANDI'))):
            # A landed Impact prevents leaving the tile, while attacks remain legal.
            stun[target] = 2
        if striker == a and 'SID_DEFENCE' in actor.skills and rn[5] < skill // 2:
            guard = True


def random_stat(base,rate,levels,cap,distribution=None):
    guaranteed, remainder = divmod(rate, 100)
    d=distribution or {base:1.0};p=remainder/100
    for _ in range(levels):
        new={}
        for value,chance in d.items():
            for gain,prob in ((guaranteed,1-p),(guaranteed+1,p)):
                k=min(cap,value+gain);new[k]=new.get(k,0)+chance*prob
        d=new
    return d


def equip(stats, weapon):
    return tuple(a + b for a, b in zip(stats, weapon['bonus'], strict=True))


def opponent(row, deployment, weapons, tuned, weapon_id, elixir):
    delta = list(row['stat_delta'].values()) if tuned else (0,) * 8
    stats = tuple(max(0, min(capacity, base + person + modifier + increase))
                  for capacity, base, person, modifier, increase in zip(row['class_caps'], row['class_base'],
                      row['person_base'], deployment['deployment_stats'], delta, strict=True))
    skills = set(deployment['native_skills'])
    if tuned and row['added_skill']:
        skills.add(row['added_skill'])
    weapon = weapons[weapon_id]
    return Fighter(equip(stats, weapon), weapon, frozenset(skills),
                   elixir=elixir and 'IID_ELIXIR' in deployment['inventory'],
                   effectiveness={'JID_GENERAL': frozenset(('armor',)),
                                  'JID_REDDRAGON/F': frozenset(('dragon',))}.get(row['jid'], frozenset()),
                   impact_rate_divisor=row['impact_rate_divisor'] if tuned else 1)


def middle_growth(base, rate, initial_cap, promoted_cap, gain, before, after):
    original = random_stat(base, rate, before, initial_cap)
    promoted = {}
    for stat, probability in original.items():
        value = min(promoted_cap, max(0, stat + gain))
        promoted[value] = promoted.get(value, 0) + probability
    distribution = random_stat(0, rate, after, promoted_cap, promoted)
    cumulative = 0.0
    for stat, probability in sorted(distribution.items()):
        cumulative += probability
        if cumulative >= .5:
            return stat
    raise ValueError('Invalid growth distribution')


def projected_stats(profile, tier, chapter):
    pre = max(0, PROMOTION_LEVEL[tier] - profile['starting_level'])
    post = TRAINING_BY_CHAPTER[chapter][tier] - 1
    return tuple(middle_growth(base, growth, initial_cap, final_cap, delta, pre, post)
                 for base, growth, initial_cap, final_cap, delta in zip(profile['base'], profile['original_growth'],
                     profile['caps'], profile['promoted_caps'], profile['promotion_delta'], strict=True))


def fitted_skills(unit, skills, assigned, *, expanded):
    intrinsic = set(unit['intrinsic_skills'])
    personal = set(unit['personal_skills']) - intrinsic
    budget = unit['expanded_cp'] if expanded else unit['original_cp']
    cost = sum(skills[name]['cost'] for name in personal)
    for name in assigned:
        if name not in personal | intrinsic and cost + skills[name]['cost'] <= budget:
            personal.add(name)
            cost += skills[name]['cost']
    return frozenset(personal | intrinsic)


def scenarios(row, audit):
    weapons, units = audit['weapons'], audit['player_progression']
    chapter = row['internal_chapter']
    duel = row['pid'] == 'PID_BLACKKNIGHT'
    finale = row['pid'].startswith('PID_ASHNARD')
    mastery = {'Gatrie': 'SID_MOONTRICK', 'Oscar': 'SID_SUNTRICK', 'Mia': 'SID_STARTRICK'}
    reassigned = {'Ike': 'SID_ANGER', 'Gatrie': 'SID_DEFENCE', 'Oscar': 'SID_DEFENCE',
                  'Boyd': 'SID_CONTINUATION', 'Mia': 'SID_STARTRICK', 'Soren': 'SID_DEFENCE'}

    def players(name, stats, weapon, aid, learned=(), traits=()):
        data = weapons[weapon]
        unit = units[name]
        copies = []
        for expanded in (False, True):
            kit = learned + (reassigned[name],) if expanded and name in reassigned else learned
            skills = fitted_skills(unit, audit['skills'], kit, expanded=expanded)
            copies.append(Fighter(equip(stats, data), data, skills, aid=aid, effectiveness=frozenset(traits)))
        return tuple(copies)

    for index, tier in enumerate(TIERS):
        aid = (16, 23, 30)[index]
        if duel or finale:
            ike = projected_stats(units['Ike'], index, chapter)
            yield 'Ike', tier, players('Ike', ike, 'IID_RAGNELL', aid, ('SID_SUNMOON',)), 1
            yield 'Ike_without_mastery', tier, players('Ike', ike, 'IID_RAGNELL', aid), 1
            if finale:
                ena = units['Ena']
                levels = (0, 3, 6)[index]
                stats = tuple(middle_growth(base, rate, maximum, maximum, 0, 0, levels)
                              for base, rate, maximum in zip(ena['transformed_base'], ena['original_growth'], ena['promoted_caps'], strict=True))
                yield 'Ena', tier, players('Ena', stats, 'IID_REDBREATH', aid, traits=('dragon',)), 1
            continue
        for name, (earlier, later, distance) in ROLES.items():
            stats = projected_stats(units[name], index, chapter)
            traits = ('armor',) if name == 'Gatrie' else ()
            learned = (mastery[name],) if name in mastery and index > 0 else ()
            yield name, tier, players(name, stats, earlier if index == 0 else later, aid, learned, traits), distance
        if row['pid'] == 'PID_BURAISU':
            stats = projected_stats(units['Boyd'], index, chapter)
            yield 'Boyd_hammer', tier, players('Boyd', stats, 'IID_HAMMER', aid), 1
    if finale:
        # The royal arrives at fixed strength. Keep it as a separate reference.
        giffca = tuple(min(base, cap) for base, cap in zip(units['Giffca']['transformed_base'],
                     units['Giffca']['promoted_caps'], strict=True))
        yield 'Giffca', 'fixed_join', players('Giffca', giffca, 'IID_LIONNAIL', 27), 1
