"""Native map EXP settlement for Laguz commands and Tibarn's innate Great Shield."""

import struct

from fe9_text import encode_chinese
from laguz_masteries import FLAG, BUFF_CODE
from laguz_transform_lab import branch, rom
from patch_ppc import PPC

BATTLE, ACTION = 0x8032EEFC, 0x802ED5C8
SINGLE_SETUP, NATIVE_MAP_EXP = 0x801A536C, 0x80033D7C
NATIVE_FIXED_EXP, NATIVE_COMBAT_EXP = 0x801A2658, 0x80035538
NATIVE_ROAR, ROAR_EFFECT_SCRIPT = 0x80199B40, 0x802917D4
PROC_START, PROC_FIND, EXP_COMMIT = 0x8000CA70, 0x8000C090, 0x80025A70
GUARD_MARK = 0x817DE700
SHIELD_RECORD, SHIELD_HELP = 0x817DE710, 0x817DE738
SHIELD_ID, SHIELD_CAPACITY = 98, 10
HUMAN_EXP, BEAST_EXP = 10, 5
NATIVE_WAIT, VORTEX_ACTION, ROAR_ACTION = 1, 29, 30
EXP_ENTRY, START_SUPPORT = 0x817DE200, 0x817DE260
END, TEXT_END = GUARD_MARK, 0x817DE780
SUPPORT_SCRIPT = 0x817DE7FC
INIT_SUPPORT, WING_COMMIT = 0x817D5000, 0x817D5130
GUARD_SUPPORT, SUPPORT_END = 0x817D5340, 0x817D53C0
START_ROAR, ROAR_END = 0x817D53C0, 0x817D54C0
WAIT_SUPPORT, WAIT_END = 0x817D5500, 0x817D5600
EFFECT_COMMIT, RECOVERY, WING_WINDUP = 0x38, 0x3C, 0x40
EQ, NE = 0x41820000, 0x40820000
BLR = 0x4E800020


