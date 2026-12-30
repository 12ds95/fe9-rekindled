"""Use the retargeted breath clip in the black dragon's map combat."""

from laguz_transform_lab import branch, rom
from patch_ppc import PPC

BLACK_DRAGON = 93
BLEND_SITE, BLEND_LOADER = 0x80182704, 0x80062C74
DIRECT_SITE, DIRECT_LOADER = 0x8005E8A0, 0x80062C14
DIRECT_UNIT_RETURN = 0x8004F50C
CAST_FALLBACK, ROUND_RESULT = 0x80097FE4, 0x8009562C
BREATH, CRITICAL_BREATH = 12, 13
BEQ, BNE = 0x41820000, 0x40820000
MAP_DRAW, MAP_DRAW_END, GX_IMAGE = 0x8006B544, 0x8006B968, 0x8021D370
GX_LIST = 0x8021F26C


def build(entry, clip, *, critical_clip=None):
    """Keep normal resource loading for every other unit and action."""
    code = PPC(entry, entry + (0x140 if critical_clip is not None else 0x90))

    def choose_clip(unit_register, model_offset=0):
        code.cmp(29, BREATH)
        code.j(BEQ, "job_" + str(unit_register))
        code.cmp(29, CRITICAL_BREATH)
        code.j(BNE, "native_" + str(unit_register))
        code.label("job_" + str(unit_register))
        code.lwz(11, unit_register, 0x18C - model_offset)
        code.lhz(11, 11, 0x38)
        code.cmp(11, BLACK_DRAGON)
        code.j(BNE, "native_" + str(unit_register))
        if critical_clip is not None:
            code.cmp(29, CRITICAL_BREATH)
            code.j(BNE, "normal_" + str(unit_register))
            code.load_address(3, critical_clip)
            code.e(0x4E800020)
            code.label("normal_" + str(unit_register))
        code.load_address(3, clip)
        code.e(0x4E800020)  # blr, retaining the native caller"s return address
        code.label("native_" + str(unit_register))

    choose_clip(28)
    code.tail(BLEND_LOADER)
    direct = code.pc
    # Only unit playback supplies a model embedded at unit + 0x1C. The loader
    # keeps that model in r30 and reuses r31 for its previous clip (possibly
    # null). Reading r31 as a unit crashed scripted actions in chapter 8.
    assert rom.u32(0x8004F32C) == 0x3BDF001C  # addi r30,r31,0x1C
    assert rom.u32(0x8004F500) == 0x7FC3F378  # mr r3,r30
    assert rom.u32(0x8005E890) == 0x83E30044  # lwz r31,0x44(r3)
    assert rom.u32(0x8005E894) == 0x7C7E1B78  # mr r30,r3
    code.lwz(11, 1, 0x44)
    code.load_address(12, DIRECT_UNIT_RETURN)
    code.cmpw(11, 12)
    code.j(BNE, "native_30")
    choose_clip(30, model_offset=0x1C)
    code.tail(DIRECT_LOADER)
    hooks = {}
    for site, native, target in ((BLEND_SITE, BLEND_LOADER, entry), (DIRECT_SITE, DIRECT_LOADER, direct)):
        original = branch(site, native, True)
        assert original == rom.u32(site)
        hooks[site] = original, branch(site, target, True)
    if critical_clip is not None:
        # The neutral wyvern has no magic2 file on disc. At the ordinary
        # cast fallback, consult the real round result before setting pose 12.
        # The earlier mastery and native clip-availability hooks stay intact.
        fallback = code.pc
        code.lwz(11, 29, 0x18C)
        code.lhz(11, 11, 0x38)
        code.cmp(11, BLACK_DRAGON)
        code.j(BNE, "normal_cast")
        code.enter()
        code.lhz(3, 31, 0x46)
        code.call(ROUND_RESULT)
        code.cmp(3, 0x51)  # native critical result
        code.leave(returns=False)
        code.j(BNE, "normal_cast")
        code.li(0, CRITICAL_BREATH)
        code.tail(CAST_FALLBACK + 4)
        code.label("normal_cast")
        code.li(0, BREATH)
        code.tail(CAST_FALLBACK + 4)
        original = 0x3800000C
        assert original == rom.u32(CAST_FALLBACK)
        hooks[CAST_FALLBACK] = original, branch(CAST_FALLBACK, fallback)
    return code.finish(), hooks


