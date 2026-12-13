"""Two recolored variants in unused tiles of the GFEJ01 skill atlas."""

import struct

from dragon_mastery import IRE_ICON
from laguz_item_reference_audit import files
from laguz_transform_lab import branch, rom
from patch_ppc import PPC
from rom_patch import Gcz

DISARM_ICON = 96
LOAD_SITE, ENTRY, PIXELS = 0x80059F88, 0x817CFE60, 0x817D0000
ATLAS, PATH = 0x802EE450, "window/icon.tpl"
IMPACT, WEAPON_BREAK = 32, 16
PITCH, TILE, STRIPE = 1024, 32, 128
EMPTY = 85


def palette_color(word):
    if word & 0x8000:
        return tuple((word >> shift & 31) * 255 // 31 for shift in (10, 5, 0)) + (255,)
    return tuple((word >> shift & 15) * 17 for shift in (8, 4, 0)) + ((word >> 12 & 7) * 255 // 7,)


def source_icons():
    disc = Gcz(rom.WIDE)
    try:
        offset, size = next((offset, size) for name, offset, size in files(disc) if name == PATH)
        raw = disc.read(offset, size)
    finally:
        disc.f.close()
    assert struct.unpack_from(">3I", raw) == (0x0020AF30, 2, 12)
    header, palette = struct.unpack_from(">2I", raw, 20)
    height, width, fmt, data = struct.unpack_from(">HHII", raw, header)
    count, _, _, palette_format, colors = struct.unpack_from(">HBBII", raw, palette)
    assert (height, width, fmt, count, palette_format) == (96, PITCH, 9, 214, 2)
    rgb = [palette_color(w) for (w,) in struct.iter_unpack(">H", raw[colors : colors + 2 * count])]

    def tile(icon):
        x, y = (icon - 1) % 32, (icon - 1) // 32
        start = data + y * TILE * width + x * STRIPE
        return b"".join(
            raw[start + r * 4 * width : start + r * 4 * width + STRIPE] for r in range(TILE // 4)
        )

    for icon in (IRE_ICON, DISARM_ICON):
        assert tile(icon) == bytes([EMPTY]) * (TILE * TILE)
    return rgb, tile(IMPACT), tile(WEAPON_BREAK)


def tiles():
    palette, impact, weapon_break = source_icons()
    red = {0: (58, 8, 16), 83: (58, 8, 16), 196: (123, 16, 33), 209: (164, 33, 41), 207: (213, 57, 57)}
    green = {
        15: (24, 49, 29),
        10: (32, 72, 36),
        11: (49, 106, 49),
        190: (41, 98, 24),
        176: (57, 156, 33),
        157: (90, 205, 49),
        161: (139, 230, 74),
        130: (189, 246, 123),
    }

    def recolor(tile, targets):
        swap = {
            source: min(
                (i for i, p in enumerate(palette) if p[3] == palette[source][3]),
                key=lambda i: sum((a - b) ** 2 for a, b in zip(palette[i], target)),
            )
            for source, target in targets.items()
        }
        return tile.translate(bytes(swap.get(i, i) for i in range(256)))

    return (recolor(impact, red), recolor(weapon_break, green))


def build():
    original = 0x7FC3F378  # mr r3,r30, after the original atlas bind
    assert rom.u32(LOAD_SITE) == original
    c = PPC(ENTRY, PIXELS)
    c.load_address(12, ATLAS)
    c.cmpw(30, 12)
    c.j(0x40820000, "native")
    c.lwz(11, 30, 0)
    c.cmp(11, 0)
    c.j(0x41820000, "native")
    c.lwz(10, 11, 4)
    c.cmp(10, 2)
    c.j(0x40820000, "native")
    c.lwz(11, 11, 8)
    c.lwz(11, 11, 8)  # second TPL descriptor
    c.lwz(10, 11, 0)
    c.load_address(12, 0x00600400)  # h=96, w=1024
    c.cmpw(10, 12)
    c.j(0x40820000, "native")
    c.lwz(10, 11, 4)
    c.cmp(10, 9)  # CI8, native palette and texture handles are reused
    c.j(0x40820000, "native")
    c.lwz(11, 11, 8)
    # At y=64 the unsigned offset exceeds an addi immediate.
    c.load_address(12, TILE * 2 * PITCH + ((IRE_ICON - 1) % 32) * STRIPE)
    c.add(11, 11, 12)
    c.load_address(8, PIXELS)
    c.addi(9, 8, TILE * TILE)
    c.li(12, TILE // 4)
    c.label("stripe")
    c.li(10, 0)
    c.li(0, STRIPE // 4)
    c.e(0x7C0903A6)  # mtctr r0
    c.label("pair")
    c.x(23, 0, 8, 10)  # lwzx
    c.x(151, 0, 11, 10)  # stwx
    c.x(23, 0, 9, 10)
    c.addi(7, 10, STRIPE)
    c.x(151, 0, 11, 7)
    c.addi(10, 10, 4)
    c.j(0x42000000, "pair")
    for offset in range(0, STRIPE * 2, 32):
        c.li(7, offset)
        c.x(86, 0, 11, 7)  # dcbf
    c.addi(8, 8, STRIPE)
    c.addi(9, 9, STRIPE)
    c.addi(11, 11, PITCH * 4)
    c.d(13, 12, 12, -1)  # addic.
    c.j(0x40820000, "stripe")
    c.e(0x7C0004AC)  # sync before the native GPU texture bind
    c.label("native")
    c.e(original)
    c.tail(LOAD_SITE + 4)
    words = c.finish()
    words.update({PIXELS + i * 4: v for i, (v,) in enumerate(struct.iter_unpack(">I", b"".join(tiles())))})
    return words, {LOAD_SITE: branch(LOAD_SITE, ENTRY)}, {LOAD_SITE: original}
