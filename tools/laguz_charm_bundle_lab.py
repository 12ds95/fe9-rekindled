"""Isolated charm code bundle for the verified cold-boot reservation.
No approved item ID or release installer; item_id is mandatory and test-only.
Do not emit unconditional OnFrame writes into possibly unreserved old savestates.
"""

from pathlib import Path
from laguz_charm_core_lab import (
    build,
    build_beast_eligibility,
    build_event_adapter,
    build_attack_menu_gate,
    build_counter_damage,
    build_post_skill_damage_hook,
    build_simple_forecast_hook,
    build_range_weapon_gate,
    build_ai_attack_gate,
)
from laguz_arena_reservation_lab import rom

VERSION = "charm-core-lab4"
BASE = 0x817E2440
END = 0x817E6440
ROOT = Path(__file__).resolve().parents[1]


def branch(src, dst, link=False):
    assert src % 4 == dst % 4 == 0 and -0x2000000 <= dst - src < 0x2000000
    return 0x48000000 | ((dst - src) & 0x3FFFFFC) | int(link)


def bundle(item_id):
    words, labels = build(BASE, item_id)
    entries = {"core": BASE, "find": labels["find"], "eligible": 0x817E3100}

    def add(name, builder, *args):
        addr = (max(words) + 4 + 31) & ~31
        new = builder(addr, *args)
        assert not set(new) & set(words)
        entries[name] = addr
        words.update(new)

    add("battle", build_event_adapter, BASE, "battle")
    add("turn", build_event_adapter, BASE, "turn")
    add("attack", build_attack_menu_gate, entries["eligible"], 0x80077578)
    add("gamble", build_attack_menu_gate, entries["eligible"], 0x8007721C)
    add("damage", build_counter_damage, entries["eligible"])
    add("post_skill", build_post_skill_damage_hook, entries["damage"])
    add("simple_forecast", build_simple_forecast_hook, entries["damage"])
    add("move_attack_range", build_range_weapon_gate, entries["eligible"])
    add("ai_attack", build_ai_attack_gate, entries["eligible"])
    identity = build_beast_eligibility(entries["eligible"])
    assert not set(identity) & set(words)
    words.update(identity)
    hooks = {
        0x80025DE0: branch(0x80025DE0, entries["battle"], True),
        0x80025E80: branch(0x80025E80, entries["battle"], True),
        0x800AC4B4: branch(0x800AC4B4, entries["turn"], True),
        0x802833B4: entries["attack"],
        0x8028330C: entries["gamble"],
        0x801A3CC8: branch(0x801A3CC8, entries["post_skill"]),
        0x8002F370: branch(0x8002F370, entries["simple_forecast"]),
        0x800A8C4C: branch(0x800A8C4C, entries["move_attack_range"], True),
        0x800F9554: branch(0x800F9554, entries["ai_attack"], True),
    }
    pre = {
        0x80025DE0: branch(0x80025DE0, 0x8003B328, True),
        0x80025E80: branch(0x80025E80, 0x8003B328, True),
        0x800AC4B4: branch(0x800AC4B4, 0x8003B24C, True),
        0x802833B4: 0x80077578,
        0x8028330C: 0x8007721C,
        0x801A3CC8: 0x7FE3FB78,
        0x8002F370: 0x7C670078,
        0x800A8C4C: branch(0x800A8C4C, 0x80091900, True),
        0x800F9554: branch(0x800F9554, 0x800F90B8, True),
    }
    for a, w in pre.items():
        assert rom.u32(a) == w, hex(a)
    assert all(BASE <= a < END for a in words)
    from laguz_transform_lab import occupied
    from half_shift_menu import candidate as half_candidate
    from laguz_healing_lab import build as healing

    existing = occupied() | set(half_candidate(True)) | set(healing()[1])
    assert not set(hooks) & existing, "Conflicting existing module hook"
    # Leave global native gauge routine intact: HUD calls it on temporary copies.
    assert 0x8003B328 not in hooks
    return words, hooks, pre, entries
