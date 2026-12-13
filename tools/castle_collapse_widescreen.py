"""Fit the collapse and finale illustrations to the widescreen frame."""

import struct

from laguz_transform_lab import rom
from patch_ppc import PPC

SITE = 0x80108448
NATIVE_RECT = 0x80007790
ENTRY, CONSTANTS, END = 0x817D5A00, 0x817D5DC0, 0x817D5E18
FINALE_ENTRY, FINALE_END = 0x817D1200, 0x817D1300
FLAG = 0x800038F8
FINALE_FLAG = 0x80005624
CHAPTER = 0x8032E798
WIDE_SENTINEL = 0x80003C20
RESOURCES = ("s/r01", "s/s11", "s/t21")
FINALE_RESOURCE = "s/y8m"

# The baked UI projection uses a 608-wide framebuffer. Use its full-bleed
# boundaries plus a little overdraw so the scripted shake can still move.
LEFT, RIGHT, TOP, BOTTOM = -102.0, 710.0, 0.0, 480.0
MIN_WIDTH, MIN_HEIGHT = 832.0, 496.0


def build():
    c = PPC(ENTRY, 0x817D5C48)

    c.load_address(12, FLAG)
    c.lwz(0, 12, 0)
    c.cmp(0, 1)
    c.j(0x40820000, "native")
    c.load_address(12, WIDE_SENTINEL)
    c.lwz(0, 12, 0)
    c.load_address(11, 0x43980000)  # 304.0 in the baked widescreen projection
    c.cmpw(0, 11)
    c.j(0x40820000, "native")
    c.load_address(12, CHAPTER)
    c.lbz(0, 12, 0)
    c.cmp(0, 29)
    c.j(0x40820000, "native")
    c.lwz(12, 30, 8)
    c.cmp(12, 0)
    c.j(0x41820000, "native")
    c.lhz(0, 12, 4)
    c.cmp(0, 0x3100)
    c.j(0x40820000, "native")
    c.lwz(0, 12, 0)
    for resource in RESOURCES:
        c.load_address(11, int.from_bytes(resource[:4].encode("ascii"), "big"))
        c.cmpw(0, 11)
        c.j(0x41820000, "fit")
    c.label("native")
    c.tail(SITE)

    def arithmetic(operation, target, first, second):
        # In the single-precision A form, only fmuls uses the frC operand.
        shift = 6 if operation == 25 else 11
        c.e(59 << 26 | target << 21 | first << 16 | second << shift | operation << 1)

    def compare(first, second):
        c.e(0xFC000000 | first << 16 | second << 11)  # fcmpu cr0

    def load_float(register, offset):
        c.d(48, register, 12, offset * 4)

    c.label("fit")
    c.load_address(12, CONSTANTS)
    load_float(0, 0)
    arithmetic(20, 5, 3, 1)  # Width
    arithmetic(20, 6, 4, 2)  # Height
    compare(5, 0)
    c.j(0x40810000, "native")
    compare(6, 0)
    c.j(0x40810000, "native")
    # The event's pan, zoom and shake live in the parent sprite matrix.
    # Fit in screen coordinates, then return to local coordinates.
    c.lwz(10, 13, -0x7C60)
    for offset in (0x64, 0x70):  # Off-diagonal X/Y terms
        c.d(48, 8, 10, offset)
        compare(8, 0)
        c.j(0x40820000, "native")
    for scale in (0x60, 0x74):
        c.d(48, 8, 10, scale)
        compare(8, 0)
        c.j(0x40810000, "native")
    axes = ((1, 3, 5, 4, 0x60, 0x6C), (2, 4, 6, 7, 0x74, 0x7C))
    for start, finish, extent, bound, scale, translation in axes:
        c.d(48, 8, 10, scale)
        c.d(48, 9, 10, translation)
        arithmetic(25, extent, extent, 8)
        arithmetic(25, start, start, 8)
        arithmetic(21, start, start, 9)

    load_float(7, 1)
    load_float(8, 2)
    load_float(9, 3)
    for extent in (5, 6):
        arithmetic(18, 8, 8, extent)
        compare(8, 7)
        c.j(0x40810000, f"next_{extent}")
        c.e(0xFCE04090)  # fmr f7,f8
        c.label(f"next_{extent}")
        c.e(0xFD004890)  # fmr f8,f9

    # The wide paintings can still pan between their original left and right
    # endpoints. Map the travel to the smaller margin of the wider viewport.
    load_float(8, 10)
    arithmetic(20, 10, 5, 8)
    load_float(8, 11)
    compare(10, 8)
    c.j(0x40810000, "center_1")
    arithmetic(25, 5, 5, 7)
    load_float(8, 6)
    load_float(9, 5)
    arithmetic(20, 8, 8, 9)
    arithmetic(20, 8, 5, 8)
    arithmetic(18, 8, 8, 10)
    arithmetic(25, 1, 1, 8)
    arithmetic(21, 1, 1, 9)
    c.jmp("clamp_1")

    for start, finish, extent, bound, scale, translation in axes:
        # Apply the same zoom to both axes about the center of the view.
        c.label(f"center_{start}")
        load_float(8, bound)
        arithmetic(20, start, start, 8)
        arithmetic(25, start, start, 7)
        arithmetic(21, start, start, 8)
        arithmetic(25, extent, extent, 7)
        # Keep the scripted position while the image covers the visible area.
        c.label(f"clamp_{start}")
        load_float(8, bound + 1)
        compare(start, 8)
        c.j(0x40810000, f"cover_far_{start}")
        c.e(0xFC004090 | start << 21)  # fmr start,f8
        c.label(f"cover_far_{start}")
        load_float(8, bound + 2)
        arithmetic(20, 8, 8, extent)
        compare(start, 8)
        c.j(0x40800000, f"finish_{start}")
        c.e(0xFC004090 | start << 21)
        c.label(f"finish_{start}")
        arithmetic(21, finish, start, extent)
        c.d(48, 8, 10, scale)
        c.d(48, 9, 10, translation)
        for value in (start, finish):
            arithmetic(20, value, value, 9)
            arithmetic(18, value, value, 8)

    # Use the native sprite fields but skip the baked 608-wide X-only stretch.
    for address in range(NATIVE_RECT, NATIVE_RECT + 12, 4):
        c.e(rom.u32(address))
    for register, offset in enumerate((0x10, 0x14, 0x20, 0x24), 1):
        c.d(52, register, 3, offset)
    c.tail(SITE + 4)

    words = c.finish()
    constants = (
        0.0,
        1.0,
        MIN_WIDTH,
        MIN_HEIGHT,
        (LEFT + RIGHT) / 2,
        LEFT,
        RIGHT,
        (TOP + BOTTOM) / 2,
        TOP,
        BOTTOM,
        608.0,
        32.0,
    )
    for i, value in enumerate(constants):
        words[CONSTANTS + 4 * i] = int.from_bytes(struct.pack(">f", value), "big")
    assert all(ENTRY <= address < END for address in words)
    return words | finale_selector(c.labels["fit"])


