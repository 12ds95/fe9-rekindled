"""Prepare the modeled chapter roster."""
from dataclasses import replace
from boss_balance_probe import Fighter, equip, opponent, scenarios

RESERVES = {'Stefan': (16, 'IID_SILVERSWORD', 1), 'Shinon': (19, 'IID_LONGBOW', 3),
            'Haar': (25, 'IID_SILVERAXE', 1), 'Geoffrey': (26, 'IID_SILVERLANCE', 1)}
IKE_ENDGAME_BOOSTERS = (7, 4, 0, 0, 2, 0, 2, 0)


def prepare(audit, difficulty, *, expanded, tuned, training='low'):
    scenes = []
    for row in audit['bosses']:
        pid = row['pid']
        if difficulty not in row['deployments']:
            continue
        deployment = row['deployments'][difficulty]
        team = {}
        for name, tier, (vanilla, player_setup), distance in scenarios(row, audit):
            if tier not in (training, 'fixed_join') or name == 'Ike_without_mastery':
                continue
            if name == 'Giffca' and difficulty != 'n' and pid == 'PID_ASHNARD':
                continue
            player = player_setup if expanded and name == 'Ike' else vanilla
            gear = None
            if pid == 'PID_ENA':
                gear = {'Soren': 'IID_ELTHUNDER', 'Boyd': 'IID_BEASTAXE'}.get(name)
            elif pid in ('PID_PRAGUE', 'PID_BEUFORRES'):
                gear = {'Mia': 'IID_HORSEKILLER', 'Soren': 'IID_THUNDER'}.get(name)
            if gear:
                weapon = audit['weapons'][gear]
                stats = tuple(value - old + new for value, old, new in
                              zip(player.stats, player.weapon['bonus'], weapon['bonus'], strict=True))
                player = replace(player, stats=stats, weapon=weapon)
            if ((name in ('Oscar', 'Boyd') and not gear and pid != 'PID_BURAISU')
                    or gear == 'IID_THUNDER'):
                # Prepare one ordinary forge per role in separate chapters.
                forged = {**player.weapon, 'might': player.weapon['might'] + 3,
                          'hit': player.weapon['hit'] + 15}
                player = replace(player, weapon=forged)
            name = 'Boyd' if name == 'Boyd_hammer' else name
            team[name] = (replace(player, aid=max(player.aid, 28)), distance)
        if pid in ('PID_BEUFORRES', 'PID_BURAISU') or pid.startswith('PID_ASHNARD'):
            ike_row = {**row, 'pid': 'PID_ASHNARD'}
            _, _, ike_options, distance = next(case for case in scenarios(ike_row, audit)
                                               if case[:2] == ('Ike', training))
            ike = ike_options[expanded]
            # The duel unlocks Ragnell. Before it, use a forged Silver Sword
            # prepared in a separate chapter from the other listed weapons.
            weapon = ike.weapon
            if pid == 'PID_BEUFORRES':
                silver = audit['weapons']['IID_SILVERSWORD']
                weapon = {**silver, 'might': silver['might'] + 3, 'hit': silver['hit'] + 15}
            caps = audit['player_progression']['Ike']['promoted_caps']
            stats = tuple(min(cap, a - old + booster) + new for a, old, booster, cap, new in
                          zip(ike.stats, ike.weapon['bonus'], IKE_ENDGAME_BOOSTERS, caps, weapon['bonus'], strict=True))
            team['Ike'] = (replace(ike, stats=stats, weapon=weapon, aid=28), distance)
        if not pid.startswith('PID_ASHNARD') and pid != 'PID_BLACKKNIGHT':
            for name, (join_chapter, item, distance) in RESERVES.items():
                if row['internal_chapter'] < join_chapter:
                    continue
                profile = audit['player_progression'][name]
                weapon = audit['weapons'][item]
                skill_bits = frozenset(profile['intrinsic_skills'] + profile['personal_skills'])
                team[name] = (Fighter(equip(profile['base'], weapon), weapon, skill_bits, aid=28), distance)
        weapons = [opponent(row, deployment, audit['weapons'], tuned, weapon, elixir=True)
                   for weapon in deployment['inventory'] if audit['weapons'][weapon]['type'] in
                   ('sword', 'lance', 'axe', 'fang')]
        weakness = {'PID_ENA': 'alize', 'PID_PRAGUE': 'knight', 'PID_BEUFORRES': 'knight'}.get(pid)
        if weakness:
            weapons = [replace(foe, effectiveness=foe.effectiveness | {weakness}) for foe in weapons]
        scenes.append((pid, team, weapons))
    return scenes
