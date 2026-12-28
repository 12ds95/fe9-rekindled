"""Tune ordinary FE9 masteries and give the story duel its own Luna rules."""

import struct

import boss_tuning as boss
import radiant_masteries as radiant
from laguz_charm_distribution import CHAPTER
from fe9_text import encode_map_help
from laguz_transform_lab import branch, rom
from patch_ppc import PPC

BASE, END = 0x817D6B00, 0x817D7600
PENETRATION, PENETRATION_END = 0x817DE500, 0x817DE560
LUNA_PENETRATION = 0x817DE530
FLARE_DRAIN_CUE, FLARE_DRAIN_CUE_END = 0x817DE560, 0x817DE5B0
ADD_DAMAGE_BONUS, ADD_DAMAGE_BONUS_END = 0x817DE780, 0x817DE800
GUARD_SITE, GUARD_ARG = 0x801A39E4, 0x7FC3F378  # mr r3,r30 (defender)
SPELL_RECOVERY, SPELL_RECOVERY_END = 0x817D6184, 0x817D6200
CONSUME_RECOVERY, CONSUME_RECOVERY_END = 0x817D6588, 0x817D6600
MAP_SPELL_IMPACT = 0x80096D9C
MAP_SPELL_CHECK, MAP_SPELL_CHECK_END = 0x817D7228, 0x817D7270
MAP_SPELL_RECOVERY, MAP_SPELL_RECOVERY_END = 0x817DF53C, 0x817DF580
MAP_SPELL_NUMBER, MAP_SPELL_NUMBER_END = 0x817DFFFC, 0x817E0040
MAP_HP_BAR, MAP_HP_NUMBER = 0x8017BA3C, 0x8017C9D4
HIT_SCALE, HIT_SCALE_END = 0x817D7DAC, 0x817D7E00
COMBO_HIT, COMBO_HIT_END = 0x817DDD68, 0x817DDDA8
COMBO_HIT_SITE, ROLL_ACCURACY, ROLL_CRITICAL = 0x801A6840, 0x8000CD58, 0x801A6854
PREPARE_COMBO, PREPARE_COMBO_END = 0x817D6AC8, BASE
COMBO_CONTEXT = PREPARE_COMBO + 0x1C
PREPARE_COMBO_SITES = (0x801A43C8, 0x801A4474)  # Astra, Aether
RESOLVE_COMBO, RESOLVE_COMBO_END = 0x817D2A44, 0x817D2B38
COMMIT_COMBO, COMMIT_COMBO_END = 0x817D2B4C, 0x817D2BC8
# Between the preparation menu and the common.m correction table.
ASTRA_CHECK, ASTRA_USES, ASTRA_END = 0x8179A600, 0x8179A620, 0x8179A660
ASTRA_FX, ASTRA_FX_END = 0x8179A660, 0x8179AA00
ASTRA_MIN_USES = 2
STRIKE_RETURN = 0x801A4610
BATTLE_SCRIPT = 0x802EDEB8
COMBO_STRIKE_MASK = 0x07  # Astra, Aether Sol, Aether Luna
ASTRA, AETHER, CONTINUATION_BIT = 49, 76, 8
FLAG, DUEL_FLAG = 0x800043B4, 0x800043B8
SKILL, SKL, STATUS_IMMUNE, REPORT = 0x80103538, 0x8003A218, 0x8003BAC0, 0x80033358
BEQ, BNE, BLT, BLE = 0x41820000, 0x40820000, 0x41800000, 0x40810000
BGT, BGE, BLR = 0x41810000, 0x40800000, 0x4E800020
SOL, LUNA, DEADEYE, STUN, FLARE = 47, 48, 53, 57, 90
DEADEYE_HIT_SCALE = 0x801A690C
DEADEYE_HIT_MULTIPLIER = (3, 2)
DAMAGE, HEAL = 0x2AA, 0x2AC
SOL_MARK, FLARE_MARK = 0x0C, 0x10  # unused locals in the native per-strike frame
FLARE_EVENT, DRAIN_EVENT = 0x40, 0x4C
ABSORB_HP = 0x10  # High weapon trait word for the native draining animation.
SPELL_IMPACT, ADD_DISPLAY_HP = 0x800CFD74, 0x80194680
UNIT_LUNA = (3, 4)
UNIT_FLARE = (3, 4)
UNIT_SOL = (7, 8)
UNIT_CONTROL = (3, 5)
DUEL_LUNA = (2, 3)
CONTROL_BONUS_MIN, CONTROL_BONUS_MAX, SOL_BONUS_MAX, DUEL_BONUS_MAX = 3, 8, 10, 8
LUNA_BONUS_MAX = 10
DEADEYE_BONUS_MIN, DEADEYE_BONUS_MAX, DEADEYE_BONUS_SHIFT = 2, 5, 2
BLACK_KNIGHT = next(b for b in boss.BOSSES if b.pid == "PID_BLACKKNIGHT")
HELP_TEXT = {
    DEADEYE: (
        f"命中×{DEADEYE_HIT_MULTIPLIER[0]}/{DEADEYE_HIT_MULTIPLIER[1]}，弓射程+1，限3格\n"
        "命中后技巧×3/5判定睡眠\n"
        "必杀后追加1/4伤害（2-5）"
    ),
    STUN: "命中后技巧×3/5判定\n追加1/2伤害（3-8）\n敌定身一回合",
    FLARE: "魔法命中后技巧×3/4判定\n无视3/4魔防\n按伤害量回复HP",
    SOL: "命中后技巧×7/8判定\n追加1/2伤害（上限10）\n按伤害量回复HP",
    LUNA: f"命中后技巧×3/4判定\n穿防3/4，追加穿防前\n普通伤害1/2（限{LUNA_BONUS_MAX}）",
}


