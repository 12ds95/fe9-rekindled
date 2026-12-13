"""Limit exhausted Laguz to ordinary counterattacks."""

from laguz_transform_lab import branch, rom
from patch_ppc import PPC

BASE, END = 0x817D2C40, 0x817D2DC0
AI_DAMAGE, AI_DAMAGE_END = 0x817D4480, 0x817D4500
BEAST_IDENTITY, PERMANENT_FORM = 0x817E3100, 0x800902D8
FLAG = 0x800036A4
PREPARE_SKILLS = 0x801A49DC
CLAMP_DEFENDER_RATES, CLAMP_RATES = 0x801A4068, 0x801A6884
STRIKE_RESULT, ROLL_STRIKE = 0x801A460C, 0x801A67B8
ROLL_HIT = 0x8000CD58
BATTLE_SCRIPT = 0x802EDEB8
DEFENDER, GAUGE, SKILLS = 0x2E0, 0x19C, 0x1BC
HIT, CRITICAL, GUARANTEED_CRITICAL = 0x2A2, 0x2A8, 0x2CA
EQ, NE, LT, RET = 0x41820000, 0x40820000, 0x41800000, 0x4E800020

# Battle procs and combat-mode skills. Form, passive stats, and scenario
# traits stay in the battle copy, including the beast bits for damage scaling.
COMBAT_SKILLS = (
    16,
    23,  # Low-HP combat proc and Handi
    *range(41, 60),  # Vantage through the native combat masteries and fear
    63,
    65,
    66,
    67,
    70,
    76,
    90,
    95,  # Gamble, Raven, Roar and other battle procs
    97,
    98,
    100,  # Disarm, Great Shield and Ire
)


def build():
    c = PPC(BASE, END)
    hooks, preimages = {}, {}

    def hook(address, original, *, link=False):
        assert rom.u32(address) == original, hex(address)
        hooks[address] = branch(address, c.pc, link)
        preimages[address] = original

    # Use the same zero-gauge, ordinary beast and nonpermanent checks as the
    # existing half-damage adapter. The defender is the second battle copy.
    hook(PREPARE_SKILLS, 0x387E01BC)  # addi r3,r30,0x1bc
    c.addi(3, 30, DEFENDER)
    c.jmp("ordinary_only", link=True)
    c.cmp(3, 0)
    c.j(NE, "skills_done")
    for i in range(4):
        mask = sum(1 << (sid % 32) for sid in COMBAT_SKILLS if sid // 32 == i)
        offset = DEFENDER + SKILLS + 4 * i
        if mask < 0x8000:
            c.li(12, mask)
        elif mask & 0xFFFF == 0:
            c.d(15, 12, 0, mask >> 16)  # lis
        else:
            c.load_address(12, mask)
        c.lwz(0, 30, offset)
        c.x(60, 0, 0, 12)  # andc r0,r0,r12
        c.stw(0, 30, offset)
    c.label("skills_done")
    c.e(preimages[PREPARE_SKILLS])
    c.tail(PREPARE_SKILLS + 4)

    # Forecast and battle recompute the rates after passive modifiers.
    hook(CLAMP_DEFENDER_RATES, branch(CLAMP_DEFENDER_RATES, CLAMP_RATES, True), link=True)
    c.enter()
    c.call(CLAMP_RATES)
    c.mr(3, 30)
    c.jmp("ordinary_only", link=True)
    c.cmp(3, 0)
    c.j(NE, "rates_done")
    c.li(0, 0)
    c.d(44, 0, 30, CRITICAL)
    c.stb(0, 30, GUARANTEED_CRITICAL)
    c.label("rates_done")
    c.leave()

    hook(STRIKE_RESULT, branch(STRIKE_RESULT, ROLL_STRIKE, True), link=True)
    c.addi(0, 29, DEFENDER)
    c.cmpw(3, 0)
    c.j(NE, "native_strike")
    c.enter()
    c.jmp("ordinary_only", link=True)
    c.cmp(3, 0)
    c.j(EQ, "weak_strike")
    c.mr(3, 30)
    c.leave(returns=False)
    c.label("native_strike")
    c.tail(ROLL_STRIKE)

    # Keep scripted hit/miss precedence and the native accuracy roll. Both
    # forced-hit and forced-critical script bits now produce an ordinary hit.
    c.label("weak_strike")
    c.load_address(12, BATTLE_SCRIPT)
    c.lbz(0, 12, 0x60)
    c.x(87, 12, 12, 0)  # lbzx r12,r12,r0
    c.andi(0, 12, 3)
    c.j(NE, "hit")
    c.andi(0, 12, 4)
    c.j(NE, "miss")
    c.d(42, 3, 30, HIT)
    c.call(ROLL_HIT)
    c.andi(0, 3, 0xFF)
    c.j(EQ, "miss")
    c.label("hit")
    c.li(3, 0x50)
    c.jmp("strike_done")
    c.label("miss")
    c.li(3, 0x52)
    c.label("strike_done")
    c.leave()

    # Return zero for a weak counter, reusing the native permanent-form result.
    c.label("ordinary_only")
    c.e(0x3D808000)  # lis r12,0x8000
    c.lwz(0, 12, FLAG & 0xFFFF)
    c.cmp(0, 1)
    c.j(NE, "ineligible")
    c.lbz(0, 3, GAUGE)
    c.cmp(0, 0)
    c.j(NE, "ineligible")
    c.enter(31)
    c.mr(31, 3)
    c.call(BEAST_IDENTITY)
    c.cmp(3, 0)
    c.j(LT, "eligibility_done")
    c.mr(3, 31)
    c.call(PERMANENT_FORM)
    c.label("eligibility_done")
    c.leave(31)
    c.label("ineligible")
    c.li(3, 1)
    c.e(RET)
    return c.finish(), hooks, preimages


def build_ai_damage(damage_adapter):
    """Use the existing exhaustion scaling in both native counter scores."""
    c = PPC(AI_DAMAGE, AI_DAMAGE_END)
    hooks, preimages = {}, {}
    for site, damage, replaced in ((0x800F462C, 31, 0xA87E02A2), (0x800F4C28, 27, 0x7FC3F378)):
        assert rom.u32(site) == replaced
        hooks[site] = branch(site, c.pc)
        preimages[site] = replaced
        c.enter()
        c.stw(4, 1, 8)  # First scorer's fast-strike/weapon test.
        c.mr(3, 29)  # Battle context and attacker share the same base.
        c.mr(4, 30)  # Defender's prepared battle copy.
        c.mr(5, damage)
        c.call(damage_adapter)
        c.mr(damage, 3)
        c.lwz(4, 1, 8)
        c.leave(returns=False)
        c.e(replaced)
        c.tail(site + 4)
    return c.finish(), hooks, preimages
