"""Align the shared 3D weapon-preview viewport and scissor with widescreen UI.

One verified call site; global GX, the enclosing 2D frame and the native viewport
restore call remain unchanged. Uses the baked local-scissor adapter.
"""

SITE, NATIVE, ADAPTER = 0x8018E150, 0x8021F7A0, 0x80003F00
ENTRY = 0x800049AC
REGIONS = ((0x800049AC, 0x800049E0), (0x80004DA8, 0x80004DE0), (0x80004EAC, 0x80004ED8))
FLAG, FACTOR = 0x80004ED8, 0x80004EDC


def branch(a, b, link=False):
    assert (b - a) % 4 == 0 and -0x2000000 <= b - a < 0x2000000
    return 0x48000000 | ((b - a) & 0x3FFFFFC) | int(link)


def build():
    # Logical instruction list, relocated into verified padding tails.
    ops = [
        0x3D808000,
        0x800C3C20,
        0x3D604398,
        0x7C005800,
        ("bne", "native"),
        0x800C4ED8,
        0x2C000001,
        ("bne", "native"),
        0x9421FFF0,
        0x7C0802A6,
        0x90010014,
        0xC00C3C20,  # f0 = 304
        0xEC210028,  # f1 -= f0
        0xC0EC4EDC,  # f7 = .75
        0xEC2101F2,  # f1 *= f7
        0xEC21002A,  # f1 += f0
        0xEC6301F2,  # f3 *= f7; y,height,depth unchanged
        ("bl", NATIVE),
        0x7F83E378,
        0x7F64DB78,
        0x7FC5F378,
        0x7FA6EB78,  # original x,y,w,h in r28,27,30,29
        ("bl", ADAPTER),  # same mapping, outward integer rounding
        0x80010014,
        0x7C0803A6,
        0x38210010,
        0x4E800020,
        ("b", NATIVE),
    ]
    positions = [a for lo, hi in REGIONS for a in range(lo, hi - 4, 4)]
    assert len(ops) <= len(positions)
    labels = {"native": positions[len(ops) - 1]}
    words = {}
    for pc, op in zip(positions, ops):
        if isinstance(op, tuple):
            kind, target = op
            target = labels.get(target, target)
            words[pc] = (
                (0x40820000 | ((target - pc) & 65535))
                if kind == "bne"
                else branch(pc, target, kind == "bl")
            )
        else:
            words[pc] = op
    for (_, hi), (lo, _) in zip(REGIONS, REGIONS[1:]):
        if hi - 8 in words:
            words[hi - 4] = branch(hi - 4, lo)
    words[FACTOR] = 0x3F400000
    words[SITE] = branch(SITE, ENTRY, True)
    return words


def verify_rom(rom):
    import portrait

    portrait.verify_rom(rom)  # validates every word of the baked adapter
    pre = {a: 0 for a in set(build()) - {SITE} | {FLAG}}
    pre[SITE] = branch(SITE, NATIVE, True)
    # Caller values remain live across GXSetViewport; its restore is separate.
    pre.update(
        {0x8018E0C0: 0x7CDC0734, 0x8018E0C4: 0x7CBB0734, 0x8018E174: branch(0x8018E174, NATIVE, True)}
    )
    for a, v in pre.items():
        assert rom.u32(a) == v, f"Weapon preview preimage mismatch {a:08x}"
    return pre