def build_appearance(entry, state, image_target=GX_IMAGE + 4):
    """Select private GX commands and atlas while the map actor draws."""
    code = PPC(entry, entry + 0x180)
    code.label("draw")
    code.mr(30, 3)
    code.load_address(12, state)
    code.lwz(11, 12, 0)  # embedded map model
    code.cmpw(23, 11)
    code.j(BNE, "stock_draw")
    code.cmp(3, 0)
    code.j(BEQ, "stock_draw")
    code.lwz(11, 12, 4)  # native mesh signature
    code.lwz(10, 3, 8)
    code.cmpw(10, 11)
    code.j(BNE, "stock_draw")
    code.lwz(11, 12, 32)  # native atlas image offset from the mesh
    code.add(10, 3, 11)
    code.srwi(10, 10, 5)
    code.e(0x554A023E)  # clrlwi r10,r10,8
    code.stw(10, 12, 16)
    code.addi(10, 3, -0x20)
    code.stw(10, 12, 36)  # current native buffer, including GS header
    code.lwz(11, 10, 0)
    code.stw(11, 12, 40)
    code.li(11, 1)
    code.stw(11, 12, 12)  # GX texture scope
    code.lwz(11, 12, 24)
    code.addi(11, 11, 1)
    code.stw(11, 12, 24)
    code.label("stock_draw")
    code.tail(MAP_DRAW + 4)

    code.label("end")
    code.load_address(12, state)
    code.lwz(11, 12, 0)
    code.cmpw(23, 11)
    code.j(BNE, "stock_end")
    code.li(11, 0)
    code.stw(11, 12, 12)
    code.label("stock_end")
    code.e(rom.u32(MAP_DRAW_END))
    code.tail(MAP_DRAW_END + 4)

    code.label("image")
    code.load_address(12, state)
    code.lwz(11, 12, 12)
    code.cmp(11, 0)
    code.j(BEQ, "stock_image")
    code.e(0x540A023E)  # clrlwi r10,r0,8, retain the 24-bit BP address
    code.lwz(11, 12, 16)
    code.cmpw(10, 11)
    code.j(BNE, "stock_image")
    code.e(0x5400000E)  # rlwinm r0,r0,0,0,7, retain the BP register number
    code.lwz(11, 12, 20)
    code.e(0x7C005B78)  # or r0,r0,r11
    code.stw(0, 12, 28)
    code.label("stock_image")
    if image_target == GX_IMAGE + 4:
        code.e(rom.u32(GX_IMAGE))
    code.tail(image_target)

    code.label("list")
    code.load_address(12, state)
    code.lwz(11, 12, 12)
    code.cmp(11, 0)
    code.j(BEQ, "stock_list")
    code.lwz(11, 12, 36)
    code.e(0x7D4BF050)  # subf r10,r11,r30
    code.lwz(11, 12, 40)
    code.cmpw(10, 11, unsigned=True)
    code.j(0x40800000, "stock_list")  # bge covers both ends after subtraction
    code.lwz(11, 12, 8)
    code.add(30, 11, 10)
    code.stw(30, 12, 44)
    code.label("stock_list")
    code.e(rom.u32(GX_LIST))
    code.tail(GX_LIST + 4)

    hooks = {
        site: (rom.u32(site), branch(site, code.labels[label]))
        for site, label in (
            (MAP_DRAW, "draw"),
            (MAP_DRAW_END, "end"),
            (GX_IMAGE, "image"),
            (GX_LIST, "list"),
        )
    }
    return code.finish(), hooks
