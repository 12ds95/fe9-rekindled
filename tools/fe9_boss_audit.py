"""Read the local GFEJ01 chapter, class and skill metadata for boss tuning."""

import struct

from boss_tuning import BOSSES, FINAL_FORM_ID, IMPACT_RATE_DIVISOR
from class_capacity import FULL_BONUS_JOBS
from laguz_assets import unpack
from laguz_item_reference_audit import files
from phase1 import load_config
from rom_patch import Gcz

DIFFICULTIES = ("n", "h", "m")
STAT_NAMES = ("hp", "str", "mag", "skl", "spd", "lck", "def", "res")
PLAYER_JOBS = {
    "Ike": ("PID_IKE", "JID_HERO"),
    "Gatrie": ("PID_GATRIE", "JID_GENERAL"),
    "Oscar": ("PID_OSCAR", "JID_PALADIN_L"),
    "Boyd": ("PID_BOLE", "JID_WARRIOR"),
    "Mia": ("PID_WAYU", "JID_SWORDMASTER/F"),
    "Soren": ("PID_SENERIO", "JID_SAGE_R_W"),
    "Ena": ("PID_ENA", "JID_REDDRAGON/F"),
    "Giffca": ("PID_GIFFCA", "JID_LION"),
    "Stefan": ("PID_SOANVALCKE", "JID_SWORDMASTER"),
    "Shinon": ("PID_CHINON", "JID_SNIPER"),
    "Haar": ("PID_HAAR", "JID_DRAGONMASTER"),
    "Geoffrey": ("PID_GEOFFRAY", "JID_PALADIN_L"),
}


def metadata(raw):
    size, extent, relocations, count = struct.unpack_from(">4I", raw)
    assert size == len(raw)
    table = 32 + extent + 4 * relocations
    names = table + 8 * count

    def text(position):
        return raw[position : raw.index(0, position)].decode("ascii")

    def reference(position):
        offset = struct.unpack_from(">I", raw, position)[0]
        return text(32 + offset) if offset else None

    return (
        {text(names + name): 32 + offset for offset, name in struct.iter_unpack(">II", raw[table:names])},
        reference,
        table - 4 * relocations,
    )


def player_progression(raw, reference, people, jobs):
    persons = {reference(p): p for p in range(people + 4, people + 4 + 340 * 84, 84)}
    classes = {reference(p): p for p in range(jobs + 4, jobs + 4 + 115 * 100, 100)}
    config = load_config()
    growth_settings = config["character_growths"]
    growth_overrides = growth_settings if growth_settings["enabled"] else {}
    labels = ("hp", "strength", "magic", "skill", "speed", "luck", "defense", "resistance")
    result = {}
    for name, (pid, promotion) in PLAYER_JOBS.items():
        person = persons[pid]
        start = classes[reference(person + 16)]
        end = classes[promotion]
        stats = struct.unpack_from(">8b", raw, person + 57)
        base = list(raw[start + 68 : start + 76])
        upgraded = list(raw[end + 68 : end + 76])
        growth = dict(zip(labels, raw[person + 65 : person + 73], strict=True))
        original_growth = list(growth.values())
        growth.update(growth_overrides.get(name, {}))
        job_id = (end - jobs - 4) // 100 + 1
        original_cp = raw[end + 64]
        intrinsic = {reference(end + off) for off in (24, 28, 32, 36, 40)} - {None}
        personal = {reference(person + off) for off in (28, 32, 36)} - {None}
        result[name] = {
            "pid": pid,
            "starting_level": raw[person + 54],
            "base": [a + b for a, b in zip(base, stats, strict=True)],
            "caps": list(raw[start + 76 : start + 84]),
            "growth": list(growth.values()),
            "original_growth": original_growth,
            "original_cp": original_cp,
            "expanded_cp": original_cp + (10 if job_id in FULL_BONUS_JOBS else 0),
            "intrinsic_skills": sorted(intrinsic),
            "personal_skills": sorted(personal),
            "promotion_delta": [a - b for a, b in zip(upgraded, base, strict=True)],
            "promoted_caps": list(raw[end + 76 : end + 84]),
            "promoted_weight": struct.unpack_from("b", raw, person + 56)[0] + raw[end + 61],
            "transformed_base": [a + b for a, b in zip(upgraded, stats, strict=True)],
        }
    return result


