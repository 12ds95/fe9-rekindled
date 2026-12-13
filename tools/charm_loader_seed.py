"""Experimental PPC seed stage for the guarded charm loader.
Emits a seed-only cold-boot hook/INI, never installs it or activates charm.
Runs after pool setup, before publishing any charm hook.
Bounds and a completely zero reservation are necessary, not a complete release
guard: dependency verification and payload validation/activation remain separate.
"""

from laguz_charm_bundle_lab import BASE, END
from laguz_arena_reservation_lab import ARENA_HI, POOL_HI

TAG_XOR = 0x4C475A31


def tag(address):
    assert BASE <= address < END and address % 4 == 0
    return address ^ TAG_XOR


def build(entry):
    assert entry % 4 == 0 and not BASE <= entry < END
    words = {}
    labels = {}
    fix = []
    pc = entry

    def e(w):
        nonlocal pc
        words[pc] = w
        pc += 4

    def label(n):
        labels[n] = pc

    def jump(op, n):
        fix.append((pc, op, n))
        e(0)

    def const(r, v):
        e(0x3C000000 | (r << 21) | (v >> 16))
        e(0x60000000 | (r << 21) | (r << 16) | (v & 65535))

    # Leaf: volatile r3-r7 and CR0 only. No stack, CTR, LR or nonvolatile changes.
    const(4, BASE)
    const(5, END)
    for address in (ARENA_HI, POOL_HI):
        const(6, address)
        e(0x80E60000)
        e(0x7C072040)
        jump(0x40820000, "reject")
    e(0x7C862378)  # mr r6,r4
    label("scan")
    e(0x80E60000)
    e(0x2C070000)
    jump(0x40820000, "reject")
    e(0x38C60004)
    e(0x7C062840)
    jump(0x41800000, "scan")
    # No writes occurred until the entire region passed validation.
    e(0x7C862378)
    label("seed")
    e(0x6CC70000 | (TAG_XOR >> 16))
    e(0x68E70000 | (TAG_XOR & 65535))
    e(0x90E60000)
    e(0x38C60004)
    e(0x7C062840)
    jump(0x41800000, "seed")
    e(0x38600001)
    e(0x4E800020)
    label("reject")
    e(0x38600000)
    e(0x4E800020)
    for a, op, n in fix:
        words[a] = op | ((labels[n] - a) & 0xFFFC)
    assert not any(BASE <= a < END for a in words)
    return words


SITE = 0x800C32E0
REGIONS = tuple(
    (a, a + 32)
    for a in (0x800034E0, 0x800035E0, 0x800049E0, 0x80004CE0, 0x80004DE0, 0x80004EE0, 0x80004FE0)
)


def candidate():
    """Checked padding + native pool-init epilogue. Seeds only, never hooks charm."""
    from laguz_transform_lab import occupied, branch
    from half_shift_menu import candidate as half
    from laguz_healing_lab import build as healing
    from laguz_arena_reservation_lab import candidate as arena, rom
    from laguz_charm_item_init_lab import build as item

    used = (
        occupied()
        | set(half(True))
        | set(healing()[0])
        | set(healing()[1])
        | set(arena())
        | set(item()[0])
        | set(item()[1])
    )
    origin = 0x80610000
    # Preserve the native epilogue return value and stack; seed's status is internal.
    prefix = [
        0x9421FFE0,
        0x90610008,
        branch(origin + 8, origin + 32, True),
        0x80610008,
        0x38210020,
        0x80010014,
        branch(origin + 24, SITE + 4),
        0x60000000,
    ]
    source = {origin + i * 4: w for i, w in enumerate(prefix)}
    source.update(build(origin + 32))
    positions = [a for lo, hi in REGIONS for a in range(lo, hi - 4, 4)]
    assert len(source) <= len(positions)
    mapping = dict(zip(sorted(source), positions))
    words = {}
    for a, w in source.items():
        dest = mapping[a]
        if w >> 26 in (16, 18):
            mask = 0xFFFC if w >> 26 == 16 else 0x3FFFFFC
            delta = w & mask
            sign = (mask + 4) // 2
            if delta & sign:
                delta -= sign * 2
            target = a + delta
            target = mapping.get(target, target)
            assert w >> 26 == 18 or -32768 <= target - dest < 32768
            w = (w & ~mask) | ((target - dest) & mask)
        words[dest] = w
    for (lo, hi), (nxt, _) in zip(REGIONS, REGIONS[1:]):
        if hi - 8 in words:
            words[hi - 4] = branch(hi - 4, nxt)
    for a in words:
        assert a not in used and rom.u32(a) == 0, hex(a)
    # These are DOL padding, not the exception-template tails used by item-init.
    # The first region follows the native memcpy leaf return. Remaining pages
    # are original zero pages shared with existing, explicitly excluded modules.
    assert rom.u32(0x800034A8) == 0x4E800020
    assert rom.u32(0x800035AC) == 0x48001E34  # terminal branch to native handler
    for lo, hi in REGIONS[2:]:
        assert all(rom.u32(a) == 0 for a in range(lo & ~255, hi, 4))
    assert rom.u32(SITE) == 0x80010014
    words[SITE] = branch(SITE, REGIONS[0][0])
    return words


def emit():
    import json, hashlib
    from pathlib import Path
    from laguz_arena_reservation_lab import rom

    words = candidate()
    # Same-address comparands protect unknown code. This does not activate payload.
    ini = "# ISOLATED cold boot seed only; requires arena-reservation-lab0.\n"
    ini += "# No charm payload or charm hooks. Disable and cold boot to roll back.\n[OnFrame]\n$FE9 Lab charm loader seed\n"
    ini += "".join(f"0x{a:08X}:dword:0x{v:08X}:0x{rom.u32(a):08X}\n" for a, v in sorted(words.items()))
    out = Path(__file__).resolve().parents[1] / "patches/experimental"
    (out / "laguz-charm-seed-lab0.ini").write_text(ini)
    data = {
        "version": "charm-seed-lab0",
        "release_enabled": False,
        "scope": "Seed stage only; no payload installation or charm activation",
        "requires": "arena-reservation-lab0 cold boot",
        "tag_xor": hex(TAG_XOR),
        "reservation": [hex(BASE), hex(END)],
        "code": {hex(a): hex(v) for a, v in words.items()},
        "preimages": {hex(a): hex(rom.u32(a)) for a in words},
        "ini_sha256": hashlib.sha256(ini.encode()).hexdigest(),
        "validation": "PPC emulator and isolated Dolphin cold-boot seed checks; see docs/laguz-charm-seed-coldboot-evidence.json",
        "remaining": [
            "payload dependency verification",
            "conditional payload loading",
            "complete payload validation and activation",
            "old-savestate live rejection",
            "full gameplay cold boot and rollback",
        ],
    }
    (out / "laguz-charm-seed-lab0.json").write_text(json.dumps(data, indent=2) + "\n")
    return data
