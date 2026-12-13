"""Pixel-aligned Strike heading for the native xinfo status panel."""

import struct

from laguz_transform_lab import rom
from patch_ppc import PPC

PALETTE, PIXELS, PALETTE_END = 0x817D93A0, 0x817D93E0, 0x817D9600
DRAW, DRAW_END = 0x817DB200, 0x817DB2D4
WIDTH, HEIGHT = 40, 24
HEADING_X, RANK_X = PIXELS + WIDTH * HEIGHT // 2, PIXELS + WIDTH * HEIGHT // 2 + 4
# Panel texture 25: the effectiveness heading occupies native rows 86..104.
# This patch receives f31 = panel x + 63 and f30 = panel y.
HEADING_OFFSET, RANK_OFFSET = 36, 81  # panel columns at x=99 and x=144
ORIGIN_Y = 85
INK = (65, 52, 8, 255)

# Newly rasterized 本武, fit against the xinfo.tpl labels. One hex digit per
# texel, with transparent padding; independent of the build machine's fonts.
MASK = (
    "0000000000000000000000000000000000000000",
    "000000002a94000000000000001105a830000000",
    "000000002fe300000000000002dc25fc4b500000",
    "000000002fd000001000276668bb74fa0bf40000",
    "000000001fd00008d2000000000004fa04f40000",
    "017666668fe6667deb122222222225fb24fd3000",
    "00211113fff5121001056555554557fc56675000",
    "00000008ffd80000000000002b9302fc00000000",
    "0000001effc87000000005532fe202fd00000000",
    "0000008f9ed2e30000000cf72fc021ee10000000",
    "000002fc1ed09e2000000bf22fc4f9cf30000000",
    "00000bf30fd01fd400000bf22fd666af60000000",
    "00008f502fd105ff81000bf22fc0005fa0001000",
    "0005f4000fd0679ffd600bf22fc0002fe2016000",
    "004d43656fe6ef7afd300bf21fc0021af9067000",
    "049102324fe32220a5000bf33fe9a824ff4c5000",
    "020000001fd0000000069dfeffc82000affe1000",
    "000000002fe100000009fffd830000002eff6000",
    "000000002ff100000005e7300000000003df9000",
    "000000001a900000000250000000000000261000",
    "0000000000000000000000000000000000000000",
    "0000000000000000000000000000000000000000",
    "0000000000000000000000000000000000000000",
    "0000000000000000000000000000000000000000",
)


def texture():
    assert len(MASK) == HEIGHT and all(len(row) == WIDTH for row in MASK)
    texels = bytearray()
    for y in range(0, HEIGHT, 8):
        for x in range(0, WIDTH, 8):
            for row in MASK[y : y + 8]:
                texels.extend(bytes.fromhex(row[x : x + 8]))
    return bytes(texels)


def build():
    # Native TPL binding uses absolute pointers and magic 0x0020AF31.
    raw = struct.pack(
        ">5IHH6If4Bff",
        0x0020AF31,
        1,
        PALETTE + 12,
        PALETTE + 20,
        0,
        HEIGHT,
        WIDTH,
        0,
        PIXELS,
        0,
        0,
        1,
        1,
        0.0,
        0,
        0,
        0,
        1,
        ORIGIN_Y,
        ORIGIN_Y + HEIGHT,
    )
    assert len(raw) == PIXELS - PALETTE and PIXELS % 32 == 0
    raw += texture()
    raw += struct.pack(">2f", HEADING_OFFSET, RANK_OFFSET)
    assert PALETTE + len(raw) <= PALETTE_END
    words = {PALETTE + index * 4: value for index, (value,) in enumerate(struct.iter_unpack(">I", raw))}
    for offset, value in ((-0x7710, 0), (-0x76CC, 0x42200000), (-0x765C, 0x41C00000)):
        assert rom.u32(0x8036E520 + offset) == value

    c = PPC(DRAW, DRAW_END)
    c.enter()
    c.call(0x8000A228)
    c.load_address(3, PALETTE)
    c.li(4, 0)
    c.li(5, 0x11)  # same texture modulation as the xinfo panel
    c.call(0x80009F60)
    c.call(0x8000A218)
    c.li(3, 1)
    c.call(0x80007898)
    c.d(48, 1, 2, -0x7710)
    c.call(0x80007870)

    c.load_address(12, PALETTE)
    c.d(48, 0, 12, HEADING_X - PALETTE)
    c.e(0xEC3F002A)  # fadds f1,f31,f0
    c.d(48, 0, 12, 56)
    c.e(0xEC5E002A)  # fadds f2,f30,f0
    c.d(48, 3, 2, -0x7710)
    c.e(0xFC801890)  # fmr f4,f3
    c.call(0x80007838)
    c.load_address(12, PALETTE)
    c.d(48, 0, 12, HEADING_X - PALETTE)
    c.e(0xEC3F002A)
    c.d(48, 0, 12, 60)
    c.e(0xEC5E002A)
    c.d(48, 3, 2, -0x76CC)
    c.e(0xEC21182A)  # fadds f1,f1,f3
    c.d(48, 4, 2, -0x765C)
    c.call(0x80007818)
    for reg, channel in enumerate(INK, 3):
        c.li(reg, channel)
    c.call(0x800076AC)
    c.call(0x800075D8)
    c.call(0x80007884)

    # Prepare the original untextured font material for the rank and progress.
    c.call(0x8000A228)
    c.li(3, 0)
    c.li(4, 0x13)
    c.call(0x8000A144)
    c.leave(returns=False)
    c.tail(0x8000A218)
    words.update(c.finish())
    return words
