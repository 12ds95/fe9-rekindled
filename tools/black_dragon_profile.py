"""Generate the Chapter 31 recruitment profile."""

import hashlib

from black_dragon_recruitment import (
    ENDING_ROSTER_RETURNS,
    ENTRY_BONUSES,
    ENTRY_GAUGE,
    ENTRY_HP,
    ENTRY_ITEMS,
    ENTRY_LEVEL,
    ENTRY_SKILLS,
    GROWTHS,
    LEGACY_PERSON_SLOT,
    PERSON_SLOT,
    READ_ROSTER,
    RECRUIT_BOOT,
    UNIT_LOADED_SITE,
    build,
)
from black_dragon_recruitment_breath import CAST, NORMAL, CRITICAL, HOVER, MAP_ATLASES
from black_dragon_breath_impact import CRITICAL_TEXTURE, MAP_CRITICAL_NAME, MAP_HIT, MAP_NAME
from black_dragon_breath_item import ITEM_ID, KEYS, NAME as BREATH_NAME, WEAPON_NAME
import black_dragon_human_map as hood_map
import kurth_ending
from black_dragon_human_model import HOOD_DONOR, KURTHNAGA
from black_dragon_full_resources import MESH_EDITS
from black_dragon_map_appearance import SHAPE_BASE, SHAPE_END
from black_dragon_status_preview import DRAW_SITE, MATRIX_SITE, SCALE as STATUS_SCALE, SHIFT_X, SHIFT_Y
from build_playtest_bundle import groups
from charm_loader_seed import TAG_XOR
from laguz_arena_reservation_lab import candidate as reserve, rom
from laguz_strike_rules import KURTH
from tactical_disarm_image import END, TACTICAL_BASE, candidate


NAME = "$FE09 - Tactical and Laguz infrastructure"
RECRUITMENT = "$FE09 - Black dragon recruitment"
VERSION = "black-dragon-recruitment-lab43"


