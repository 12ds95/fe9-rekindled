"""Equipped Beorcguard movement and legacy Hunting Ring slot cleanup for the tactical image."""

from fe9_text import encode_map_help
from hunting_ring_items import FLYING, GROUND, PERSONAL
from laguz_transform_lab import branch, rom
from patch_ppc import PPC

BEORCGUARD_ID = 117
BONUS = 1
MOVE_CAP = 20
FLAG = 0x80003EB4
MOVE_SITE, MOVE, MOVE_END = 0x80039868, 0x817E07BC, 0x817E08B0
MOVE_GETTER = 0x80039688
STATUS_MOVE_SITE, STATUS_MOVE = 0x8008327C, 0x817DB31C
STATUS_DRAW_SITE, STATUS_DRAW = 0x800832B4, 0x817DB350
WEIGHT_LABEL_SITE, WEIGHT_LABEL = 0x800832C8, 0x817DB3C4
TEXT_DRAW = 0x8000F844
GREEN_TEXT_STYLE = 0x0C  # native green used for maximum HP in the same header
BONUS_DRAW, BONUS_SIGN, BONUS_FORMAT = 0x817DB1B0, 0x817DB1F8, 0x817DB1FC
LOAD_SITE, LOAD = 0x8001B9AC, 0x817E2098
HELP_SITE, HELP = 0x8001E114, 0x817DC26C
HELP_TEXT = 0x817DC2B0
# The protection effect and Laguz restriction from Mess/common.m, MH_I_VSHUMAN.
NATIVE_PROTECTION = bytes.fromhex("97888ea98a4c899c8d8e934993c1978796b3978789bb0a95d38a6994ea97489770")
HELP_BODY = encode_map_help("装备后移动力+1") + b"\n" + NATIVE_PROTECTION
BEQ, BNE, BLT = 0x41820000, 0x40820000, 0x41800000
BGT, BGE = 0x41810000, 0x40800000
RETURN = 0x4E800020


def check_flag(c, inactive):
    c.load_address(11, FLAG)
    c.lwz(11, 11, 0)
    c.cmp(11, 1)
    c.j(BNE, inactive)


