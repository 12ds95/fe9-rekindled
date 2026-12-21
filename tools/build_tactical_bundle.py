"""Build the incremental tactical playtest profile; no installation or save writes."""

import hashlib
import json
from pathlib import Path
from build_playtest_bundle import groups

ROOT = Path(__file__).resolve().parents[1]


def build():
    # Regenerate the entire dependency chain rather than reusing stale INIs.
    import sys

    sys.path.insert(0, str(ROOT / "patches"))
    import build as standard
    from build_playtest_bundle import build as laguz
    from tactical_pass_image import emit as pass_image
    from tactical_pull_image import emit as pull_image
    from tactical_disarm_image import TACTICAL_BASE, candidate, emit as disarm_image
    from laguz_arena_reservation_lab import candidate as reserve, rom
    from charm_loader_seed import TAG_XOR
    from hunting_pursuit import FLAG as PURSUIT_FLAG
    from demi_base_gauge import FLAG as DEMI_BASE_FLAG
    from dragon_breath_range import FLAG as BREATH_FLAG, RED_BREATH, WHITE_BREATH
    from hunting_ring_items import FLYING, GROUND, ICONS, PERSONAL
    from laguz_charm_distribution import (
        BEORCGUARD,
        GROUND_CARRIER,
        GROUND_MAP,
        RANULF,
        RANULF_GUARD_FLAG,
        RANULF_MAP,
    )
    from beorcguard_movement import BEORCGUARD_ID, BONUS, FLAG as GUARD_MOVE_FLAG
    from laguz_strike import FLAG as STRIKE_FLAG
    from parity_command import FLAG as PARITY_FLAG
    from terrain_mastery_guard import FLAG as TERRAIN_MASTERY_FLAG
    from enemy_ai_zero_damage import FLAG as ZERO_DAMAGE_FLAG
    from enemy_ai_recovery_attack import FLAG as RECOVERY_ATTACK_FLAG
    from radiant_masteries import ROAR_MIN_CHANCE
    from laguz_strike_rules import BONUSES, GATES, MAGIC, ROYAL_PROGRESS
    from ranged_sword_distribution import (
        FIRST as FIRST_SWORD_DISTRIBUTION_CHAPTER,
        SILVER_DROP,
        SILVER_OPENING,
    )
    from ranged_swords import FLAG, IRON_LANCE, SWORDS, item_id
    import ranged_knives as knives
    import exhausted_canto
    import mastery_balance
    import deadeye_range
    import laguz_masteries
    import laguz_active_rewards
    import laguz_half_gauge
    import laguz_heron_form
    import laguz_human_counter
    import tactical_pull_animation
    import laguz_weak_counter
    import class_critical
    import class_skill_display
    import castle_collapse_widescreen
    import laguz_active_presentation
    import base_intel_replay
    import support_replay
    import fear_presentation
    import dragon_mastery
    import dragon_breath_flash_wide
    import fimbulvetr_fog_wide
    import guest_breath_matrix_batch
    import black_dragon_map_appearance
    import skills as refunds
    from tactical_pull_image import END

    standard.generate()
    laguz()
    pass_image()
    pull_image()
    meta = disarm_image()
    source = ROOT / "patches/experimental/tactical-disarm/GFEJ01.ini"
    definitions, enabled = groups(source.read_text())
    old = "$FE09 - Tactical Disarm Pull Pass and Laguz loader candidate"
    new = "$FE09 - Tactical and Laguz infrastructure"
    definitions = {new if k == old else k: v for k, v in definitions.items()}
    enabled = [new if k == old else k for k in enabled]
    image, payload, low, hooks, checksum = candidate(swords=True, knives=True)
    # These seed words become guarded behavior branches after activation.
    # OnFrame must only seed an empty word or it would undo those branches.
    manual = definitions["$FE09 - Laguz manual transformation"]
    for address, expected in laguz_heron_form.MANUAL_PREIMAGES.items():
        line = f"0x{address:08X}:dword:0x{expected:08X}"
        assert rom.u32(address) == 0
        manual[manual.index(line)] = line + ":0x00000000"
    guarded_low = {**reserve(size=END - TACTICAL_BASE), **low, **hooks}
    definitions[new] = [
        f"0x{a:08X}:dword:0x{w:08X}:0x{rom.u32(a):08X}" for a, w in sorted(guarded_low.items())
    ] + [
        f"0x{a:08X}:dword:0x{w:08X}:0x{a ^ TAG_XOR:08X}"
        for a, w in sorted(payload.items())
        if w != (a ^ TAG_XOR)
    ]
    refund_words = refunds.build(
        extra_scrolls={21: 193, 97: 194, dragon_mastery.IRE: dragon_mastery.IRE_SCROLL},
        skill_count=dragon_mastery.IRE + 1,
    )
    refund_words = dragon_mastery.protect_refund(refund_words)
    definitions["$FE09 - Tactical refund infrastructure"] = [
        f"0x{a:08X}:dword:0x{w:08X}" for a, w in sorted(refund_words.items())
    ]
    switches = (
        ("Ranged swords", FLAG),
        ("Hunting pursuit", PURSUIT_FLAG),
        ("Beorcguard movement", GUARD_MOVE_FLAG),
        ("Base Demi gauge", DEMI_BASE_FLAG),
        ("Dragon breath range", BREATH_FLAG),
        ("Laguz strike", STRIKE_FLAG),
        ("Active Parity", PARITY_FLAG),
        ("Ranged knives", knives.FLAG),
        ("Terrain mastery guard", TERRAIN_MASTERY_FLAG),
        ("Enemy AI zero damage", ZERO_DAMAGE_FLAG),
        ("Enemy AI lethal before recovery", RECOVERY_ATTACK_FLAG),
        ("Ranulf Beorcguard", RANULF_GUARD_FLAG),
        ("Exhausted Ring Canto", exhausted_canto.FLAG),
        ("Mastery balance", mastery_balance.FLAG),
        ("Dual Laguz masteries", laguz_masteries.FLAG),
        ("Black Knight Luna", mastery_balance.DUEL_FLAG),
        ("Class critical bonus", class_critical.FLAG),
        ("Laguz weak counter", laguz_weak_counter.FLAG),
        ("Laguz half turn drain", laguz_half_gauge.FLAG),
        ("Reyson active half form", laguz_heron_form.FLAG),
        ("Laguz human counter", laguz_human_counter.FLAG),
        ("Support replay", support_replay.FLAG),
        ("Laguz active presentation", laguz_active_presentation.FLAG),
        ("Dragon masteries", dragon_mastery.FLAG),
        ("Dragon breath widescreen flash", dragon_breath_flash_wide.FLAG),
        ("Fimbulvetr widescreen fog", fimbulvetr_fog_wide.FLAG),
        ("Black dragon map appearance", black_dragon_map_appearance.FLAG),
        ("Castle collapse widescreen", castle_collapse_widescreen.FLAG),
        ("Finale illustration widescreen", castle_collapse_widescreen.FINALE_FLAG),
        ("Fear presentation", fear_presentation.FLAG),
        ("Final boss Fear", fear_presentation.BOSS_FLAG),
        (guest_breath_matrix_batch.TACTICAL_FEATURE, guest_breath_matrix_batch.FLAG),
    )
    assert len({flag for _, flag in switches}) == len(switches)
    for feature, flag in switches:
        assert rom.u32(flag) == 0 and flag not in guarded_low and flag not in payload
        assert flag not in image["independent"]["dependencies"]
        for value, label in ((1, "ON"), (0, "OFF")):
            definitions[f"$FE09 - {feature} {label}"] = [f"0x{flag:08X}:dword:0x{value:08X}"]
        state = "OFF" if feature == guest_breath_matrix_batch.TACTICAL_FEATURE else "ON"
        enabled.append(f"$FE09 - {feature} {state}")
    for label, state in (("ON", True), ("OFF", False)):
        definitions[f"$FE09 - {guest_breath_matrix_batch.TACTICAL_FEATURE} {label}"] = (
            guest_breath_matrix_batch.tactical_switch(state)
        )
    range_owners, native_range_owners = deadeye_range.ai_range_owner_words()
    assert not (
        range_owners.keys()
        & (
            guarded_low.keys()
            | image["independent"]["behavior_hooks"].keys()
            | image["independent"]["dependencies"].keys()
        )
    )
    for state, values, expected in (
        ("ON", range_owners, native_range_owners),
        ("OFF", native_range_owners, range_owners),
    ):
        definitions[f"$FE09 - Mastery balance {state}"].extend(
            f"0x{a:08X}:dword:0x{w:08X}:0x{expected[a]:08X}" for a, w in sorted(values.items())
        )
    _, class_display, class_display_native = class_skill_display.build()
    assert not (class_display.keys() & image["independent"]["behavior_hooks"].keys())
    for state, values, expected in (
        ("ON", class_display, class_display_native),
        ("OFF", class_display_native, class_display),
    ):
        definitions[f"$FE09 - Class skill display {state}"] = [
            f"0x{a:08X}:dword:0x{w:08X}:0x{expected[a]:08X}" for a, w in sorted(values.items())
        ]
    enabled.append("$FE09 - Class skill display ON")
    # A cleared slot can be copied without the system's unlocked-map bits.
    # Keep the native cleared-slot requirement and show all six maps after it.
    trial_sites = {
        0x801F3E68: 0x41820028,
        0x801F3E98: 0x41820034,
        0x801F3ED4: 0x41820034,
        0x801F3F10: 0x41820034,
        0x801F3F4C: 0x41820034,
        0x801F3F88: 0x41820034,
    }
    assert all(rom.u32(site) == word for site, word in trial_sites.items())
    assert not trial_sites.keys() & image["independent"]["behavior_hooks"].keys()
    trial_group = "$FE09 - GBA linked trial maps"
    for state in ("ON", "OFF"):
        definitions[f"{trial_group} {state}"] = [
            f"0x{site:08X}:dword:0x{new:08X}:0x{old:08X}"
            for site, native in trial_sites.items()
            for new, old in ((0x60000000, native) if state == "ON" else (native, 0x60000000),)
        ]
    enabled.append(f"{trial_group} ON")
    import dialogue_snow
    dialogue_snow.add(definitions, enabled, rom)
    import extras_gallery
    extras_gallery.add(definitions, enabled, rom)
    import marcia_blink
    marcia_blink.add(definitions, enabled, rom)
    import preparation_skills
    preparation_skills.add(definitions, enabled)
    import field_balance
    field_balance.add(definitions, enabled)
    import chinese_prompts
    chinese_prompts.add(definitions, enabled, base=chinese_prompts.NO_RECRUIT_BASE)
    writes = {}
    for name in enabled:
        for line in definitions[name]:
            address = int(line.split(":")[0], 16)
            assert address not in writes or writes[address] == line, hex(address)
            writes[address] = line
    text = (
        "# Tactical playtest. Cold boot + ordinary save required. Keep items190–201 support.\n[OnFrame]\n"
    )
    text += "".join(n + "\n" + "\n".join(v) + "\n" for n, v in definitions.items())
    text += "[OnFrame_Enabled]\n" + "\n".join(enabled) + "\n"
    out = ROOT / "patches/tactical"
    out.mkdir(exist_ok=True)
    from native_layout import check_text, check_zero_references
    check_zero_references(rom)
    check_text(text)
    (out / "GFEJ01.ini").write_text(text)
    from guest_full_battle_30 import GROUP as battle_divider_group, build as build_battle_divider

    battle_divider_switch = build_battle_divider(out / "GFEJ01.ini")
    meta.update(
        version=(ROOT / "VERSION").read_text().strip(),
        release=False,
        profile="tactical",
        enabled=enabled,
        sha256=hashlib.sha256(text.encode()).hexdigest(),
        dolphin_aspect_hint={
            "default": "preserve",
            "recommended_for_baked_widescreen": "wide",
            "installer_option": "--aspect-hint wide",
        },
        item_count=image["independent"]["item_count"],
        reservation=[hex(TACTICAL_BASE), hex(END)],
        battle_render_divider={
            "group": battle_divider_group,
            "switch_writes": len(battle_divider_switch),
            "default_enabled": False,
        },
        full_dragon_breath_batch={
            "flag": hex(guest_breath_matrix_batch.FLAG),
            "off_restores_native_calls": True,
            "default_enabled": False,
            "validation": "docs/guest-breath-matrix-batch.md",
        },
        dragon_masteries={
            "flag": hex(dragon_mastery.FLAG),
            "ire_sid": dragon_mastery.IRE,
            "ire_refund_iid": dragon_mastery.IRE_SCROLL,
            "ena_owned_roster_book": dragon_mastery.IRE_SCROLL,
            "earth_blessing_cp": dragon_mastery.BOON_CP,
            "earth_blessing_removable": False,
            "ire_cp": dragon_mastery.IRE_CP,
            "renewal_cp": dragon_mastery.RENEWAL_CP,
            "validation": "docs/dragon-masteries-dev130.md",
        },
        dragon_breath_map_hud_validation="docs/dragon-masteries-dev130.md#dev150-龙息地图战斗重复扣血",
        dragon_breath_map_sequence_validation="docs/dragon-masteries-dev130.md#dev151-龙息动作与零余额追猎收尾",
        image_checksum=hex(checksum),
        base_skill_equip_validation="docs/base-skill-equip-dev89.md",
        laguz_gauge_hud_validation="docs/laguz-implementation.md#dev133-治疗演出的化身槽",
        help_text_validation="docs/help-text-dev90.md#dev136-改版说明复核",
        chapter_bexp_preview_validation="docs/chapter-entry-masteries-capacity-dev31.md#dev137-终章跳过空提示",
        dragon_breath_widescreen_flash={
            "flag": hex(dragon_breath_flash_wide.FLAG),
            "scope": "Centered 4:3 screen-fill plates and the finale Medallion overlay",
            "validation": "docs/black-dragon-action-roadmap.md#宽屏闪光修复与验收",
        },
        fimbulvetr_widescreen_fog={
            "flag": hex(fimbulvetr_fog_wide.FLAG),
            "resources": list(fimbulvetr_fog_wide.RESOURCES),
            "validation": "docs/finale-tv-demo-results.md#岚刃宽屏雾效缺边",
        },
        finale_transformation_validation="docs/finale-presentation-dev154.md",
        black_dragon_map_appearance={
            "flag": hex(black_dragon_map_appearance.FLAG),
            "validation": "docs/black-dragon-action-roadmap.md#回图外观与吐息收尾",
            "adjacent_breath_validation": "docs/black-dragon-action-roadmap.md#一格地图吐息喷口",
        },
        commander_after_action_validation="docs/commander-focus-dev91.md",
        commander_hud_validation="docs/commander-hud-dev93.md",
        fear_presentation={
            "flag": hex(fear_presentation.FLAG),
            "skill": fear_presentation.SKILL,
            "scope": "Shared map effect with prelude notice in full battle and native HP notice in map battle",
            "validation": "docs/fear-presentation-dev108.md",
        },
        final_boss_fear={
            "flag": hex(fear_presentation.BOSS_FLAG),
            "owners": ["PID_ASHNARD", "PID_ASHNARD2"],
            "validation": "docs/fear-final-boss-dev110.md",
        },
        class_capacity_validation="docs/laguz-capacity-dev95.md",
        shared_chapter_support_validation="docs/shared-support-dev96.md",
        support_replay={
            "flag": hex(support_replay.FLAG),
            "validation": "docs/support-replay-dev98.md",
            "extras": {
                "pairs": 68,
                "ranks": ["C", "B", "A"],
                "branching_ranks": 5,
                "requires_save": False,
                "base_intel_chapters": len(base_intel_replay.catalog()),
                "base_intel_versions": sum(len(rows) for _, rows in base_intel_replay.catalog()),
                "recruitment_report": "MS_31_INFO_KURTH",
                "validation": "docs/support-replay-dev155.md",
            },
        },
        marcia_blink={"closed_height": 18, "writes_texture": True, "tile": 9, "ci8_words": 6,
                      "arena": [hex(marcia_blink.START), hex(marcia_blink.END)],
                      "flag": hex(marcia_blink.FLAG), "repair_dev178": True},
        chinese_messages=chinese_prompts.metadata(chinese_prompts.NO_RECRUIT_BASE),
        field_balance={key: dict(flag=hex(flag), default_enabled=True)
                       for key, flag in field_balance.GROUPS.items()},
        preparation_skills={'flag': hex(preparation_skills.FLAG), 'default_enabled': True, 'bexp': False},
        extras_gallery={"counts": list(extras_gallery.COUNTS), "requires_clear": False, "writes_save": False},
        gba_trial_maps={
            "ids": ["C94", "C95", "C96"],
            "native_ids": ["C91", "C92", "C93"],
            "requires_cleared_slot": True,
            "mode": "native trial map selection",
        },
        combat_consistency_validation="docs/combat-consistency-dev125.md",
        castle_collapse_widescreen={
            "flag": hex(castle_collapse_widescreen.FLAG),
            "resources": list(castle_collapse_widescreen.RESOURCES),
            "validation": "docs/castle-collapse-widescreen-dev126.md",
        },
        finale_illustration_widescreen={
            "flag": hex(castle_collapse_widescreen.FINALE_FLAG),
            "resource": castle_collapse_widescreen.FINALE_RESOURCE,
            "validation": "docs/finale-archive-widescreen-dev161.md",
        },
        laguz_active_presentation={
            "flag": hex(laguz_active_presentation.FLAG),
            "validation": "docs/laguz-active-presentation-dev127.md#dev134-魔防之杖特效",
        },
        hunting_rings={
            "personal": {"item": PERSONAL, "icon": ICONS[PERSONAL], "chapter": 9},
            "ground": {
                "item": GROUND,
                "icon": ICONS[GROUND],
                "chapter": GROUND_MAP - 1,
                "carrier": GROUND_CARRIER,
                "acquisition": "steal",
            },
            "flying": {"item": FLYING, "icon": ICONS[FLYING], "chapter": 18},
        },
        hunting_pursuit={
            "flag": hex(PURSUIT_FLAG),
            "requires": "Hunting Ring ON",
            "validation": "docs/active-combat-dev65.md",
        },
        exhausted_ring_canto={
            "flag": hex(exhausted_canto.FLAG),
            "pursuit": False,
            "validation": "docs/exhaustion-and-masteries-dev80.md",
            "command_visibility_validation": "docs/exhausted-command-visibility-dev92.md",
        },
        laguz_map_exhaustion={
            "shared_by": "all ordinary transformed Laguz, including Herons",
            "validation": "docs/laguz-implementation.md#dev142-半化身腕轮状态标签",
        },
        mastery_balance={
            "flag": hex(mastery_balance.FLAG),
            "duel_flag": hex(mastery_balance.DUEL_FLAG),
            "deadeye_hit_multiplier": list(mastery_balance.DEADEYE_HIT_MULTIPLIER),
            "deadeye_hit_validation": "docs/deadeye-hit-dev106.md",
            "deadeye_bow_range_bonus": deadeye_range.BONUS,
            "deadeye_bow_range_cap": deadeye_range.MAX_RANGE,
            "deadeye_damage_bonus_divisor": 1 << mastery_balance.DEADEYE_BONUS_SHIFT,
            "deadeye_damage_bonus_minimum": mastery_balance.DEADEYE_BONUS_MIN,
            "deadeye_damage_bonus_cap": mastery_balance.DEADEYE_BONUS_MAX,
            "mastery_damage_critical": "native critical damage plus unscaled mastery bonus",
            "deadeye_validation": "docs/deadeye-balance-dev88.md",
            "deadeye_ai_validation": "docs/deadeye-ai-range-audit-dev124.md",
            "recovery_validation": "docs/mastery-recovery-dev101.md",
            "siege_flare_recovery": "native map HP bar and recovery number at impact",
            "siege_flare_validation": "docs/siege-flare-dev122.md",
            "map_flare_validation": "docs/deadeye-ai-map-flare-dev123.md",
            "damage_validation": "docs/mastery-critical-damage-dev87.md",
            "aether_critical_validation": "docs/aether-critical-dev111.md",
            "luna_damage_validation": "docs/luna-balance-dev112.md",
            "guaranteed_combo_hits": ["Aether", "Astra"],
            'combo_weapon_uses_required': {'Aether': 1, 'Astra': mastery_balance.ASTRA_MIN_USES},
            'astra_durability_strikes': [1, 3, 5],
            "combo_accuracy_rolls": 1,
            "combo_hit_validation": "docs/mastery-hit-dev121.md",
            "validation": "docs/exhaustion-and-masteries-dev80.md",
        },
        roar_minimum_proc_chance=ROAR_MIN_CHANCE,
        class_critical={
            "flag": hex(class_critical.FLAG),
            "skill": class_critical.SKILL_ID,
            "bonuses_by_job": class_critical.BONUSES,
            "jobs": class_critical.JOBS,
            "capacity": 0,
            "validation": "docs/assassin-critical-dev103.md",
        },
        class_skill_display={"slots": 3, "validation": "docs/class-skill-display-dev114.md"},
        laguz_weak_counter={"validation": "docs/laguz-combat-dev115.md"},
        laguz_human_counter={
            "range": 1,
            "weapon_might": 0,
            "base_hit": 90,
            "experience_multiplier": 2,
            "animation": "map",
            "contact": "native tackle animation key 0",
            "impact_pause_frames": laguz_human_counter.IMPACT_PAUSE,
            "recovery_frames": laguz_human_counter.RECOVERY_TICKS,
            "validation": "docs/laguz-human-counter-dev116.md#dev118-验收",
        },
        pull_animation={
            "turn_frames": 8,
            "reach_frames": tactical_pull_animation.REACH_FRAMES,
            "retreat_frames": len(tactical_pull_animation.DRAG_STEPS),
            "walk_clip_rate": 1.0,
            "validation": "docs/laguz-human-counter-dev116.md#dev118-验收",
        },
        laguz_heron_form={
            "full_gauge": 20,
            "active_half_person": laguz_heron_form.REYSON,
            "half_gauge": [10, 19],
            "half_min_level": 10,
            "demi_band_item": laguz_heron_form.DEMI_BAND,
            "demi_band_allowed": False,
            "half_chant": "one selected ally from the four cardinal adjacent tiles",
            "flying_ring": "transformed Herons use native Canto only",
            "validation": "docs/laguz-dev174.md",
        },
        laguz_status_labels={
            "demi_band": "HALF on the map popup and character status",
            "validation": "docs/laguz-implementation.md#dev142-半化身腕轮状态标签",
        },
        laguz_half_gauge={"turn_drain": laguz_half_gauge.DRAIN, "validation": "docs/laguz-dev174.md"},
        demi_base_gauge={
            "flag": hex(DEMI_BASE_FLAG),
            "menus": ["base", "deployment"],
            "validation": "docs/laguz-implementation.md#dev148-出击准备的半化身腕轮",
        },
        dual_laguz_masteries={
            "flag": hex(laguz_masteries.FLAG),
            "roar_status": "Native Snarl: no actions or counters, incoming hit 100 until target phase end",
            "roar_validation": "docs/laguz-masteries-dev82.md#dev172-咆哮行动封锁",
            "field_roar_range": [1, 1],
            "field_roar_accuracy": "clamp(65 + Skill - enemy Luck, 35, 85)",
            "wing_guard": laguz_masteries.GUARD_BONUS,
            "strike_vortex_might": [6, 7, 8],
            "vortex_slow": {"penalty": "floor(current Speed / 4)", "refresh": False},
            "field_exp": {
                "human": laguz_active_rewards.HUMAN_EXP,
                "transformed": laguz_active_rewards.BEAST_EXP,
            },
            "great_shield": {
                "skill": laguz_active_rewards.SHIELD_ID,
                "capacity": laguz_active_rewards.SHIELD_CAPACITY,
                "character": "PID_TIBARN",
            },
            "validation": "docs/laguz-masteries-dev82.md#dev135-主动指令与奥义效果",
            "presentation_validation": "docs/bird-masteries-presentation-dev83.md",
        },
        ranulf_beorcguard={
            "flag": hex(RANULF_GUARD_FLAG),
            "chapter": RANULF_MAP - 1,
            "character": RANULF,
            "item": BEORCGUARD,
            "validation": "docs/ranulf-beorcguard-dev75.md",
        },
        active_parity={"flag": hex(PARITY_FLAG), "skill": 65, "validation": "docs/active-combat-dev65.md"},
        enemy_ai_recovery_attack={
            "flag": hex(RECOVERY_ATTACK_FLAG),
            "default": True,
            "difficulties": ["hard", "maniac"],
            "validation": "docs/enemy-ai-recovery-dev105.md",
        },
        terrain_mastery_guard={
            "flag": hex(TERRAIN_MASTERY_FLAG),
            "validation": "docs/terrain-masteries-dev70.md",
        },
        enemy_ai_zero_damage={"flag": hex(ZERO_DAMAGE_FLAG), "validation": "docs/enemy-ai-regressions.md"},
        ranged_knives={
            "flag": hex(knives.FLAG),
            "items": list(range(knives.FIRST, knives.COUNT + 1)),
            "range": [1, 2],
            "first_chapters": [k.chapter - 1 for k in knives.KNIVES],
            "shop_stock_matches": "IID_HANDSPEAR",
            "validation": "docs/ranged-knives-dev66.md",
        },
        dragon_breath_range={
            "items": [WHITE_BREATH, RED_BREATH],
            "range": [1, 2],
            "flag": hex(BREATH_FLAG),
            "requires_cold_boot": True,
            "map_plume": "Native origin and width; forward reach follows two-tile geometry",
        },
        laguz_strike={
            "flag": hex(STRIKE_FLAG),
            "gates": GATES,
            "might_bonus": BONUSES,
            "royal_entry_progress": ROYAL_PROGRESS,
            "status_ranks": ["C", "B", "A"],
            "display_validation": "docs/laguz-strike-display-dev76.md",
            "label_validation": "docs/laguz-strike-label-dev77.md",
            "save_tag": MAGIC.decode(),
            "rank_up_popup": "native battle report",
            "legacy_migration_ceiling": GATES[-1],
            "validation": "docs/laguz-strike-v2.md",
        },
        beorcguard_movement={
            "item": BEORCGUARD_ID,
            "movement_bonus": BONUS,
            "requires_equipped": True,
            "flag": hex(GUARD_MOVE_FLAG),
            "validation": "docs/ranged-swords-and-beorcguard-dev97.md",
        },
        ranged_swords={
            "items": [item_id(i) for i in range(len(SWORDS))],
            "ranks": {sword.key: sword.rank for sword in SWORDS},
            "flag": hex(FLAG),
            "shop_stock_matches": "IID_HANDAXE",
            "physical_range": [1, 2],
            "validation": "docs/ranged-swords-dev39.md",
            "planned_enemy_distribution_first_chapter": FIRST_SWORD_DISTRIBUTION_CHAPTER - 1,
            "late_distribution_validation": "docs/ranged-sword-distribution-dev72.md",
            "silver_opening_chapter": SILVER_OPENING - 1,
            "silver_drop_chapter": SILVER_DROP - 1,
            "silver_and_allied_validation": "docs/ranged-swords-and-beorcguard-dev97.md",
            "tanith_reinforcements": {
                "lead_sidearms": [item_id(1), item_id(2)],
                "silver_tier_first_chapter": SILVER_OPENING - 1,
                "javelin_carrier_sidearm": IRON_LANCE,
                "validation": "docs/tanith-reinforcements-dev102.md",
            },
            "effect_validation": "docs/ranged-sword-effects-dev40.md",
            "screen_flash_validation": "docs/ranged-sword-flash-dev94.md",
            "mastery_validation": "docs/ranged-sword-masteries-dev41.md",
            "map_combat_validation": "docs/ranged-sword-map-combat-dev42.md",
            "map_effect_validation": "docs/ranged-sword-map-combat-dev43.md",
            "map_projectile_validation": "docs/ranged-sword-map-projectiles-dev44.md",
            "effect_tiers_validation": "docs/ranged-sword-effect-tiers-dev45.md",
            "reinforcement_validation": "docs/ranged-sword-reinforcements-dev46.md",
            "existing_sidearm_validation": "docs/ranged-sword-sidearm-dev47.md",
        },
        rollback="Ranged knives OFF stops new supply and preserves items199–201. Older tactical loaders require a save without those items. "
        "Ranged swords OFF preserves items195–197 and existing forges. Use a save without item 198 with the prior tactical loader.",
        validation="See docs/ranged-swords-and-beorcguard-dev97.md, docs/enemy-ai-regressions.md, "
        "docs/terrain-masteries-dev70.md, docs/insight-and-armory-dev69.md, "
        "docs/combat-combination-dev67.md, "
        "docs/ranged-knives-dev66.md, "
        "docs/inventory-boots-display-dev54.md, "
        "docs/roar-and-ai-pursuit-dev53.md, docs/hunting-pursuit-dev52.md, "
        "docs/hunting-ring-variants-dev51.md, "
        "docs/inventory-boots-display-dev50.md, "
        "docs/inventory-boots-dev49.md, "
        "docs/hunting-pursuit-dev48.md, "
        "docs/ranged-sword-sidearm-dev47.md, "
        "docs/ranged-sword-reinforcements-dev46.md, "
        "docs/ranged-sword-effect-tiers-dev45.md, "
        "docs/ranged-sword-map-projectiles-dev44.md, "
        "docs/ranged-sword-map-combat-dev43.md, "
        "docs/ranged-sword-map-combat-dev42.md, "
        "docs/ranged-sword-masteries-dev41.md, "
        "docs/ranged-sword-effects-dev40.md, docs/ranged-swords-dev39.md, "
        "docs/boss-tuning-dev38.md and docs/tactical-delivery.md.",
        pending=[
            "Pass Canto/AI movement callers",
            "Brom later recruitment/recreation",
            "broader forecast cancellation/weapon switching",
            "extended chapter/event regression",
        ],
        icons="Ire uses a red variant of Impact; Disarm uses a green variant of Weapon Break.",
        deferred=["Handi: native skill suppression does not reduce ordinary attack damage"],
    )
    (out / "manifest.json").write_text(json.dumps(meta, indent=2) + "\n")
    return meta