def generate(text, *, full_preview=True, switch=None):
    definitions, enabled = groups(text)
    if NAME not in definitions or "$FE09 - Black dragon map appearance ON" not in enabled:
        raise ValueError("The isolated Tactical profile must enable Black dragon map appearance.")
    arena = min(TACTICAL_BASE, hood_map.ARENA_BASE)
    if full_preview:
        arena = min(arena, SHAPE_BASE, MESH_EDITS, kurth_ending.BASE)
    compiled, payload, low, hooks, checksum = candidate(
        swords=True, knives=True, recruitment=True, recruitment_full=full_preview
    )
    entry = reserve(size=END - arena) | low | hooks
    with_recruitment = [f"0x{a:08X}:dword:0x{v:08X}:0x{rom.u32(a):08X}" for a, v in sorted(entry.items())]
    with_recruitment += [
        f"0x{a:08X}:dword:0x{v:08X}:0x{a ^ TAG_XOR:08X}"
        for a, v in sorted(payload.items())
        if v != a ^ TAG_XOR
    ]
    variant = None
    if switch is None:
        replacement = with_recruitment
    else:
        stock = definitions[NAME]
        common = set(stock).intersection(with_recruitment)
        variant = f"{RECRUITMENT} {'ON' if switch else 'OFF'}"
        replacement = [line for line in stock if line in common]
        replacement.extend(
            [
                f"{RECRUITMENT} OFF",
                *(line for line in stock if line not in common),
                f"{RECRUITMENT} ON",
                *(line for line in with_recruitment if line not in common),
            ]
        )

    # Keep all unrelated enabled groups and settings at their original values.
    import chinese_prompts as prompts
    if prompts.NAME in definitions:
        before = definitions[prompts.NAME]
        assert before == prompts.rows(prompts.NO_RECRUIT_BASE)
        after = prompts.rows(prompts.BASE) if switch is None else prompts.full_rows()
        text = text.replace('\n'.join([prompts.NAME, *before]), '\n'.join([prompts.NAME, *after]), 1)
        assert groups(text)[0][prompts.NAME] == after
    lines = text.splitlines(keepends=True)
    start = next(i for i, line in enumerate(lines) if line.strip() == NAME)
    end = next(i for i in range(start + 1, len(lines)) if lines[i].startswith(("$", "[")))
    lines[start + 1 : end] = [line + "\n" for line in replacement]
    if variant is not None:
        enabled_start = lines.index("[OnFrame_Enabled]\n")
        enabled_tactical = lines.index(f"{NAME}\n", enabled_start)
        lines.insert(enabled_tactical + 1, variant + "\n")
    result = "".join(lines)
    _, recruitment_hooks, _, ring_adapter = build()
    assert recruitment_hooks.items() <= compiled["independent"]["behavior_hooks"].items()
    manifest = {
        "version": VERSION if full_preview else VERSION + "-map-only",
        "profile": "isolated Tactical only",
        "reservation": f"{arena:#010x}",
        "payload_checksum": f"{checksum:#010x}",
        "ini_sha256": hashlib.sha256(result.encode()).hexdigest(),
        "hooks": {f"{a:#010x}": f"{v:#010x}" for a, v in recruitment_hooks.items()},
        "map_breath": {"cast": hex(CAST), "normal": hex(NORMAL), "critical": hex(CRITICAL)},
        "map_impact": {
            "hook": hex(MAP_HIT),
            "normal": MAP_NAME[1],
            "critical": MAP_CRITICAL_NAME[1],
            "critical_texture": hex(CRITICAL_TEXTURE),
        },
        "natural_weapon": {"id": ITEM_ID, "key": KEYS[0], "name": BREATH_NAME, "range": [1, 2]},
        "map_hover": hex(HOVER),
        "map_atlases": hex(MAP_ATLASES),
        "human_map": {
            "model": hood_map.MODEL,
            "pack": hood_map.PATH,
            "motions": f"{HOOD_DONOR} walk and wait, {KURTHNAGA} combat",
            "garment": f"{HOOD_DONOR}/pack.cmp",
            "loader": hex(hood_map.PACK),
        },
        "status_preview": {
            "scale": STATUS_SCALE,
            "shift": [SHIFT_X, SHIFT_Y],
            "hooks": {
                hex(site): hex(compiled["independent"]["behavior_hooks"][site])
                for site in (MATRIX_SITE, DRAW_SITE)
            },
        },
        "ring_adapter": {f"{ring_adapter[0]:#010x}": f"{ring_adapter[1]:#010x}"},
        "entry": {
            "level": ENTRY_LEVEL,
            "experience": 0,
            "transformed_hp": ENTRY_HP,
            "gauge": ENTRY_GAUGE,
            "bonuses": ENTRY_BONUSES,
            "growths": GROWTHS,
            "items": ENTRY_ITEMS,
            "skills": ENTRY_SKILLS,
            "strike": {"rank": "B", "progress": KURTH.initial},
        },
        "selected_index": 4,
        "stock_skip_index": 3,
        "person": {
            "id": PERSON_SLOT,
            "legacy_id": LEGACY_PERSON_SLOT,
            "data_init": hex(RECRUIT_BOOT),
            "presentation_unit": hex(UNIT_LOADED_SITE),
        },
        "roster_load": {
            "presentation_reset": hex(READ_ROSTER),
            "farewell_retains_selection_at": [hex(pc) for pc in ENDING_ROSTER_RETURNS],
        },
        "infrastructure_sha256": hashlib.sha256("\n".join(with_recruitment).encode()).hexdigest(),
    }
    if variant is not None:
        manifest["recruitment_switch"] = {
            "enabled": variant,
            "baseline_sha256": hashlib.sha256("\n".join(stock).encode()).hexdigest(),
            "requires_cold_boot": True,
        }
    if full_preview:
        import black_dragon_full_human as hood
        import black_dragon_full_resources as full
        from black_dragon_framing import (
            CLIMB_END,
            CLIMB_SCALE,
            CLIMB_START,
            CLIMB_VERTICAL,
            FRAME_SITE,
            PROJECT_SITE,
            PROJECTION_SITES,
            SCALE,
        )

        manifest["rank_card"] = {
            "range": [hex(kurth_ending.BASE), hex(kurth_ending.LIMIT)],
            "name": "クルトナーガ",
            "hooks": {hex(a): hex(v) for a, v in kurth_ending.build()[1].items()},
            "texture_sha256": hashlib.sha256(kurth_ending.texture()).hexdigest(),
        }
        manifest["rank_card"]["source"] = "fe09"
        manifest["beast_map_vertices"] = [hex(SHAPE_BASE), hex(SHAPE_END)]
        manifest["full_battle"] = {
            name: hex(getattr(full, name))
            for name in ("START", "LOADED", "SCENE_END", "MAP_RETURN", "STATE", "PACK")
        }
        manifest["full_battle"]["weapon_descriptor"] = f"xwp/{WEAPON_NAME}.dbx"
        manifest["full_battle"]["retreat_clip"] = "red1_ded_no.ga"
        manifest["full_battle"]["critical_framing"] = {
            "projection": hex(PROJECT_SITE),
            "projection_restores": [hex(site) for site in PROJECTION_SITES[1:]],
            "animation_frame": hex(FRAME_SITE),
            "start": CLIMB_START,
            "end": CLIMB_END,
            "scale": SCALE,
            "climb_scale": CLIMB_SCALE,
            "vertical_offset": CLIMB_VERTICAL,
        }
        manifest["human_full"] = {
            "model": hood.MODEL,
            "pack": hood.PACK_PATH,
            "texture": hood.TEXTURE_PATH,
            "motions": list(hood.MOTIONS),
            "root_scale": hood.ROOT_SCALE,
            "root_locator": hood.ROOT_LOCATOR,
            "model_scale": hood.MODEL_SCALE,
            "defender_selector": hex(full.DEFENDER_MODEL),
            "pack_exists": hex(full.PACK_EXISTS),
            "dbx_table": hex(hood.DBX_TABLE),
        }
    from native_layout import check_text
    check_text(result)
    return result, manifest