def build(previous_hooks, *, wing_feedback=None):
    from laguz_active_presentation import FLAG as PRESENTATION_FLAG
    from laguz_active_presentation import (
        EFFECT_SCRIPT,
        LEAD,
        RECOVERY_FRAMES,
        WING_EFFECT,
        WING_WINDUP_FRAMES,
    )

    words = {GUARD_MARK: 0}
    hooks, preimages = {}, {}

    def gate(c, fallback):
        c.load_address(12, FLAG)
        c.lwz(12, 12, 0)
        c.cmp(12, 1)
        c.j(NE, fallback)

    def hook(c, site, expected, *, link=False):
        assert rom.u32(site) == expected, (hex(site), hex(rom.u32(site)))
        hooks[site] = branch(site, c.pc, link)
        preimages[site] = expected

    c = PPC(EXP_ENTRY, START_SUPPORT)
    # The same capped, skill-aware EXP and level-up path used by White Heron.
    c.lwz(0, 3, 0x1BC)
    c.andi(0, 0, 0x200)
    c.li(4, HUMAN_EXP)
    c.j(EQ, "award")
    c.li(4, BEAST_EXP)
    c.label("award")
    c.tail(NATIVE_FIXED_EXP)
    words.update(c.finish())

    c = PPC(START_SUPPORT, END)
    # r3 is the map actor, r4 is its action's parent process.
    c.enter(31, 32)
    c.mr(31, 3)
    c.load_address(3, SUPPORT_SCRIPT)
    c.call(PROC_START)
    if wing_feedback is not None:
        c.call(INIT_SUPPORT)
    else:
        c.stw(31, 3, 0x30)
    c.leave(31, 32)

    wait_roar = c.pc
    c.enter()
    c.load_address(3, ROAR_EFFECT_SCRIPT)
    c.call(PROC_FIND)
    c.cmp(3, 0)
    c.li(3, 0)
    c.j(NE, "effect_running")
    c.li(3, 1)
    c.label("effect_running")
    c.leave()

    support_award = c.pc
    c.enter(30, 32)
    c.mr(30, 3)
    c.lwz(31, 30, 0x30)
    c.load_address(3, BATTLE)
    c.mr(4, 31)
    c.li(5, -1)
    c.call(SINGLE_SETUP)
    c.mr(4, 31)
    c.lwz(0, 31, 0x1BC)
    c.andi(0, 0, 0x200)
    c.li(5, HUMAN_EXP)
    c.j(EQ, "support_rate")
    c.li(5, BEAST_EXP)
    c.label("support_rate")
    c.load_address(3, BATTLE)
    c.mr(6, 30)
    c.li(7, 1)
    c.call(NATIVE_MAP_EXP)
    c.leave(30, 32)

    site = 0x80026560
    hook(c, site, 0x88FF0008)
    c.e(preimages[site])
    c.load_address(12, GUARD_MARK)
    c.lwz(11, 12, 0)
    c.cmp(11, 0)
    c.j(EQ, "dispatch_native")
    c.li(0, 0)
    c.stw(0, 12, 0)
    c.cmp(7, NATIVE_WAIT)
    c.j(NE, "dispatch_native")
    c.lwz(3, 31, 0)
    c.cmpw(11, 3)
    c.j(NE, "dispatch_native")
    gate(c, "dispatch_native")
    if wing_feedback is None:
        c.call(BUFF_CODE)
        c.lwz(3, 31, 0)
    c.mr(4, 30)
    c.call(START_SUPPORT if wing_feedback is None else GUARD_SUPPORT)
    c.tail(0x80027348)
    c.label("dispatch_native")
    c.tail(site + 4)

    dispatch = c
    c = PPC(START_ROAR, ROAR_END)
    site = 0x80026F28
    hook(c, site, branch(site, NATIVE_ROAR, True), link=True)
    gate(c, "roar_native")

    def roar_support(c):
        c.load_address(12, ACTION)
        c.lwz(3, 12, 0)
        c.mr(4, 31)
        c.call(START_SUPPORT)

    c.enter(30, 32)
    c.mr(31, 3)
    c.mr(30, 4)
    if wing_feedback is not None:
        c.load_address(12, PRESENTATION_FLAG)
        c.lwz(12, 12, 0)
        c.cmp(12, 1)
        c.j(NE, "roar_immediate")
        roar_support(c)
        c.cmp(3, 0)
        c.j(EQ, "roar_send")
        c.stw(30, 3, EFFECT_COMMIT)
        c.li(30, 0)  # The support proc applies the original callback after the flash.
        c.label("roar_send")
        c.mr(3, 31)
        c.mr(4, 30)
        c.call(NATIVE_ROAR)
        c.jmp("roar_done")
        c.label("roar_immediate")
    c.call(NATIVE_ROAR)
    roar_support(c)
    c.label("roar_done")
    c.leave(30, 32)
    c.label("roar_native")
    c.tail(NATIVE_ROAR)
    words.update(c.finish())
    c = dispatch

    site = 0x80027044
    hook(c, site, branch(site, NATIVE_COMBAT_EXP, True), link=True)
    gate(c, "vortex_native")
    c.lwz(12, 3, 0x190)
    c.lbz(12, 12, 8)
    c.cmp(12, 0)
    c.j(NE, "vortex_native")
    c.tail(EXP_ENTRY)
    c.label("vortex_native")
    c.tail(NATIVE_COMBAT_EXP)

    site = 0x80025E80
    hook(c, site, branch(site, 0x8003B328, True), link=True)
    gate(c, "gauge_native")
    c.load_address(12, ACTION)
    c.lwz(0, 12, 0)
    c.cmpw(0, 3)
    c.j(NE, "gauge_native")
    c.lbz(0, 12, 8)
    for action in (VORTEX_ACTION, ROAR_ACTION):
        c.cmp(0, action)
        c.j(EQ, "gauge_uncharged")
    c.label("gauge_native")
    native = previous_hooks[site]
    displacement = native & 0x03FFFFFC
    assert native >> 26 == 18 and native & 3 == 1
    c.tail(site + displacement - (0x04000000 if displacement & 0x02000000 else 0))
    c.label("gauge_uncharged")
    c.li(3, 0)
    c.e(BLR)

    site = 0x8003DEBC
    hook(c, site, 0x809C018C)
    gate(c, "person_native")
    c.lhz(0, 4, 0x18)
    c.cmp(0, 64)  # native PID_TIBARN, separate from the cutscene-only IDs
    c.j(NE, "person_native")
    c.lwz(0, 28, 0x1C8)
    c.d(24, 0, 0, 1 << (SHIELD_ID - 96))
    c.stw(0, 28, 0x1C8)
    c.label("person_native")
    c.e(preimages[site])
    c.tail(site + 4)
    words.update(c.finish())

    wait_effects = wait_roar if wing_feedback is None else WAIT_SUPPORT
    # PROC_START executes script commands during allocation. Yield before
    # reading the actor or effect fields that its callers initialize.
    script = (0x100A, 0x2015, wait_effects, 0x200F, support_award, 0x100A, 0x200F, EXP_COMMIT, 0)
    words.update({SUPPORT_SCRIPT + 4 * i: value for i, value in enumerate(script)})

    if wing_feedback is not None:
        c = PPC(INIT_SUPPORT, WING_COMMIT)
        c.cmp(3, 0)
        c.e(0x4D820020)  # beqlr
        c.stw(31, 3, 0x30)
        c.li(0, 0)
        c.stw(0, 3, WING_EFFECT)
        c.stw(0, 3, EFFECT_COMMIT)
        c.stw(0, 3, RECOVERY)
        c.stw(0, 3, WING_WINDUP)
        c.e(BLR)
        words.update(c.finish())

        c = PPC(GUARD_SUPPORT, SUPPORT_END)
        c.enter(30)
        c.mr(31, 3)
        c.call(START_SUPPORT)
        c.mr(30, 3)
        c.load_address(12, PRESENTATION_FLAG)
        c.lwz(12, 12, 0)
        c.cmp(12, 1)
        c.j(NE, "immediate")
        c.cmp(30, 0)
        c.j(EQ, "immediate")
        c.load_address(12, WING_COMMIT)
        c.stw(12, 30, EFFECT_COMMIT)
        c.li(12, WING_WINDUP_FRAMES)
        c.stw(12, 30, WING_WINDUP)
        c.jmp("done")
        c.label("immediate")
        c.mr(3, 31)
        c.call(BUFF_CODE)
        c.label("done")
        c.leave(30)
        words.update(c.finish())

        c = PPC(WAIT_SUPPORT, WAIT_END)
        c.enter(31)
        c.mr(31, 3)
        c.lwz(5, 31, WING_WINDUP)
        c.cmp(5, 0)
        c.j(EQ, "wait_effect")
        c.d(13, 5, 5, -1)
        c.stw(5, 31, WING_WINDUP)
        c.j(NE, "wait")
        c.lwz(3, 31, 0x30)
        c.mr(4, 31)
        c.call(wing_feedback)
        c.jmp("wait")
        c.label("wait_effect")
        c.lwz(4, 3, WING_EFFECT)
        c.cmp(4, 0)
        c.j(EQ, "wait_roar")
        c.lwz(4, 4, 0)
        c.load_address(5, EFFECT_SCRIPT)
        c.cmpw(4, 5)
        c.j(EQ, "wait")
        c.label("wait_roar")
        c.call(wait_roar)
        c.cmp(3, 0)
        c.j(EQ, "wait")
        c.lwz(5, 31, RECOVERY)
        c.cmp(5, 0)
        c.j(NE, "countdown")
        c.lwz(12, 31, EFFECT_COMMIT)
        c.cmp(12, 0)
        c.j(EQ, "no_commit")
        c.mr(3, 31)
        c.e(0x7D8903A6)  # mtctr r12
        c.e(0x4E800421)  # bctrl
        c.label("no_commit")
        c.load_address(12, PRESENTATION_FLAG)
        c.lwz(12, 12, 0)
        c.cmp(12, 1)
        c.j(NE, "ready")
        c.li(5, RECOVERY_FRAMES)
        c.stw(5, 31, RECOVERY)
        c.jmp("wait")
        c.label("countdown")
        c.d(13, 5, 5, -1)  # addic.
        c.stw(5, 31, RECOVERY)
        c.j(NE, "wait")
        c.label("ready")
        c.li(3, 1)
        c.jmp("done")
        c.label("wait")
        c.li(3, 0)
        c.label("done")
        c.leave(31)
        words.update(c.finish())

        c = PPC(WING_COMMIT, LEAD)
        c.lwz(3, 3, 0x30)
        c.tail(BUFF_CODE)
        words.update(c.finish())

    c = PPC(SHIELD_HELP, TEXT_END)
    key = 0
    for value in ("大盾", "受攻击时按技巧判定\n成功则本击伤害为0", "SID_FE9P_GREATSHIELD"):
        key = c.pc
        raw = encode_chinese(value) + b"\0"
        raw += b"\0" * (-len(raw) % 4)
        for (instruction,) in struct.iter_unpack(">I", raw):
            c.e(instruction)
    words.update(c.finish())
    record = bytearray(40)
    struct.pack_into(">2I", record, 0, key, SHIELD_HELP)
    # Tibarn receives this skill at unit creation. It has no learning prerequisites or scroll.
    record[0x18:0x1B] = bytes((SHIELD_ID, 0x26, SHIELD_CAPACITY))
    words.update({SHIELD_RECORD + 4 * i: w for i, (w,) in enumerate(struct.iter_unpack(">I", record))})
    return words, hooks, preimages
