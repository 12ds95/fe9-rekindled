"""Undo duplicate UI projection only for the native unit silhouette composite.

The captured model is already in screen coordinates. Other uses of the shared
quad drawer, the 3D camera and UI layout must retain their original behavior.
"""

from weapon_preview import branch

SITES = (0x80058BB4, 0x80058BE8, 0x80058C1C, 0x80058C50)
ENTRY = 0x80004CB4
REGIONS = ((ENTRY, 0x80004CE0), (0x80004FAC, 0x80004FE0))
FLAG = 0x800041FC


def build():
    ops = [
        0x3D808000,
        0x818C3C20,
        0x3D604398,
        0x7C0C5800,
        ("bne", "store"),
        0x3D808000,
        0x818C41FC,
        0x2C0C0001,
        ("bne", "store"),
        0x81810124,
        0x3D608004,
        0x616BD1B0,
        0x7C0C5800,
        ("bne", "store"),
        0x3D808000,
        0xC0AC3C20,
        0xC0CC3C24,
        0xEC212828,
        0xEC2101B2,
        0xEC21282A,
        0xD0268000,
        0x4E800020,
    ]
    positions = [a for lo, hi in REGIONS for a in range(lo, hi - 4, 4)]
    assert len(ops) <= len(positions)
    words = {}
    for pc, op in zip(positions, ops):
        words[pc] = 0x40820000 | ((positions[-2] - pc) & 65535) if isinstance(op, tuple) else op
    for (_, hi), (lo, _) in zip(REGIONS, REGIONS[1:]):
        words[hi - 4] = branch(hi - 4, lo)
    words.update({a: branch(a, ENTRY, True) for a in SITES})
    return words


def verify_rom(rom):
    pre = {a: 0 for a in set(build()) - set(SITES) | {FLAG}}
    pre.update({a: 0xD0268000 for a in SITES})
    pre.update(
        {0x8005882C: 0x9421FEE0, 0x80058834: 0x90010124, 0x8004D1AC: branch(0x8004D1AC, 0x8005882C, True)}
    )
    for a, v in pre.items():
        assert rom.u32(a) == v, f"Silhouette preimage mismatch {a:08x}: {rom.u32(a):08x}"
    return pre


# Original hover panel rounds an easing camera position to whole EFB pixels.
# Retain its bounds/hitbox rounding, but draw using the unrounded projection.
HOVER_ORIGINAL = {
    0x800A5550: 0xEFE32028,
    0x800A5554: 0xEFC22028,
    0x800A5AE8: 0x90010084,
    0x800A5AEC: 0xEC201028,
    0x800A5AF4: 0x90610080,
    0x800A5AF8: 0xC8010080,
    0x800A5AFC: 0xEC401028,
}
# Frame/portrait uses a second translation derived from integer rect+44/+46.
# Keep its screen position in the same float space as text/status icons.
HOVER_SMOOTH = {
    0x800A5550: 0xC3E10048,
    0x800A5554: 0xC3C1004C,
    0x800A5AE8: 0xC0028FCC,
    0x800A5AEC: 0xEC3F0028,
    0x800A5AF4: 0xC0028FD0,
    0x800A5AF8: 0x60000000,
    0x800A5AFC: 0xEC5E0028,
}


def verify_hover(rom):
    for a, v in HOVER_ORIGINAL.items():
        assert rom.u32(a) == v, f"Hover preimage mismatch {a:08x}"
    return HOVER_ORIGINAL
