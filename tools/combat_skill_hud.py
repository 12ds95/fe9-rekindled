"""Show confirmed combat skills at native animation playback boundaries."""

import struct

from laguz_transform_lab import branch, rom
from native_hud_frame import DRAW_POSITIONED as DRAW_FRAME, REPORT_TPL, frame_data
from patch_ppc import PPC

FLAG = 0x80003CFC
ENTRY, MARK, LIMIT = 0x817DCA00, 0x817DCA00, 0x817DD400
CLIPS, EXTRA = 0x817DE000, 0x817DE100
TIMELINE = 0x8032F79C
FULL_PARENT, MAP_PARENT = 0x80292CF8, 0x80290078
FULL_DRAW, MAP_DRAW = 0x800D2D4C, 0x8017C228
PARTICIPANTS = 0x8032EEFC
NIHIL, NIHIL_LEFT_EVENT, NIHIL_RIGHT_EVENT = 42, 0x16, 0x0A
OWNER, TPL = 0x18, 0x38
LANES, LANE_SIZE = 0x40, 0x10
HEAD, TAIL, TIMER, CURRENT = range(8, 12)
BATTLE_CONTEXT, NOTICE_PROC = 0, 4
# GFEJ01 combat-event IDs documented by the native 80032708 trace table.
EVENTS = {
    0x35: 65,
    0x36: 41,
    0x37: 49,
    0x38: 47,
    0x39: 76,
    0x3A: 50,
    0x3B: 63,
    0x3C: 16,
    0x3D: 53,
    0x3E: 43,
    0x3F: 48,
    0x40: 90,
    0x41: 51,
    0x42: 56,
    0x43: 52,
    0x44: 44,
    0x45: 45,
    0x46: 46,
    0x48: 57,
    0x49: 55,
}
MAP_STEP, FULL_STEP = 0x80095CE4, 0x800CB868
MAP_EFFECT_FLAGS = 0x80098174
MAP_NOTICES, MAP_NOTICES_END = 0x817E4A80, 0x817E4C80
MAP_BIRD_NOTICE = 0x817D6080
EARLY_NOTICE, EARLY_DURATION = 0x80, 120
ROAR_VISUAL_BLOCK, DISARM_VISUAL_BLOCK = 4, 0x40
FULL_VISUAL_NOTICES = 0x817D8398
FULL_BUILD_START = 0x800D2C68
FULL_BUILD_STEPS = (0x800CC90C, 0x800CCACC)
TIMELINE_RESET = 0x801A301C
BUFFER, SCRIPT, TABLE = 0x817E1740, 0x817E1748, 0x817E1760
FRAME, TEXT = 0x817E48E0, 0x817E4A20

EQ, NE, LT, GE, GT, LE = 0x41820000, 0x40820000, 0x41800000, 0x40800000, 0x41810000, 0x40810000