def resume_guard(c):
    # All combinations of optional masteries must rejoin the native item
    # lookup once, with total damage ready for Laguzguard and then Miracle.
    c.e(GUARD_ARG)
    c.tail(GUARD_SITE + 4)


def build(*, bird_hit=None, skill_help=None):
    c = PPC(BASE, END)
    sites = {}

    def site(address, name, expected, link=False):
        assert rom.u32(address) == expected, (hex(address), hex(rom.u32(address)), hex(expected))
        sites[address] = (name, expected, link)
        c.label(name)

    def flag(address, off, on=1):
        c.load_address(12, address)
        c.lwz(0, 12, 0)
        c.cmp(0, on)
        c.j(BNE, off)

    def signed_half(rd, unit, offset):
        c.d(42, rd, unit, offset)

    def strike_flags():
        c.lbz(0, 28, 0x60)
        c.slwi(0, 0, 1)
        c.x(279, 0, 27, 0)  # lhzx r0,r27,r0

    def check_skill(sid, absent):
        c.addi(3, 31, 0x1BC)
        c.li(4, sid)
        c.call(ASTRA_CHECK if sid == ASTRA else SKILL)
        c.andi(0, 3, 255)
        c.j(BEQ, absent)

    def multiply_ratio(numerator, denominator):
        c.d(7, 3, 3, numerator)  # mulli
        c.li(12, denominator)
        c.x(459, 3, 3, 12)  # divwu (native nonnegative Skill)

    def bonus(minimum, maximum, shift=1):
        c.li(3, minimum)
        c.li(4, maximum)
        c.li(7, shift)
        c.call(ADD_DAMAGE_BONUS)

    def report(event):
        c.addi(3, 29, 0x8A0)
        c.li(4, event)
        c.li(5, 0)
        c.call(REPORT)

    site(0x801A34E0, "clear_marks", 0x881F0295)
    c.li(0, 0)
    c.stw(0, 1, SOL_MARK)
    c.stw(0, 1, FLARE_MARK)
    c.e(0x881F0295)
    c.tail(0x801A34E4)

    site(0x801A35D4, "luna_roll", branch(0x801A35D4, radiant.RAND_CHANCE, True), True)
    c.jmp("duel", link=False)  # duel compares with r31 and preserves the incoming Skill

    site(0x801A365C, "flare_roll", branch(0x801A365C, radiant.RAND_CHANCE, True), True)
    flag(FLAG, "roll_native")
    multiply_ratio(*UNIT_FLARE)
    c.label("roll_native")
    c.tail(radiant.RAND_CHANCE)

    site(0x801A38C0, "stun_roll", branch(0x801A38C0, radiant.RAND_CHANCE, True), True)
    flag(FLAG, "stun_native")
    # The pre-existing boss hook receives the original half-Skill rate.
    flag(boss.FLAG, "stun_generic")
    c.load_address(12, CHAPTER)
    c.lbz(0, 12, 0)
    c.cmp(0, 31)
    c.j(BNE, "stun_generic")
    c.lwz(12, 31, 0x188)
    c.cmp(12, 0)
    c.j(BEQ, "stun_generic")
    c.lhz(0, 12, 0x18)
    c.cmp(0, boss.FINAL_FORM_ID)
    c.j(BEQ, "stun_native")
    c.label("stun_generic")
    c.enter()
    c.mr(3, 31)
    c.call(SKL)
    c.e(0x7C630774)  # extsb r3,r3
    multiply_ratio(*UNIT_CONTROL)
    c.leave(returns=False)
    c.label("stun_native")
    c.tail(boss.IMPACT_ENTRY)

    site(0x801A35E0, "luna_hit", 0xA89E029A)
    strike_flags()
    c.andi(4, 0, 4)  # scripted Luna subhit of Aether bypasses the Black Knight check
    c.j(BNE, "luna_regular")
    c.lwz(12, 31, 0x188)
    c.cmp(12, 0)
    c.j(BEQ, "luna_regular")
    c.lhz(0, 12, 0x18)
    c.cmp(0, BLACK_KNIGHT.person_id)
    c.j(BNE, "luna_regular")
    c.enter()
    c.jmp("duel_check", link=True)
    c.mr(12, 3)
    c.leave(returns=False)
    c.cmp(12, 0)
    c.j(BEQ, "luna_native")
    # Focus the extra penetration on the duel and cap its increase over FE9.
    signed_half(4, 30, 0x29A)
    c.e(0x7C840E70)  # srawi r4,r4,1
    c.addi(4, 4, -DUEL_BONUS_MAX)
    c.cmp(4, 0)
    c.j(BGE, "luna_apply")
    c.li(4, 0)
    c.jmp("luna_apply")
    c.label("luna_regular")
    flag(FLAG, "luna_native")
    c.tail(LUNA_PENETRATION)
    c.label("luna_apply")
    c.call(PENETRATION)
    c.tail(0x801A35F8)  # native damage store, zero clamp and event
    c.label("luna_native")
    c.e(0xA89E029A)
    c.tail(0x801A35E4)

    site(0x801A3698, "flare_hit", 0xA89E029A)
    flag(FLAG, "flare_native")
    c.li(0, 1)
    c.stw(0, 1, FLARE_MARK)
    signed_half(4, 30, 0x29A)
    c.e(0x7C841670)  # srawi r4,r4,2
    c.call(PENETRATION)
    c.tail(0x801A36B0)  # native damage store, zero clamp and event
    c.label("flare_native")
    c.e(0xA89E029A)
    c.tail(0x801A369C)

    site(0x801A38EC, "stun_hit", 0x881E01A4)
    flag(FLAG, "stun_status")
    flag(boss.FLAG, "stun_bonus")
    c.load_address(12, CHAPTER)
    c.lbz(0, 12, 0)
    c.cmp(0, 31)
    c.j(BNE, "stun_bonus")
    c.lwz(12, 31, 0x188)
    c.cmp(12, 0)
    c.j(BEQ, "stun_bonus")
    c.lhz(0, 12, 0x18)
    c.cmp(0, boss.FINAL_FORM_ID)
    c.j(BEQ, "stun_status")
    c.label("stun_bonus")
    bonus(CONTROL_BONUS_MIN, CONTROL_BONUS_MAX)
    c.label("stun_status")
    c.e(0x881E01A4)
    c.tail(0x801A38F0)

    site(GUARD_SITE, "before_guard", GUARD_ARG)
    flag(FLAG, "miracle")
    c.load_address(12, 0x8032EEFC)
    c.lwz(0, 12, 0xCAC)
    c.andi(0, 0, 0x4000)  # native forecast mode suppresses random skills
    c.j(BNE, "miracle")
    c.enter()
    check_skill(DEADEYE, "sol")
    c.mr(3, 31)
    c.call(SKL)
    c.e(0x7C630774)
    multiply_ratio(*UNIT_CONTROL)
    c.call(radiant.RAND_CHANCE)
    c.andi(0, 3, 255)
    c.j(BEQ, "sol")
    c.mr(3, 30)
    c.call(STATUS_IMMUNE)
    c.andi(0, 3, 255)
    c.j(BNE, "sol")
    bonus(DEADEYE_BONUS_MIN, DEADEYE_BONUS_MAX, DEADEYE_BONUS_SHIFT)
    report(0x3D)
    c.lhz(0, 30, 0x1A4)
    c.li(3, 5)
    assert rom.u32(0x801A3C4C) == 0x50603DB0
    c.e(0x50603DB0)  # native sleep duration field, preserve other status bits
    c.d(44, 0, 30, 0x1A4)

    c.label("sol")
    strike_flags()
    c.andi(0, 0, 2)  # Aether plays the native heal only
    c.j(BNE, "miracle_restore")
    check_skill(SOL, "miracle_restore")
    c.mr(3, 31)
    c.call(SKL)
    c.e(0x7C630774)
    multiply_ratio(*UNIT_SOL)
    c.call(radiant.RAND_CHANCE)
    c.andi(0, 3, 255)
    c.j(BEQ, "miracle_restore")
    bonus(0, SOL_BONUS_MAX)
    c.li(0, 1)
    c.stw(0, 1, 32 + SOL_MARK)
    c.label("miracle_restore")
    c.leave(returns=False)
    c.label("miracle")
    if bird_hit is None:
        resume_guard(c)
    else:
        c.tail(bird_hit)

    site(0x801A3BD0, "deadeye_late", 0x387F01BC)
    flag(FLAG, "deadeye_native")
    c.tail(0x801A3C54)
    c.label("deadeye_native")
    c.e(0x387F01BC)
    c.tail(0x801A3BD4)

    site(0x801A3D14, "sol_final", 0x881C0060)
    flag(FLAG, "sol_native")
    strike_flags()
    c.andi(0, 0, 2)
    c.j(BNE, "sol_event")
    c.lwz(0, 1, SOL_MARK)
    c.cmp(0, 0)
    c.j(BNE, "sol_event")
    c.tail(0x801A3D88)
    c.label("sol_event")
    c.tail(0x801A3D70)
    c.label("sol_native")
    c.e(0x881C0060)
    c.tail(0x801A3D18)

    site(0x801A3D88, "flare_drain", 0xA87F02CE)
    c.lwz(0, 1, FLARE_MARK)
    c.cmp(0, 0)
    c.j(BEQ, "total")
    # Use the same recovery cue as an absorbing weapon. Sol or an absorbing
    # weapon has already scheduled its own cue if its recovery is positive.
    signed_half(0, 31, HEAL)
    c.cmp(0, 0)
    c.j(BGT, "total")
    signed_half(0, 31, DAMAGE)
    c.cmp(0, 0)
    c.j(BLE, "total")
    c.d(44, 0, 31, HEAL)
    c.tail(FLARE_DRAIN_CUE)
    c.label("total")
    drain_done = c.pc
    c.e(0xA87F02CE)
    c.tail(0x801A3D8C)

    site(0x801A4728, "commit_capped_recovery", 0x7C800735)
    # The timeline uses r4 after the actual-damage cap. Commit the same
    # delta to the combat unit so the final map HP agrees with playback.
    c.lbz(24, 30, 0x1A8)
    c.e(0x7F180774)  # extsb r24,r24
    c.add(24, 24, 4)
    c.e(0x7C800735)  # extsh. r0,r4
    c.tail(0x801A472C)

    c.label("duel")
    c.lwz(12, 31, 0x188)
    c.cmp(12, 0)
    c.j(BEQ, "luna_normal_roll")
    c.lhz(0, 12, 0x18)
    c.cmp(0, BLACK_KNIGHT.person_id)
    c.j(BNE, "luna_normal_roll")
    c.enter()
    c.stw(3, 1, 8)
    c.jmp("duel_check", link=True)
    c.mr(12, 3)
    c.lwz(3, 1, 8)
    c.leave(returns=False)
    c.cmp(12, 0)
    c.j(BEQ, "luna_native_roll")
    multiply_ratio(*DUEL_LUNA)
    c.jmp("luna_native_roll")
    c.label("luna_normal_roll")
    flag(FLAG, "luna_native_roll")
    multiply_ratio(*UNIT_LUNA)
    c.label("luna_native_roll")
    c.tail(radiant.RAND_CHANCE)

    c.label("duel_check")
    flag(DUEL_FLAG, "not_duel")
    flag(boss.FLAG, "not_duel")
    c.load_address(12, CHAPTER)
    c.lbz(0, 12, 0)
    c.cmp(0, BLACK_KNIGHT.chapter)
    c.j(BNE, "not_duel")
    c.lwz(12, 31, 0x190)
    c.cmp(12, 0)
    c.j(BEQ, "not_duel")
    c.lbz(0, 12, 8)
    c.cmp(0, 1)
    c.j(BNE, "not_duel")
    c.lwz(12, 31, 0x18C)
    c.cmp(12, 0)
    c.j(BEQ, "not_duel")
    c.lhz(0, 12, 0x38)
    c.cmp(0, BLACK_KNIGHT.job_id)
    c.j(BNE, "not_duel")
    c.li(3, 1)
    c.e(BLR)
    c.label("not_duel")
    c.li(3, 0)
    c.e(BLR)

    # Chain the existing Roar and Colossus description callbacks for other SIDs.
    text = END - 0x1B0
    raw = bytearray()
    pointers = {}
    for sid, line in HELP_TEXT.items():
        pointers[sid] = text + len(raw)
        raw.extend(encode_map_help(line) + b"\0")
    raw.extend(bytes(-len(raw) % 4))
    for i, address in enumerate(radiant.HELP_SITES):
        site(address, f"help_{i}", 0x9421FFF0)
        flag(FLAG, f"help_native_{i}")
        c.lbz(0, 3, 0x18)
        for sid, ptr in pointers.items():
            c.cmp(0, sid)
            c.j(BNE, f"help_{i}_skip_{sid}")
            c.load_address(3, ptr)
            c.e(BLR)
            c.label(f"help_{i}_skip_{sid}")
        c.label(f"help_native_{i}")
        if skill_help is not None:
            c.tail(skill_help[i])
        elif bird_hit is None:
            c.tail(radiant.HELP_BASE + i * 0x60)
        else:
            from laguz_masteries import SKILL_HELP_FIRST, SKILL_HELP_SECOND

            c.tail((SKILL_HELP_FIRST, SKILL_HELP_SECOND)[i])
    assert c.pc <= text and text + len(raw) <= 0x817D7578, hex(c.pc)
    words = c.finish()
    words.update({text + 4 * i: w for i, (w,) in enumerate(struct.iter_unpack(">I", raw))})
    hooks = {a: branch(a, c.labels[n], link) for a, (n, _, link) in sites.items()}

    # At full HP the capped recovery is zero. The synthetic drain cue would
    # select the wrong map projectile playback for an ordinary spell.
    c = PPC(FLARE_DRAIN_CUE, FLARE_DRAIN_CUE_END)
    c.mr(3, 31)
    c.call(boss.MAX_HP)
    c.e(0x7C630774)  # extsb r3,r3, as in native recovery settlement
    c.lbz(4, 31, 0x1A8)
    c.cmpw(4, 3)
    c.j(BGE, "drain_done")
    report(DRAIN_EVENT)  # native strike epilogue restores the caller's LR
    c.label("drain_done")
    c.tail(drain_done)
    words.update(c.finish())

    # r4 carries the effective guard. Only the penetration difference is added
    # to DAMAGE, which the native strike generator already triples on a critical.
    assert rom.u32(0x801A4640) == 0x1C000003  # mulli r0,r0,3
    c = PPC(PENETRATION, PENETRATION_END)
    signed_half(5, 31, 0x298)
    signed_half(6, 30, 0x29A)
    c.x(40, 4, 4, 5, rc=True)  # subf. r4,r4,r5
    c.j(BGE, "base")
    c.li(4, 0)
    c.label("base")
    c.x(40, 6, 6, 5, rc=True)  # subf. r6,r6,r5
    c.j(BGE, "resolved")
    c.li(6, 0)
    c.label("resolved")
    signed_half(3, 31, DAMAGE)
    c.add(3, 3, 4)
    c.sub(0, 3, 6)
    c.e(BLR)

    # r4 enters with the Aether subhit bit. Both use quarter defense, and
    # only standalone Luna adds half of the noncritical, pre-penetration damage.
    assert c.pc == LUNA_PENETRATION
    c.mr(7, 4)
    signed_half(4, 30, 0x29A)
    c.e(0x7C841670)  # srawi r4,r4,2
    c.call(PENETRATION)
    c.cmp(7, 0)
    c.j(BNE, "luna_store")
    c.srwi(6, 6, 1)  # PENETRATION leaves the clamped base damage in r6
    c.cmp(6, LUNA_BONUS_MAX)
    c.j(BLE, "luna_bonus")
    c.li(6, LUNA_BONUS_MAX)
    c.label("luna_bonus")
    c.add(0, 0, 6)
    c.label("luna_store")
    c.tail(0x801A35F8)
    words.update(c.finish())

    # r3/r4 bound the bonus, and r7 selects the divisor as a right shift.
    c = PPC(ADD_DAMAGE_BONUS, ADD_DAMAGE_BONUS_END)
    signed_half(5, 31, 0x298)
    signed_half(6, 30, 0x29A)
    c.sub(5, 5, 6)
    c.x(792, 5, 5, 7)  # sraw r5,r5,r7
    c.cmpw(5, 4)
    c.j(BLE, "lower")
    c.mr(5, 4)
    c.label("lower")
    c.cmpw(5, 3)
    c.j(BGE, "store")
    c.mr(5, 3)
    c.label("store")
    signed_half(6, 31, DAMAGE)
    c.add(6, 6, 5)
    c.d(44, 6, 31, DAMAGE)
    c.e(BLR)
    words.update(c.finish())
    c = PPC(SPELL_RECOVERY, SPELL_RECOVERY_END)
    # Ordinary spell effects have a hit cue but no returning drain effect.
    # Once the spell hits, play its recorded attacker HP delta exactly once.
    c.lbz(0, 13, -0x7530)  # native scripted battles have their own HP choreography
    c.cmp(0, 0)
    c.j(BNE, "impact_native")
    c.lwz(4, 31, 0x220)  # the current strike's signed attacker HP change
    c.cmp(4, 0)
    c.j(BLE, "impact_native")
    c.li(5, 4)
    c.addi(6, 31, 0x234)  # four attacker effect slots, with -1 for unused entries
    c.label("find_flare_effect")
    c.cmp(5, 0)
    c.j(BEQ, "impact_native")
    c.lwz(0, 6, 0)
    c.cmp(0, FLARE_EVENT - 0x35)  # native full-animation skill-effect index
    c.j(BEQ, "impact_recover")
    c.addi(6, 6, 4)
    c.addi(5, 5, -1)
    c.jmp("find_flare_effect")
    c.label("impact_recover")
    c.li(0, 0)
    c.stw(0, 31, 0x220)
    c.lwz(3, 31, 0xB0)  # attacker's native HP display object
    c.enter()
    c.call(ADD_DISPLAY_HP)
    c.leave(returns=False)
    c.label("impact_native")
    c.e(0x801F0244)
    c.tail(SPELL_IMPACT + 4)

    words.update(c.finish())
    assert rom.u32(SPELL_IMPACT) == 0x801F0244
    hooks[SPELL_IMPACT] = branch(SPELL_IMPACT, SPELL_RECOVERY)

    # Ordinary projectiles lack the returning-drain marker used by absorbing
    # weapons. Native impact playback has already parsed the capped HP delta.
    assert rom.u32(MAP_SPELL_IMPACT) == 0x7F83E378  # mr r3,r28
    c = PPC(MAP_SPELL_CHECK, MAP_SPELL_CHECK_END)
    c.d(15, 12, 0, FLAG >> 16)
    c.lwz(0, 12, FLAG & 0xFFFF)
    c.cmp(0, 1)
    c.j(BNE, "map_native")
    c.d(29, 28, 0, 0x80)  # andis. r0,r28,0x80: native map Flare effect bit
    c.j(BEQ, "map_native")
    c.lwz(3, 30, 0x38)  # active striker's map HUD record
    c.lwz(12, 3, 0)
    c.lwz(12, 12, 0x28C)  # projectile's snapshot, including the last weapon use
    c.lwz(0, 12, 0x38)
    c.andi(0, 0, ABSORB_HP)
    c.j(BNE, "map_native")
    c.lwz(0, 3, 0x0C)  # IEEE-754 HP deltas are small finite integers
    c.cmp(0, 0)
    c.j(BLE, "map_native")
    c.tail(MAP_SPELL_RECOVERY)
    c.label("map_native")
    map_native = c.pc
    c.mr(3, 28)
    c.tail(MAP_SPELL_IMPACT + 4)
    words.update(c.finish())

    c = PPC(MAP_SPELL_RECOVERY, MAP_SPELL_RECOVERY_END)
    c.enter(31)
    c.mr(31, 3)
    c.d(48, 0, 31, 0x0C)  # lfs f0,0xc(r31)
    c.e(0xFC00001E)  # fctiwz f0,f0
    c.d(54, 0, 1, 8)  # stfd f0,8(r1)
    c.lwz(4, 1, 12)
    c.stw(4, 1, 16)
    c.li(0, 0)
    c.stw(0, 31, 0x0C)  # consume the delta before spawning the effects
    c.mr(5, 30)
    c.call(MAP_HP_BAR)
    c.tail(MAP_SPELL_NUMBER)
    words.update(c.finish())

    c = PPC(MAP_SPELL_NUMBER, MAP_SPELL_NUMBER_END)
    c.lbz(0, 30, 0x34)
    c.cmp(0, 2)  # native scripted playback omits the floating number
    c.j(BEQ, "map_number_done")
    c.mr(3, 31)
    c.lwz(4, 1, 16)
    c.mr(5, 30)
    c.call(MAP_HP_NUMBER)
    c.label("map_number_done")
    c.leave(31, returns=False)
    c.tail(map_native)
    words.update(c.finish())
    hooks[MAP_SPELL_IMPACT] = branch(MAP_SPELL_IMPACT, MAP_SPELL_CHECK)

    c = PPC(CONSUME_RECOVERY, CONSUME_RECOVERY_END)
    # Some full-animation phases can replay the hit callback within a strike.
    # Claim only the attacker's pending recovery from the native strike player.
    c.cmp(4, 0)
    c.j(BLE, "add_hp")
    c.e(0x7D8802A6)  # mflr r12
    c.load_address(0, 0x800CEE24)  # first and last native full-strike return addresses
    c.cmpw(12, 0, unsigned=True)
    c.j(BLT, "add_hp")
    c.load_address(0, 0x800D01B4)
    c.cmpw(12, 0, unsigned=True)
    c.j(BGT, "add_hp")
    c.lbz(0, 13, -0x7530)
    c.cmp(0, 0)
    c.j(BNE, "add_hp")
    c.lwz(0, 31, 0xB0)
    c.cmpw(3, 0)
    c.j(BNE, "add_hp")
    c.lwz(0, 31, 0x220)
    c.cmpw(4, 0)
    c.j(BNE, "add_hp")
    c.li(0, 0)
    c.stw(0, 31, 0x220)
    c.label("add_hp")
    c.e(0x8003007C)  # lwz r0,0x7c(r3)
    c.tail(ADD_DISPLAY_HP + 4)

    words.update(c.finish())
    assert rom.u32(ADD_DISPLAY_HP) == 0x8003007C
    hooks[ADD_DISPLAY_HP] = branch(ADD_DISPLAY_HP, CONSUME_RECOVERY)
    preimages = {a: expected for a, (_, expected, _) in sites.items()}
    preimages[SPELL_IMPACT] = 0x801F0244
    preimages[MAP_SPELL_IMPACT] = 0x7F83E378
    preimages[ADD_DISPLAY_HP] = 0x8003007C

    c = PPC(HIT_SCALE, HIT_SCALE_END)
    # Native code checks Deadeye before this hook and applies Gamble and
    # clamps the final accuracy afterward.
    c.load_address(12, FLAG)
    c.lwz(11, 12, 0)
    c.cmp(11, 1)
    c.j(BNE, "native_hit_scale")
    numerator, denominator = DEADEYE_HIT_MULTIPLIER
    c.d(7, 0, 0, numerator)
    c.li(11, denominator)
    c.x(491, 0, 0, 11)  # divw r0,r0,r11; negative hit still clamps to zero
    c.tail(DEADEYE_HIT_SCALE + 4)
    c.label("native_hit_scale")
    original = 0x5400083C  # slwi r0,r0,1
    assert rom.u32(DEADEYE_HIT_SCALE) == original
    c.e(original)
    c.tail(DEADEYE_HIT_SCALE + 4)
    words.update(c.finish())
    hooks[DEADEYE_HIT_SCALE] = branch(DEADEYE_HIT_SCALE, HIT_SCALE)
    preimages[DEADEYE_HIT_SCALE] = original

    c = PPC(COMBO_HIT, COMBO_HIT_END)
    # Preserve premarked scenario combos. Natural combos are determined
    # after the normal accuracy roll, in the strike that will execute them.
    flag(FLAG, "roll_accuracy")
    c.load_address(12, BATTLE_SCRIPT + 0x20)
    c.lbz(0, 12, 0x40)
    c.slwi(0, 0, 1)
    c.x(279, 0, 12, 0)  # lhzx r0,r12,r0
    c.andi(0, 0, COMBO_STRIKE_MASK)
    c.j(BEQ, "resolve_combo")
    c.tail(ROLL_CRITICAL)
    c.label("resolve_combo")
    c.tail(COMBO_CONTEXT)
    c.label("roll_accuracy")
    ordinary_accuracy = c.pc
    c.call(ROLL_ACCURACY)
    c.tail(COMBO_HIT_SITE + 4)
    words.update(c.finish())
    original = branch(COMBO_HIT_SITE, ROLL_ACCURACY, True)
    assert rom.u32(COMBO_HIT_SITE) == original
    hooks[COMBO_HIT_SITE] = branch(COMBO_HIT_SITE, COMBO_HIT)
    preimages[COMBO_HIT_SITE] = original

    c = PPC(PREPARE_COMBO, PREPARE_COMBO_END)
    c.d(15, 12, 0, FLAG >> 16)  # the flag is in the low half of this page
    c.lwz(0, 12, FLAG & 0xFFFF)
    c.cmp(0, 1)
    c.j(BNE, "prepare_native")
    c.li(3, 0)
    c.e(BLR)
    c.label("prepare_native")
    c.tail(radiant.RAND_CHANCE)
    assert c.pc == COMBO_CONTEXT
    assert rom.u32(STRIKE_RETURN) == 0x987E0295  # store the current swing's result
    c.lwz(0, 1, 0x14)
    c.load_address(12, STRIKE_RETURN)
    c.cmpw(0, 12)
    c.j(BEQ, "combat_loop")
    c.tail(ordinary_accuracy)
    c.label("combat_loop")
    c.tail(RESOLVE_COMBO)
    words.update(c.finish())
    for address in PREPARE_COMBO_SITES:
        original = branch(address, radiant.RAND_CHANCE, True)
        assert rom.u32(address) == original
        hooks[address] = branch(address, PREPARE_COMBO, True)
        preimages[address] = original

    c = PPC(RESOLVE_COMBO, RESOLVE_COMBO_END)
    # r26 and r27 are free after native preparation. Keep the follow-up
    # marker and a negative count in the strike loop's saved registers.
    c.cmp(27, 0)
    c.j(BGE, "round_accuracy")
    c.addi(27, 27, 1)
    c.mr(4, 26)
    c.tail(COMMIT_COMBO + 4)  # emit a follow-up marker in the current slot only
    c.label("round_accuracy")
    c.call(ROLL_ACCURACY)
    c.andi(0, 3, 255)
    c.j(BEQ, "miss")
    c.cmp(27, 0)  # positive when a scripted combo was already scheduled
    c.j(BNE, "critical")
    c.lwz(0, 29, 0xCAC)
    c.andi(0, 0, 0x4000)
    c.j(BNE, "critical")
    c.lbz(0, 13, -0x7530)
    c.cmp(0, 0)
    c.j(BNE, "critical")
    c.lbz(5, 22, 0x60)
    c.sub(0, 28, 21)
    c.add(0, 0, 5)
    c.cmp(0, 28)  # leave room for up to four extra entries in 32 native slots
    c.j(BGT, "critical")
    c.slwi(5, 5, 1)
    c.addi(5, 5, 0x20)
    c.x(279, 0, 22, 5)  # lhzx r0,r22,r5
    c.andi(0, 0, CONTINUATION_BIT)
    c.j(BEQ, "try_astra")
    c.srwi(0, 28, 1)
    c.cmpw(21, 0)
    c.j(BGE, "critical")  # Continuation's extra strikes cannot initiate a combo
    for label, skill, fail, count, marker, followup in (
        ("try_astra", ASTRA, "try_aether", 4, 1, 1),
        ("try_aether", AETHER, "critical", 1, 0x4002, 4),
    ):
        c.label(label)
        check_skill(skill, fail)
        c.mr(3, 31)
        c.call(SKL)
        if skill == ASTRA:
            c.e(0x7C630E70)  # srawi r3,r3,1
        c.call(radiant.RAND_CHANCE)
        c.andi(0, 3, 255)
        c.j(BEQ, fail)
        c.li(27, -count)
        c.li(26, followup)
        c.li(4, marker)
        c.tail(COMMIT_COMBO)
    c.label("miss")
    c.tail(COMBO_HIT_SITE + 4)
    c.label("critical")
    c.tail(ROLL_CRITICAL)
    words.update(c.finish())

    c = PPC(COMMIT_COMBO, COMMIT_COMBO_END)
    c.jmp("start")
    c.lbz(5, 22, 0x60)
    c.slwi(5, 5, 1)
    c.addi(5, 5, 0x20)
    c.add(5, 22, 5)
    c.label("mark")
    c.lhz(0, 5, 0)
    c.x(444, 0, 0, 4)  # or r0,r0,r4
    c.d(44, 0, 5, 0)
    c.tail(ROLL_CRITICAL)
    c.label("start")
    c.lbz(5, 22, 0x60)
    c.slwi(5, 5, 1)
    c.addi(5, 5, 0x20)
    c.add(5, 22, 5)
    c.lhz(0, 5, 0)
    c.andi(0, 0, CONTINUATION_BIT)
    c.j(BEQ, "extend")
    # A mastery takes priority over Continuation's unplayed extra strikes.
    c.sub(7, 28, 21)
    c.srwi(28, 28, 1)
    c.mr(6, 5)
    c.li(12, CONTINUATION_BIT)
    c.label("clear_continuation")
    c.lhz(0, 6, 0)
    c.x(60, 0, 0, 12)  # andc r0,r0,r12
    c.d(44, 0, 6, 0)
    c.addi(6, 6, 2)
    c.d(13, 7, 7, -1)  # addic.
    c.j(BNE, "clear_continuation")
    c.label("extend")
    c.sub(28, 28, 27)
    c.jmp("mark")
    words.update(c.finish())

    # Check the live BattleUnit before the Astra proc roll. The final use
    # retains the ordinary damage and critical roll, with no Astra RNG draw.
    c = PPC(ASTRA_CHECK, ASTRA_USES)
    c.lbz(0, 31, 0x2C8)
    c.cmp(0, ASTRA_MIN_USES)
    c.j(BLT, 'ineligible')
    c.tail(SKILL)
    c.label('ineligible')
    c.li(3, 0)
    c.e(BLR)
    words.update(c.finish())

    # Enter after Laguz Strike has accounted for the attempt. Only natural
    # Astra uses r26=1 with r27=-4,-3,-2,-1,0. Aether uses r26=4.
    # Do not count global hit slots: each combo starts its own sequence.
    from laguz_strike import NATIVE_USES
    c = PPC(ASTRA_USES, ASTRA_END)
    c.cmp(26, 1)
    c.j(BNE, 'spend')
    c.cmp(27, -3)
    c.j(BEQ, 'discount')
    c.cmp(27, -1)
    c.j(BNE, 'spend')
    c.label('discount')
    flag(FLAG, 'spend')
    c.e(BLR)
    c.label('spend')
    c.tail(NATIVE_USES)
    words.update(c.finish())
    effects, sites, original = astra_presentation()
    assert not (words.keys() & effects.keys() or sites.keys() & hooks.keys())
    words.update(effects)
    hooks.update(sites)
    preimages.update(original)
    return words, hooks, preimages


