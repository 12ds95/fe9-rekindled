"""Cold-boot Pass candidate composed with the existing192 Laguz image.

No implicit installation. Uses only gaps checked against the complete image,
including activation tables; does not increase or resize the existing arena.
"""

from laguz_transform_lab import branch, rom
from charm_independent_image import build as base_image
from tactical_pass_scroll import build as scroll
from tactical_pass_path import (
    build as path,
    build_unit_adapter,
    PLAYER_SITES,
    SOLVER,
    ROUTE_SITES,
    ROUTE_ENTRY,
)

TABLE = 0x817E3CC0  # Standalone Pass table: leave room for route hooks.
FLAG = 0x80003ED4
DATA = 0x817E3C00
REGIONS = ((0x817E5B58, 0x817E5D00), (0x817E53F4, 0x817E5600), (0x817E6250, 0x817E6300))


def relocate(words, regions):
    """Relocate a branch-only PPC routine, preserving relative external calls.

    Caller must not embed absolute pointers to code labels in the routine.
    Each bank reserves one branch for fallthrough to the next bank.
    """
    positions = [a for lo, hi in regions for a in range(lo, hi - 4, 4)]
    assert len(words) <= len(positions)
    assert list(words) == list(range(min(words), max(words) + 4, 4))
    mapping = dict(zip(words, positions))
    result = {}
    for address, value in words.items():
        dest = mapping[address]
        if value >> 26 in (16, 18):
            assert not value & 2, "Absolute branch requires separate relocation"
            mask = 0xFFFC if value >> 26 == 16 else 0x3FFFFFC
            sign = (mask + 4) // 2
            delta = value & mask
            if delta & sign:
                delta -= 2 * sign
            target = mapping.get(address + delta, address + delta)
            assert -sign <= target - dest < sign
            value = (value & ~mask) | ((target - dest) & mask)
        result[dest] = value
    for (_, hi), (lo, _) in zip(regions, regions[1:]):
        if hi - 8 in result:
            result[hi - 4] = branch(hi - 4, lo)
    return result


def build(**kwargs):
    b = base_image(**kwargs, tactical_pass=True)
    code, raw, _ = scroll(0x806B0000, DATA, allocation_count=b["item_count"])
    extra = relocate(code, REGIONS)
    extra.update({DATA + i: int.from_bytes(raw[i : i + 4], "big") for i in range(0, len(raw), 4)})
    extra.update(path(0x817E5DE0))
    from tactical_pass_recruit import build as recruit, PREIMAGE, SITE

    recruitment, recruitment_hooks = recruit(FLAG)
    assert not extra.keys() & recruitment.keys()
    extra.update(recruitment)
    assert SITE not in b["behavior_hooks"]
    b["behavior_hooks"].update(recruitment_hooks)
    b["behavior_preimages"][SITE] = PREIMAGE
    for site, unit in PLAYER_SITES.items():
        entry = 0x817E5E60 if unit == 29 else 0x817E5EE0
        adapter = build_unit_adapter(entry, 0x817E5DE0, unit, FLAG)
        assert not extra.keys() & adapter.keys()
        extra.update(adapter)
        assert site not in b["behavior_hooks"]
        assert rom.u32(site) == branch(site, SOLVER, True)
        b["behavior_hooks"][site] = branch(site, entry, True)
        b["behavior_preimages"][site] = rom.u32(site)
    route = build_unit_adapter(ROUTE_ENTRY, 0x817E5DE0, None, FLAG)
    assert not extra.keys() & route.keys()
    extra.update(route)
    for site in ROUTE_SITES:
        assert site not in b["behavior_hooks"] and rom.u32(site) == branch(site, SOLVER, True)
        b["behavior_hooks"][site] = branch(site, ROUTE_ENTRY, True)
        b["behavior_preimages"][site] = rom.u32(site)
    assert not b["code"].keys() & extra.keys()
    b["code"].update(extra)
    assert rom.u32(FLAG) == 0
    assert FLAG not in b["dependencies"] and FLAG not in b["behavior_hooks"]
    return b