def inspect(path):
    disc = Gcz(path)
    try:
        assert disc.read(0, 6) == b"GFEJ01"
        entries = {name: (offset, size) for name, offset, size in files(disc)}
        data = disc.read(*entries["FE8Data.bin"])
        sections, reference, _ = metadata(data)
        people, jobs = sections["PersonData"], sections["JobData"]
        assert struct.unpack_from(">I", data, people)[0] == 340
        assert struct.unpack_from(">I", data, jobs)[0] == 115
        skills = {
            name: (data[pos + 24], data[pos + 26])
            for name, pos in sections.items()
            if name.startswith("SID_")
        }
        by_id = {sid: (name, cost) for name, (sid, cost) in skills.items()}
        chapters = {}
        for chapter in sorted({boss.chapter for boss in BOSSES}):
            chapters[chapter] = unpack(disc.read(*entries[f"zmap/bmap{chapter:02}/dispos.cmp"]))

        rows = []
        for boss in BOSSES:
            person = people + 4 + (boss.person_id - 1) * 84
            job = jobs + 4 + (boss.job_id - 1) * 100
            assert (reference(person), reference(job)) == (boss.pid, boss.jid)
            personal = {reference(person + off) for off in (28, 32, 36)} - {None}
            intrinsic = {reference(job + off) for off in (24, 28, 32, 36, 40)} - {None}
            original_cp = data[job + 64]
            tactical_cp = original_cp + (10 if boss.job_id in FULL_BONUS_JOBS else 0)
            added = by_id[boss.skill][0] if boss.skill else None
            if added:
                assert boss.cost == by_id[boss.skill][1] and added not in personal | intrinsic
            difficulties = {}
            for difficulty in DIFFICULTIES:
                raw = chapters[boss.chapter][f"dispos_{difficulty}.bin"]
                groups, ref, end = metadata(raw)
                starts = sorted(set(groups.values()) | {end})
                matches = []
                for group, pos in groups.items():
                    count = raw[pos]
                    after = starts[starts.index(pos) + 1]
                    if after - pos != 4 + count * 108:
                        continue
                    for i in range(count):
                        row = pos + 4 + i * 108
                        if raw[row + 97] != 1 or (ref(row), ref(row + 4) or reference(person + 16)) != (
                            boss.pid,
                            boss.jid,
                        ):
                            continue
                        deployed = {ref(row + off) for off in range(44, 64, 4)} - {None}
                        before = sum(skills[name][1] for name in (deployed | personal) - intrinsic)
                        assert before + boss.cost <= tactical_cp
                        matches.append(
                            {
                                "group": group,
                                "level": raw[row + 96],
                                "spawn": list(raw[row + 92 : row + 94]),
                                "native_skills": sorted(personal | intrinsic | deployed),
                                "used_cp": before,
                                "tuned_cp": before + boss.cost,
                                "inventory": [
                                    item for slot in range(12, 44, 4) if (item := ref(row + slot))
                                ],
                                "flags": raw[row + 98],
                                "deployment_stats": list(struct.unpack_from(">8b", raw, row + 67)),
                            }
                        )
                if boss.pid == "PID_ASHNARD2" and difficulty == "n":
                    assert not matches
                    continue
                assert len(matches) == 1, (boss, difficulty, matches)
                difficulties[difficulty] = matches[0]
            rows.append(
                {
                    "internal_chapter": boss.chapter,
                    "pid": boss.pid,
                    "person_id": boss.person_id,
                    "jid": boss.jid,
                    "job_id": boss.job_id,
                    "original_cap": original_cp,
                    "tactical_cap": tactical_cp,
                    "added_skill": added,
                    "added_skill_id": boss.skill,
                    "added_skill_cost": boss.cost,
                    "stat_delta": dict(zip(STAT_NAMES, boss.stats)),
                    "impact_rate_divisor": IMPACT_RATE_DIVISOR if boss.person_id == FINAL_FORM_ID else 1,
                    "person_base": list(struct.unpack_from(">8b", data, person + 57)),
                    "class_base": list(data[job + 68 : job + 76]),
                    "class_caps": list(data[job + 76 : job + 84]),
                    "intrinsic_skills": sorted(intrinsic),
                    "deployments": difficulties,
                }
            )
        audited = {
            name
            for row in rows
            for deployment in row["deployments"].values()
            for name in deployment["native_skills"]
        }
        audited.update(row["added_skill"] for row in rows if row["added_skill"])
        players = player_progression(data, reference, people, jobs)
        for player in players.values():
            audited.update(player["intrinsic_skills"] + player["personal_skills"])
        audited.update(
            (
                "SID_ANGER",
                "SID_CONTINUATION",
                "SID_DEFENCE",
                "SID_MOONTRICK",
                "SID_STARTRICK",
                "SID_SUNMOON",
                "SID_SUNTRICK",
            )
        )
        scenario_weapons = {
            "IID_RAGNELL",
            "IID_SILVERSWORD",
            "IID_SILVERLANCE",
            "IID_SILVERAXE",
            "IID_STEELSWORD",
            "IID_STEELLANCE",
            "IID_STEELAXE",
            "IID_ELWIND",
            "IID_ELTHUNDER",
            "IID_REDBREATH",
            "IID_LIONNAIL",
            "IID_HAMMER",
            "IID_HORSEKILLER",
            "IID_LONGBOW",
            "IID_BEASTAXE",
            "IID_THUNDER",
        }
        scenario_weapons.update(
            item
            for row in rows
            for deployment in row["deployments"].values()
            for item in deployment["inventory"]
        )
        items = sections["ItemData"]
        item_count = struct.unpack_from(">I", data, items)[0]
        weapons = {}
        for i in range(item_count):
            item = items + 4 + i * 96
            name = reference(item)
            if name not in scenario_weapons:
                continue
            weapons[name] = {
                "type": reference(item + 12),
                "damage_type": reference(item + 16),
                "traits": [trait for off in range(24, 56, 4) if (trait := reference(item + off))],
                "might": data[item + 67],
                "hit": data[item + 68],
                "weight": data[item + 69],
                "crit": data[item + 70],
                "range": list(data[item + 71 : item + 73]),
                "bonus": list(struct.unpack_from(">8b", data, item + 75)),
            }
        return {
            "game": "GFEJ01",
            "stat_order": STAT_NAMES,
            "skills": {name: dict(zip(("id", "cost"), skills[name])) for name in sorted(audited)},
            "weapons": weapons,
            "bosses": rows,
            "player_progression": players,
        }
    finally:
        disc.f.close()
