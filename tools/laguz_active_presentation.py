"""Map HUD for the three Laguz commands and the Wing Guard effect."""

import struct

from laguz_transform_lab import rom
from patch_ppc import PPC

FLAG = 0x800038FC
SHOW, WING_FEEDBACK = 0x817D4C00, 0x817D4E00
SCRIPT, POSITION = 0x817D4F60, 0x817D4F80
LEAD, VORTEX_EXP, DELAY_DISPATCH = 0x817D5140, 0x817D5240, 0x817D52C0
LEAD_SCRIPT, EXP_SCRIPT, END = 0x817D5300, 0x817D5320, 0x817D5340
ACTION_SITE, NATIVE_ACTION = 0x8027F724, 0x80028184
VORTEX_EXP_SITE, NATIVE_VORTEX_EXP = 0x802919E4, 0x801B3B18
MAP_EXP_SITE, NATIVE_MAP_EXP, MAP_BATTLE_PROC = 0x8028496C, 0x8009713C, 0x8028473C
EXP_RESUME = DELAY_DISPATCH + 12
PROC_START, PROC_ALLOC = 0x8000CA70, 0x8000CAC0
EFFECT_SCRIPT, WING_EFFECT = 0x802804E8, 0x34  # Support proc +0x34 is the owned effect.
LIFETIME, FRAMES = 0x30, 32
INTRO_FRAMES, WING_WINDUP_FRAMES, RECOVERY_FRAMES = 36, 10, 18
NOTICE_TREE = 4  # The native map visualizer's scheduler tree.
EQ, NE = 0x41820000, 0x40820000
BLR = 0x4E800020


