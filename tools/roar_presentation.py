"""Native full and map battle presentation for confirmed mastery and Disarm hits."""

import struct

from combat_skill_hud import DISARM_VISUAL_BLOCK as DISARM_BLOCK
from combat_skill_hud import EXTRA, MAP_BIRD_NOTICE, MARK, ROAR_VISUAL_BLOCK, TIMELINE
from laguz_transform_lab import branch, rom
from patch_ppc import PPC

BIRD_EFFECTS, BIRD_MAP = 0x817E1848, 0x817D6500
WRATH_KEYS = 0x817D55D8
EFFECT_COUNT, EFFECT_READ, EFFECT_PENDING, EFFECT_KEY, EFFECT_QUEUE = 0, 1, 2, 4, 8
EFFECT_LIMIT = 64
BIRD_BITS = 0x30
FULL_EFFECT_ENTRY, FULL_EFFECT_SITE = 0x817D73D4, 0x80052EEC
FULL_LOAD_ENTRY, FULL_LOAD_SITE = 0x817DFD70, 0x800CC22C

MARK_ROAR, FULL_WRATH, FULL_CRITICAL = 0x817DFF84, 0x817E036C, 0x817E0DA4
FULL_IMPACT_INIT, FULL_IMPACT_REAL = 0x817E0DFC, 0x817E0E08
FULL_IMPACT_LOAD, FULL_IMPACT = 0x817D81D0, 0x817D81E0
FULL_HIT_HP, FULL_HIT_CAMERA = 0x817D82C0, 0x817D82D4
# Native command +0x14 and scene +0x178 are byte fields followed by padding.
# The command vector copies all 0x58 bytes, including this one-byte marker.
BORROWED_COMMAND, BORROWED_SCENE = 0x15, 0x179
FULL_IMPACT_INIT_SITE, FULL_IMPACT_LOAD_SITE = 0x800CBC1C, 0x800CB8B0
FULL_IMPACT_REAL_SITE = 0x800CBD70
FULL_IMPACT_SITES = (0x800CF058, 0x800CF834, 0x800CFCDC)
FULL_HIT_HP_SITE, FULL_HIT_CAMERA_SITE = 0x800CF06C, 0x800CF080
NATIVE_FULL_IMPACT = 0x80112380
NATIVE_FULL_HP = 0x801946B0
MAP_EVENT, MAP_STRIKER, MAP_IMPACT = 0x817E065C, 0x817E401C, 0x817E5F54
MAP_WAVE, SOUND = 0x817E3A84, 0x817E1834
FULL_DISARM, MAP_DISARM, DISARM_EFFECT = 0x817D818C, 0x817E6118, 0x817E01B0
MARK_BLOCK = 0x817E01C0
MAP_COEXISTING_ROAR = 0x817D82B0
WRATH_SITE, CRITICAL_SITE, MAP_SITE = 0x800CC50C, 0x800CBDA8, 0x80095CE0
WRATH_EVENT, STRIKE_MARK, HIT_MARK, MAP_CONSUMED = 0x3E, ROAR_VISUAL_BLOCK, 8, 0x40
# DISARM_BLOCK shares the bit with MAP_CONSUMED on a different event type.
DISARM_EVENT, DISARM_NOTICE = 0x43, 2
SMITE_EFFECT, SNARL_REACTION = 0x802727FC, 0x80181F30
BEQ, BNE, BGT, BLT, BGE = 0x41820000, 0x40820000, 0x41810000, 0x41800000, 0x40800000


