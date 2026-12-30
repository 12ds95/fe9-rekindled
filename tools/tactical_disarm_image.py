"""Unreleased 194-item, SID97 Disarm/Pull/Pass/Laguz cold-boot image."""

from tactical_pull_image import build as base_image, END
from tactical_disarm_scroll import build as scroll
from tactical_disarm_guard import build as guard
from tactical_disarm_stage import build as stage
from tactical_disarm_proc import build as proc
from tactical_disarm_recruit import build as recruit, SITE as RECRUIT_SITE, PREIMAGE
from tactical_skill_extension import build as skills
from tactical_disarm_hook import build as hit_hook
from laguz_transform_lab import rom
from black_dragon_map_appearance import (
    BUFFERS as MAP_BUFFERS,
    BUFFER_END as MAP_BUFFER_END,
    SHAPE_BASE as MAP_SHAPE_BASE,
)

BASE, TABLE = 0x817DCA00, 0x817DE200
# Leave room for the post-init behavior hook table before the scroll initializer.
INIT, GUARD, STAGE, PROC = 0x817DF720, 0x817DFC00, 0x817DFCE0, 0x817DFE00
TYPED_INIT, TYPED_INIT_END = 0x817DA114, 0x817DA600
TACTICAL_FOCUS = 0x817D7380
# Reserve the writable map caches below the checked activation tables.
TACTICAL_BASE = MAP_BUFFERS[0]

TACTICAL_TABLE = 0x816E1000
DRAGON_SKILL_ACCESS = 0x817CFE00
TACTICAL_AI_RESUME = 0x817D6440
RECRUIT, ACCESS, HIT = 0x817DFF00, 0x817E0000, 0x817E0040
RECORD, DATA = 0x817E0180, 0x817E0200
FLAG = 0x80003EDC