def candidate():
    from charm_independent_loader import activation, ENTRY
    from charm_loader_bootstrap import build as bootstrap

    return bootstrap(
        localized=True,
        activation_factory=lambda: activation(
            shop=True, distribution=True, hunting=True, image_factory=build, table_base=TABLE
        ),
        activation_entry=ENTRY,
    )


def emit():
    import hashlib, json
    from pathlib import Path
    from build_playtest_bundle import groups
    from charm_loader_seed import tag
    from laguz_arena_reservation_lab import candidate as reserve
    import skills

    root = Path(__file__).resolve().parents[1]
    definitions, enabled = groups((root / "patches/playtest/GFEJ01.ini").read_text())
    old = "$FE09 - Laguz charm and exhaustion"
    assert old in definitions and old in enabled
    del definitions[old]
    enabled.remove(old)
    b, contents, low, hooks, digest = candidate()
    low = {**reserve(), **low, **hooks}
    name = "$FE09 - Tactical Pass and Laguz loader candidate"
    definitions[name] = [f"0x{a:08X}:dword:0x{v:08X}:0x{rom.u32(a):08X}" for a, v in sorted(low.items())]
    definitions[name] += [
        f"0x{a:08X}:dword:0x{v:08X}:0x{tag(a):08X}" for a, v in sorted(contents.items()) if v != tag(a)
    ]
    enabled.append(name)
    native_refunds = set(skills.build())
    new_refunds = skills.build(extra_scrolls={21: 193})
    assert not new_refunds.keys() & low.keys()
    for name, lines in definitions.items():
        definitions[name] = [line for line in lines if int(line.split(":")[0], 16) not in native_refunds]
    definitions["$FE09 - Tactical refund infrastructure"] = [
        f"0x{a:08X}:dword:0x{v:08X}" for a, v in sorted(new_refunds.items())
    ]
    enabled.append("$FE09 - Tactical refund infrastructure")
    for value, label in ((1, "ON"), (0, "OFF")):
        definitions[f"$FE09 - Pass {label}"] = [f"0x{FLAG:08X}:dword:0x{value:08X}"]
    enabled.append("$FE09 - Pass ON")
    writes = {}
    for name in enabled:
        for line in definitions[name]:
            address = int(line.split(":")[0], 16)
            assert address not in writes or writes[address] == line, hex(address)
            writes[address] = line
    text = "# Isolated Pass candidate; cold boot only. Items190-193 require this loader.\n[OnFrame]\n"
    text += "".join(name + "\n" + "\n".join(lines) + "\n" for name, lines in definitions.items())
    text += "[OnFrame_Enabled]\n" + "\n".join(enabled) + "\n"
    out = root / "patches/experimental/tactical-pass"
    out.mkdir(exist_ok=True)
    (out / "GFEJ01.ini").write_text(text)
    manifest = {
        "version": "tactical-pass-candidate-1",
        "base_version": (root / "VERSION").read_text().strip(),
        "sha256": hashlib.sha256(text.encode()).hexdigest(),
        "image_checksum": hex(digest),
        "item_count": b["independent"]["item_count"],
        "pass_flag": hex(FLAG),
        "enabled": enabled,
        "release": False,
        "validation": "See docs/tactical-pass-coldboot.json for isolated cold boot, native learning/refund and ordinary-save roundtrip; not full Pass acceptance.",
        "initial_skill": {
            "Volke": "SID21 on native new-unit construction only",
            "Sothe": "unchanged; Blossom15 plus Pass15 exceeds Thief20",
        },
        "pending": [
            "other movement callers",
            "final icon",
            "193-aware rollback tooling",
            "combined map release regression",
        ],
        "rollback": "Use pre-193 saves with the previous loader; Pass OFF disables traversal but retains item/skill metadata and refunds.",
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    return manifest