def build(draw, hud_flag):
    from combat_skill_hud import CURRENT, LANES, TIMER, TPL
    from laguz_masteries import HAWK, RAVEN, ROAR
    from laguz_active_rewards import ACTION, GUARD_MARK, NATIVE_WAIT, ROAR_ACTION, VORTEX_ACTION
    from wing_guard_assets import DATA as WING_KEY

    c = PPC(SHOW, WING_FEEDBACK)
    # r3 = active map action, r4 = skill ID. The notice runs on its own
    # scheduler tree so a waiting map action cannot pause its timer.
    for flag in (FLAG, hud_flag):
        c.load_address(12, flag)
        c.lwz(12, 12, 0)
        c.cmp(12, 1)
        c.e(0x4C820020)  # bnelr
    c.cmp(3, 0)
    c.e(0x4D820020)  # beqlr
    c.enter(31)
    c.mr(31, 4)
    c.li(4, NOTICE_TREE)
    c.load_address(3, SCRIPT)
    c.call(PROC_ALLOC)
    c.cmp(3, 0)
    c.j(EQ, "done")
    c.lwz(0, 3, 0)
    c.load_address(12, SCRIPT)
    c.cmpw(0, 12)
    c.j(NE, "done")
    c.li(0, 0)
    c.stw(0, 3, TPL)
    c.stb(31, 3, LANES + CURRENT)
    c.li(0, FRAMES)
    c.stw(0, 3, LIFETIME)
    c.mr(4, 3)
    draw_address = c.pc
    c.load_address(3, 0)
    c.call(0x800584C8)
    c.label("done")
    c.leave(31)

    c.label("draw")
    c.li(0, 2)  # Lifetime is advanced by the map proc, not the renderer.
    c.stb(0, 3, LANES + TIMER)
    c.load_address(12, POSITION)
    c.d(48, 1, 12, 0)
    c.d(48, 2, 12, 4)
    c.li(4, 0)
    c.tail(draw)

    c.label("tick")
    c.lwz(4, 3, LIFETIME)
    c.d(13, 4, 4, -1)
    c.stw(4, 3, LIFETIME)
    c.e(0x4C820020)
    c.tail(0x8000C158)

    c.label("release")
    c.lwz(3, 3, TPL)
    c.cmp(3, 0)
    c.e(0x4D820020)
    c.tail(0x8006CB6C)
    c.words[draw_address] |= c.labels["draw"] >> 16
    c.words[draw_address + 4] |= c.labels["draw"] & 0xFFFF
    script = (0x2004, c.labels["release"], 0x100A, 0x201A, c.labels["tick"], 0)
    words = c.finish()
    words.update({SCRIPT + 4 * i: value for i, value in enumerate(script)})
    words.update(dict(zip((POSITION, POSITION + 4), struct.unpack(">2I", struct.pack(">2f", 304, 84)))))

    c = PPC(WING_FEEDBACK, SCRIPT)
    # r3 = actor, r4 = its support/EXP process. The active presentation
    # switch is independent of the global combat skill HUD switch.
    c.load_address(12, FLAG)
    c.lwz(12, 12, 0)
    c.cmp(12, 1)
    c.e(0x4C820020)
    c.cmp(4, 0)
    c.e(0x4D820020)
    c.enter(29)
    c.mr(31, 3)
    c.mr(30, 4)
    c.load_address(3, WING_KEY)
    c.call(0x80052EEC)
    c.cmp(3, 0)
    c.j(EQ, "done")
    c.mr(29, 3)
    c.stw(3, 30, WING_EFFECT)
    c.mr(4, 31)
    c.call(0x80052988)
    c.mr(3, 29)
    c.mr(4, 31)
    # Anchor the Barrier effect to the actor acting as its own target.
    c.call(0x80052994)
    c.mr(3, 29)
    c.call(0x80052328)
    c.label("done")
    c.leave(29)
    words.update(c.finish())

    def enabled(c, flag, fallback):
        c.load_address(12, flag)
        c.lwz(12, 12, 0)
        c.cmp(12, 1)
        c.j(NE, fallback)

    def schedule(c, script, native):
        c.mr(4, 31)
        c.load_address(3, script)
        c.call(PROC_START)
        c.cmp(3, 0)
        c.j(NE, "done")
        c.mr(3, 31)
        c.call(native)
        c.label("done")
        c.leave(31)

    c = PPC(LEAD, VORTEX_EXP)
    enabled(c, FLAG, "native")
    enabled(c, hud_flag, "native")
    c.load_address(12, ACTION)
    c.lbz(0, 12, 8)
    for action, skill in ((VORTEX_ACTION, RAVEN), (ROAR_ACTION, ROAR)):
        c.li(4, skill)
        c.cmp(0, action)
        c.j(EQ, "notice")
    c.cmp(0, NATIVE_WAIT)
    c.j(NE, "native")
    c.load_address(11, GUARD_MARK)
    c.lwz(11, 11, 0)
    c.cmp(11, 0)
    c.j(EQ, "native")
    c.lwz(12, 12, 0)
    c.cmpw(11, 12)
    c.j(NE, "native")
    c.li(4, HAWK)
    c.label("notice")
    c.enter(31)
    c.mr(31, 3)
    c.call(SHOW)
    schedule(c, LEAD_SCRIPT, NATIVE_ACTION)
    c.label("native")
    c.tail(NATIVE_ACTION)
    words.update(c.finish())

    c = PPC(VORTEX_EXP, DELAY_DISPATCH)
    enabled(c, FLAG, "native")
    c.load_address(12, ACTION)
    c.lbz(0, 12, 8)
    c.cmp(0, VORTEX_ACTION)
    c.j(NE, "native")
    c.enter(31)
    c.mr(31, 3)
    schedule(c, EXP_SCRIPT, EXP_RESUME)
    c.label("native")
    c.tail(EXP_RESUME)
    words.update(c.finish())

    c = PPC(DELAY_DISPATCH, LEAD_SCRIPT)
    c.lwz(3, 3, 0x18)  # Give the original callback its parent process.
    c.tail(NATIVE_ACTION)
    c.lwz(3, 3, 0x18)
    assert c.pc == EXP_RESUME
    c.lwz(11, 3, 0)
    c.load_address(12, MAP_BATTLE_PROC)
    c.cmpw(11, 12)
    c.j(EQ, "map_exp")
    c.tail(NATIVE_VORTEX_EXP)
    c.label("map_exp")
    c.tail(NATIVE_MAP_EXP)
    words.update(c.finish())
    for location, frames, callback in (
        (LEAD_SCRIPT, INTRO_FRAMES, DELAY_DISPATCH),
        (EXP_SCRIPT, RECOVERY_FRAMES, DELAY_DISPATCH + 8),
    ):
        sequence = ((frames << 16) | 0x100A, 0x200F, callback, 0)
        words.update({location + 4 * i: value for i, value in enumerate(sequence)})

    assert all(SHOW <= a < END for a in words)
    preimages = {
        ACTION_SITE: NATIVE_ACTION,
        VORTEX_EXP_SITE: NATIVE_VORTEX_EXP,
        MAP_EXP_SITE: NATIVE_MAP_EXP,
    }
    assert all(rom.u32(a) == v and rom.u32(a - 4) == 0x200F for a, v in preimages.items())
    return words, {ACTION_SITE: LEAD, VORTEX_EXP_SITE: VORTEX_EXP, MAP_EXP_SITE: VORTEX_EXP}, preimages