def build(*, birds=False):
    if birds:
        from bird_wrath_assets import resources

        _, bird_keys, _, _, _ = resources()
        assert len(bird_keys) == 3

    def select_wrath_key(c, mark):
        c.srwi(5, mark, 4)
        c.slwi(5, 5, 2)
        c.load_address(12, WRATH_KEYS - 4)
        c.x(23, 3, 12, 5)  # lwzx from three consecutive variants

    pre = {
        WRATH_SITE: 0x4180FB88,
        CRITICAL_SITE: 0x809901FC,
        MAP_SITE: 0x7C0400AE,
        FULL_IMPACT_INIT_SITE: 0x901A001C,
        FULL_IMPACT_LOAD_SITE: 0x83240018,
        FULL_IMPACT_REAL_SITE: 0x901A0018,
        FULL_HIT_CAMERA_SITE: 0xC0260084,
        FULL_HIT_HP_SITE: branch(FULL_HIT_HP_SITE, NATIVE_FULL_HP, True),
    }
    pre.update({site: branch(site, NATIVE_FULL_IMPACT, True) for site in FULL_IMPACT_SITES})
    assert all(rom.u32(a) == v for a, v in pre.items())
    assert rom.u32(0x802886E8 + (WRATH_EVENT - 10) * 4) == 0x800CC110
    assert rom.u32(0x802886E8 + (DISARM_EVENT - 10) * 4) == 0x800CC11C
    assert rom.u32(0x8019B250) == branch(0x8019B250, SNARL_REACTION, True)
    sound = b"SFX_EVT_BEAST_ROAR1\0"
    sound += bytes(-len(sound) % 4)
    words = {SOUND + 4 * i: v for i, (v,) in enumerate(struct.iter_unpack(">I", sound))}
    if birds:
        effect = b"EID_WPBK_HIT\0".ljust(16, b"\0")
        words.update({DISARM_EFFECT + 4 * i: v for i, (v,) in enumerate(struct.iter_unpack(">I", effect))})
        words.update({WRATH_KEYS + 4 * i: key for i, key in enumerate(bird_keys)})
        # Keep the native map action selected by the actual hit result. Ire
        # has its own notice and aura. Faking a critical can replay a dragon's
        # map clip and send another launch marker for the same strike.

    # Keep the hit index for the map renderer and the native skill block
    # index for the full renderer. Neither marker changes the combat events.
    c = PPC(MARK_ROAR, 0x817E0000)
    c.load_address(5, TIMELINE)
    c.cmpw(3, 5)
    c.j(BNE, "hud")
    c.lhz(5, 3, 0)
    c.cmp(5, 254)
    c.j(BGT, "hud")
    c.load_address(6, EXTRA)
    c.add(6, 6, 5)
    c.lbz(7, 6, 0)
    c.cmp(4, DISARM_NOTICE)
    c.j(BEQ, "write_hit")
    c.d(24, 7, 7, HIT_MARK)
    c.label("write_hit")
    c.x(444, 7, 7, 4)
    c.stb(7, 6, 0)
    c.slwi(7, 5, 2)
    c.add(7, 7, 3)
    c.label("previous")
    c.cmp(5, 0)
    c.j(BEQ, "hud")
    c.addi(5, 5, -1)
    c.addi(6, 6, -1)
    c.lbz(0, 7, 0)
    c.addi(7, 7, -4)
    c.cmp(0, 0x57)
    c.j(BEQ, "hud")
    c.cmp(0, 0x56)
    c.j(BNE, "previous")
    c.tail(MARK_BLOCK)
    c.label("hud")
    c.tail(MARK)
    words.update(c.finish())

    c = PPC(MARK_BLOCK, 0x817E0200)
    c.lbz(7, 6, 0)
    c.cmp(4, DISARM_NOTICE)
    c.j(BEQ, "disarm_block")
    c.d(24, 7, 7, STRIKE_MARK)
    if birds:
        c.e(0x508706B6)  # rlwimi r7,r4,0,26,27: copy only the bird kind
    c.jmp("write_block")
    c.label("disarm_block")
    c.d(24, 7, 7, DISARM_BLOCK)
    c.label("write_block")
    c.stb(7, 6, 0)
    c.tail(MARK)
    words.update(c.finish())

    # At the end of native script 56, process one visual-only Wrath record
    # through the normal effect list and preload handler. The read cursor
    # must finish at exactly the same native event as it did on entry.
    c = PPC(FULL_WRATH, 0x817E0440)
    c.j(BLT, "native_loop")
    c.j(BGT, "native_end")
    c.lwz(4, 29, 0x1FC)
    c.load_address(3, TIMELINE)
    c.cmpw(3, 4)
    c.j(BNE, "native_end")
    c.lhz(5, 4, 0)
    c.sub(6, 5, 25)
    c.addi(6, 6, -1)
    c.d(10, 0, 6, 254)  # cmplwi
    c.j(BGT, "native_end")
    c.load_address(3, EXTRA)
    c.x(87, 8, 3, 6)  # lbzx
    if birds:
        c.andi(0, 8, DISARM_BLOCK)
        c.j(BNE, "disarm_full")
        roar_full = c.pc
    c.andi(0, 8, STRIKE_MARK)
    c.j(BEQ, "native_end")
    c.lwz(6, 30, 0x50)
    c.d(10, 0, 6, 4)  # cmplwi
    c.j(0x40800000, "native_end")
    c.addi(7, 30, 0x30)
    c.label("check_wrath")
    c.cmp(6, 0)
    c.j(BEQ, "add_wrath")
    c.lwz(0, 7, 0)
    c.cmp(0, WRATH_EVENT - 0x35)
    c.j(BEQ, "native_end")
    c.addi(6, 6, -1)
    c.addi(7, 7, 4)
    c.jmp("check_wrath")
    c.label("add_wrath")
    if birds:
        c.load_address(3, BIRD_EFFECTS)
        c.andi(8, 8, BIRD_BITS)
        c.stb(8, 3, EFFECT_PENDING)
    c.addi(0, 5, -1)
    c.d(44, 0, 4, 0)  # sth
    c.li(4, WRATH_EVENT)
    c.tail(0x800CC110)
    if birds:
        c.label("disarm_full")
        c.tail(FULL_DISARM)
    c.label("native_loop")
    c.tail(0x800CC094)
    c.label("native_end")
    c.tail(WRATH_SITE + 4)
    words.update(c.finish())

    if birds:
        # Use the original weapon-break effect slot for presentation only.
        # The combat timeline retains its original event codes and item state.
        c = PPC(FULL_DISARM, 0x817D8200)
        c.lwz(6, 30, 0x54)
        c.d(10, 0, 6, 4)
        c.j(0x40800000, "continue")
        c.addi(7, 30, 0x40)
        c.label("check")
        c.cmp(6, 0)
        c.j(BEQ, "add")
        c.lwz(0, 7, 0)
        c.cmp(0, DISARM_EVENT - 0x35)
        c.j(BEQ, "continue")
        c.addi(6, 6, -1)
        c.addi(7, 7, 4)
        c.jmp("check")
        c.label("add")
        c.addi(0, 5, -1)
        c.d(44, 0, 4, 0)
        c.li(4, DISARM_EVENT)
        c.tail(0x800CC11C)
        c.label("continue")
        c.tail(roar_full)
        words.update(c.finish())

    # Mark only clips promoted here. A native critical event can follow the
    # mastery event and then clears the marker before the command is copied.
    c = PPC(FULL_CRITICAL, FULL_IMPACT_INIT)
    c.e(pre[CRITICAL_SITE])
    c.lwz(0, 26, 0x18)
    c.cmp(0, 0)
    c.j(BNE, "native")
    c.load_address(3, TIMELINE)
    c.cmpw(3, 4)
    c.j(BNE, "native")
    c.lhz(3, 4, 0)
    c.sub(3, 3, 28)
    c.addi(3, 3, -1)
    c.d(10, 0, 3, 254)  # cmplwi
    c.j(BGT, "native")
    c.load_address(5, EXTRA)
    c.x(87, 0, 5, 3)
    c.andi(0, 0, HIT_MARK)
    c.j(BEQ, "native")
    c.li(0, 1)
    c.stw(0, 26, 0x18)  # Keep the impact result at +0x1c intact.
    c.stb(0, 26, BORROWED_COMMAND)
    c.label("native")
    c.tail(CRITICAL_SITE + 4)
    words.update(c.finish())

    c = PPC(FULL_IMPACT_INIT, FULL_IMPACT_REAL)
    c.e(pre[FULL_IMPACT_INIT_SITE])  # r0 is the native zero for a fresh strike.
    c.stb(0, 26, BORROWED_COMMAND)
    c.tail(FULL_IMPACT_INIT_SITE + 4)
    words.update(c.finish())

    c = PPC(FULL_IMPACT_REAL, 0x817E0E20)
    c.e(pre[FULL_IMPACT_REAL_SITE])
    c.li(12, 0)
    c.stb(12, 26, BORROWED_COMMAND)
    c.tail(FULL_IMPACT_REAL_SITE + 4)
    words.update(c.finish())

    c = PPC(FULL_IMPACT_LOAD, FULL_IMPACT)
    c.lbz(25, 4, BORROWED_COMMAND)
    c.stb(25, 3, BORROWED_SCENE)
    c.e(pre[FULL_IMPACT_LOAD_SITE])
    c.tail(FULL_IMPACT_LOAD_SITE + 4)
    words.update(c.finish())

    # Some animation states request the defender's critical impact based on
    # the attack clip. Keep the ordinary hit and the native death argument.
    c = PPC(FULL_IMPACT, 0x817D8200)
    c.cmp(4, 1)
    c.j(BNE, "impact")
    c.lbz(12, 31, BORROWED_SCENE)
    c.cmp(12, 1)
    c.j(BNE, "impact")
    c.li(4, 0)
    c.label("impact")
    c.tail(NATIVE_FULL_IMPACT)
    words.update(c.finish())

    # The melee critical clip also selects stronger HP-number motion and
    # impact camera recoil. Use the ordinary melee settings on borrowed hits.
    c = PPC(FULL_HIT_HP, FULL_HIT_CAMERA)
    c.lbz(12, 31, BORROWED_SCENE)
    c.cmp(12, 1)
    c.j(BNE, "hp")
    c.li(5, 0)
    c.label("hp")
    c.tail(NATIVE_FULL_HP)
    words.update(c.finish())

    c = PPC(FULL_HIT_CAMERA, 0x817D8300)
    c.lbz(12, 31, BORROWED_SCENE)
    c.cmp(12, 1)
    c.j(BNE, "critical_camera")
    c.e(0xC0260080)  # lfs f1,0x80(r6), as in the ordinary melee impact
    c.tail(FULL_HIT_CAMERA_SITE + 4)
    c.label("critical_camera")
    c.e(pre[FULL_HIT_CAMERA_SITE])
    c.tail(FULL_HIT_CAMERA_SITE + 4)
    words.update(c.finish())

    c = PPC(MAP_EVENT, 0x817E0700)
    c.load_address(9, TIMELINE)
    c.cmpw(4, 9)
    c.j(BNE, "native")
    c.d(10, 0, 8, 254)  # cmplwi
    c.j(BGT, "native")
    c.load_address(9, EXTRA)
    c.add(9, 9, 8)
    c.lbz(10, 9, 0)
    if birds:
        c.andi(11, 10, HIT_MARK | DISARM_NOTICE)
        c.j(BEQ, "native")
        c.andi(11, 10, MAP_CONSUMED)
    else:
        c.andi(11, 10, HIT_MARK | MAP_CONSUMED)
        c.cmp(11, HIT_MARK)
    c.j(BNE, "native")
    c.d(24, 10, 10, MAP_CONSUMED)
    c.stb(10, 9, 0)
    c.enter(size=48)
    for register in range(3, 9):
        c.stw(register, 1, 8 + 4 * (register - 3))
    c.mr(3, 4)
    c.mr(4, 8)
    c.andi(6, 10, BIRD_BITS | HIT_MARK | DISARM_NOTICE if birds else BIRD_BITS)
    c.call(MAP_STRIKER)
    for register in range(3, 9):
        c.lwz(register, 1, 8 + 4 * (register - 3))
    c.leave(size=48, returns=False)
    c.addi(0, 5, 4)
    c.label("native")
    c.e(pre[MAP_SITE])
    c.tail(MAP_SITE + 4)
    words.update(c.finish())

    c = PPC(MAP_STRIKER, 0x817E4090)
    c.slwi(5, 4, 2)
    c.add(5, 3, 5)
    c.label("previous")
    c.cmp(4, 0)
    c.j(BEQ, "done")
    c.lbz(3, 5, 0)
    c.addi(4, 4, -1)
    c.addi(5, 5, -4)
    c.cmp(3, 0x20)
    c.j(BEQ, "found")
    c.cmp(3, 0x21)
    c.j(BEQ, "found")
    c.cmp(3, 0x22)
    c.j(BNE, "previous")
    c.label("done")
    c.e(0x4E800020)
    c.label("found")
    c.addi(3, 3, -0x20)
    if birds:
        c.andi(0, 6, DISARM_NOTICE)
        c.j(BNE, "disarm_map")
        c.andi(6, 6, BIRD_BITS)
    else:
        c.cmp(6, 0)
    c.j(BNE, "bird_map")
    c.tail(MAP_IMPACT)
    c.label("bird_map")
    c.tail(BIRD_MAP)
    if birds:
        c.label("disarm_map")
        c.cmp(3, 1)
        c.e(0x4D810020)  # bgtlr: only two participants have a paired defender.
        c.tail(MAP_DISARM)
    words.update(c.finish())

    if birds:
        c = PPC(MAP_DISARM, 0x817E6190)
        c.enter(30, 48)
        c.mr(30, 3)
        c.andi(0, 6, HIT_MARK)
        c.j(BEQ, "target")
        c.call(MAP_COEXISTING_ROAR)
        c.label("target")
        c.d(26, 30, 3, 1)
        c.call(0x8009664C)
        c.mr(30, 3)
        c.cmp(3, 0)
        c.j(BEQ, "done")
        c.load_address(3, DISARM_EFFECT)
        c.li(4, 0)
        c.call(FULL_EFFECT_SITE)
        c.cmp(3, 0)
        c.j(BEQ, "done")
        c.mr(4, 30)
        c.mr(30, 3)
        c.call(0x80052988)
        c.mr(3, 30)
        c.call(0x80052328)
        c.label("done")
        c.leave(30, 48)
        words.update(c.finish())

        c = PPC(MAP_COEXISTING_ROAR, 0x817D8300)
        if birds:
            c.andi(6, 6, BIRD_BITS)
            c.j(BEQ, "roar")
            c.tail(BIRD_MAP)
            c.label("roar")
        c.tail(MAP_IMPACT)
        words.update(c.finish())

    c = PPC(MAP_IMPACT, 0x817E6000)
    c.enter(29, 48)
    c.mr(31, 3)
    c.call(0x8009664C)
    c.mr(30, 3)
    c.d(26, 31, 3, 1)  # xori r3,r31,1
    c.call(0x8009664C)
    c.mr(29, 3)
    c.cmp(30, 0)
    c.j(BEQ, "done")
    c.cmp(29, 0)
    c.j(BEQ, "done")
    c.load_address(3, SOUND)
    c.li(4, 100)
    c.call(0x80144F04)
    c.mr(3, 29)
    c.li(4, 0)
    c.li(5, 16)
    c.li(6, 0)
    c.call(0x80182500)  # Native Snarl's temporary target presentation.
    c.mr(3, 29)
    c.li(4, 0)
    c.call(SNARL_REACTION)
    c.call(MAP_WAVE)  # r30 and r29 are still the source and target models.
    c.label("done")
    c.leave(29, 48)
    words.update(c.finish())

    c = PPC(MAP_WAVE, 0x817E3B00)
    c.enter(size=32)
    c.load_address(3, SMITE_EFFECT)
    c.li(4, 0)
    c.call(0x80052EEC)
    c.cmp(3, 0)
    c.j(BEQ, "done")
    c.stw(3, 1, 8)
    for f, offset in ((1, 4), (2, 8), (3, 12)):
        c.d(48, f, 29, offset)
    c.call(0x8005296C)
    for f, unit, offset in ((1, 30, 4), (2, 30, 8), (3, 29, 4), (4, 29, 8)):
        c.d(48, f, unit, offset)
    c.call(0x80058700)
    c.lwz(3, 1, 8)
    c.lwz(3, 3, 0x30)
    c.d(52, 1, 3, 0x24)
    c.label("done")
    c.leave()
    words.update(c.finish())
    if birds:
        c = PPC(BIRD_MAP, 0x817D6588)
        c.enter(29, 48)
        c.mr(31, 6)
        c.mr(29, 3)
        c.call(0x8009664C)
        c.mr(30, 3)
        c.cmp(30, 0)
        c.j(BEQ, "done")
        c.mr(3, 29)
        c.mr(4, 31)
        c.call(MAP_BIRD_NOTICE)
        select_wrath_key(c, 31)
        c.li(4, 0)
        c.call(FULL_EFFECT_SITE)
        c.mr(29, 3)
        c.cmp(29, 0)
        c.j(BEQ, "done")
        c.mr(3, 29)
        c.mr(4, 30)
        c.call(0x80052988)
        c.mr(3, 29)
        c.call(0x80052328)
        c.label("done")
        c.leave(29, 48)
        words.update(c.finish())
        words[BIRD_EFFECTS] = words[BIRD_EFFECTS + 4] = 0

        # Queue the actual native Wrath resource key and variants in preload
        # order. Ordinary Wrath and Roar occupy their own untinted entries.
        c = PPC(FULL_LOAD_ENTRY, 0x817DFE00)
        c.cmp(31, WRATH_EVENT - 0x35)
        c.j(BNE, "native")
        c.load_address(12, BIRD_EFFECTS)
        c.lbz(5, 12, EFFECT_COUNT)
        c.cmp(5, EFFECT_LIMIT)
        c.j(BGE, "native")
        c.stw(3, 12, EFFECT_KEY)
        c.lbz(6, 12, EFFECT_PENDING)
        c.addi(7, 12, EFFECT_QUEUE)
        c.x(215, 6, 7, 5)  # stbx
        c.addi(5, 5, 1)
        c.stb(5, 12, EFFECT_COUNT)
        c.li(0, 0)
        c.stb(0, 12, EFFECT_PENDING)
        c.cmp(6, 0)
        c.j(BEQ, "native")
        select_wrath_key(c, 6)
        c.label("native")
        c.tail(0x80054B70)
        words.update(c.finish())

        # Native playback still supplies the original key. Select the same
        # private pack as preload for this occurrence, without overriding RGBA.
        c = PPC(FULL_EFFECT_ENTRY, 0x817D7480)
        c.load_address(12, BIRD_EFFECTS)
        c.lwz(0, 12, EFFECT_KEY)
        c.cmpw(3, 0)
        c.j(BNE, "native")
        c.lbz(5, 12, EFFECT_COUNT)
        c.lbz(6, 12, EFFECT_READ)
        c.cmpw(6, 5)
        c.j(BGE, "native")
        c.addi(7, 12, EFFECT_QUEUE)
        c.x(87, 5, 7, 6)  # lbzx
        c.addi(6, 6, 1)
        c.stb(6, 12, EFFECT_READ)
        c.cmp(5, 0)
        c.j(BEQ, "native")
        select_wrath_key(c, 5)
        c.label("native")
        c.e(0x9421FFE0)
        c.tail(FULL_EFFECT_SITE + 4)
        words.update(c.finish())
        pre[FULL_LOAD_SITE] = branch(FULL_LOAD_SITE, 0x80054B70, True)
        pre[FULL_EFFECT_SITE] = 0x9421FFE0
        assert all(rom.u32(site) == pre[site] for site in (FULL_LOAD_SITE, FULL_EFFECT_SITE))
    hooks = {
        site: branch(site, entry)
        for site, entry in (
            (WRATH_SITE, FULL_WRATH),
            (CRITICAL_SITE, FULL_CRITICAL),
            (MAP_SITE, MAP_EVENT),
            (FULL_IMPACT_INIT_SITE, FULL_IMPACT_INIT),
            (FULL_IMPACT_REAL_SITE, FULL_IMPACT_REAL),
            (FULL_IMPACT_LOAD_SITE, FULL_IMPACT_LOAD),
            (FULL_HIT_CAMERA_SITE, FULL_HIT_CAMERA),
        )
    }
    hooks.update({site: branch(site, FULL_IMPACT, True) for site in FULL_IMPACT_SITES})
    hooks[FULL_HIT_HP_SITE] = branch(FULL_HIT_HP_SITE, FULL_HIT_HP, True)
    if birds:
        hooks[FULL_LOAD_SITE] = branch(FULL_LOAD_SITE, FULL_LOAD_ENTRY, True)
        hooks[FULL_EFFECT_SITE] = branch(FULL_EFFECT_SITE, FULL_EFFECT_ENTRY)
    return words, hooks, pre
