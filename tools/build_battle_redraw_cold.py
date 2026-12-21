"""Build an isolated cold-boot redraw variant from a matching Tactical profile."""

from hashlib import sha256

from build_playtest_bundle import groups
from charm_loader_seed import TAG_XOR
from guest_battle_effect_guard import COLD_FLAG, COLD_GROUP, ENTRY, SITE
import guest_battle_pipeline_marker as battle_prewarm
from guest_forblaze_soft import COLD_FLAG as SOFT_FLAG, COLD_GROUP as SOFT_GROUP
from guest_forblaze_soft import EMITTER, ENTRY as SOFT_ENTRY, REDRAW_CODE
from guest_spell_soft_cold import (
    AURA_FLAG,
    AURA_GROUP,
    FIMBULVETR_FLAG,
    FIMBULVETR_GROUP,
    WIND_FLAG,
    WIND_GROUP,
)
from laguz_arena_reservation_lab import candidate as reserve, rom
from tactical_disarm_image import END, candidate

INFRASTRUCTURE = "$FE09 - Tactical and Laguz infrastructure"
RECRUIT_ON = "$FE09 - Black dragon recruitment ON"
RECRUIT_OFF = "$FE09 - Black dragon recruitment OFF"
SWITCH = f"${COLD_GROUP}"
SWITCH_WRITE = f"0x{COLD_FLAG:08X}:dword:0x00000001:0x00000000"
SOFT_SWITCH = f"${SOFT_GROUP}"
SOFT_WRITE = f"0x{SOFT_FLAG:08X}:dword:0x00000001:0x00000000"
WIND_SWITCH = f"${WIND_GROUP}"
WIND_WRITE = f"0x{WIND_FLAG:08X}:dword:0x00000001:0x00000000"
AURA_SWITCH = f"${AURA_GROUP}"
AURA_WRITE = f"0x{AURA_FLAG:08X}:dword:0x00000001:0x00000000"
FIMBULVETR_SWITCH = f"${FIMBULVETR_GROUP}"
FIMBULVETR_WRITE = f"0x{FIMBULVETR_FLAG:08X}:dword:0x00000001:0x00000000"


def compiled_rows(
    *, recruitment, redraw, forblaze=False, tornado=False, aura=False, fimbulvetr=False, prewarm=False
):
    image, payload, code, hooks, checksum = candidate(
        swords=True,
        knives=True,
        recruitment=recruitment,
        recruitment_full=recruitment,
        battle_redraw=redraw,
        forblaze_soft=forblaze,
        tornado_soft=tornado,
        aura_soft=aura,
        fimbulvetr_soft=fimbulvetr,
        battle_prewarm=prewarm,
    )
    # The authenticated image includes every reserved word, including Kurth's
    # ending card below the mesh edits. Match the loader for either variant.
    arena = min(payload)
    assert len(payload) * 4 == END - arena and max(payload) == END - 4
    low = reserve(size=END - arena) | code | hooks
    assert COLD_FLAG not in low and COLD_FLAG not in payload
    assert COLD_FLAG not in image["independent"]["dependencies"]
    assert (SITE in image["independent"]["behavior_hooks"]) == redraw
    if prewarm:
        flag = battle_prewarm.COLD_FLAG
        assert battle_prewarm.SITE in image["independent"]["behavior_hooks"]
        assert flag not in low and flag not in payload
        assert flag not in image["independent"]["dependencies"]
    if forblaze or tornado or aura or fimbulvetr:
        assert {SOFT_ENTRY, EMITTER} <= image["independent"]["behavior_hooks"].keys()
        feature_flags = {SOFT_FLAG}
        if tornado or aura or fimbulvetr:
            feature_flags.add(WIND_FLAG)
        if aura:
            feature_flags.add(AURA_FLAG)
        if fimbulvetr:
            feature_flags.add(FIMBULVETR_FLAG)
        for flag in feature_flags:
            assert flag not in low and flag not in payload
            assert flag not in image["independent"]["dependencies"]
    words = {f"0x{a:08X}:dword:0x{w:08X}:0x{rom.u32(a):08X}" for a, w in low.items()}
    words.update(
        f"0x{a:08X}:dword:0x{w:08X}:0x{a ^ TAG_XOR:08X}" for a, w in payload.items() if w != a ^ TAG_XOR
    )
    return words, checksum


