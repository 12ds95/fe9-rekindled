"""Laguz field commands and combat masteries for tactical GFEJ01."""

from hunting_pursuit import CONTEXT, PHASE
from fe9_text import encode_chinese, encode_map_help
from laguz_transform_lab import branch, rom
from patch_ppc import PPC
from radiant_masteries import STATUS_IMMUNE

FLAG = 0x800043BC
HAWK, RAVEN, ROAR = 45, 67, 70
VORTEX_ITEM = 85
VORTEX_BASE_BONUS = 2
SKILL, LUCK = 0x8003A218, 0x80039FE8
SPEED, SPEED_BONUS_SITE = 0x8003A1A0, 0x8003A1F0
WAIT = 0x80077B48
SLOW = 0x08  # unused bit in Unit+0x1a5, preserved by native combat/save copies
SLOW_BYTE, TONICS = 0x1A5, 0x1A6
SLOW_DELAY_BYTE, SLOW_DELAY = 0x1A7, 0x01  # fourth byte of the native status record
GUARD_BONUS = 3
ROAR_BASE, ROAR_MIN, ROAR_MAX = 65, 35, 85

BIRD_HIT, BIRD_END = 0x817D70E0, 0x817D7270
HIT_EFFECTS, SKILL_TEXT, SKILL_TEXT_END = 0x817D5760, 0x817D5860, 0x817D59F0
HAWK_MENU, HAWK_MENU_END = BIRD_END, 0x817D7380
BUFF_CODE, BUFF_END = 0x817D7BF0, 0x817D7D00
ROAR_DISPATCH, ROAR_END = 0x817DC85C, 0x817DCA00
TEXT, TEXT_END = 0x817E2388, 0x817E2440
OTHER_TEXT, OTHER_TEXT_END = 0x817D8E2C, 0x817D8F00
HAWK_VT, HAWK_OBJECT = 0x817D7578, 0x817D75CC
SKILL_HELP_FIRST, SKILL_HELP_SECOND = 0x817D7D2C, 0x817E3C74
BEQ, BNE, BLT, BGT, BGE, BLE = 0x41820000, 0x40820000, 0x41800000, 0x41810000, 0x40800000, 0x40810000
BLR = 0x4E800020
HAWK_NOTICE, RAVEN_NOTICE = 0x10, 0x20

HAWK_NAME = "翼之守护"
COMMAND_REWARD_HELP = "人形经验10，化身5"
GUARD_HELP = "守备、魔防+3，每回合减1\n和药水取高，槽不减\n" + COMMAND_REWARD_HELP
VORTEX_HELP = "射程1-2，本武C/B/A威力6/7/8\n命中后敌速减1/4，限1回合\n槽不减，" + COMMAND_REWARD_HELP
ROAR_HELP = "1格禁行动1回合，首领不可选\n命中65+技-敌幸运，35-85%\n槽不减，" + COMMAND_REWARD_HELP
BIRD_ROLL_HELP = "命中后发动率为速度/2+节律\n"
HAWK_SKILL_HELP = BIRD_ROLL_HELP + "最低8%，追加速度/4伤害\n守备魔防+3，可主动使用"
RAVEN_SKILL_HELP = BIRD_ROLL_HELP + "最低8%，追加速度/4伤害\n敌速减1/4限1回合，可主动用"
ROAR_SKILL_HELP = "本武命中，力量/2+节律判定\n最低8%，附伤力量/4，可主动\n禁行动、反击1回合，首领除外"


