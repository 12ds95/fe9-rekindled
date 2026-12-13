"""Fit three innate skills in the base preview and status skill panel."""

import struct

from laguz_transform_lab import branch, rom
from patch_ppc import PPC

BASE, END = 0x817D32DC, 0x817D3460
BASE_COUNT, BASE_COUNT_END = 0x817D2BD0, 0x817D2C40
CLASS_STEP = 78
TEXT_SCALE = 0.625
BASE_TEXT_CALL, SCALED_TEXT = 0x8017906C, 0x8000F844
THIRD_SKILL = 0x54  # The status renderer uses only five of the six personal slots.
HELP_PAGE = 0x80283AD0 + 0x2E4
SECOND_HELP = HELP_PAGE + 20 * 20
COMPACT_BIT = 0x100
BLT, BGE, BEQ, BNE = 0x41800000, 0x40800000, 0x41820000, 0x40820000


def float_word(value):
    return struct.unpack(">I", struct.pack(">f", value))[0]


def build():
    c = PPC(BASE, END - 4)
    hooks, preimages = {}, {}

    def replace(address, expected, value):
        assert rom.u32(address) == expected, hex(address)
        preimages[address], hooks[address] = expected, value

    def site(address, expected):
        replace(address, expected, branch(address, c.pc))

    # Count the same visible job skills that the native preview loop draws.
    replace(0x801787E0, 0x3B000038, branch(0x801787E0, BASE_COUNT))
    count = PPC(BASE_COUNT, BASE_COUNT_END)
    count.li(25, 0)
    count.li(26, 0)
    count.li(27, 0)
    count.label("next_skill")
    count.lwz(3, 28, 0x18C)
    count.addi(3, 3, 0x1C)
    count.mr(4, 25)
    count.call(0x801035D4)
    count.cmp(3, 0)
    count.j(BEQ, "advance")
    count.lbz(0, 3, 0x19)
    count.cmp(0, 0)
    count.j(BEQ, "advance")
    count.addi(26, 26, 1)
    count.cmp(26, 3)
    count.j(BGE, "compact")
    count.label("advance")
    count.addi(25, 25, 1)
    count.cmp(25, 100)
    count.j(BLT, "next_skill")
    count.jmp("count_done")
    count.label("compact")
    count.li(27, 1)
    count.label("count_done")
    count.li(24, 56)
    count.tail(0x801787E4)

    # Carry the choice in the high byte of the class drawing method's tint flag.
    site(0x80178848, 0x7D8903A6)
    c.e(0x536945EE)  # rlwimi r9,r27,8,23,23
    c.e(0x7D8903A6)
    c.tail(0x8017884C)
    tint_call = 0x80178FD8
    replace(tint_call, branch(tint_call, 0x8000A228, True), branch(tint_call, c.pc, True))
    c.andi(0, 9, COMPACT_BIT)
    c.x(444, 31, 31, 0)  # or r31,r31,r0
    c.tail(0x8000A228)

    site(0x80178850, 0x3B180077)
    c.cmp(27, 0)
    c.j(BNE, "base_compact_step")
    c.addi(24, 24, 119)
    c.tail(0x80178854)
    c.label("base_compact_step")
    c.addi(24, 24, CLASS_STEP)
    c.cmp(24, 56 + 3 * CLASS_STEP)
    c.j(BLT, "base_continue")
    c.tail(0x80178860)
    c.label("base_continue")
    c.tail(0x80178854)

    site(0x80178FFC, 0xC022A13C)
    c.andi(0, 31, COMPACT_BIT)
    c.j(BNE, "base_compact_height")
    c.e(0xC022A13C)
    c.tail(0x80179000)
    c.label("base_compact_height")
    c.load_address(12, END - 4)
    c.d(48, 1, 12, 0)  # lfs f1,0(r12)
    c.tail(0x80179000)

    site(0x8007CB0C, 0x907E0038)
    c.sub(0, 30, 31)
    c.cmp(0, 8)
    c.j(BLT, "class_first_two")
    c.stw(3, 31, THIRD_SKILL)
    c.tail(0x8007CB20)  # All three displayed class entries have been collected.
    c.label("class_first_two")
    c.e(0x907E0038)
    c.tail(0x8007CB10)

    # The next two blocks write displayed personal skills into +0x40..+0x50.
    # They must leave +0x54 available for the third class entry even on a full list.
    for site_address in (0x8007CBBC, 0x8007CC70):
        site(site_address, 0x93DD0040)
        done = f"personal_done_{site_address:x}"
        c.sub(0, 29, 31)
        c.cmp(0, THIRD_SKILL - 0x40)
        c.j(BGE, done)
        c.e(0x93DD0040)
        c.label(done)
        c.tail(site_address + 4)

    site(0x8007F084, 0x837F0038)
    c.cmp(26, 2)
    c.j(BNE, "status_first_two")
    c.lwz(27, 30, THIRD_SKILL)
    c.tail(0x8007F088)
    c.label("status_first_two")
    c.e(0x837F0038)
    c.tail(0x8007F088)
    site(0x8007F11C, 0x3BBD0077)
    c.lwz(0, 30, THIRD_SKILL)
    c.cmp(0, 0)
    c.j(BNE, "status_compact_step")
    c.addi(29, 29, 119)
    c.tail(0x8007F120)
    c.label("status_compact_step")
    c.addi(29, 29, CLASS_STEP)
    c.tail(0x8007F120)
    replace(0x8007F120, 0x2C1A0002, 0x2C1A0003)

    site(0x8007F0F4, 0xC0628908)
    c.lwz(0, 30, THIRD_SKILL)
    c.cmp(0, 0)
    c.j(BNE, "status_compact_font")
    c.e(0xC0628908)
    c.tail(0x8007F0F8)
    c.label("status_compact_font")
    c.load_address(12, END - 4)
    c.d(48, 3, 12, 0)  # lfs f3,0(r12)
    c.tail(0x8007F0F8)

    # 0x8000FA98 measures height for centering. The base printer does not
    # use that scale, so pass it explicitly to the scaled text printer.
    replace(BASE_TEXT_CALL, branch(BASE_TEXT_CALL, 0x8000F9AC, True), branch(BASE_TEXT_CALL, c.pc, True))
    c.andi(0, 31, COMPACT_BIT)
    c.j(BNE, "base_compact_font")
    c.tail(0x8000F9AC)
    c.label("base_compact_font")
    c.mr(7, 5)  # Keep the skill name and the original format string.
    c.mr(6, 4)
    c.li(4, 1)
    c.li(5, 0)
    c.load_address(12, END - 4)
    c.d(48, 3, 12, 0)  # lfs f3,0(r12)
    c.e(0xEC831828)  # fsubs f4,f3,f3 (default letter spacing)
    c.tail(SCALED_TEXT)

    # Status help already supports skill index 0x16 (the last pointer at +0x54).
    # Add a help position for it and let native navigation skip an empty pointer.
    # Update the second help position when rebuilding the selected unit's panel.
    site(0x8007CC84, 0xBB410008)
    c.lwz(0, 31, THIRD_SKILL)
    c.cmp(0, 0)
    c.load_address(11, float_word(419))
    c.j(BEQ, "store_help_x")
    c.load_address(11, float_word(300 + CLASS_STEP))
    c.label("store_help_x")
    c.load_address(12, SECOND_HELP)
    c.stw(11, 12, 0)
    c.e(0xBB410008)
    c.tail(0x8007CC88)
    third = HELP_PAGE + 26 * 20
    replace(SECOND_HELP + 8, 0x031513FF, 0x0315131A)
    for offset, value in enumerate(
        (float_word(300 + 2 * CLASS_STEP), float_word(170), 0x031514FF, 0x14160000)
    ):
        replace(third + 4 * offset, 0, value)

    words = c.finish() | count.finish()
    words[END - 4] = float_word(TEXT_SCALE)
    return words, hooks, preimages