def finale_selector(fit):
    assert rom.u32(FINALE_FLAG) == 0
    c = PPC(FINALE_ENTRY, FINALE_END)
    c.load_address(12, CHAPTER)
    c.lbz(0, 12, 0)
    c.cmp(0, 31)
    c.j(0x40820000, "collapse")
    c.load_address(12, FINALE_FLAG)
    c.lwz(0, 12, 0)
    c.cmp(0, 1)
    c.j(0x40820000, "collapse")
    c.load_address(12, WIDE_SENTINEL)
    c.lwz(0, 12, 0)
    c.load_address(11, 0x43980000)
    c.cmpw(0, 11)
    c.j(0x40820000, "collapse")
    c.lwz(12, 30, 8)
    c.cmp(12, 0)
    c.j(0x41820000, "collapse")
    c.lhz(0, 12, 4)
    c.cmp(0, int.from_bytes(FINALE_RESOURCE[4:].encode("ascii") + b"\0", "big"))
    c.j(0x40820000, "collapse")
    c.lwz(0, 12, 0)
    c.load_address(11, int.from_bytes(FINALE_RESOURCE[:4].encode("ascii"), "big"))
    c.cmpw(0, 11)
    c.j(0x40820000, "collapse")
    c.tail(fit)
    c.label("collapse")
    c.tail(ENTRY)
    return c.finish()