def build(*, dragon_hit=None):
    from mastery_balance import resume_guard
    from laguz_active_rewards import GUARD_MARK, SHIELD_ID, SHIELD_HELP, START_SUPPORT, VORTEX_ACTION
    from roar_presentation import MARK_ROAR
    import radiant_masteries as radiant

    words, hooks, preimages = {}, {}, {}

    def merge(code):
        emitted = code.finish()
        assert not words.keys() & emitted.keys()
        words.update(emitted)

    def gate(c, address, failure):
        c.load_address(12, address)
        c.lwz(12, 12, 0)
        c.cmp(12, 1)
        c.j(BNE, failure)

    def hook(site, entry, expected, link=False):
        assert rom.u32(site) == expected, (hex(site), hex(rom.u32(site)), hex(expected))
        hooks[site] = branch(site, entry, link)
        preimages[site] = expected

    def strings(start, end, values):
        pointers = []
        for value in values:
            pointers.append(start)
            raw = value + b"\0"
            raw += b"\0" * (-len(raw) % 4)
            for i in range(0, len(raw), 4):
                words[start + i] = int.from_bytes(raw[i : i + 4], "big")
            start += len(raw)
        assert start <= end, hex(start)
        return pointers

    name, guard_help = strings(TEXT, TEXT_END, (encode_chinese(HAWK_NAME), encode_map_help(GUARD_HELP)))
    (roar_help,) = strings(OTHER_TEXT, OTHER_TEXT_END, (encode_map_help(ROAR_HELP),))
    hawk_skill, raven_skill, roar_skill, vortex_help = strings(
        SKILL_TEXT,
        SKILL_TEXT_END,
        map(encode_map_help, (HAWK_SKILL_HELP, RAVEN_SKILL_HELP, ROAR_SKILL_HELP, VORTEX_HELP)),
    )

    c = PPC(BIRD_HIT, BIRD_END)
    # Native hit processing after the miss gate, before defensive Miracle.
    # Status changes use BattleUnits and are committed by native copyback.
    gate(c, FLAG, "hit_done")
    c.lwz(12, 31, 0x28C)
    c.cmp(12, 0)
    c.j(BEQ, "hit_done")
    c.lhz(4, 12, 0x0E)
    c.cmp(4, VORTEX_ITEM)
    c.j(BEQ, "vortex_command")
    c.lwz(0, 31, 0x1BC)
    c.andi(0, 0, 0x200)  # Laguz's native battle-form flag
    c.j(BEQ, "hit_done")
    for item in (72, 188):  # IID_HAWKBEAK and the royal variant
        c.cmp(4, item)
        c.j(BEQ, "hawk_skill")
    c.li(26, RAVEN)
    for item in (74, 189):  # IID_CROWBEAK and the royal variant
        c.cmp(4, item)
        c.j(BEQ, "has_mastery")
    c.jmp("hit_done")
    c.label("hawk_skill")
    c.li(26, HAWK)
    c.label("has_mastery")
    c.addi(3, 31, 0x1BC)
    c.mr(4, 26)
    c.call(radiant.HAS_SKILL)
    c.andi(0, 3, 0xFF)
    c.j(BEQ, "hit_done")
    for sid in (95, 23):  # native Nihil / skill suppression
        c.addi(3, 30, 0x1BC)
        c.li(4, sid)
        c.call(radiant.HAS_SKILL)
        c.andi(0, 3, 0xFF)
        c.j(BNE, "hit_done")
    c.load_address(12, 0x8032FBA8)
    c.lwz(0, 12, 0)
    c.andi(0, 0, 0x4000)
    c.j(BNE, "hit_done")
    c.mr(3, 31)
    c.call(SPEED)
    c.e(0x7C630774)  # extsb r3,r3
    c.slwi(26, 26, 8)
    c.x(444, 26, 26, 3)  # pack SID and speed in saved per-strike r26
    c.mr(3, 31)
    c.call(radiant.BIORHYTHM)
    c.andi(5, 26, 0xFF)
    c.srwi(5, 5, 1)
    c.add(3, 3, 5)
    c.cmp(3, radiant.ROAR_MIN_CHANCE)
    c.j(BGE, "bird_roll")
    c.li(3, radiant.ROAR_MIN_CHANCE)
    c.label("bird_roll")
    c.call(radiant.RAND_CHANCE)
    c.andi(0, 3, 0xFF)
    c.j(BEQ, "hit_done")
    c.d(42, 4, 31, 0x2AA)  # add to resolved damage, preserving Miracle
    c.cmp(4, 0)
    c.j(BLT, "hit_done")
    c.andi(3, 26, 0xFF)
    c.srwi(3, 3, 2)
    c.add(4, 4, 3)
    c.d(44, 4, 31, 0x2AA)
    c.srwi(4, 26, 8)
    c.cmp(4, HAWK)
    c.li(4, HAWK_NOTICE)
    c.j(BEQ, "bird_notice")
    c.li(4, RAVEN_NOTICE)
    c.label("bird_notice")
    c.addi(3, 29, 0x8A0)
    c.call(MARK_ROAR)
    c.call(HIT_EFFECTS)
    c.jmp("hit_done")
    c.label("vortex_command")
    c.call(HIT_EFFECTS + 4)
    c.label("hit_done")
    if dragon_hit is None:
        resume_guard(c)
    else:
        c.tail(dragon_hit)
    merge(c)

    c = PPC(HIT_EFFECTS, SKILL_TEXT)
    c.jmp("mastery")
    # The standalone wind spell shares the landed-hit path. It adds no
    # mastery roll, damage, or notice. Its map action already plays its HUD.
    c.load_address(12, CONTEXT)
    c.lbz(0, 12, 8)
    c.cmp(0, VORTEX_ACTION)
    c.e(0x4C820020)  # bnelr
    c.jmp("slow")
    c.label("mastery")
    c.srwi(0, 26, 8)
    c.cmp(0, HAWK)
    c.j(BNE, "slow")
    c.mr(3, 31)
    c.tail(BUFF_CODE)
    c.label("slow")
    c.lbz(0, 30, SLOW_BYTE)
    c.andi(0, 0, SLOW)
    c.e(0x4C820020)  # bnelr: a second hit cannot extend the active status.
    c.enter()
    c.mr(3, 30)
    c.call(STATUS_IMMUNE)
    c.andi(0, 3, 0xFF)
    c.j(BNE, "end_slow")
    c.lbz(0, 30, SLOW_BYTE)
    c.d(24, 0, 0, SLOW)
    c.stb(0, 30, SLOW_BYTE)
    c.lwz(4, 30, 0x190)
    c.cmp(4, 0)
    c.j(BEQ, "end_slow")
    c.lbz(4, 4, 8)
    c.load_address(12, PHASE)
    c.lbz(0, 12, 0)
    c.cmpw(4, 0)
    c.j(BNE, "end_slow")
    # A counter lands during the target's phase. Preserve it through the
    # partial phase, then expire it at the next end of that faction's phase.
    c.lbz(0, 30, SLOW_DELAY_BYTE)
    c.d(24, 0, 0, SLOW_DELAY)
    c.stb(0, 30, SLOW_DELAY_BYTE)
    c.label("end_slow")
    c.leave()
    merge(c)

    c = PPC(HAWK_MENU, HAWK_MENU_END)
    for label, ptr in (("name", name), ("help", guard_help)):
        c.label(label)
        c.load_address(3, ptr)
        c.e(BLR)
    c.label("available")
    gate(c, FLAG, "hidden")
    c.load_address(12, CONTEXT)
    c.lbz(0, 12, 0x12)
    c.cmp(0, 0)
    c.j(BNE, "hidden")
    c.lwz(3, 12, 0)
    c.cmp(3, 0)
    c.j(BEQ, "hidden")
    c.enter()
    c.addi(3, 3, 0x1BC)
    c.li(4, HAWK)
    c.call(radiant.HAS_SKILL)
    c.andi(0, 3, 0xFF)
    c.li(3, 3)
    c.j(BEQ, "return")
    c.li(3, 0)
    c.label("return")
    c.leave()
    c.label("hidden")
    c.li(3, 3)
    c.e(BLR)
    c.label("action")
    c.enter()
    c.jmp("available", link=True)
    c.cmp(3, 0)
    c.j(BNE, "cancel")
    c.load_address(12, CONTEXT)
    c.lwz(3, 12, 0)
    c.load_address(12, GUARD_MARK)
    c.stw(3, 12, 0)
    c.leave(returns=False)
    c.tail(WAIT)
    c.label("cancel")
    c.li(3, 0)
    c.leave()
    for i in range(21):
        label = {3: "name", 4: "help", 8: "available", 11: "action"}.get(i)
        words[HAWK_VT + i * 4] = c.labels[label] if label else rom.u32(0x80283538 + i * 4)
    words[HAWK_OBJECT] = HAWK_VT
    merge(c)

    c = PPC(BUFF_CODE, BUFF_END)
    c.lbz(0, 3, TONICS)
    c.li(5, GUARD_BONUS)
    c.d(24, 0, 0, GUARD_BONUS)  # two unused low bits, separate from Torch
    c.srwi(4, 0, 5)
    c.cmpw(4, 5)
    c.j(BGE, "store_tonics")  # preserve stronger Pure Water
    c.e(0x50A02E34)  # rlwimi r0,r5,5,24,26
    c.label("store_tonics")
    c.stb(0, 3, TONICS)
    c.e(BLR)

    hook(0x80039F7C, c.pc, 0x386303C0)
    gate(c, FLAG, "defense_native")
    c.lbz(0, 29, TONICS)
    c.andi(0, 0, 3)
    c.add(30, 30, 0)
    c.label("defense_native")
    c.e(0x386303C0)
    c.tail(0x80039F80)

    native_speed_bonus = 0x80037D38
    hook(SPEED_BONUS_SITE, c.pc, branch(SPEED_BONUS_SITE, native_speed_bonus, True), True)
    gate(c, FLAG, "speed_native")
    c.lbz(0, 3, SLOW_BYTE)
    c.andi(0, 0, SLOW)
    c.j(BEQ, "speed_native")
    c.enter()
    c.call(native_speed_bonus)
    # Return an adjustment to the native getter, which adds r31 and clamps
    # at zero. Round the loss down, including equipment in the current Spd.
    c.add(4, 31, 3)
    c.x(824, 4, 4, 2)  # srawi r4,r4,2
    c.sub(3, 3, 4)
    c.leave()
    c.label("speed_native")
    c.tail(native_speed_bonus)

    hook(0x80101F94, c.pc, 0x88830002)
    c.lbz(4, 3, 2)
    c.andi(0, 4, 3)
    c.j(BEQ, "defense_decay_done")
    c.addi(4, 4, -1)
    c.stb(4, 3, 2)
    c.label("defense_decay_done")
    c.tail(0x80101F98)

    site = 0x80101FC8
    hook(site, c.pc, 0x88830001)
    c.lbz(4, 3, SLOW_BYTE - 0x1A4)
    c.lbz(0, 3, SLOW_DELAY_BYTE - 0x1A4)
    c.andi(5, 0, SLOW_DELAY)
    c.j(BEQ, "expire_slow")
    c.andi(0, 0, 0xFF ^ SLOW_DELAY)
    c.stb(0, 3, SLOW_DELAY_BYTE - 0x1A4)
    c.tail(site + 4)
    c.label("expire_slow")
    c.andi(4, 4, 0xFF ^ SLOW)
    c.stb(4, 3, SLOW_BYTE - 0x1A4)
    c.tail(site + 4)

    hook(0x80101E7C, c.pc, BLR)
    c.jmp("clear_slow")
    hook(0x80101E24, c.pc, BLR)
    c.lbz(0, 3, 2)
    c.andi(0, 0, 0xFC)
    c.stb(0, 3, 2)
    c.label("clear_slow")
    c.lbz(0, 3, SLOW_BYTE - 0x1A4)
    c.andi(0, 0, 0xFF ^ SLOW)
    c.stb(0, 3, SLOW_BYTE - 0x1A4)
    c.lbz(0, 3, SLOW_DELAY_BYTE - 0x1A4)
    c.andi(0, 0, 0xFF ^ SLOW_DELAY)
    c.stb(0, 3, SLOW_DELAY_BYTE - 0x1A4)
    c.e(BLR)
    merge(c)

    c = PPC(ROAR_DISPATCH, ROAR_END)
    site = 0x80026EFC
    hook(site, c.pc, 0x3C608033)
    gate(c, FLAG, "snarl_native")
    gate(c, radiant.FLAG, "snarl_native")
    c.lwz(3, 31, 4)
    c.call(STATUS_IMMUNE)
    c.andi(0, 3, 0xFF)
    c.j(BNE, "snarl_miss")
    c.lwz(3, 31, 0)
    c.call(SKILL)
    c.e(0x7C630774)
    c.addi(3, 3, ROAR_BASE)
    c.stw(3, 1, 0x24)
    c.lwz(3, 31, 4)
    c.call(LUCK)
    c.e(0x7C630774)
    c.lwz(4, 1, 0x24)
    c.sub(3, 4, 3)
    c.cmp(3, ROAR_MIN)
    c.j(BGE, "snarl_upper")
    c.li(3, ROAR_MIN)
    c.label("snarl_upper")
    c.cmp(3, ROAR_MAX)
    c.j(BLE, "snarl_roll")
    c.li(3, ROAR_MAX)
    c.label("snarl_roll")
    c.call(radiant.RAND_CHANCE)
    c.andi(0, 3, 0xFF)
    c.j(BNE, "snarl_native")
    c.label("snarl_miss")
    c.load_address(3, 0x802670B6)  # SFX_BMP_MISS1
    c.li(4, 100)
    c.call(0x80144F04)
    c.lwz(3, 31, 0)
    c.mr(4, 30)
    c.call(START_SUPPORT)
    c.tail(0x80027348)
    c.label("snarl_native")
    c.e(0x3C608033)
    c.tail(site + 4)

    hook(0x800757AC, c.pc, 0x540004E7)
    gate(c, FLAG, "snarl_limit_native")
    gate(c, radiant.FLAG, "snarl_limit_native")
    c.tail(0x800757BC)  # target collection, without the old use cap
    c.label("snarl_limit_native")
    c.e(0x540004E7)
    c.tail(0x800757B0)

    for site, ptr, label in ((0x80075728, roar_help, "roar"), (0x800755A8, vortex_help, "vortex")):
        hook(site, c.pc, 0x9421FFF0)
        gate(c, FLAG, label + "_native")
        if label == "roar":
            gate(c, radiant.FLAG, label + "_native")
        c.load_address(3, ptr)
        c.e(BLR)
        c.label(label + "_native")
        c.e(0x9421FFF0)
        c.tail(site + 4)

    # Transfer the native defense roll and its suppression check to Great Shield.
    for site, native in (
        (0x801A3C70, radiant.HAS_SKILL),
        (0x801A65C4, radiant.HAS_SKILL),
        (0x801A66D0, 0x80103664),
    ):
        hook(site, c.pc, branch(site, native, True), True)
        gate(c, FLAG, f"wing_{site:x}")
        c.li(4, SHIELD_ID)
        c.label(f"wing_{site:x}")
        c.tail(native)
    merge(c)

    for i in range(len(radiant.HELP_SITES)):
        entry = radiant.HELP_BASE + i * 0x60
        start, end = (SKILL_HELP_FIRST, 0x817D7E00) if i == 0 else (SKILL_HELP_SECOND, 0x817E3D00)
        c = PPC(start, end)
        gate(c, FLAG, "help_native")
        c.lbz(0, 3, 0x18)
        for sid, ptr in (
            (ROAR, roar_skill),
            (HAWK, hawk_skill),
            (SHIELD_ID, SHIELD_HELP + 8),
            (RAVEN, raven_skill),
        ):
            c.cmp(0, sid)
            c.j(BNE, f"help_{sid}")
            if sid == ROAR:
                gate(c, radiant.FLAG, "help_native")
            c.load_address(3, ptr)
            c.e(BLR)
            c.label(f"help_{sid}")
        c.label("help_native")
        c.tail(entry)
        merge(c)
    return words, hooks, preimages