def build(*, help_entry=HELP):
    preimages = {
        MOVE_SITE: 0x7CA00774,
        LOAD_SITE: 0xB07E0004,
        HELP_SITE: 0x9421FFF0,
        STATUS_MOVE_SITE: branch(STATUS_MOVE_SITE, MOVE_GETTER, True),
        STATUS_DRAW_SITE: branch(STATUS_DRAW_SITE, TEXT_DRAW, True),
        WEIGHT_LABEL_SITE: 0xC0028B24,
    }
    for site, original in preimages.items():
        assert rom.u32(site) == original, hex(site)
    assert rom.u32(0x80039870) == 0x2C1F0000 | MOVE_CAP
    assert rom.u32(0x80083300) == 0xFC20F090  # Weight value uses f30 for its x position
    assert rom.u32(0x80290BB0 + 4 * GREEN_TEXT_STYLE) == 0x008200FF
    for offset, value in (
        (-0x7658, 0x41000000),
        (-0x76E8, 0x41900000),
        (-0x76B0, 0x41F80000),
        (-0x76E4, 0x41200000),
        (-0x7470, 0x43E00000),
        (-0x76F8, 0x3F800000),
        (-0x7710, 0),
    ):
        assert rom.u32(0x8036E520 + offset) == value

    # Join native movement after equipment bonuses, before the final 0..20
    # clamp. The native immobility and ported Roar early exits stay in force.
    c = PPC(MOVE, MOVE_END)
    check_flag(c, "native")
    c.lwz(6, 30, 0x1BC)
    c.andi(0, 6, 0x300)  # Native human and beast Laguz forms.
    c.j(BEQ, "native")
    c.addi(7, 30, 0x1EC)
    c.addi(8, 7, 4 * 8)
    c.label("scan")
    c.lbz(0, 7, 5)
    c.andi(0, 0, 0x80)  # Accessory equipped.
    c.j(BEQ, "next")
    c.lwz(6, 7, 0)
    c.cmp(6, 0)
    c.j(BEQ, "next")
    c.lhz(6, 6, 14)
    c.cmp(6, BEORCGUARD_ID)
    c.j(BEQ, "boost")
    c.label("next")
    c.addi(7, 7, 8)
    c.cmpw(7, 8, unsigned=True)
    c.j(BLT, "scan")
    c.label("native")
    c.li(11, 0)
    c.e(preimages[MOVE_SITE])
    c.tail(MOVE_SITE + 4)
    c.label("boost")
    c.e(preimages[MOVE_SITE])
    c.add(6, 31, 0)  # movement before Beorcguard and the native clamp
    c.li(11, BONUS)
    c.add(0, 0, 11)
    # Return the effective Beorcguard contribution in volatile r11 for the
    # status page. No later instruction in the native getter alters it.
    c.cmp(6, MOVE_CAP - BONUS)
    c.j(BGT, "cap")
    c.cmp(6, 0)
    c.j(BGE, "done")
    c.addi(11, 6, BONUS)
    c.jmp("nonnegative")
    c.label("cap")
    c.d(8, 11, 6, MOVE_CAP)  # subfic r11,r6,20
    c.label("nonnegative")
    c.cmp(11, 0)
    c.j(BGE, "done")
    c.li(11, 0)
    c.label("done")
    c.tail(MOVE_SITE + 4)
    words = c.finish()
    hooks = {MOVE_SITE: branch(MOVE_SITE, MOVE)}

    # The instructions between these two status calls never touch r11.
    # Only this display caller subtracts the bonus from the native total.
    c = PPC(STATUS_MOVE, STATUS_DRAW)
    c.enter()
    c.call(MOVE_GETTER)
    c.cmp(3, 0)
    c.j(BNE, "split")
    c.li(11, 0)  # immobility exits before the accessory hook
    c.label("split")
    c.sub(3, 3, 11)
    c.leave()
    words.update(c.finish())
    hooks[STATUS_MOVE_SITE] = branch(STATUS_MOVE_SITE, STATUS_MOVE, True)

    c = PPC(STATUS_DRAW, WEIGHT_LABEL)
    c.cmp(11, 0)
    c.j(BEQ, "normal")
    c.enter()
    c.stw(11, 1, 8)
    c.d(54, 1, 1, 16)  # stfd f1,16(r1)
    c.d(54, 2, 1, 24)  # stfd f2,24(r1)
    # Both numbers use the header's text layout. The stat panel's sprite
    # renderer places separate 15px quads and can overlap the Weight label.
    c.d(48, 0, 2, -0x7658)  # lfs f0,8.0 from the native UI constants
    c.e(0xEC210028)  # fsubs f1,f1,f0
    c.call(TEXT_DRAW)
    c.d(48, 0, 2, -0x76E8)  # sign at original x + 18
    c.load_address(6, BONUS_SIGN)
    c.call(BONUS_DRAW)
    c.d(48, 0, 2, -0x76B0)  # digit at original x + 31
    c.load_address(6, BONUS_FORMAT)
    c.call(BONUS_DRAW)
    c.leave()
    c.label("normal")
    c.tail(TEXT_DRAW)
    words.update(c.finish())
    hooks[STATUS_DRAW_SITE] = branch(STATUS_DRAW_SITE, STATUS_DRAW, True)

    # Give the two green glyphs independent x positions on the same baseline.
    c = PPC(BONUS_DRAW, BONUS_SIGN)
    c.d(50, 1, 1, 16)
    c.d(50, 2, 1, 24)
    c.e(0xEC21002A)  # fadds f1,f1,f0
    c.d(48, 3, 2, -0x76F8)  # same scale as the base number
    c.d(48, 4, 2, -0x7710)
    c.li(3, GREEN_TEXT_STYLE)
    c.li(4, 0)
    c.li(5, 0)
    c.lwz(7, 1, 8)
    c.e(rom.u32(0x800832B0))  # crset cr1eq for the native variadic formatter
    c.tail(TEXT_DRAW)
    words.update(c.finish())
    words[BONUS_SIGN] = int.from_bytes(b"+\0\0\0", "big")
    words[BONUS_FORMAT] = int.from_bytes(b"%d\0\0", "big")

    # At this point f30 only supplies the upcoming Weight value position.
    # Move both the label and value by 10 when the bonus layout is enabled.
    c = PPC(WEIGHT_LABEL, 0x817DB400)
    check_flag(c, "native")
    c.d(48, 0, 2, -0x76E4)
    c.e(0xEFDE002A)  # fadds f30,f30,f0
    c.d(48, 0, 2, -0x7470)  # Weight label x: 438 -> 448
    c.tail(WEIGHT_LABEL_SITE + 4)
    c.label("native")
    c.e(preimages[WEIGHT_LABEL_SITE])
    c.tail(WEIGHT_LABEL_SITE + 4)
    words.update(c.finish())
    hooks[WEIGHT_LABEL_SITE] = branch(WEIGHT_LABEL_SITE, WEIGHT_LABEL)

    # Clear only a legacy ring's equipped bit as native save code restores
    # the item slot. Item ID, durability and drop bit still round-trip.
    c = PPC(LOAD, 0x817E2140)
    c.lwz(4, 30, 0)
    c.cmp(4, 0)
    c.j(BEQ, "store")
    c.lhz(4, 4, 14)
    c.cmp(4, GROUND)
    c.j(BEQ, "clear")
    c.cmp(4, PERSONAL)
    c.j(BEQ, "clear")
    c.cmp(4, FLYING)
    c.j(BNE, "store")
    c.label("clear")
    c.andi(3, 3, 0xFF7F)
    c.label("store")
    c.e(preimages[LOAD_SITE])
    c.tail(LOAD_SITE + 4)
    words.update(c.finish())
    hooks[LOAD_SITE] = branch(LOAD_SITE, LOAD)

    c = PPC(HELP, HELP_TEXT)
    check_flag(c, "native")
    c.lhz(11, 3, 14)
    c.cmp(11, BEORCGUARD_ID)
    c.j(BNE, "native")
    c.load_address(3, HELP_TEXT)
    c.e(RETURN)
    c.label("native")
    c.e(preimages[HELP_SITE])
    c.tail(HELP_SITE + 4)
    words.update(c.finish())
    hooks[HELP_SITE] = branch(HELP_SITE, help_entry)
    raw = HELP_BODY + b"\0"
    raw += bytes(-len(raw) % 4)
    assert HELP_TEXT + len(raw) <= 0x817DC300
    words.update({HELP_TEXT + i: int.from_bytes(raw[i : i + 4], "big") for i in range(0, len(raw), 4)})

    return words, hooks, preimages
