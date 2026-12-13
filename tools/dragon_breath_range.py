"""Extend native dragon breath range and the map plume's forward reach."""

from laguz_transform_lab import branch, rom
from patch_ppc import PPC

FLAG = 0x800043C8
SITE = 0x80019CA0
ENTRY = 0x817DC0A8
WHITE_BREATH, RED_BREATH = 69, 70
MAP_SCALE_SITE, NATIVE_CONCAT = 0x80052824, 0x801FC97C
MAP_SCALE_ENTRY, MAP_SCALE_END = 0x817D5C48, 0x817D5D7C
MAP_LAUNCH_SITE, MAP_LAUNCH_TAIL = 0x80097440, 0x80097568
MAP_LAUNCH_ENTRY, MAP_LAUNCH_END = 0x817D56F4, 0x817D5740
EQ, NE, GT, GE = 0x41820000, 0x40820000, 0x41810000, 0x40800000


def build():
    original = 0x981E001E  # stb r0,0x1e(r30), in the native ItemData parser
    assert rom.u32(SITE) == original and rom.u32(FLAG) == 0
    c = PPC(ENTRY, 0x817DC100)
    c.cmp(0, 1)  # Native maximum range already loaded into r0.
    c.j(0x40820000, "store")
    c.load_address(4, FLAG)  # r4 is scratch until the next native call.
    c.lwz(4, 4, 0)
    c.cmp(4, 1)
    c.j(0x40820000, "store")
    c.lhz(4, 30, 0x0E)  # Item ID populated earlier in the same loop.
    c.cmp(4, WHITE_BREATH)
    c.j(0x41820000, "extend")
    c.cmp(4, RED_BREATH)
    c.j(0x40820000, "store")
    c.label("extend")
    c.li(0, 2)
    c.label("store")
    c.e(original)
    c.tail(SITE + 4)
    return c.finish(), {SITE: branch(SITE, ENTRY)}, {SITE: original}


def map_launch():
    from black_dragon_breath_item import ITEM_ID as BLACK_BREATH

    original = 0x807D0038  # lwz r3,0x38(r29)
    assert rom.u32(MAP_LAUNCH_SITE) == original
    c = PPC(MAP_LAUNCH_ENTRY, MAP_LAUNCH_END)
    c.e(original)
    # The dragon critical clip can emit another launch marker after this
    # action has consumed its last strike. Keep the native animation tail.
    c.lbz(0, 29, 0x41)
    c.x(954, 0, 0, 0, rc=True)  # extsb. r0,r0
    c.j(GT, "launch")
    c.lwz(12, 3, 0)
    c.cmp(12, 0)
    c.j(EQ, "launch")
    c.lwz(12, 12, 0x28C)
    c.cmp(12, 0)
    c.j(EQ, "launch")
    c.lhz(12, 12, 0x0E)
    for breath in (WHITE_BREATH, RED_BREATH, BLACK_BREATH):
        c.cmp(12, breath)
        c.j(EQ, "finish_animation")
    c.label("launch")
    c.tail(MAP_LAUNCH_SITE + 4)
    c.label("finish_animation")
    c.tail(MAP_LAUNCH_TAIL)
    return (
        c.finish(),
        {MAP_LAUNCH_SITE: branch(MAP_LAUNCH_SITE, MAP_LAUNCH_ENTRY)},
        {MAP_LAUNCH_SITE: original},
    )


def map_plume(entry=MAP_SCALE_ENTRY, end=MAP_SCALE_END, *, black_breath=False):
    """Stretch the native fixed plume along local Z for a two-tile strike."""
    original = branch(MAP_SCALE_SITE, NATIVE_CONCAT, True)
    assert rom.u32(MAP_SCALE_SITE) == original
    c = PPC(entry, end)
    c.lwz(11, 30, 0x30)  # effect instance; r3/r4/r5 are the matrix operands
    c.lwz(0, 11, 8)
    c.andi(0, 0, 0x200)  # the native map projectile sets this on creation
    c.j(EQ, "native")
    c.lwz(12, 11, 0x2C)
    c.lwz(12, 12, 0)
    c.lwz(0, 12, 0)
    c.load_address(6, 0x4549445F)  # EID_
    c.cmpw(0, 6)
    c.j(NE, "native")
    c.lwz(0, 12, 4)
    c.load_address(6, 0x42524541)  # BREA
    c.cmpw(0, 6)
    c.j(NE, "native")
    c.lwz(0, 12, 8)
    c.load_address(6, 0x54485748)  # THWH, white breath
    c.cmpw(0, 6)
    c.j(NE, "red")
    c.lwz(0, 12, 12)
    c.load_address(6, 0x49544500)  # ITE\0, excludes the separate impact asset
    c.cmpw(0, 6)
    c.j(NE, "native")
    c.jmp("distance")
    c.label("red")
    if black_breath:
        c.load_address(6, 0x5448534D)  # THSM, private black breath
        c.cmpw(0, 6)
        c.j(NE, "native_red")
        c.lwz(0, 12, 12)
        c.load_address(6, 0x4F4B4500)  # OKE\0
        c.cmpw(0, 6)
        c.j(NE, "native")
        c.jmp("distance")
        c.label("native_red")
    c.load_address(6, 0x54485245)  # THRE, red breath
    c.cmpw(0, 6)
    c.j(NE, "native")
    c.lhz(0, 12, 12)
    c.d(10, 0, 0, 0x4400)  # D\0
    c.j(NE, "native")
    c.label("distance")
    c.load_address(12, FLAG)
    c.lwz(0, 12, 0)
    c.cmp(0, 1)
    c.j(NE, "native")
    c.lwz(7, 11, 0x34)  # native emitter and receiver battle-unit copies
    c.lwz(8, 11, 0x30)
    c.cmp(7, 0)
    c.j(EQ, "native")
    c.cmp(8, 0)
    c.j(EQ, "native")
    for register, field in ((9, 0x19E), (10, 0x19F)):
        c.lbz(register, 7, field)
        c.lbz(0, 8, field)
        c.sub(register, register, 0)
        c.cmp(register, 0)
        c.j(GE, f"positive_{register}")
        c.d(8, register, register, 0)  # subfic: take the absolute difference
        c.label(f"positive_{register}")
    c.add(0, 9, 10)
    c.cmp(0, 2)
    c.j(NE, "native")
    c.d(15, 6, 0, 0x4000)  # straight two-tile shot, scale 2.0
    c.cmp(9, 1)
    c.j(NE, "factor")
    c.load_address(6, 0x3FB504F3)  # diagonal, scale sqrt(2)
    c.label("factor")
    c.stw(6, 1, 0x18)  # the renderer's temporary position vector is unused here
    c.d(48, 1, 1, 0x18)
    for offset in (8, 0x18, 0x28):  # Z column of the native rotation matrix
        c.d(48, 0, 4, offset)
        c.e(0xEC000072)  # fmuls f0,f0,f1
        c.d(52, 0, 4, offset)
    c.label("native")
    c.tail(NATIVE_CONCAT)
    return (c.finish(), {MAP_SCALE_SITE: branch(MAP_SCALE_SITE, entry, True)}, {MAP_SCALE_SITE: original})