def build(**kwargs):
    from combat_skill_hud import MARK as notice_marker, build as skill_hud

    # The typed profile's expanded behavior hook table uses the old init area.
    typed = kwargs.get("ranged_swords_entry") is not None
    if kwargs.get("ranged_knives"):
        from roar_presentation import MARK_ROAR as notice_marker
    init = TYPED_INIT if typed else INIT
    guard_entry = GUARD + 0x20 if typed else GUARD
    b = base_image(**kwargs, tactical_disarm_entry=init)
    if kwargs.get("ranged_knives"):
        from skill_icon_colors import DISARM_ICON
    else:
        DISARM_ICON = 35
    cw, raw, ptr = scroll(init, DATA, RECORD, allocation_count=b["item_count"], icon=DISARM_ICON)
    if kwargs.get("ranged_knives"):
        from laguz_active_rewards import SHIELD_RECORD
        from class_critical import RECORD as CRITICAL_RECORD
        from dragon_mastery import RECORD as IRE_RECORD

        sw, sh, sp = skills(
            DRAGON_SKILL_ACCESS,
            RECORD,
            shield_record=SHIELD_RECORD,
            critical_record=CRITICAL_RECORD,
            ire_record=IRE_RECORD,
        )
    else:
        sw, sh, sp = skills(ACCESS, RECORD)
    rw, rh = recruit(FLAG, RECRUIT)
    hw, hh, hp = hit_hook(HIT, PROC, FLAG, notice_marker)
    extras = [
        cw,
        guard(guard_entry),
        stage(STAGE, guard_entry),
        proc(PROC, guard_entry, STAGE, 97),
        sw,
        rw,
        hw,
        {RECORD + i: 0 for i in range(0, 40, 4)},
        {DATA + i: int.from_bytes(raw[i : i + 4], "big") for i in range(0, len(raw), 4)},
    ]
    for part in extras:
        lo, hi = (TYPED_INIT, TYPED_INIT_END) if typed and part is cw else (BASE, 0x817E0440)
        if kwargs.get("ranged_knives") and part is sw:
            lo, hi = DRAGON_SKILL_ACCESS, DRAGON_SKILL_ACCESS + 0x60
        assert all(lo <= a < hi for a in part)
        assert not b["code"].keys() & part.keys()
        b["code"].update(part)
    for hooks, pre in ((sh, sp), (rh, {RECRUIT_SITE: PREIMAGE}), (hh, hp)):
        assert not b["behavior_hooks"].keys() & hooks.keys()
        b["behavior_hooks"].update(hooks)
        b["behavior_preimages"].update(pre)
    assert rom.u32(FLAG) == 0 and FLAG not in b["dependencies"]
    from commander_after_action import build as orders

    ow, oh, op = orders()
    assert not b["code"].keys() & ow.keys()
    assert not b["behavior_hooks"].keys() & oh.keys()
    b["code"].update(ow)
    b["behavior_hooks"].update(oh)
    b["behavior_preimages"].update(op)
    from story_edge_anchor import build as story_edges

    if kwargs.get("ranged_knives"):
        from castle_collapse_widescreen import FINALE_ENTRY as rectangle_entry, build as castle_collapse

        collapse = castle_collapse()
        assert not b["code"].keys() & collapse.keys()
        b["code"].update(collapse)
        ew, eh, ep = story_edges(continuation=rectangle_entry)
    else:
        ew, eh, ep = story_edges()
    assert not b["code"].keys() & ew.keys()
    assert not b["behavior_hooks"].keys() & eh.keys()
    b["code"].update(ew)
    b["behavior_hooks"].update(eh)
    b["behavior_preimages"].update(ep)
    from general_skill_books import build as general_skill_books

    gw, gh, gp = general_skill_books()
    assert not b["code"].keys() & gw.keys()
    assert not b["behavior_hooks"].keys() & gh.keys()
    b["code"].update(gw)
    b["behavior_hooks"].update(gh)
    b["behavior_preimages"].update(gp)
    from levelup_hp_floor import build as hp_floor

    lw, lh, lp = hp_floor()
    assert not b["code"].keys() & lw.keys()
    assert not b["behavior_hooks"].keys() & lh.keys()
    b["code"].update(lw)
    b["behavior_hooks"].update(lh)
    b["behavior_preimages"].update(lp)
    from chapter_bexp_preview import build as bexp_preview
    from native_hud_frame import build as native_hud_frame

    fw = native_hud_frame()
    assert not b["code"].keys() & fw.keys()
    b["code"].update(fw)
    bw, bh, bp = bexp_preview()
    assert not b["code"].keys() & bw.keys()
    assert not b["behavior_hooks"].keys() & bh.keys()
    b["code"].update(bw)
    b["behavior_hooks"].update(bh)
    b["behavior_preimages"].update(bp)
    from radiant_masteries import build as masteries

    if typed:
        from roar_presentation import MARK_ROAR as notice_marker, build as roar_presentation

        rw, rh, rp = roar_presentation(birds=kwargs.get("ranged_knives", False))
        assert not b["code"].keys() & rw.keys()
        assert not b["behavior_hooks"].keys() & rh.keys()
        b["code"].update(rw)
        b["behavior_hooks"].update(rh)
        b["behavior_preimages"].update(rp)
    mw, mh, mp = masteries(notice_marker, dual_use=typed and kwargs.get("ranged_knives", False))
    assert not b["code"].keys() & mw.keys()
    assert not b["behavior_hooks"].keys() & mh.keys()
    b["code"].update(mw)
    b["behavior_hooks"].update(mh)
    b["behavior_preimages"].update(mp)
    from shared_chapter_support import build as support

    sw, sh, sp = support(strike=typed)
    assert not b["code"].keys() & sw.keys()
    assert not b["behavior_hooks"].keys() & sh.keys()
    b["code"].update(sw)
    b["behavior_hooks"].update(sh)
    b["behavior_preimages"].update(sp)
    nw, nh, np = skill_hud(birds=typed and kwargs.get("ranged_knives", False))
    assert not b["code"].keys() & nw.keys()
    assert not b["behavior_hooks"].keys() & nh.keys()
    b["code"].update(nw)
    b["behavior_hooks"].update(nh)
    b["behavior_preimages"].update(np)
    from boss_tuning import build as boss_tuning

    tw, th, tp = boss_tuning()
    assert not b["code"].keys() & tw.keys()
    assert not b["behavior_hooks"].keys() & th.keys()
    b["code"].update(tw)
    b["behavior_hooks"].update(th)
    b["behavior_preimages"].update(tp)
    b["disarm"] = {"skill": 97, "scroll": 194, "record": RECORD, "flag": FLAG, "resources": ptr}
    return b