def astra_presentation():
    """Keep the native strike and recovery clips. Skip unused contacts only."""
    # Map 0x41 is the remaining contact count, 0x45 the motion selector.
    # Full command +0x18 is the attack type, +0x1c the receiver result.
    # Death replaces that result with 3. Save the real value in command
    # padding before replacement. This travels with the 0x58-byte vector.
    hooks, pre = {}, {}
    c = PPC(ASTRA_FX, ASTRA_FX_END)

    def patch(site, original, link=False):
        assert rom.u32(site) == original, hex(site)
        pre[site] = original
        hooks[site] = branch(site, c.pc, link)

    def enabled(off):
        c.load_address(12, FLAG)
        c.lwz(12, 12, 0)
        c.cmp(12, 1)
        c.j(BNE, off)

    patch(0x80097928, branch(0x80097928, 0x80098608, True), True)
    # Defensive fallback for clips with extra contacts or no seekable bank.
    # The native 0x37 event decoder sets bit 27 only for Astra.
    c.d(29, 28, 12, 0x0800)  # andis. r12,r28,0x800
    c.j(BEQ, 'empty_native')
    enabled('empty_native')
    c.e(BLR)
    c.label('empty_native')
    c.tail(0x80098608)

    patch(0x80097C94, 0x887F0041)
    c.lbz(3, 31, 0x41)
    c.cmp(3, 1)
    c.j(BNE, 'map_done')
    c.lbz(12, 31, 0x45)
    c.cmp(12, 4)
    c.j(BNE, 'map_done')
    enabled('map_done')
    c.mr(3, 30)
    c.jmp('recover', link=True)
    c.lbz(3, 31, 0x41)
    c.label('map_done')
    c.tail(0x80097C98)

    patch(0x800CBFD0, 0x38000003)
    c.lwz(12, 26, 0x18)
    c.cmp(12, 8)
    c.j(BNE, 'death')
    enabled('death')
    c.lwz(12, 26, 0x1C)
    c.stb(12, 26, 0x16)
    c.label('death')
    c.li(0, 3)
    c.tail(0x800CBFD4)

    patch(0x800CF274, 0x801F021C)
    # 0xffffe5f6 denotes an empty motion event, never another hit.
    c.lwz(0, 31, 0x21C)
    c.lwz(12, 31, 0x210)
    c.cmp(12, 8)
    c.j(BNE, 'sentinel_native')
    enabled('sentinel_native')
    c.tail(0x800CF3A4)
    c.label('sentinel_native')
    c.tail(0x800CF278)

    patch(0x800CF2BC, 0x38800003)
    c.li(4, 3)
    c.lwz(12, 31, 0x210)
    c.cmp(12, 8)
    c.j(BNE, 'impact')
    enabled('impact')
    c.lwz(12, 31, 0x218)  # next command continues this very combo
    c.cmp(12, 0)
    c.j(BNE, 'result')
    c.lwz(3, 31, 0x9C)
    c.lwz(3, 3, 0xE0)
    c.jmp('recover', link=True)
    c.label('result')
    c.lwz(0, 31, 0x21C)
    c.cmp(0, 3)
    c.j(BNE, 'live')
    c.lwz(12, 31, 0x20C)
    c.lwz(11, 31, 0x204)
    c.cmpw(12, 11, unsigned=True)
    c.j(BGT, 'impact')
    c.cmp(12, 1)
    c.j(BLT, 'impact')
    c.d(7, 12, 12, 0x58)  # mulli
    c.lwz(11, 31, 0x208)
    c.add(12, 11, 12)
    c.lbz(4, 12, 0x16 - 0x58)
    c.jmp('impact')
    c.label('live')
    c.mr(4, 0)
    c.label('impact')
    # Native code uses r0 to derive the separate death argument in r6.
    c.tail(0x800CF2C0)

    # Follow the native event iterator at 800644bc. Seek to the fifth
    # contact only once this combo has run out of actual strikes. The
    # next update samples (time, time+speed], excluding the hit itself.
    # This preserves each asset's own timings and final return movement.
    c.label('recover')
    for offset in (0x44, 0, 0):
        c.cmp(3 if offset else 6, 0)
        c.j(BEQ, 'done')
        c.lwz(6, 3 if offset else 6, offset)
    c.cmp(6, 0)
    c.j(BEQ, 'done')
    c.lhz(7, 6, 0)
    c.cmp(7, 256)
    c.j(BGT, 'done')
    c.lwz(8, 6, 4)
    c.cmp(8, 0)
    c.j(BEQ, 'done')
    c.li(9, 5)
    c.label('frame')
    c.cmp(7, 0)
    c.j(BEQ, 'done')
    c.addi(7, 7, -1)
    c.lhz(10, 8, 0)
    c.addi(8, 8, 2)
    c.d(10, 0, 10, 0xFFFF)
    c.j(BEQ, 'frame')
    c.add(10, 6, 10)
    c.lhz(11, 10, 2)
    c.cmp(11, 4)
    c.j(BGT, 'done')
    c.mr(12, 10)
    c.label('event')
    c.cmp(11, 0)
    c.j(BEQ, 'frame')
    c.addi(11, 11, -1)
    c.lhz(5, 12, 4)
    c.addi(12, 12, 2)
    c.cmp(5, 0)
    c.j(BNE, 'event')
    c.addi(9, 9, -1)
    c.cmp(9, 0)
    c.j(BNE, 'frame')
    # Convert positive u16 frame number to IEEE binary32 using integers.
    c.lhz(5, 10, 0)
    c.cmp(5, 0)
    c.j(BEQ, 'done')
    c.x(26, 5, 7, 0)  # cntlzw r7,r5
    c.addi(8, 7, -8)
    c.x(24, 5, 5, 8)  # slw r5,r5,r8 (mantissa including leading 1)
    c.d(8, 7, 7, 157)  # subfic r7,r7,127+31-1
    c.slwi(7, 7, 23)
    c.add(5, 5, 7)
    c.lwz(6, 3, 0x58)
    c.cmpw(5, 6, unsigned=True)
    c.j(BLE, 'done')
    c.stw(5, 3, 0x58)
    c.label('done')
    c.e(BLR)
    return c.finish(), hooks, pre
