"""Melee-only defense for untransformed Laguz, using a battle-local strike."""

from laguz_transform_lab import branch, rom
from patch_ppc import PPC

BASE, CODE_END = 0x817D2500, 0x817D2BD0
ITEM, ATTEMPT = BASE, BASE + 0x48
SHOVE_FRAME, SHOVE_EVENTS = CODE_END - 0x98, CODE_END - 0x84
CONTACT_AGE, RECOVERY_AGE = SHOVE_FRAME + 4, SHOVE_FRAME + 8
SAVED_RATE, ROUND_OUTCOME = SHOVE_FRAME + 12, SHOVE_FRAME + 16
IMPACT_PAUSE, RECOVERY_TICKS, CONTACT_TIMEOUT = 6, 10, 44
ANIMATOR, ANIM_RATE, ANIM_KEY, SHOVE_ACTION = 0x1C, 0x5C, 0x8005EC78, 6
FLAG = 0x800038F4
BATTLE, DEFENDER = 0x8032EEFC, 0x2E0
JOB, SKILLS, UNIT = 0x18C, 0x1BC, 0x280
WEAPON, SNAPSHOT, SLOT, USES = 0x284, 0x28C, 0x294, 0x2C8
DISTANCE, MODE = 0xCA8, 0xCAC
CAT_CLAW_ID, ITEM_SIZE = 66, 72
HUMAN_JOBS = (77, 78, 79, 81, 82, 83, 84, 85)
VALIDATE_WEAPONS = 0x801A7750
PREPARE_DEFENDER = (0x801A57B4, 0x801A5A20)
ELIGIBILITY, ELIGIBILITY_END = 0x817D4320, 0x817D4480
AI_COUNTER_CHECK, AI_CAN_COUNTER = 0x800F5468, 0x800F54C8
INVENTORY_SLOT, EQUIPPED_WEAPON = 0x80036EAC, 0x80037044
STRIKE_RESULT, BATTLE_MODE = 0x801A4610, 0x800279D8
MAP_CONTACT, MAP_END, MAP_START = 0x800978BC, 0x80097E44, 0x80097EDC
NATIVE_ACTION, SHOVE_MOTION, ANIMATION_DONE = 0x80182594, 0x801854EC, 0x8004B23C
DEFENSE_EXPERIENCE = 0x800358AC
PLAY_POSITIONAL_SOUND, SHOVE_IMPACT = 0x80144E50, 0x80272818

EQ, NE, LE, GE = 0x41820000, 0x40820000, 0x40810000, 0x40800000


def build_eligibility(*, recruit_pid=None):
    c = PPC(ELIGIBILITY, ELIGIBILITY_END)
    # r3 = map defender, r4 = attacking item, r5 = distance. Return the
    # native claw template that can be used for the virtual counter.
    c.cmp(5, 1)
    c.j(NE, "none")
    c.d(15, 12, 0, FLAG >> 16)
    c.lwz(0, 12, FLAG & 0xFFFF)
    c.cmp(0, 1)
    c.j(NE, "none")
    c.cmp(4, 0)
    c.j(EQ, "none")
    c.lwz(0, 4, 0x3C)
    c.andi(0, 0, 0x400)  # native weapon disables counterattacks
    c.j(NE, "none")
    c.cmp(3, 0)
    c.j(EQ, "none")
    # The virtual claw must agree with native Snarl in both AI and forecast.
    c.lbz(0, 3, 0x1A5)
    c.andi(0, 0, 7)
    c.j(NE, "none")
    c.lwz(0, 3, SKILLS)
    c.andi(0, 0, 0x700)
    c.cmp(0, 0x100)
    c.j(NE, "none")
    c.lwz(5, 3, JOB)
    c.cmp(5, 0)
    c.j(EQ, "none")
    c.lhz(0, 5, 0x38)
    for job in HUMAN_JOBS:
        c.cmp(0, job)
        c.j(EQ, "claw")
    if recruit_pid is None:
        c.jmp("none")
    else:
        from black_dragon_recruitment import HUMAN_JOB

        c.cmp(0, HUMAN_JOB)
        c.j(NE, "none")
        c.lwz(5, 3, 0x188)
        c.cmp(5, 0)
        c.j(EQ, "none")
        c.lwz(5, 5, 0)
        c.load_address(0, recruit_pid)
        c.cmpw(5, 0)
        c.j(NE, "none")
    c.label("claw")
    c.lwz(3, 13, -0x7BBC)  # native item table
    c.cmp(3, 0)
    c.j(EQ, "none")
    c.addi(3, 3, (CAT_CLAW_ID - 1) * ITEM_SIZE)
    c.lhz(0, 3, 14)
    c.cmp(0, CAT_CLAW_ID)
    c.j(NE, "none")
    c.e(0x4E800020)
    c.label("none")
    c.li(3, 0)
    c.e(0x4E800020)

    ai_check = c.pc
    # Native evaluates each legal tile before building its battle snapshot.
    # The prospective slot is at plan+2. Special weapon actions use other
    # selectors and continue through the native check here.
    c.cmp(26, 1)
    c.j(NE, "equipped")
    c.lwz(0, 27, SKILLS)
    c.andi(0, 0, 0x700)
    c.cmp(0, 0x100)
    c.j(NE, "equipped")
    c.lhz(4, 6, 2)
    c.cmp(4, 4)
    c.j(GE, "equipped")
    c.enter()
    c.mr(3, 23)
    c.call(INVENTORY_SLOT)
    c.lwz(4, 3, 0)
    c.mr(3, 27)
    c.mr(5, 26)
    c.call(ELIGIBILITY)
    c.cmp(3, 0)
    c.leave(returns=False)
    c.j(EQ, "equipped")
    c.tail(AI_CAN_COUNTER)
    c.label("equipped")
    c.mr(3, 27)
    c.tail(EQUIPPED_WEAPON)
    return c.finish(), ai_check


