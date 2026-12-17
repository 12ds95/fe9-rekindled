"""Shape Marcia's closed lash on both CN palettes and cover the static iris."""

from patch_ppc import PPC, branch

GROUP = "$FE09 - Marcia blink"
# Reserved by the full Tactical loader between support replay and its hook tables.
# Empty bytes in .rodata can be real camera vectors, even when fully aligned.
START, END = 0x816DDD40, 0x816DE000
# The SDK BSS list stops at the zero length at 0x800055E4 (800033C0).
FLAG = 0x800055E8
# First word of the third CI8 tile row, unique among all 4347 Face images.
SMALL, LARGE = 0xA1AF8A8E, 0x91957D75
SITES = ((0x8007941C, 0x80079420, 30), (0x8007A02C, 0x8007A034, 29))
FLIP = 0x540007FF

# Two bottom CI8 scanlines. Only the first 12 pixels can intersect the lash.
# Tiled 8x4 ordering means that the last four columns use a second GX block.
OFFSETS = (208, 212, 216, 220, 240, 248)
LASH = {
    SMALL: (0xF2C9B7C5, 0xBBBBC5C7, 0xB7C9FCFC, 0xCACAFCFC, 0x04D0BBA4, 0x04C4C5AB),
    LARGE: (0xFA02A39D, 0x9D9DA6A8, 0xA39C6969, 0xABAA6969, 0x06C29D94, 0x06A3A694),
}
# Exact dev178 footprints for old states. Never clear a region unconditionally.
# Each tuple holds consecutive words, including references to the old caves.
LEGACY = {
    0x800055EC: (
        0x816A0010,
        0x916900F0,
        0x816A0014,
        0x916900F8,
        0x4826BFFC,
    ),
    0x8007941C: (
        0x481F81A5,
        0x7D9E6378,
    ),
    0x80079490: (0x481FAB11,),
    0x80079558: (0x481E85F1,),
    0x8007960C: (0x481E853D,),
    0x8007A02C: (0x481F7595,),
    0x8007A034: (0x7D9D6378,),
    0x8007A05C: (0x481F9F51,),
    0x8007A140: (0x481E7A31,),
    0x8007A210: (0x481E7961,),
    0x80261B48: (
        0x2C1E0012,
        0x40820008,
        0xC082806C,
        0x4BDA5CC4,
    ),
    0x80261B70: (
        0x2C1D0012,
        0x40820008,
        0xC082806C,
        0x4BDA5C9C,
    ),
    0x802622F8: (
        0xFA02A39D,
        0x9D9DA6A8,
        0xA39C6969,
        0xABAA6969,
        0x06C29D94,
        0x06A3A694,
    ),
    0x802715C0: (
        0x81830000,
        0x6D8B0010,
        0x280B0010,
        0x558C843E,
        0x40820028,
        0x81230008,
        0x81690080,
        0x6D6AA1AF,
        0x280A8A8E,
        0x41822544,
        0x6D6A9195,
        0x280A7D75,
        0x40820008,
        0x48002540,
        0x540007FF,
        0x4E800020,
    ),
    0x80272E38: (
        0xF2C9B7C5,
        0xBBBBC5C7,
        0xB7C9FCFC,
        0xCACAFCFC,
        0x04D0BBA4,
        0x04C4C5AB,
    ),
    0x80273B28: (
        0x3D408027,
        0x614A2E38,
        0x48009BF8,
        0x3D408026,
        0x614A22F8,
        0x48009BEC,
    ),
    0x80273FA0: (
        0x2C1E0012,
        0x41820010,
        0x48000020,
        0x2C1D0012,
        0x40820018,
        0x806D83A0,
        0xC0030028,
        0xC0228160,
        0xEC00082A,
        0xD0030028,
        0x4BD96250,
    ),
    0x8027D728: (
        0x39800012,
        0x816A0000,
        0x916900D0,
        0x816A0004,
        0x916900D4,
        0x4800080C,
    ),
    0x8027DF48: (
        0x816A0008,
        0x916900D8,
        0x816A000C,
        0x916900DC,
        0x4BD87694,
    ),
}


def enabled(c, skip):
    c.load_address(12, FLAG)
    c.lwz(12, 12, 0)
    c.cmp(12, 1)
    c.j(0x40820000, skip)


def extension():
    """Publish the hooks only after validating the complete reserved image."""
    c = PPC(START, END)
    hooks, pre = {}, {}
    for _, load, rd in SITES:
        # The native flip executes first. Branch back without touching LR.
        hooks[load] = branch(load, c.pc)
        pre[load] = 0xA0030000 | (rd << 21)
        done = f"done{rd}"
        c.lhz(rd, 3, 0)
        enabled(c, done)
        c.cmp(rd, 16)
        c.j(0x40820000, done)
        c.lhz(12, 3, 2)
        c.cmp(12, 16)
        c.j(0x40820000, done)
        c.lwz(9, 3, 8)
        c.lwz(11, 9, 128)
        for sig in (SMALL, LARGE):
            nxt = f"next{rd}_{sig}"
            c.load_address(10, sig)
            c.cmpw(11, 10)
            c.j(0x40820000, nxt)
            for offset, value in zip(OFFSETS, LASH[sig], strict=True):
                c.load_address(10, value)
                c.stw(10, 9, offset)
            c.li(rd, 18)
            c.jmp(done)
            c.label(nxt)
        c.label(done)
        c.cmp(0, 0)
        c.tail(load + 4)

    for rd, depth, calls in (
        (30, 0x80079490, (0x80079558, 0x8007960C)),
        (29, 0x8007A05C, (0x8007A140, 0x8007A210)),
    ):
        for sites, target in (((depth,), 0x8000A218), (calls, 0x80007818)):
            for site in sites:
                hooks[site] = branch(site, c.pc, True)
                pre[site] = branch(site, target, True)
            draw = f"draw{rd}_{target}"
            enabled(c, draw)
            c.cmp(rd, 18)
            c.j(0x40820000, draw)
            if sites == calls:
                c.d(48, 4, 2, -0x7F94)
            else:
                c.lwz(3, 13, -0x7C60)
                c.d(48, 0, 3, 0x28)
                c.d(48, 1, 2, -0x7EA0)
                c.e(0xEC00082A)
                c.d(52, 0, 3, 0x28)
            c.label(draw)
            c.tail(target)
    return c.finish(), hooks, pre


def recovery(rom):
    # The shake destructor copied the first three lash words to the map
    # camera. Only undo those exact residues, never freeze live shake offsets.
    for addr, words in LEGACY.items():
        for i, old in enumerate(words):
            a = addr + i * 4
            yield a, rom.u32(a), old
    for i, old in enumerate(LEGACY[0x80272E38][:3]):
        yield 0x802C8420 + 4 * i, 0, old


def add(definitions, enabled_groups, rom):
    _, hooks, pre = extension()
    if rom.u32(FLAG) != 0 or any(rom.u32(a) != v for a, v in pre.items()):
        raise ValueError("Unexpected Marcia draw preimage")
    cleanup = []
    for a, value, old in recovery(rom):
        assert old and hooks.get(a) != old
        cleanup.append(f"0x{a:08X}:dword:0x{value:08X}:0x{old:08X}")
    for state, index in (("ON", 1), ("OFF", 0)):
        definitions[f"{GROUP} {state}"] = [
            f"0x{FLAG:08X}:dword:0x{index:08X}:0x{1 - index:08X}",
            *cleanup,
        ]
    enabled_groups.append(GROUP + " ON")