def candidate(
    *,
    swords=False,
    knives=False,
    recruitment=False,
    recruitment_full=False,
    battle_redraw=False,
    forblaze_soft=False,
    tornado_soft=False,
    aura_soft=False,
    fimbulvetr_soft=False,
    battle_prewarm=False,
):
    assert not recruitment_full or recruitment
    assert not recruitment or (swords and knives)
    assert not battle_redraw or knives
    assert not battle_prewarm or battle_redraw
    assert not (forblaze_soft or tornado_soft or aura_soft or fimbulvetr_soft) or battle_redraw
    assert not knives or swords
    from charm_independent_loader import activation, ENTRY
    from charm_loader_bootstrap import build as bootstrap
    from charm_loader_seed import TAG_XOR

    table_base = TACTICAL_TABLE if knives else TABLE
    if swords:
        import demi_base_gauge
        import dragon_breath_range
        import enemy_ai_zero_damage
        import exhausted_canto
        import mastery_balance
        import hunting_pursuit
        import hunting_ring_items as rings
        import beorcguard_movement
        import laguz_strike
        import laguz_masteries
        import parity_command
        import ranged_knives
        import ranged_swords
        import field_balance
        import tactical_help
        import terrain_mastery_guard

        if recruitment:
            import black_dragon_breath_item as breath_item
            import black_dragon_human_map as human_map
            import black_dragon_human_motion as human_motion
            import black_dragon_recruitment_breath as recruitment_breath
            import black_dragon_status_preview as status_preview
            from black_dragon_recruitment import (
                HUMAN_JOB,
                STATE as RECRUIT_STATE,
                buffers as recruitment_buffers,
            )
            from ranged_sword_effects import OPEN_SITE as effect_open
        recruit_pid = recruitment_buffers()[1]["PID_KURTHNAGA"] if recruitment else None
        if recruitment_full:
            import black_dragon_full_resources as full_resources
            import kurth_ending
            from black_dragon_full_human import DBX_TABLE as hood_dbx_table

        def factory(**kwargs):
            image = build(
                **kwargs,
                parity=True,
                hawk_mastery=knives,
                ranged_swords_entry=ranged_swords.INIT,
                flying_ring_entry=ranged_knives.FINAL_INIT if knives else rings.FLYING_INIT,
                ranged_knives=knives,
                black_dragon=recruitment,
            )
            flying, raw, _ = rings.build(
                rings.FLYING_INIT, rings.FLYING_DATA, allocation_count=image["item_count"], stage="flying"
            )
            flying.update(ranged_swords.words(rings.FLYING_DATA, raw))
            knife_stock = None
            if knives:
                _, knife_pointers = ranged_knives.resources()
                knife_stock = ranged_knives.FLAG, knife_pointers[ranged_knives.key(ranged_knives.KNIVES[0])]
            extensions = (
                ranged_swords.build(
                    allocation_count=image["item_count"],
                    knife_dbx=ranged_knives.weapon_assets() if knives else None,
                    knife_ids=(ranged_knives.FIRST, ranged_knives.COUNT) if knives else None,
                    knife_stock=knife_stock,
                    late_distribution=knives,
                    battle_entry=ranged_knives.MAP_ADAPTER if knives else ranged_swords.RANGED_SKILLS,
                    publish_more=recruitment_breath.PUBLISH if recruitment else None,
                    extra_dbx=breath_item.battle_dbx() if recruitment_full else None,
                    additional_dbx=full_resources.human_dbx() if recruitment_full else (),
                    dbx_table=hood_dbx_table if recruitment_full else None,
                ),
                hunting_pursuit.build(
                    settle=field_balance.PLAYER_SETTLE if knives else hunting_pursuit.SETTLE,
                    canto_check=exhausted_canto.CANTO_CHECK if knives else hunting_pursuit.ELIGIBLE,
                    focus=TACTICAL_FOCUS if knives else hunting_pursuit.FOCUS,
                    ai_resume=TACTICAL_AI_RESUME if knives else hunting_pursuit.AI_RESUME,
                ),
                beorcguard_movement.build(
                    help_entry=tactical_help.ITEM_HELP if knives else beorcguard_movement.HELP
                ),
                demi_base_gauge.build(),
                laguz_strike.build(field_rules=knives, vortex=knives, recruit_pid=recruit_pid, royal_entry=knives,
                                    use_weapon=mastery_balance.ASTRA_USES if knives else laguz_strike.NATIVE_USES),
                parity_command.build(ire=knives),
                terrain_mastery_guard.build(),
                (flying, {}, {}),
            )
            if knives:
                import deadeye_range
                import class_critical
                import class_skill_display
                import laguz_half_gauge
                import laguz_heron_form
                import laguz_human_counter
                import laguz_weak_counter
                import dragon_mastery
                import skill_icon_colors
                from laguz_charm_bundle_lab import bundle as charm_bundle
                import enemy_ai_recovery_attack
                import support_replay

                for site, expected in laguz_heron_form.MANUAL_PREIMAGES.items():
                    assert image["dependencies"].pop(site) == expected
                plume = (
                    dragon_breath_range.map_plume(
                        recruitment_breath.REACH, recruitment_breath.DATA, black_breath=True
                    )
                    if recruitment
                    else dragon_breath_range.map_plume()
                )
                extensions += (
                    ranged_knives.build(
                        job_initializer=dragon_mastery.SKILL_INIT,
                        allocation_count=image["item_count"],
                        item_initializer=breath_item.INIT_CHAIN if recruitment else ranged_knives.INIT,
                    ),
                    plume,
                    dragon_mastery.build(next_init=class_critical.JOB_INIT, black_dragon=recruitment),
                    dragon_breath_range.map_launch(),
                    skill_icon_colors.build(),
                    enemy_ai_zero_damage.build(candidate_filter=enemy_ai_recovery_attack.FILTER),
                    enemy_ai_recovery_attack.build(),
                    class_critical.build(),
                    support_replay.build(recruitment=recruitment),
                    (class_skill_display.build()[0], {}, {}),
                    laguz_weak_counter.build(),
                    laguz_half_gauge.build(),
                    laguz_weak_counter.build_ai_damage(charm_bundle(image["item_id"])[3]["damage"]),
                    laguz_human_counter.build(recruit_pid=recruit_pid),
                    laguz_heron_form.build(),
                    (tactical_help.build(), {}, {}),
                )
                # These adapters delegate to the existing callbacks and keep their code
                # resident. Each adapter verifies its original instruction before installation.
                from laguz_active_rewards import build as active_rewards
                from laguz_active_presentation import WING_FEEDBACK

                replacements = (
                    exhausted_canto.build(),
                    mastery_balance.build(
                        bird_hit=laguz_masteries.BIRD_HIT,
                        skill_help=(tactical_help.SKILL_HELP_FIRST, tactical_help.SKILL_HELP_SECOND),
                    ),
                    laguz_masteries.build(dragon_hit=dragon_mastery.BASE),
                    active_rewards(image["behavior_hooks"], wing_feedback=WING_FEEDBACK),
                )
                for _, _, preimages in replacements:
                    for site, expected in preimages.items():
                        if site in image["behavior_hooks"]:
                            assert image["behavior_preimages"].pop(site) == expected
                            del image["behavior_hooks"][site]
                from dragon_breath_flash_wide import build as dragon_breath_flash
                from fimbulvetr_fog_wide import build as fimbulvetr_fog
                from black_dragon_map_appearance import build as black_dragon_map

                extensions += (
                    *replacements,
                    deadeye_range.build(),
                    dragon_breath_flash(),
                    fimbulvetr_fog(),
                    black_dragon_map(
                        recruit_pid=recruit_pid,
                        recolor_at=recruitment_breath.MAP_ATLASES if recruitment else None,
                        status_preview=status_preview.PREVIEW if recruitment else None,
                        dragonkin=recruitment_full,
                    ),
                )
            if recruitment:
                _, sword_hooks, sword_preimages = extensions[0]
                breath = recruitment_breath.build(
                    sword_hooks.pop(effect_open),
                    recruit_pid=recruit_pid,
                    full_publish=full_resources.PUBLISH if recruitment_full else None,
                )
                assert sword_preimages.pop(effect_open) == breath[2][effect_open]
                map_model = human_map.build(
                    RECRUIT_STATE,
                    recruitment_breath.OPEN,
                    recruitment_breath.PACK,
                    recruitment_breath.DECOMPRESS,
                )
                for site, expected in map_model[2].items():
                    del breath[1][site]
                    assert breath[2].pop(site) == expected
                if recruitment_full:
                    full = full_resources.build(recruit_pid, human_map.OPEN, human_map.PACK)
                    assert all(full[2][site] == expected for site, expected in map_model[2].items())
                    assert kurth_ending.LIMIT <= full_resources.MESH_EDITS
                    extensions += (full, (map_model[0], {}, {}), kurth_ending.build())
                else:
                    extensions += (map_model,)
                from black_dragon_recruitment import build as black_dragon_recruitment, charm_class_dispatch

                rw, rh, rp, (ring_site, ring_hook) = black_dragon_recruitment()
                charm_code, charm_replacements = charm_class_dispatch(recruit_pid, image["item_id"])
                extensions += (
                    (rw, rh, rp),
                    breath,
                    (breath_item.build(), {}, {}),
                    (charm_code, {}, {}),
                    human_motion.build(recruit_pid, RECRUIT_STATE, HUMAN_JOB),
                    status_preview.build(recruit_pid),
                )
            if knives:
                # Authenticate the divider with the rest of Tactical. The optional external group
                # must only write its native entry points and code outside the checksummed arena.
                from guest_full_battle_30 import tactical_words as battle_divider_words
                from guest_breath_matrix_batch import tactical_extension as breath_batch

                import marcia_blink, support_replay, chinese_dialogue, chinese_prompts
                import preparation_skills
                import trial_record, enemy_phase_speed
                extensions += (preparation_skills.build(), trial_record.build(), enemy_phase_speed.build())
                if recruitment:
                    assert human_map.CODE_END <= preparation_skills.START < preparation_skills.END <= mastery_balance.ASTRA_CHECK < mastery_balance.ASTRA_END <= mastery_balance.ASTRA_FX < mastery_balance.ASTRA_FX_END <= enemy_phase_speed.START < enemy_phase_speed.END <= chinese_dialogue.START < chinese_dialogue.END <= recruitment_breath.MAP_ATLASES

                assert support_replay.TABLE_END <= marcia_blink.START < marcia_blink.END <= field_balance.VIEW < field_balance.END <= TACTICAL_TABLE
                extensions += ((battle_divider_words(), {}, {}), breath_batch(), marcia_blink.extension(), chinese_dialogue.extension(chinese_prompts.BASE if recruitment else chinese_prompts.NO_RECRUIT_BASE))
            if battle_redraw:
                from guest_battle_effect_guard import tactical_extension as effect_redraw

                extensions += (effect_redraw(),)
            if battle_prewarm:
                from guest_battle_pipeline_marker import tactical_extension as battle_transition

                extensions += (battle_transition(),)
            if tornado_soft or aura_soft or fimbulvetr_soft:
                from guest_spell_soft_cold import tactical_extension as spell_scopes

                extensions += (spell_scopes(aura=aura_soft, fimbulvetr=fimbulvetr_soft),)
            elif forblaze_soft:
                from guest_forblaze_soft import tactical_extension as forblaze_scope

                extensions += (forblaze_scope(),)
            for words, hooks, preimages in extensions:
                for key, additions in (
                    ("code", words),
                    ("behavior_hooks", hooks),
                    ("behavior_preimages", preimages),
                ):
                    overlap = image[key].keys() & additions.keys()
                    assert not overlap, (key, [hex(address) for address in sorted(overlap)])
                    image[key].update(additions)
            if recruitment:
                assert image["code"][ring_site] == 0x2C000060
                image["code"][ring_site] = ring_hook
                for site, (expected, replacement) in charm_replacements.items():
                    assert image["code"][site] == expected
                    image["code"][site] = replacement
            for key, additions in zip(
                ("code", "item_hooks", "item_preimages"), dragon_breath_range.build()
            ):
                assert not image[key].keys() & additions.keys()
                image[key].update(additions)
            return image

        reservation_base = TACTICAL_BASE if knives else rings.VARIANTS_BASE
        if recruitment:
            reservation_base = min(TACTICAL_BASE, human_map.ARENA_BASE)
            if recruitment_full:
                reservation_base = min(
                    reservation_base, MAP_SHAPE_BASE, full_resources.MESH_EDITS, kurth_ending.BASE
                )
            # Keep the larger hook table below the motion data in both render modes.
            table_base = human_map.DATA_END if recruitment_full else recruitment_breath.TABLE_BASE
    else:
        factory, reservation_base = build, BASE
    result = bootstrap(
        localized=True,
        reservation_base=reservation_base,
        activation_entry=ENTRY,
        activation_factory=lambda: activation(
            shop=True,
            distribution=True,
            hunting=True,
            image_factory=factory,
            reservation_base=reservation_base,
            table_base=table_base,
        ),
    )
    if knives:
        layout, payload, _, _, _ = result
        if recruitment_full:
            assert human_map.DATA_END <= min(layout["tables"])
            assert max(layout["tables"]) + 4 <= full_resources.DECOMPRESS
        for address in range(TACTICAL_BASE, MAP_BUFFER_END, 4):
            assert payload[address] == address ^ TAG_XOR, (
                f"Tactical image overlaps map cache at {address:#010x}"
            )
    return result