def build(*, recruit_pid=None):
    c = PPC(ATTEMPT + 4, CODE_END)
    hooks, preimages = {}, {}

    def hook(site, expected, *, link=False, entry=None):
        assert rom.u32(site) == expected, hex(site)
        hooks[site] = branch(site, c.pc if entry is None else entry, link)
        preimages[site] = expected

    def match_weapon(unit, offset, fallback):
        c.load_address(12, ITEM)
        c.lwz(0, unit, offset)
        c.cmpw(0, 12)
        c.j(NE, fallback)

    def map_striker(fallback, actor=29):
        c.load_address(11, BATTLE + DEFENDER)
        c.lwz(0, 11, UNIT)
        c.cmpw(0, actor)
        c.j(NE, fallback)
        match_weapon(11, SNAPSHOT, fallback)

    prepare = c.pc
    for site in PREPARE_DEFENDER:
        hook(site, branch(site, VALIDATE_WEAPONS, True), link=True, entry=prepare)

    c.load_address(12, BATTLE)
    c.cmpw(4, 12)
    c.j(NE, "check_switch")
    c.load_address(12, ATTEMPT)
    c.li(0, 0)
    c.stw(0, 12, 0)
    c.label("check_switch")
    c.lwz(0, 3, WEAPON)
    c.cmp(0, 0)
    c.j(NE, "validate")
    c.enter()
    c.stw(3, 1, 8)
    c.stw(4, 1, 12)
    c.lwz(5, 4, DISTANCE)
    c.lwz(4, 4, WEAPON)
    c.lwz(3, 3, UNIT)
    c.call(ELIGIBILITY)
    c.mr(5, 3)
    c.cmp(5, 0)
    c.lwz(3, 1, 8)
    c.lwz(4, 1, 12)
    c.leave(returns=False)
    c.j(EQ, "validate")
    c.load_address(12, ITEM)
    c.mr(6, 12)
    c.li(7, ITEM_SIZE // 4)
    c.e(0x7CE903A6)  # mtctr r7
    c.label("copy_item")
    c.lwz(0, 5, 0)
    c.stw(0, 6, 0)
    c.addi(5, 5, 4)
    c.addi(6, 6, 4)
    c.j(0x42000000, "copy_item")
    c.li(0, 0)
    c.stb(0, 12, 0x19)  # might, with native claw accuracy and zero weight
    c.stw(12, 3, WEAPON)
    c.stw(12, 3, SNAPSHOT)
    # Native multi-hit skills consult the remaining uses even on unbreakable
    # weapons. Keep the template's value, with no inventory slot to write.
    c.lbz(5, 12, 0x18)
    c.slwi(0, 5, 24)
    c.stw(0, 3, WEAPON + 4)
    c.stw(0, 3, SNAPSHOT + 4)
    c.li(0, -1)
    c.stb(0, 3, SLOT)  # native copyback skips weapon and WEXP for this slot
    c.stb(5, 3, USES)
    c.label("validate")
    c.tail(VALIDATE_WEAPONS)

    # Store an attempt for this battle copy even on a miss or zero damage.
    hook(STRIKE_RESULT, 0x987E0295)
    c.e(preimages[STRIKE_RESULT])
    c.load_address(12, BATTLE)
    c.cmpw(29, 12)
    c.j(NE, "strike_result")
    match_weapon(30, SNAPSHOT, "strike_result")
    c.stw(30, 12, ATTEMPT - ITEM)
    c.label("strike_result")
    c.tail(STRIKE_RESULT + 4)

    # Double the result of the native experience modifiers, before copyback
    # and the normal per-unit cap.
    hook(DEFENSE_EXPERIENCE, 0x7C7D1B78)
    match_weapon(31, DEFENDER + SNAPSHOT, "experience")
    c.lwz(0, 12, ATTEMPT - ITEM)
    c.addi(11, 31, DEFENDER)
    c.cmpw(0, 11)
    c.j(NE, "experience")
    c.slwi(3, 3, 1)
    c.cmp(3, 100)
    c.j(LE, "experience")
    c.li(3, 100)
    c.label("experience")
    c.e(preimages[DEFENSE_EXPERIENCE])
    c.tail(DEFENSE_EXPERIENCE + 4)

    # Only an exchange that produced a human strike uses map animation.
    hook(BATTLE_MODE, 0x54800001)
    match_weapon(5, DEFENDER + SNAPSHOT, "battle_mode")
    c.lwz(0, 12, ATTEMPT - ITEM)
    c.addi(11, 5, DEFENDER)
    c.cmpw(0, 11)
    c.j(NE, "battle_mode")
    c.d(25, 4, 4, 0x8000)
    c.stw(4, 5, MODE)
    c.label("battle_mode")
    c.e(preimages[BATTLE_MODE])
    c.tail(BATTLE_MODE + 4)

    hook(MAP_START, branch(MAP_START, NATIVE_ACTION, True), link=True)
    map_striker("native_action", actor=3)
    c.li(4, SHOVE_ACTION)
    c.d(44, 4, 30, 0x44)
    # The map attack owns the strike count; some models return zero for Shove.
    c.lbz(0, 30, 0x41)
    c.cmp(0, 0)
    c.j(0x41810000, "start_shove")
    c.li(0, 1)
    c.stb(0, 30, 0x41)
    c.jmp("start_shove")
    c.label("native_action")
    c.tail(NATIVE_ACTION)

    c.label("start_shove")
    c.load_address(12, SHOVE_FRAME)
    c.li(0, 0)
    for address in (SHOVE_FRAME, CONTACT_AGE, RECOVERY_AGE, SAVED_RATE, ROUND_OUTCOME):
        c.stw(0, 12, address - SHOVE_FRAME)
    c.enter(size=0x50)
    c.stw(3, 1, 0x38)  # Actor-only Shove callback reads Proc + 0x30.
    c.addi(3, 1, 8)
    c.call(SHOVE_MOTION)
    c.leave(size=0x50)

    # Read key 0 from the real tackle clip, then give one set of events to
    # the map battle. The map renderer still owns reactions, damage and FX.
    hook(MAP_CONTACT, 0x3BDD001C)
    c.e(preimages[MAP_CONTACT])
    map_striker("map_contact")
    c.load_address(30, SHOVE_EVENTS)
    c.li(0, -1)
    c.stw(0, 30, 0x7C)
    c.stw(0, 30, 0x80)
    c.lwz(11, 30, SHOVE_FRAME - SHOVE_EVENTS)
    c.addi(11, 11, 1)
    c.stw(11, 30, SHOVE_FRAME - SHOVE_EVENTS)
    c.lwz(12, 30, CONTACT_AGE - SHOVE_EVENTS)
    c.cmp(12, 0)
    c.j(NE, "shove_recovery")
    c.enter()
    c.cmp(11, 1)
    c.j(NE, "read_shove_key")
    c.d(42, 3, 31, 0x46)
    c.call(0x8009562C)
    c.stw(3, 30, ROUND_OUTCOME - SHOVE_EVENTS)
    c.cmp(3, 0x52)
    c.j(NE, "read_shove_key")
    # The native miss handler reacts to key 1 and then advances the round
    # using the key 0/1 balance. Open the pair now, before the dodge.
    c.li(0, 0)
    c.d(44, 0, 30, 0x7C)
    c.label("read_shove_key")
    c.addi(3, 29, ANIMATOR)
    c.li(4, 0)
    c.call(ANIM_KEY)
    c.lwz(11, 30, SHOVE_FRAME - SHOVE_EVENTS)
    c.cmp(3, 0)
    c.j(NE, "shove_impact")
    c.cmp(11, CONTACT_TIMEOUT)
    c.j(0x41800000, "return_contact")
    c.label("shove_impact")
    c.stw(11, 30, CONTACT_AGE - SHOVE_EVENTS)
    c.lwz(3, 30, ROUND_OUTCOME - SHOVE_EVENTS)
    c.li(0, 0)
    c.cmp(3, 0x52)
    c.j(NE, "write_impact_key")
    c.li(0, 1)
    c.label("write_impact_key")
    c.d(44, 0, 30, 0x7C)
    c.addi(11, 11, RECOVERY_TICKS)
    c.cmp(3, 0x50)
    c.j(EQ, "pause_hit")
    c.cmp(3, 0x51)
    c.j(NE, "schedule_recovery")
    c.label("pause_hit")
    c.lwz(0, 29, ANIMATOR + ANIM_RATE)
    c.stw(0, 30, SAVED_RATE - SHOVE_EVENTS)
    c.li(0, 0)
    c.stw(0, 29, ANIMATOR + ANIM_RATE)
    c.addi(11, 11, IMPACT_PAUSE)
    c.label("schedule_recovery")
    c.stw(11, 30, RECOVERY_AGE - SHOVE_EVENTS)
    c.label("return_contact")
    c.leave(returns=False)
    c.jmp("map_contact")

    c.label("shove_recovery")
    c.addi(12, 12, IMPACT_PAUSE)
    c.cmpw(11, 12)
    c.j(NE, "recovery_event")
    c.lwz(0, 30, SAVED_RATE - SHOVE_EVENTS)
    c.cmp(0, 0)
    c.j(EQ, "recovery_event")
    c.stw(0, 29, ANIMATOR + ANIM_RATE)
    c.label("recovery_event")
    c.lwz(0, 30, ROUND_OUTCOME - SHOVE_EVENTS)
    c.cmp(0, 0x52)
    c.j(EQ, "map_contact")
    c.lwz(0, 30, RECOVERY_AGE - SHOVE_EVENTS)
    c.cmpw(11, 0)
    c.j(NE, "map_contact")
    c.li(0, 1)
    c.d(44, 0, 30, 0x7C)
    c.label("map_contact")
    c.tail(MAP_CONTACT + 4)

    # The normal done check uses the attack clip's end. Shove returns to
    # ready after its follow-through, or restarts if the round has more hits.
    hook(MAP_END, branch(MAP_END, ANIMATION_DONE, True), link=True)
    map_striker("native_end", actor=3)
    c.load_address(12, SHOVE_FRAME)
    c.lwz(11, 12, RECOVERY_AGE - SHOVE_FRAME)
    c.cmp(11, 0)
    c.j(EQ, "hold_motion")
    c.lwz(0, 12, 0)
    c.cmpw(0, 11)
    c.j(0x41800000, "hold_motion")
    c.lbz(0, 31, 0x41)
    c.e(0x7C000775)  # native uses a signed remaining-strikes byte
    c.j(LE, "motion_finished")
    c.enter()
    c.jmp("start_shove", link=True)
    c.leave(returns=False)
    c.label("hold_motion")
    c.li(3, 0)
    c.e(0x4E800020)
    c.label("motion_finished")
    c.li(3, 1)
    c.e(0x4E800020)
    c.label("native_end")
    c.tail(ANIMATION_DONE)

    # Both native melee hit renderers use positional sound. One holds the
    # actor directly, the other holds its map strike Proc and round outcome.
    hook(PLAY_POSITIONAL_SOUND, 0x9421FFF0)
    c.e(0x7D4802A6)  # mflr r10
    for return_site in (0x80097A4C, 0x80097C34):
        c.load_address(12, return_site)
        c.cmpw(10, 12)
        c.j(EQ, "ordinary_hit_sound")
    for bound, reject in ((0x80098608, 0x41800000), (0x80098924, 0x40800000)):
        c.load_address(12, bound)
        c.cmpw(10, 12, unsigned=True)
        c.j(reject, "map_audio")
    c.cmp(31, 0x50)
    c.j(EQ, "fallback_hit_sound")
    c.cmp(31, 0x51)
    c.j(NE, "map_audio")
    c.label("fallback_hit_sound")
    c.lwz(11, 29, 0x38)
    c.cmp(11, 0)
    c.j(EQ, "map_audio")
    c.lwz(11, 11, 0)
    c.cmp(11, 0)
    c.j(EQ, "map_audio")
    match_weapon(11, SNAPSHOT, "map_audio")
    c.jmp("shove_audio")
    c.label("ordinary_hit_sound")
    map_striker("map_audio")
    c.label("shove_audio")
    c.load_address(3, SHOVE_IMPACT)
    c.label("map_audio")
    c.e(preimages[PLAY_POSITIONAL_SOUND])
    c.tail(PLAY_POSITIONAL_SOUND + 4)

    assert c.pc <= SHOVE_FRAME
    data = dict.fromkeys(
        (
            *range(BASE, ATTEMPT + 4, 4),
            *range(SHOVE_FRAME, SHOVE_EVENTS, 4),
            SHOVE_EVENTS + 0x7C,
            SHOVE_EVENTS + 0x80,
        ),
        0,
    )
    eligibility, ai_check = build_eligibility(recruit_pid=recruit_pid)
    hook(AI_COUNTER_CHECK, branch(AI_COUNTER_CHECK, EQUIPPED_WEAPON, True), link=True, entry=ai_check)
    return {**data, **c.finish(), **eligibility}, hooks, preimages