def generate(
    text,
    *,
    enabled=False,
    forblaze=None,
    tornado=None,
    aura=None,
    fimbulvetr=None,
    prewarm=None,
    redraw_with_recruitment=True,
):
    definitions, selected = groups(text)
    variants = {RECRUIT_ON: True, RECRUIT_OFF: False}
    (active,) = set(selected) & variants.keys()
    assert INFRASTRUCTURE in selected
    switches = {SWITCH: SWITCH_WRITE}
    feature_flags = {COLD_FLAG}
    feature_sites = {SITE}
    spell_scopes = any(value is not None for value in (forblaze, tornado, aura, fimbulvetr))
    shared_scopes = any(value is not None for value in (tornado, aura, fimbulvetr))
    if spell_scopes:
        switches[SOFT_SWITCH] = SOFT_WRITE
        feature_flags.add(SOFT_FLAG)
        feature_sites.update((SOFT_ENTRY, EMITTER))
    if shared_scopes:
        switches[WIND_SWITCH] = WIND_WRITE
        feature_flags.add(WIND_FLAG)
    if aura is not None:
        switches[AURA_SWITCH] = AURA_WRITE
        feature_flags.add(AURA_FLAG)
    if fimbulvetr is not None:
        switches[FIMBULVETR_SWITCH] = FIMBULVETR_WRITE
        feature_flags.add(FIMBULVETR_FLAG)
    prewarm_switch = f"${battle_prewarm.COLD_GROUP}"
    if prewarm is not None:
        switches[prewarm_switch] = f"0x{battle_prewarm.COLD_FLAG:08X}:dword:0x00000001:0x00000000"
        feature_flags.add(battle_prewarm.COLD_FLAG)
        feature_sites.add(battle_prewarm.SITE)
    assert not switches.keys() & definitions.keys()
    for name, rows in definitions.items():
        addresses = {int(row.split(":")[0], 16) for row in rows}
        assert not addresses & feature_flags, name
        if name not in (INFRASTRUCTURE, RECRUIT_ON, RECRUIT_OFF):
            assert not addresses & feature_sites, name
    modified = {}
    checksums = {}
    for name, recruitment in variants.items():
        base, before = compiled_rows(recruitment=recruitment, redraw=False)
        assert set(definitions[INFRASTRUCTURE] + definitions[name]) == base, name
        if recruitment and not redraw_with_recruitment:
            modified[name] = base
            checksums[name] = {"original": hex(before), "redraw": hex(before)}
            continue
        modified[name], after = compiled_rows(
            recruitment=recruitment,
            redraw=True,
            forblaze=forblaze is not None,
            tornado=tornado is not None,
            aura=aura is not None,
            fimbulvetr=fimbulvetr is not None,
            prewarm=prewarm is not None,
        )
        checksums[name] = {"original": hex(before), "redraw": hex(after)}
    shared = modified[RECRUIT_ON] & modified[RECRUIT_OFF]
    replacements = {INFRASTRUCTURE: shared, **{name: rows - shared for name, rows in modified.items()}}

    tail_start = min(
        text.index(section) for section in ("[OnFrame_Disabled]", "[OnFrame_Enabled]") if section in text
    )
    output = []
    replacing = False
    for line in text[:tail_start].splitlines(keepends=True):
        name = line.strip()
        if line.startswith(("$", "[")):
            replacing = name in replacements
            output.append(line)
            if replacing:
                output.extend(f"{row}\n" for row in sorted(replacements[name]))
        elif not replacing:
            output.append(line)
    output.extend(f"{group}\n{row}\n\n" for group, row in switches.items())
    tail = text[tail_start:]
    activate = [
        group
        for group, on in (
            (SWITCH, enabled),
            (SOFT_SWITCH, forblaze),
            (WIND_SWITCH, tornado),
            (AURA_SWITCH, aura),
            (FIMBULVETR_SWITCH, fimbulvetr),
            (prewarm_switch, prewarm),
        )
        if on
    ]
    if activate:
        section = "[OnFrame_Enabled]\n"
        assert tail.count(section) == 1
        tail = tail.replace(section, section + "".join(f"{group}\n" for group in activate), 1)
    result = "".join(output) + tail
    new_definitions, new_selected = groups(result)
    for name, rows in modified.items():
        assert set(new_definitions[INFRASTRUCTURE] + new_definitions[name]) == rows
    assert all(new_definitions[k] == v for k, v in definitions.items() if k not in replacements)
    assert set(new_selected) == set(selected) | set(activate)
    manifest = {
        "version": "lab2",
        "game_id": "GFEJ01",
        "group": COLD_GROUP,
        "enabled": enabled,
        "cold_boot_required": True,
        "hook": hex(SITE),
        "entry": hex(ENTRY),
        "flag": hex(COLD_FLAG),
        "original_tactical_checksum": checksums[active]["original"],
        "tactical_checksum": checksums[active]["redraw"],
        "tactical_variants": checksums,
        "sha256": sha256(result.encode()).hexdigest(),
    }
    if spell_scopes:
        manifest["forblaze"] = {
            "group": SOFT_GROUP,
            "enabled": bool(forblaze),
            "flag": hex(SOFT_FLAG),
            "code_base": hex(REDRAW_CODE),
            "hooks": [hex(SOFT_ENTRY), hex(EMITTER)],
        }
    if shared_scopes:
        manifest["tornado"] = {
            "group": WIND_GROUP,
            "enabled": bool(tornado),
            "flag": hex(WIND_FLAG),
            "code_base": hex(REDRAW_CODE),
            "hooks": [hex(SOFT_ENTRY), hex(EMITTER)],
        }
    if aura is not None:
        manifest["aura"] = {
            "group": AURA_GROUP,
            "enabled": aura,
            "flag": hex(AURA_FLAG),
            "code_base": hex(REDRAW_CODE),
            "hooks": [hex(SOFT_ENTRY), hex(EMITTER)],
        }
    if fimbulvetr is not None:
        manifest["fimbulvetr"] = {
            "group": FIMBULVETR_GROUP,
            "enabled": fimbulvetr,
            "flag": hex(FIMBULVETR_FLAG),
            "code_base": hex(REDRAW_CODE),
            "hooks": [hex(SOFT_ENTRY), hex(EMITTER)],
        }
    if prewarm is not None:
        manifest["battle_prewarm"] = {
            "group": battle_prewarm.COLD_GROUP,
            "enabled": prewarm,
            "flag": hex(battle_prewarm.COLD_FLAG),
            "hook": hex(battle_prewarm.SITE),
            "entry": hex(battle_prewarm.ENTRY),
            "fifo_marker": hex(battle_prewarm.BP_PACKET),
            "dolphin_option": "MetalFE09BattleReplayPrewarm",
        }
    from native_layout import check_text
    check_text(result)
    return result, manifest