def emit():
    import hashlib, json
    from pathlib import Path
    from build_playtest_bundle import groups
    from laguz_arena_reservation_lab import candidate as reserve
    import skills as refunds

    root = Path(__file__).resolve().parents[1]
    definitions, enabled = groups((root / "patches/experimental/tactical-pull/GFEJ01.ini").read_text())
    old = "$FE09 - Tactical Pull Pass and Laguz loader candidate"
    assert old in definitions and old in enabled
    del definitions[old]
    enabled.remove(old)
    b, img, low, hooks, digest = candidate()
    low = {**reserve(size=END - BASE), **low, **hooks}
    name = "$FE09 - Tactical Disarm Pull Pass and Laguz loader candidate"
    definitions[name] = [f"0x{a:08X}:dword:0x{v:08X}:0x{rom.u32(a):08X}" for a, v in sorted(low.items())]
    definitions[name] += [
        f"0x{a:08X}:dword:0x{v:08X}:0x{a ^ 0x4C475A31:08X}"
        for a, v in sorted(img.items())
        if v != (a ^ 0x4C475A31)
    ]
    enabled.append(name)
    replacement = refunds.build(extra_scrolls={21: 193, 97: 194}, skill_count=98)
    name = "$FE09 - Tactical refund infrastructure"
    assert name in definitions and name in enabled
    definitions[name] = [f"0x{a:08X}:dword:0x{v:08X}" for a, v in sorted(replacement.items())]
    for value, label in ((1, "ON"), (0, "OFF")):
        definitions[f"$FE09 - Disarm {label}"] = [f"0x{FLAG:08X}:dword:0x{value:08X}"]
    enabled.append("$FE09 - Disarm ON")
    from levelup_hp_floor import FLAG as hp_floor_flag
    from general_skill_books import FLAG as general_skill_flag
    from commander_after_action import FLAG as order_flag
    from chapter_bexp_preview import FLAG as bexp_preview_flag
    from shared_chapter_support import FLAG as support_flag
    from combat_skill_hud import FLAG as skill_hud_flag
    from boss_tuning import FLAG as boss_tuning_flag
    from radiant_masteries import FLAG as masteries_flag, action_tests as roar_action_tests
    from tactical_pull_animation import MOTION_FLAG

    for label, flag in (
        ("Commander after action", order_flag),
        ("Pull shove motion", MOTION_FLAG),
        ("General skill books", general_skill_flag),
        ("Level-up HP floor", hp_floor_flag),
        ("Chapter BEXP preview", bexp_preview_flag),
        ("Shared chapter support", support_flag),
        ("Combat skill HUD", skill_hud_flag),
        ("Boss tuning", boss_tuning_flag),
    ):
        assert rom.u32(flag) == 0 and flag not in low and flag not in img
        assert flag not in b["independent"]["dependencies"]
        for value, state in ((1, "ON"), (0, "OFF")):
            definitions[f"$FE09 - {label} {state}"] = [f"0x{flag:08X}:dword:0x{value:08X}"]
        enabled.append(f"$FE09 - {label} ON")
    assert rom.u32(masteries_flag) == 0 and masteries_flag not in low and masteries_flag not in img
    assert masteries_flag not in b["independent"]["dependencies"]
    for value, state, words in zip((1, 0), ("ON", "OFF"), roar_action_tests()):
        definitions[f"$FE09 - Radiant Dawn masteries {state}"] = [
            f"0x{a:08X}:dword:0x{v:08X}" for a, v in {masteries_flag: value, **words}.items()
        ]
    enabled.append("$FE09 - Radiant Dawn masteries ON")
    from class_capacity import build as class_capacity

    for state, words in zip(("ON", "OFF"), class_capacity(rom)):
        definitions[f"$FE09 - Class skill capacity {state}"] = [
            f"0x{a:08X}:dword:0x{v:08X}" for a, v in words.items()
        ]
    enabled.append("$FE09 - Class skill capacity ON")
    writes = {}
    for name in enabled:
        for line in definitions[name]:
            a = int(line.split(":")[0], 16)
            assert a not in writes or writes[a] == line, hex(a)
            writes[a] = line
    text = "# Unreleased isolated Disarm candidate. Cold boot required; prior savestates unsupported.\n[OnFrame]\n"
    text += "".join(name + "\n" + "\n".join(lines) + "\n" for name, lines in definitions.items())
    text += "[OnFrame_Enabled]\n" + "\n".join(enabled) + "\n"
    out = root / "patches/experimental/tactical-disarm"
    out.mkdir(exist_ok=True)
    (out / "GFEJ01.ini").write_text(text)
    meta = {
        "version": "tactical-disarm-candidate-2",
        "release": False,
        "base_version": (root / "VERSION").read_text().strip(),
        "sha256": hashlib.sha256(text.encode()).hexdigest(),
        "image_checksum": hex(digest),
        "reservation": [hex(BASE), hex(END)],
        "item_count": 194,
        "skill_id": 97,
        "disarm_flag": hex(FLAG),
        "enabled": enabled,
        "settlement": "Successful hit rolls floor(Skl/2); unequip after battle; current remaining rounds unchanged.",
        "validation": "PPC initialization/integrity and nondebug cold boot passed; native learn/refund/capacity checks, controlled-proc battle to Steal, ordinary soldier next-action reequipment, and learned-skill/refunded-scroll ordinary save cold roundtrips passed on candidate0; candidate2 changes help encoding only and its nondebug cold-boot glyph check passed. See docs/tactical-disarm-{coldboot,learning,battle-steal,save-roundtrip}.json.",
        "pending": [
            "final icon",
            "Brom later recruitment/recreation",
            "broader forecast cancellation/weapon switching RNG isolation",
            "combined regressions",
        ],
        "rollback": "Use a pre-194/pre-SID97 ordinary save with the previous patch. OFF disables proc and initial grant but retains skill/item metadata. No vanilla export yet.",
    }
    (out / "manifest.json").write_text(json.dumps(meta, indent=2) + "\n")
    return meta