def map_ranged_notices(event_skills, enqueue_highlight):
    from ranged_swords import NATIVE_MAP_STRIKE_FLAGS, SWORDS, item_id

    c = PPC(MAP_NOTICES, MAP_NOTICES_END)
    c.load_address(12, FLAG)
    c.lwz(12, 12, 0)
    c.cmp(12, 1)
    c.j(NE, "native")
    c.enter(27, 48)
    c.mr(30, 3)  # Native event-block start.
    c.call(NATIVE_MAP_STRIKE_FLAGS)
    c.mr(31, 3)
    c.d(29, 31, 0, 0x3000)  # The effect scheduler found Sol or Luna.
    c.j(EQ, "done")
    c.load_address(12, PARTICIPANTS)
    c.lwz(0, 12, 0xCA8)
    c.cmp(0, 2)
    c.j(LT, "done")
    c.lwz(12, 13, -0x78A0)
    for offset in (None, 0, 0x28C):
        if offset is not None:
            c.lwz(12, 12, offset)
        c.cmp(12, 0)
        c.j(EQ, "done")
    c.lhz(0, 12, 14)
    c.cmp(0, item_id(0))
    c.j(LT, "done")
    c.cmp(0, item_id(len(SWORDS) - 1))
    c.j(GT, "done")
    c.cmp(30, 0)
    c.j(LT, "done")

    # Notify before the pre-hit effect starts. Mark the event only if the
    # window accepted it so native playback can still report it as a fallback.
    c.load_address(28, TIMELINE + 4)
    c.slwi(0, 30, 2)
    c.add(28, 28, 0)
    c.label("next")
    c.addi(30, 30, 1)
    c.addi(28, 28, 4)
    c.cmp(30, 254)
    c.j(GT, "done")
    c.lbz(3, 28, 0)
    c.cmp(3, 0)
    c.j(EQ, "done")
    c.cmp(3, 0x20)
    c.j(LT, "next")
    c.cmp(3, 0x24)
    c.j(LE, "done")
    c.cmp(3, 0x50)
    c.j(LT, "skill")
    c.cmp(3, 0x52)
    c.j(LE, "done")
    c.jmp("next")
    c.label("skill")
    c.cmp(3, 0x38)
    c.j(EQ, "notice")
    c.cmp(3, 0x3F)
    c.j(NE, "next")
    c.label("notice")
    c.load_address(27, EXTRA)
    c.add(27, 27, 30)
    c.lbz(0, 27, 0)
    c.andi(0, 0, EARLY_NOTICE)
    c.j(NE, "next")
    c.mr(4, 30)
    c.call(event_skills)
    c.andi(3, 3, 255)  # Keep the native skill and its participant bit.
    c.j(EQ, "next")
    c.load_address(4, MAP_PARENT)
    c.call(enqueue_highlight)
    c.load_address(12, BUFFER)
    c.lwz(0, 12, NOTICE_PROC)
    c.cmp(0, 0)
    c.j(EQ, "next")
    c.lbz(0, 27, 0)
    c.d(24, 0, 0, EARLY_NOTICE)
    c.stb(0, 27, 0)
    c.jmp("next")

    c.label("done")
    c.mr(3, 31)
    c.leave(27, 48)
    c.label("native")
    c.tail(NATIVE_MAP_STRIKE_FLAGS)
    return c.finish(), branch(MAP_EFFECT_FLAGS, NATIVE_MAP_STRIKE_FLAGS, True)


def remap_wing_shield(return_to):
    from laguz_active_rewards import SHIELD_ID
    from laguz_masteries import FLAG as DUAL_MASTERIES

    c = PPC(0x817D8374, 0x817D8400)
    c.cmp(7, 0x2D)  # native Great Shield event, originally displayed as Wing Shield
    c.j(NE, "done")
    c.load_address(5, DUAL_MASTERIES)
    c.lwz(5, 5, 0)
    c.cmp(5, 1)
    c.j(NE, "done")
    c.li(7, SHIELD_ID)
    c.label("done")
    c.tail(return_to)
    return c.finish()


def build(*, birds=False, native_fear=False):
    if birds or native_fear:
        import fear_presentation
    if birds:
        from dragon_mastery import IRE, IRE_NOTICE

        from laguz_masteries import HAWK, HAWK_NOTICE, RAVEN, RAVEN_NOTICE
    c = PPC(ENTRY, LIMIT)
    hooks, preimages = {}, {}

    def hook(site, word, link):
        assert rom.u32(site) == word, (hex(site), hex(rom.u32(site)), hex(word))
        hooks[site] = branch(site, c.pc, link)
        preimages[site] = word

    def enabled(fallback):
        c.load_address(12, FLAG)
        c.lwz(12, 12, 0)
        c.cmp(12, 1)
        c.j(NE, fallback)

    # ABI r3 timeline, r4 extra skill bit (1 Roar, 2 Disarm). The byte is
    # indexed by the next native event; it never enters the animation format.
    assert c.pc == MARK
    enabled("mark_done")
    c.load_address(5, TIMELINE)
    c.cmpw(3, 5)
    c.j(NE, "mark_done")
    c.lhz(5, 3, 0)
    c.cmp(5, 254)
    c.j(GT, "mark_done")
    c.load_address(6, EXTRA)
    c.add(6, 6, 5)
    c.lbz(5, 6, 0)
    c.x(444, 5, 5, 4)  # or r5,r5,r4, both can proc on the same strike
    c.stb(5, 6, 0)
    c.label("mark_done")
    c.e(0x4E800020)

    hook(TIMELINE_RESET, 0x9421FFC0, False)
    # Roar's presentation uses the same sidecar even with the HUD switched off.
    # The native battle generator reads r4 to distinguish Attack from Gamble.
    c.enter()
    c.stw(3, 1, 8)
    c.load_address(12, BUFFER)
    c.li(0, 0)
    c.stw(0, 12, BATTLE_CONTEXT)
    c.stw(0, 12, NOTICE_PROC)
    if birds:
        from roar_presentation import BIRD_EFFECTS

        c.load_address(11, BIRD_EFFECTS)
        c.stw(0, 11, 0)
        c.stw(0, 11, 4)
    c.load_address(3, EXTRA)
    c.stw(4, 1, 12)
    c.jmp("clear_sidecar", link=True)
    c.lwz(4, 1, 12)
    c.lwz(3, 1, 8)
    c.leave(returns=False)
    c.e(preimages[TIMELINE_RESET])
    c.tail(TIMELINE_RESET + 4)

    hook(FULL_BUILD_START, branch(FULL_BUILD_START, 0x800CC9B8, True), True)
    enabled("full_build_native")
    c.load_address(12, TIMELINE)
    c.lwz(11, 3, 0x1FC)
    c.cmpw(12, 11)
    c.j(NE, "full_build_native")
    c.enter()
    c.stw(3, 1, 8)
    c.load_address(4, BUFFER)
    c.stw(3, 4, BATTLE_CONTEXT)
    c.load_address(3, CLIPS)
    c.li(4, 0)
    c.li(5, 256)
    c.call(0x8000540C)
    c.lwz(3, 1, 8)
    c.leave(returns=False)
    c.label("full_build_native")
    c.tail(0x800CC9B8)

    for site in FULL_BUILD_STEPS:
        hook(site, branch(site, 0x800CC048, True), True)
    enabled("full_block_native")
    c.load_address(12, TIMELINE)
    c.lwz(11, 3, 0x1FC)
    c.cmpw(12, 11)
    c.j(NE, "full_block_native")  # cutscenes can supply a separate stream
    c.lwz(10, 3, 0x204)
    c.cmp(10, 63)
    c.j(GT, "full_block_native")
    c.enter(26, 64)
    c.stw(3, 1, 8)
    c.stw(4, 1, 12)
    c.slwi(10, 10, 2)
    c.load_address(28, CLIPS)
    c.add(28, 28, 10)
    c.lhz(30, 11, 0)
    c.slwi(0, 30, 2)
    c.add(29, 11, 0)
    c.lhz(27, 29, 6)
    c.add(27, 27, 30)  # marker 56 halfword is the size of this event block
    c.cmp(27, 254)
    c.j(GT, "full_block_end")
    c.lwz(31, 28, 0)
    c.li(26, 0)
    c.mr(10, 31)
    c.label("measure_clip")
    c.cmp(10, 0)
    c.j(EQ, "full_event")
    c.addi(26, 26, 8)
    c.srwi(10, 10, 8)
    c.jmp("measure_clip")
    c.label("full_event")
    c.lbz(3, 29, 4)
    c.mr(4, 30)
    c.cmp(3, 0x56)
    c.j(NE, "full_event_native")
    c.load_address(5, EXTRA)
    if birds:
        c.x(87, 6, 5, 4)  # lbzx
        c.tail(FULL_VISUAL_NOTICES)
    else:
        c.x(87, 0, 5, 4)  # lbzx
        c.andi(0, 0, ROAR_VISUAL_BLOCK)
        c.j(EQ, "full_event_native")
        c.li(7, 70)
    full_notice_side = c.pc
    c.li(9, 0x56)
    c.jmp("event_side", link=True)
    c.jmp("full_add")
    c.label("full_event_native")
    full_event_native = c.pc
    if birds:
        c.li(10, 0)  # Full playback gets Disarm from 56, even when it also reads 57.
    c.jmp("decode_event_skills" if birds else "event_skills", link=True)
    c.label("full_add")
    c.cmp(3, 0)
    c.j(EQ, "full_next")
    c.cmp(26, 32)
    c.j(GE, "full_store")
    c.andi(0, 3, 255)
    c.x(24, 0, 0, 26)  # slw r0,r0,r26
    c.add(31, 31, 0)
    c.addi(26, 26, 8)
    c.srwi(3, 3, 8)
    c.jmp("full_add")
    c.label("full_next")
    c.addi(29, 29, 4)
    c.addi(30, 30, 1)
    c.cmpw(30, 27)
    c.j(0x40810000, "full_event")
    c.label("full_store")
    c.stw(31, 28, 0)
    c.label("full_block_end")
    c.lwz(3, 1, 8)
    c.lwz(4, 1, 12)
    c.leave(26, 64, returns=False)
    c.label("full_block_native")
    c.tail(0x800CC048)

    hook(FULL_STEP, 0x9421FF60, False)
    enabled("full_step_native")
    c.load_address(11, BUFFER)
    c.lwz(10, 11, BATTLE_CONTEXT)
    c.cmpw(3, 10)
    c.j(NE, "full_step_native")
    c.lwz(5, 3, 0x20C)
    c.lwz(4, 3, 0x204)
    c.cmpw(5, 4, unsigned=True)
    c.j(GE, "full_step_native")
    c.cmp(5, 63)
    c.j(GT, "full_step_native")
    c.slwi(5, 5, 2)
    c.load_address(11, CLIPS)
    c.add(11, 11, 5)
    c.lwz(4, 11, 0)
    c.cmp(4, 0)
    c.j(EQ, "full_step_native")
    c.li(0, 0)
    c.stw(0, 11, 0)
    c.enter()
    c.stw(3, 1, 8)
    c.mr(3, 4)
    c.load_address(4, FULL_PARENT)
    c.jmp("enqueue", link=True)
    c.lwz(3, 1, 8)
    c.leave(returns=False)
    c.label("full_step_native")
    c.e(preimages[FULL_STEP])
    c.tail(FULL_STEP + 4)

    hook(MAP_STEP, 0x2C000023, False)
    # Native map playback is a leaf with live r0 and r3..r8.
    enabled("map_step_native")
    c.enter(size=64)
    for i, register in enumerate((0, 3, 4, 5, 6, 7, 8)):
        # enter() uses r0 to save LR. Event kind is reloaded from the stream.
        if register:
            c.stw(register, 1, 8 + i * 4)
    c.slwi(9, 8, 2)
    c.add(9, 4, 9)
    c.lbz(3, 9, 4)
    c.stw(3, 1, 8)
    c.mr(4, 8)
    c.jmp("event_skills", link=True)
    c.cmp(3, 0)
    c.j(EQ, "map_step_return")
    c.load_address(4, MAP_PARENT)
    c.jmp("enqueue", link=True)
    c.label("map_step_return")
    for i, register in enumerate((0, 3, 4, 5, 6, 7, 8)):
        c.lwz(register if register else 9, 1, 8 + i * 4)
    c.leave(size=64, returns=False)
    c.mr(0, 9)
    c.label("map_step_native")
    c.e(preimages[MAP_STEP])
    c.tail(MAP_STEP + 4)

    # Event bytes carry a skill ID and the participant bit. Native 20/21
    # select the striker before each round, even with Vantage or a follow-up.
    c.label("event_skills")
    if birds:
        c.li(10, 2)  # Map playback gets Disarm from the actual hit.
        c.label("decode_event_skills")
    c.mr(9, 3)
    # The native generator emits these pre-strike events only when Nihil
    # suppresses an opponent's skill. The event identifies the owner directly.
    c.li(7, NIHIL)
    c.cmp(3, NIHIL_LEFT_EVENT)
    c.j(EQ, "event_done")
    c.li(7, NIHIL | 128)
    c.cmp(3, NIHIL_RIGHT_EVENT)
    c.j(EQ, "event_done")
    c.li(7, 0)
    c.cmp(4, 254)
    c.j(GT, "event_done")
    c.load_address(5, EXTRA)
    c.add(5, 5, 4)
    c.lbz(6, 5, 0)
    c.andi(0, 6, EARLY_NOTICE)
    c.j(NE, "extra_skills")  # The map pre-hit effect already queued the native skill.
    c.load_address(5, TABLE - 0x35)
    c.add(5, 5, 3)
    c.cmp(3, 0x35)
    c.j(LT, "extra_skills")
    c.cmp(3, 0x49)
    c.j(GT, "extra_skills")
    c.lbz(7, 5, 0)
    c.label("extra_skills")
    bird_words = {}
    if birds:
        c.tail(0x817D8374)
        bird_words = remap_wing_shield(c.pc)
    c.andi(0, 6, 1)
    c.j(EQ, "extra_disarm")
    c.cmp(7, 0)
    c.j(EQ, "roar_only")
    c.addi(7, 7, 70 << 8)
    c.jmp("extra_disarm")
    c.label("roar_only")
    c.li(7, 70)
    c.label("extra_disarm")
    if birds:
        c.x(28, 6, 0, 10, True)  # and. r0,r6,r10
    else:
        c.andi(0, 6, 2)
    c.j(EQ, "has_event")
    c.cmp(7, 255)
    c.j(GT, "disarm_third")
    c.cmp(7, 0)
    c.j(EQ, "disarm_only")
    c.addi(7, 7, 97 << 8)
    c.jmp("has_event")
    c.label("disarm_only")
    c.li(7, 97)
    c.jmp("event_side")
    c.label("disarm_third")
    c.d(25, 7, 7, 97)  # oris, append a third notice without a gap
    c.label("has_event")
    c.cmp(7, 0)
    c.j(EQ, "event_done")
    c.label("event_side")
    c.cmp(9, 0x36)  # Vantage is reported for the initial defender before round 1.
    c.j(EQ, "event_right")
    c.cmp(9, 0x35)  # Parity can be supplied by either original combatant.
    c.j(EQ, "parity_side")
    c.load_address(5, TIMELINE)
    c.slwi(8, 4, 2)
    c.add(5, 5, 8)
    c.li(8, 0)
    c.label("find_striker")
    c.cmp(4, 0)
    c.j(EQ, "encode_side")
    c.lbz(0, 5, 0)
    c.addi(5, 5, -4)
    c.addi(4, 4, -1)
    c.cmp(0, 0x20)
    c.j(EQ, "defensive_skills")
    c.cmp(0, 0x21)
    c.j(EQ, "right_striker")
    c.cmp(0, 0x22)
    c.j(NE, "find_striker")
    c.li(7, 0)  # A third participant has no corresponding HP window.
    c.jmp("event_done")
    c.label("parity_side")
    c.load_address(5, PARTICIPANTS)
    c.lwz(0, 5, 0x1C4)
    c.andi(0, 0, 2)
    c.j(NE, "event_done")
    c.lwz(0, 5, 0x4A4)
    c.andi(0, 0, 2)
    c.j(NE, "event_right")
    c.jmp("event_done")
    c.label("right_striker")
    c.li(8, 1)
    c.label("defensive_skills")
    for event in (0x45, 0x46, 0x49):
        c.cmp(9, event)
        c.j(EQ, "flip_defensive")
    c.jmp("encode_side")
    c.label("flip_defensive")
    c.d(26, 8, 8, 1)  # xori, switch to the receiving combatant
    c.label("encode_side")
    c.cmp(8, 0)
    c.j(EQ, "event_done")
    c.label("event_right")
    # Only mark nonempty bytes, including side effects on the same strike.
    for shift, high_half in ((0, False), (8, False), (0, True)):
        c.d(29 if high_half else 28, 7, 0, 127 << shift)
        c.j(EQ, "event_done")
        c.d(25 if high_half else 24, 7, 7, 128 << shift)
    c.label("event_done")
    c.mr(3, 7)
    c.e(0x4E800020)

    # Keep one notice process for the native HP owner's lifetime. It owns
    # one resource reference even when either lane is temporarily empty.
    c.label("enqueue")
    c.li(6, 0)
    c.jmp("enqueue_core")
    c.label("enqueue_highlight")
    c.li(6, EARLY_NOTICE)
    c.label("enqueue_core")
    c.enter(28, 48)
    c.mr(31, 6)
    c.mr(30, 3)
    c.load_address(3, BUFFER)
    c.lwz(29, 3, NOTICE_PROC)
    c.cmp(29, 0)
    c.j(NE, "insert")
    c.mr(3, 4)
    c.call(0x8000C090)
    c.cmp(3, 0)
    c.j(EQ, "enqueue_done")
    c.mr(4, 3)
    c.load_address(3, SCRIPT)
    c.call(0x8000CAC0)
    c.mr(29, 3)
    c.li(0, 0)
    c.stw(0, 29, TPL)
    for offset in range(LANES, LANES + 2 * LANE_SIZE, 4):
        c.stw(0, 29, offset)
    c.load_address(4, BUFFER)
    c.stw(29, 4, NOTICE_PROC)
    c.label("insert")
    c.andi(3, 30, 127)
    c.cmp(3, 0)
    c.j(EQ, "enqueue_done")
    c.andi(28, 30, 128)
    c.srwi(28, 28, 3)
    c.add(28, 29, 28)
    c.addi(28, 28, LANES)
    c.lbz(4, 28, TAIL)
    c.lbz(5, 28, HEAD)
    c.sub(5, 4, 5)
    c.andi(5, 5, 255)
    c.cmp(5, 8)
    c.j(LT, "append")
    c.lbz(5, 28, HEAD)
    c.addi(5, 5, 1)  # Prefer the latest activation when a lane is full.
    c.stb(5, 28, HEAD)
    c.label("append")
    c.andi(5, 4, 7)
    c.add(5, 28, 5)
    c.x(444, 3, 3, 31)
    c.stb(3, 5, 0)
    c.addi(4, 4, 1)
    c.stb(4, 28, TAIL)
    c.lbz(4, 28, TIMER)
    c.cmp(4, 18)
    c.j(LT, "insert_next")
    c.li(0, 18)
    c.stb(0, 28, TIMER)
    c.label("insert_next")
    c.srwi(30, 30, 8)
    c.jmp("insert")
    c.label("enqueue_done")
    c.leave(28, 48)

    c.label("release")
    c.load_address(4, BUFFER)
    c.lwz(0, 4, NOTICE_PROC)
    c.cmpw(0, 3)
    c.j(NE, "release_tpl")
    c.li(0, 0)
    c.stw(0, 4, NOTICE_PROC)
    c.label("release_tpl")
    c.lwz(3, 3, TPL)
    c.cmp(3, 0)
    c.e(0x4D820020)  # beqlr
    c.tail(0x8006CB6C)
    c.label("no_update")
    c.e(0x4E800020)

    hook(MAP_DRAW, branch(MAP_DRAW, 0x8017C23C, True), True)
    enabled("map_draw_native")
    c.enter(31)
    c.mr(31, 3)
    c.call(0x8017C23C)
    c.lbz(0, 31, 0x40)
    c.cmp(0, 0)
    c.j(EQ, "map_draw_done")
    c.load_address(3, BUFFER)
    c.lwz(3, 3, NOTICE_PROC)
    c.cmp(3, 0)
    c.j(EQ, "map_draw_done")
    c.lwz(4, 31, OWNER)
    c.lwz(5, 3, OWNER)
    c.cmpw(4, 5)
    c.j(NE, "map_draw_done")
    c.lwz(5, 4, 0x38)
    c.li(4, 0)
    c.cmpw(5, 31)
    c.j(EQ, "map_anchor")
    c.li(4, 1)
    c.label("map_anchor")
    c.load_address(5, TEXT)
    c.d(48, 1, 31, 0x30)
    c.d(48, 0, 5, 32)  # Half the native map HP frame width.
    c.e(0xEC21002A)
    c.d(48, 2, 31, 0x34)
    c.d(48, 0, 5, 36)
    c.e(0xFC020040)  # fcmpo cr0,f2,f0
    c.j(LT, "map_below")
    c.d(48, 0, 5, 40)
    c.e(0xFC020040)
    c.j(LT, "map_above")
    c.d(48, 0, 5, 64)  # Keep the entire prompt inside the bottom edge.
    c.e(0xFC020040)
    c.j(LE, "map_below")
    c.label("map_above")
    c.d(48, 0, 5, 44)  # Above HP, with clearance for the name.
    c.jmp("map_place")
    c.label("map_below")
    c.d(48, 0, 5, 48)  # Below HP, with clearance for the Laguz gauge.
    c.label("map_place")
    c.e(0xEC42002A)
    c.jmp("draw", link=True)
    c.label("map_draw_done")
    c.leave(31)
    c.label("map_draw_native")
    c.tail(0x8017C23C)

    hook(FULL_DRAW, 0x807F0008, False)
    enabled("full_draw_native")
    c.load_address(11, BUFFER)
    c.lwz(10, 11, BATTLE_CONTEXT)
    c.cmpw(31, 10)
    c.j(NE, "full_draw_native")
    c.lwz(3, 11, NOTICE_PROC)
    c.cmp(3, 0)
    c.j(EQ, "full_draw_native")
    c.enter(29, 48)
    c.mr(29, 3)
    c.li(30, 0)
    c.label("full_draw_side")
    c.slwi(4, 30, 2)
    c.add(4, 31, 4)
    c.lwz(4, 4, 0xA4)
    c.cmp(4, 0)
    c.j(EQ, "full_draw_next")
    for offset in (0x3C, 0x2C):
        c.lbz(0, 4, offset)
        c.cmp(0, 0)
        c.j(EQ, "full_draw_next")
    c.lwz(4, 4, 0x38)
    c.cmp(4, 0)
    c.j(EQ, "full_draw_next")
    c.lbz(0, 4, 0x2C)
    c.cmp(0, 0)
    c.j(EQ, "full_draw_next")
    c.lwz(0, 4, 0x6C)
    c.cmp(0, 0)
    c.j(LE, "full_draw_next")
    c.lwz(5, 31, 0x274)
    c.x(316, 5, 5, 30)  # xor, native participant-to-screen-side mapping
    c.andi(5, 5, 1)
    c.slwi(5, 5, 2)
    c.load_address(6, TEXT)
    c.add(5, 6, 5)
    c.d(48, 1, 5, 52)
    c.d(48, 2, 6, 60)
    c.mr(3, 29)
    c.mr(4, 30)
    c.jmp("draw", link=True)
    c.label("full_draw_next")
    c.addi(30, 30, 1)
    c.cmp(30, 2)
    c.j(LT, "full_draw_side")
    c.leave(29, 48, returns=False)
    c.label("full_draw_native")
    c.e(preimages[FULL_DRAW])
    c.tail(FULL_DRAW + 4)

    # r3 = notice process, r4 = combat participant, f1/f2 = center X / top Y.
    c.label("draw")
    c.enter(28, 64)
    c.mr(28, 3)
    c.slwi(4, 4, 4)
    c.add(29, 28, 4)
    c.addi(29, 29, LANES)
    c.d(52, 1, 1, 16)
    c.d(52, 2, 1, 20)
    c.lbz(4, 29, TIMER)
    c.cmp(4, 0)
    c.j(NE, "draw_current")
    c.lbz(4, 29, HEAD)
    c.lbz(5, 29, TAIL)
    c.cmpw(4, 5)
    c.j(EQ, "draw_done")
    c.andi(5, 4, 7)
    c.add(5, 29, 5)
    c.lbz(3, 5, 0)
    c.andi(3, 3, 127)
    c.stb(3, 29, CURRENT)
    c.addi(4, 4, 1)
    c.stb(4, 29, HEAD)
    c.li(4, 36)
    c.lbz(0, 5, 0)
    c.andi(0, 0, EARLY_NOTICE)
    c.j(EQ, "draw_current")
    c.li(4, EARLY_DURATION)
    c.label("draw_current")
    c.addi(4, 4, -1)
    c.stb(4, 29, TIMER)
    c.lbz(3, 29, CURRENT)
    c.call(0x800195B4)
    c.lwz(30, 3, 4)
    c.lwz(3, 28, TPL)
    c.cmp(3, 0)
    c.j(NE, "draw_frame")
    c.addi(3, 28, TPL)
    c.load_address(4, REPORT_TPL)
    c.call(0x8006E180)
    c.lwz(3, 28, TPL)
    c.label("draw_frame")
    c.load_address(4, FRAME)
    c.addi(5, 1, 16)
    c.call(DRAW_FRAME)
    c.load_address(31, TEXT)
    c.mr(3, 30)
    c.li(4, -1)
    c.d(48, 1, 31, 8)  # f1 = text scale
    c.call(0x80010354)
    c.e(0x6C638000)  # xoris r3,r3,0x8000, convert signed screen width
    c.stw(3, 1, 12)
    c.d(15, 0, 0, 0x4330)
    c.stw(0, 1, 8)
    c.call(0x8000A228)
    c.d(48, 1, 31, 12)
    c.call(0x80009BDC)
    c.li(3, 0)
    c.li(4, 0x13)
    c.call(0x8000A144)
    c.call(0x8000A218)
    c.d(50, 0, 1, 8)
    c.d(50, 1, 31, 16)
    c.d(48, 3, 31, 8)
    c.d(48, 4, 31, 24)
    c.d(48, 2, 1, 20)
    c.d(48, 6, 31, 4)
    c.e(0xEC42302A)  # fadds f2,f2,f6, label inset from the frame top
    c.e(0xEC000828)  # fsubs f0,f0,f1
    c.d(48, 1, 31, 0)
    c.d(48, 5, 1, 16)
    c.e(0xEC20287C)  # fnmsubs f1,f0,f1,f5 -> center - width / 2
    c.li(3, 1)
    c.li(4, 1)
    c.li(5, 0)
    c.mr(6, 30)
    c.e(0x4CC63242)
    c.call(0x8000F844)
    c.call(0x80009AF8)
    c.label("draw_done")
    c.leave(28, 64)

    c.label("clear_sidecar")
    c.li(4, 0)
    c.li(5, 256)
    c.tail(0x8000540C)

    words = c.finish()
    if birds:
        notice = PPC(MAP_BIRD_NOTICE, MAP_BIRD_NOTICE + 0x60)
        notice.load_address(12, FLAG)
        notice.lwz(12, 12, 0)
        notice.cmp(12, 1)
        notice.e(0x4C820020)  # bnelr
        notice.cmp(4, HAWK_NOTICE)
        notice.li(5, HAWK)
        notice.j(EQ, "participant")
        notice.cmp(4, IRE_NOTICE)
        notice.li(5, IRE)
        notice.j(EQ, "participant")
        notice.li(5, RAVEN)
        notice.label("participant")
        notice.cmp(3, 1)
        notice.j(GT, "done")  # No HP window for the third participant.
        notice.slwi(3, 3, 7)
        notice.add(3, 3, 5)
        notice.load_address(4, MAP_PARENT)
        notice.tail(c.labels["enqueue"])
        notice.label("done")
        notice.e(0x4E800020)
        words.update(notice.finish())
    if birds:
        notice_decode = PPC(FULL_VISUAL_NOTICES, 0x817D8400)
        notice_decode.li(7, 0)
        notice_decode.andi(0, 6, ROAR_VISUAL_BLOCK | HAWK_NOTICE | RAVEN_NOTICE)
        notice_decode.j(EQ, "full_disarm")
        notice_decode.li(7, 70)
        # Native 56 owns the effect clip. The 57 hit can sit outside the
        # skill block and is never guaranteed to pass through this decoder.
        notice_decode.andi(0, 0, HAWK_NOTICE | RAVEN_NOTICE)
        notice_decode.j(EQ, "full_disarm")
        notice_decode.cmp(0, HAWK_NOTICE)
        notice_decode.li(7, HAWK)
        notice_decode.j(EQ, "full_disarm")
        notice_decode.cmp(0, IRE_NOTICE)
        notice_decode.li(7, IRE)
        notice_decode.j(EQ, "full_disarm")
        notice_decode.li(7, RAVEN)
        notice_decode.label("full_disarm")
        # A confirmed hit's 57 entry is not always in the full decoder's current
        # block. Read its notice from the enclosing 56, as for the other effects.
        notice_decode.andi(0, 6, DISARM_VISUAL_BLOCK)
        notice_decode.j(EQ, "full_has_extra")
        notice_decode.cmp(7, 0)
        notice_decode.j(EQ, "full_only_disarm")
        notice_decode.addi(7, 7, 97 << 8)
        notice_decode.jmp("full_has_extra")
        notice_decode.label("full_only_disarm")
        notice_decode.li(7, 97)
        notice_decode.label("full_has_extra")
        notice_decode.cmp(7, 0)
        notice_decode.j(NE, "notice_side")
        notice_decode.tail(full_event_native)
        notice_decode.label("notice_side")
        notice_decode.tail(full_notice_side)
        words.update(notice_decode.finish())
    early_words, original = map_ranged_notices(c.labels["event_skills"], c.labels["enqueue_highlight"])
    assert rom.u32(MAP_EFFECT_FLAGS) == original
    hooks[MAP_EFFECT_FLAGS] = branch(MAP_EFFECT_FLAGS, MAP_NOTICES, True)
    preimages[MAP_EFFECT_FLAGS] = original
    words.update(early_words)
    words.update(frame_data(FRAME, -76, 0, 76, 40))
    text = struct.pack(
        ">4fd11f", 0.5, 7, 1, -1, 4503601774854144.0, 0, 0, 134, 64, 236, -60, 72, 166, 441, 114, 332
    )
    words.update({TEXT + i: int.from_bytes(text[i : i + 4], "big") for i in range(0, len(text), 4)})
    words.update({CLIPS + i: 0 for i in range(0, 512, 4)})
    words[BUFFER] = words[BUFFER + 4] = 0
    # The parent destroys this yielded process and runs its cleanup.
    script = (0x2004, c.labels["release"], 0x100A, 0x201A, c.labels["no_update"], 0)
    words.update({SCRIPT + 4 * i: w for i, w in enumerate(script)})
    table = bytes(EVENTS.get(i, 0) for i in range(0x35, 0x4D))
    words.update({TABLE + i: int.from_bytes(table[i : i + 4], "big") for i in range(0, len(table), 4)})
    if birds or native_fear:
        fear_words, fear_hooks, fear_preimages = fear_presentation.build(
            c.labels["enqueue"], c.labels["enqueue_highlight"], c.labels["draw"], BUFFER, FLAG, native_only=native_fear
        )
        assert not words.keys() & fear_words.keys()
        assert not hooks.keys() & fear_hooks.keys()
        words.update(fear_words)
        hooks.update(fear_hooks)
        preimages.update(fear_preimages)
    if birds:
        from laguz_active_presentation import build as active_presentation

        active, active_hooks, active_preimages = active_presentation(c.labels["draw"], FLAG)
        assert not words.keys() & active.keys()
        assert not hooks.keys() & active_hooks.keys()
        words.update(active)
        hooks.update(active_hooks)
        preimages.update(active_preimages)
    return {**words, **bird_words}, hooks, preimages
