"""Per-character Strike on native attack calculation and combat copyback."""

from fe9_text import encode_chinese
import laguz_strike_label as status_label
from laguz_strike_rules import (
    BONUSES,
    GATES,
    HISTORY_WEIGHTS,
    MAGIC,
    KURTH,
    NATURAL_IDS,
    PROFILES,
    ROYAL_PROGRESS,
    SIZE,
)
from laguz_transform_lab import branch, rom
from patch_ppc import PPC

BASE, LIMIT = 0x817D9600, 0x817DA600
STATE, PENDING, PROFILE_TABLE, DEFAULTS = BASE, BASE + 0x10, BASE + 0x20, BASE + 0x50
PROGRESS_TEXT, SIGN_TEXT, NUMBER_TEXT = BASE + 0x68, BASE + 0x78, BASE + 0x7C
ENTRY = BASE + 0x80
WRITE_TAIL, READ_TAIL, PROLOGUE = BASE + 0x800, BASE + 0x880, BASE + 0xA00
NOTICE_TEXT = BASE + 0xB00
RECRUIT_PROFILE = 0x817BEF80  # In the isolated recruitment arena before its event code.
RECRUIT_RESTORE_RANK = RECRUIT_PROFILE + 0x40
RECRUIT_NATURAL = 0x817BEE00
ROYAL_RESTORE = 0x817C0B80
STATUS_DRAW, STATUS_DRAW_LIMIT = 0x817D8AF8, 0x817D8C00
ATTACK_DRAW, ATTACK_DRAW_LIMIT = 0x817DC0E4, 0x817DC1E4
HELP_MIGHT_DRAW, HELP_MIGHT_DRAW_LIMIT = 0x817DFAD0, 0x817DFC20
GREEN_BONUS = 0x817DA080
FLAG = 0x80003CF4
BATTLE, BATTLE_UNIT_SIZE = 0x8032EEFC, 0x2E0
MAP_UNIT, ITEM, HELD_ITEM, ARMY, GAME = 0x280, 0x28C, 0x284, 0x802C8364, 0x8032E788
NATIVE_MIGHT, NATIVE_USES, NATIVE_COMMIT = 0x8001CA70, 0x801A5DA0, 0x80034230
RESET_SITE, ATTEMPT_SITE, MIGHT_SITE = 0x801A3070, 0x801A4774, 0x801A6DF4
DISPLAY_SITE, STATUS_PANEL_CALLER = 0x8008191C, 0x800819B0
WEAPON_PREVIEW_CALLER = 0x8007BD38
ATTACK_DRAW_SITE, ATTACK_DRAW_END = 0x80080B28, 0x80080C88
HELP_MIGHT_DRAW_SITE = 0x80165CB4
UNIT_POOL, UNIT_STRIDE, FIRST_ITEM_SLOT = 0x802AF5E4, 0x280, 0x1CC
COMMIT_SITES = (0x801A29C4, 0x801A29D8)
RANK_REPORT_SITE, REPORT_POPUP, RANK_SOUND = 0x80025EBC, 0x801B52D4, 0x80266C74
NOTICE = PENDING + 2
TEXT_DRAW, MEMCPY, MEMSET = 0x8000F844, 0x800054F4, 0x8000540C
GREEN_TEXT_STYLE = 12  # native steady green, shared with the Boots display
EQ, NE, LT, GT, LE, GE = 0x41820000, 0x40820000, 0x41800000, 0x41810000, 0x40810000, 0x40800000
RET = 0x4E800020


def inventory_owner(c, fallback):
    """Resolve r11 (live inventory slot) into r9 (its unit)."""
    c.load_address(12, UNIT_POOL + FIRST_ITEM_SLOT)
    c.cmpw(11, 12, unsigned=True)
    c.j(LT, fallback)
    c.load_address(0, ARMY)
    c.cmpw(11, 0, unsigned=True)
    c.j(GE, fallback)
    c.sub(10, 11, 12)
    c.li(0, UNIT_STRIDE)
    c.x(459, 9, 10, 0)  # divwu r9,r10,r0
    c.x(235, 9, 9, 0)  # mullw r9,r9,r0
    c.sub(10, 10, 9)
    c.cmp(10, 8 * 8)
    c.j(GE, fallback)
    c.andi(0, 10, 7)
    c.j(NE, fallback)
    c.add(9, 12, 9)
    c.addi(9, 9, -FIRST_ITEM_SLOT)


def build(*, field_rules=False, vortex=False, recruit_pid=None, royal_entry=False, use_weapon=NATIVE_USES):
    from shared_chapter_support import MAGIC as SUPPORT_MAGIC, SIZE as SUPPORT_SIZE, STATE as SUPPORT

    import field_balance

    def view():
        if field_rules:
            c.call(field_balance.VIEW)
        else:
            c.jmp('profile', link=True)

    profiles = PROFILES if recruit_pid is None else (*PROFILES, KURTH)
    c = PPC(ENTRY, WRITE_TAIL)
    hooks, preimages = {}, {}

    def hook(site, original, name, link=True):
        assert rom.u32(site) == original, hex(site)
        hooks[site] = branch(site, c.pc, link)
        preimages[site] = original
        c.label(name)

    def flag(reg, fallback):
        c.load_address(reg, FLAG)
        c.lwz(reg, reg, 0)
        c.cmp(reg, 1)
        c.j(NE, fallback)

    def participant(fallback):
        # Resolve only the two canonical, committed BattleUnits.
        c.load_address(10, BATTLE)
        c.load_address(11, PENDING)
        c.cmpw(3, 10)
        c.j(EQ, "side")
        c.addi(10, 10, BATTLE_UNIT_SIZE)
        c.cmpw(3, 10)
        c.j(NE, fallback)
        c.addi(11, 11, 1)
        c.label("side")

    hook(RESET_SITE, 0x80FE0280, "reset_counter", False)
    c.load_address(12, PENDING)
    c.li(0, 0)
    c.stw(0, 12, 0)
    c.e(preimages[RESET_SITE])
    c.tail(RESET_SITE + 4)

    hook(ATTEMPT_SITE, branch(ATTEMPT_SITE, NATIVE_USES, True), "attempt")
    flag(12, "attempt_native")
    c.load_address(10, BATTLE)
    c.cmpw(29, 10)  # the real context, never the other forecast contexts
    c.j(NE, "attempt_native")
    participant("attempt_native")
    c.enter()
    c.stw(3, 1, 8)
    c.stw(11, 1, 12)
    c.lwz(4, 3, ITEM)
    c.jmp("is_natural", link=True)
    c.cmp(4, 0)
    c.j(EQ, "attempt_end")
    c.lwz(3, 1, 8)
    c.lwz(3, 3, MAP_UNIT)
    c.jmp("profile", link=True)
    c.cmp(3, 0)
    c.j(EQ, "attempt_end")
    c.lwz(11, 1, 12)
    c.lbz(9, 11, 0)
    c.cmp(9, GATES[-1])
    c.j(GE, "attempt_end")
    c.addi(9, 9, 1)
    c.stb(9, 11, 0)
    c.label("attempt_end")
    c.lwz(3, 1, 8)
    c.leave(returns=False)
    c.label("attempt_native")
    c.tail(use_weapon)

    for site in COMMIT_SITES:
        orig = branch(site, NATIVE_COMMIT, True)
        assert rom.u32(site) == orig
        hooks[site], preimages[site] = branch(site, c.pc, True), orig
    c.label("commit")
    # Read and consume the count before native copyback. The new level is
    # granted afterwards by the native routine, independently of Strike.
    c.load_address(10, BATTLE)
    c.load_address(11, PENDING)
    c.cmpw(3, 10)
    c.j(EQ, "commit_side")
    c.addi(10, 10, BATTLE_UNIT_SIZE)
    c.cmpw(3, 10)
    c.j(NE, "commit_native")
    c.addi(11, 11, 1)
    c.label("commit_side")
    c.lbz(9, 11, 0)
    c.li(0, 0)
    c.stb(0, 11, 0)
    c.cmp(9, 0)
    c.j(EQ, "commit_native")
    flag(12, "commit_native")
    c.enter()
    c.stw(9, 1, 12)
    c.stw(3, 1, 8)
    c.lwz(3, 3, MAP_UNIT)
    c.jmp("profile", link=True)
    c.cmp(3, 0)
    c.j(EQ, "commit_done")
    c.lwz(9, 1, 12)
    c.lbz(10, 3, 0)
    c.add(0, 10, 9)
    c.cmp(0, GATES[-1])
    c.j(LE, "award")
    c.li(0, GATES[-1])
    c.label("award")
    c.stb(0, 3, 0)
    c.cmp(10, GATES[-1])
    c.j(GE, "commit_done")
    c.cmp(0, GATES[-1])
    c.j(GE, "queue_notice")
    c.cmp(10, GATES[0])
    c.j(GE, "commit_done")
    c.cmp(0, GATES[0])
    c.j(LT, "commit_done")
    c.label("queue_notice")
    c.load_address(11, NOTICE)
    c.li(0, 1)
    c.stb(0, 11, 0)
    c.label("commit_done")
    c.lwz(3, 1, 8)
    c.leave(returns=False)
    c.label("commit_native")
    c.tail(NATIVE_COMMIT)

    # All three battle flows run this native rank report after copyback.
    # Keep the Report process, sound and wait semantics used by Beorc ranks.
    hook(RANK_REPORT_SITE, 0x9421FFF0, "rank_report", False)
    c.load_address(11, NOTICE)
    c.lbz(0, 11, 0)
    c.cmp(0, 0)
    c.j(EQ, "rank_native")
    c.li(0, 0)
    c.stb(0, 11, 0)
    c.enter()
    c.mr(5, 3)
    c.load_address(3, NOTICE_TEXT)
    c.load_address(4, RANK_SOUND)
    c.li(6, 1)
    c.call(REPORT_POPUP)
    c.li(3, 1)
    c.leave()
    c.label("rank_native")
    c.e(preimages[RANK_REPORT_SITE])
    c.tail(RANK_REPORT_SITE + 4)

    hook(MIGHT_SITE, branch(MIGHT_SITE, NATIVE_MIGHT, True), "might")
    if vortex:
        from laguz_human_counter import ITEM as HUMAN_STRIKE_ITEM

        c.load_address(12, HUMAN_STRIKE_ITEM)
        c.lwz(0, 3, 0)
        c.cmpw(0, 12)
        c.j(NE, "regular_might")
        c.li(3, 0)  # Native item Might floors ordinary weapons at one.
        c.e(RET)
        c.label("regular_might")
    c.enter()
    c.stw(3, 1, 8)
    c.call(NATIVE_MIGHT)
    c.stw(3, 1, 12)
    if vortex:
        from laguz_masteries import FLAG as MASTERY_FLAG, VORTEX_BASE_BONUS, VORTEX_ITEM

        c.load_address(12, MASTERY_FLAG)
        c.lwz(12, 12, 0)
        c.cmp(12, 1)
        c.j(NE, "natural_might")
        c.lwz(4, 1, 8)
        c.lwz(4, 4, 0)
        c.cmp(4, 0)
        c.j(EQ, "natural_might")
        c.lhz(0, 4, 14)
        c.cmp(0, VORTEX_ITEM)
        c.j(NE, "natural_might")
        c.addi(3, 3, VORTEX_BASE_BONUS)
        c.stw(3, 1, 12)
        flag(12, "might_done")
        c.lwz(3, 30, MAP_UNIT)
        view()
        c.cmp(3, 0)
        c.j(EQ, "might_done")
        c.jmp("progress", link=True)
        c.li(4, 3)
        c.x(459, 6, 6, 4)  # each natural Might tier contributes one to Vortex
        c.jmp("add_might")
        c.label("natural_might")
    flag(12, "might_done")
    c.lwz(4, 1, 8)
    c.lwz(4, 4, 0)
    c.jmp("is_natural", link=True)
    c.cmp(4, 0)
    c.j(EQ, "might_done")
    c.lwz(3, 30, MAP_UNIT)
    view()
    c.cmp(3, 0)
    c.j(EQ, "might_done")
    c.jmp("progress", link=True)
    c.label("add_might")
    c.lwz(3, 1, 12)
    c.add(3, 3, 6)
    c.stw(3, 1, 12)
    c.label('might_done')
    c.lwz(3, 1, 12)
    if field_rules:
        c.tail(field_balance.REDUCE)
    else:
        c.leave()

    # r3 -> pointer to WEXP and r4 -> read-only profile. Person identity
    # survives chapter/army transitions, whereas the native unit index shifts.
    c.label("profile")
    c.cmp(3, 0)
    c.j(EQ, "no_profile")
    c.lwz(4, 3, 0x190)
    c.cmp(4, 0)
    c.j(EQ, "no_profile")
    c.lbz(0, 4, 8)
    c.cmp(0, 0)
    c.j(EQ, "person")
    c.cmp(0, 5)
    c.j(NE, "no_profile")
    c.label("person")
    person_reg = 4 if recruit_pid is None else 6
    c.lwz(person_reg, 3, 0x188)
    c.cmp(person_reg, 0)
    c.j(EQ, "no_profile")
    c.lhz(5, person_reg, 0x18)
    c.load_address(4, PROFILE_TABLE)
    c.load_address(3, STATE + 4)
    c.li(8, len(profiles))
    c.label("next")
    c.lbz(0, 4, 0)
    c.cmpw(5, 0)
    c.j(EQ, "profile_found")
    c.addi(3, 3, 1)
    c.addi(4, 4, 4)
    c.d(13, 8, 8, -1)
    c.j(NE, "next")
    c.label("no_profile")
    c.li(3, 0)
    c.label("profile_found")
    if recruit_pid is None:
        c.e(RET)
    else:
        c.tail(RECRUIT_PROFILE)

    c.label("is_natural")
    c.cmp(4, 0)
    c.j(EQ, "not_natural")
    if vortex:
        c.load_address(0, HUMAN_STRIKE_ITEM)
        c.cmpw(4, 0)
        c.j(EQ, "not_natural")
    c.lhz(4, 4, 14)
    if recruit_pid is not None:
        c.tail(RECRUIT_NATURAL)
    else:
        for item in NATURAL_IDS:
            c.cmp(4, item)
            c.j(EQ, "natural")
    c.label("not_natural")
    c.li(4, 0)
    c.label("natural")
    c.e(RET)

    c.label("progress")  # r6 Might, r7 displayed rank, r8 progress, r9 next threshold
    c.lbz(8, 3, 0)
    c.li(6, BONUSES[0])
    c.li(7, ord("C"))
    c.li(9, GATES[0])
    c.cmp(8, GATES[0])
    c.j(LT, "rank_ready")
    c.li(6, BONUSES[1])
    c.li(7, ord("B"))
    c.li(9, GATES[1])
    c.cmp(8, GATES[1])
    c.j(LT, "rank_ready")
    c.li(6, BONUSES[2])
    c.li(7, ord("A"))
    c.label("rank_ready")
    c.e(RET)

    c.label("migrate")  # initialize only after a native load without STK1
    c.enter(27, 48)
    c.jmp("defaults", link=True)
    c.load_address(31, ARMY)
    c.li(30, 2)
    c.label("army")
    c.lwz(29, 31, 0)
    c.label("unit")
    c.cmp(29, 0)
    c.j(EQ, "next_army")
    c.mr(3, 29)
    c.jmp("profile", link=True)
    c.cmp(3, 0)
    c.j(EQ, "next_unit")
    c.lhz(5, 29, 0x228)
    c.lhz(6, 29, 0x22A)
    c.cmpw(6, 5)
    c.j(LE, "history")
    c.mr(6, 5)
    c.label("history")
    battle_weight, kill_weight, divisor = HISTORY_WEIGHTS
    assert divisor == 4
    c.d(7, 5, 5, battle_weight)
    c.d(7, 6, 6, kill_weight)
    c.add(5, 5, 6)
    c.srwi(5, 5, 2)
    c.lbz(6, 4, 1)
    c.add(5, 5, 6)
    c.cmp(5, GATES[-1])
    c.j(LE, "store")
    c.li(5, GATES[-1])
    c.label("store")
    c.stb(5, 3, 0)
    c.label("next_unit")
    c.lwz(29, 29, 0x184)
    c.jmp("unit")
    c.label("next_army")
    c.addi(31, 31, 60)  # deployed and reserve army lists
    c.d(13, 30, 30, -1)
    c.j(NE, "army")
    c.leave(27, 48)

    c.label("defaults")
    c.load_address(4, DEFAULTS)
    c.load_address(3, STATE)
    for offset in range(0, SIZE, 4):
        c.lwz(0, 4, offset)
        c.stw(0, 3, offset)
    c.li(0, 0)
    c.stw(0, 3, SIZE)
    c.e(RET)
    words = c.finish()
    labels = c.labels
    if recruit_pid is not None:
        from black_dragon_breath_item import ITEM_ID

        natural = PPC(RECRUIT_NATURAL, RECRUIT_PROFILE)
        for item in (*NATURAL_IDS, ITEM_ID):
            natural.cmp(4, item)
            natural.e(0x4D820020)  # beqlr
        natural.li(4, 0)
        natural.e(RET)
        words.update(natural.finish())

        check = PPC(RECRUIT_PROFILE, RECRUIT_RESTORE_RANK)
        check.cmp(3, 0)
        check.j(EQ, "return")
        check.cmp(5, KURTH.id)
        check.j(NE, "return")
        check.lwz(6, 6, 0)
        check.load_address(0, recruit_pid)
        check.cmpw(6, 0)
        check.j(EQ, "return")
        check.li(3, 0)
        check.label("return")
        check.e(RET)
        words.update(check.finish())
        rank = PPC(RECRUIT_RESTORE_RANK, RECRUIT_PROFILE + 0x80)
        # Existing STK1 records have zero in the final, previously unused byte.
        rank.load_address(4, STATE)
        rank.lbz(0, 4, SIZE - 1)
        rank.cmp(0, KURTH.initial)
        rank.e(0x4C800020)  # bgelr
        rank.li(0, KURTH.initial)
        rank.stb(0, 4, SIZE - 1)
        rank.e(RET)
        words.update(rank.finish())

    # Native card and memory writers provide the base/current cursor and
    # bounded extent. Preserve SUP1 and append the separately versioned STK1.
    c = PPC(WRITE_TAIL, READ_TAIL)
    c.lwz(3, 4, 4)
    c.lwz(0, 4, 0)
    c.sub(7, 3, 0)
    c.addi(7, 7, SUPPORT_SIZE)
    c.cmpw(7, 5, unsigned=True)
    c.j(GT, "write_done")
    c.enter()
    c.stw(3, 1, 8)
    c.sub(6, 5, 7)
    c.stw(6, 1, 12)
    c.load_address(4, SUPPORT)
    c.li(5, SUPPORT_SIZE)
    c.call(MEMCPY)
    c.lwz(6, 1, 12)
    c.cmp(6, SIZE)
    c.j(LT, "write_restore")
    c.lwz(3, 1, 8)
    c.addi(3, 3, SUPPORT_SIZE)
    c.load_address(4, STATE)
    c.li(5, SIZE)
    c.call(MEMCPY)
    c.label("write_restore")
    c.leave()
    c.label("write_done")
    c.e(RET)
    words.update(c.finish())

    c = PPC(READ_TAIL, PROLOGUE)
    c.enter(31)
    c.lwz(31, 4, 4)
    c.lwz(0, 4, 0)
    c.sub(7, 31, 0)
    c.addi(7, 7, SUPPORT_SIZE)
    c.cmpw(7, 5, unsigned=True)
    c.j(GT, "clear_support")
    c.sub(7, 5, 7)
    c.stw(7, 1, 8)

    def signature(register, base, expected, fallback):
        # MIND can leave the tail cursor unaligned in the memory image.
        for offset, value in enumerate(expected):
            c.lbz(register, base, offset)
            c.cmp(register, value)
            c.j(NE, fallback)

    signature(0, 31, SUPPORT_MAGIC.to_bytes(4, "big"), "clear_support")
    c.load_address(3, SUPPORT)
    c.mr(4, 31)
    c.li(5, SUPPORT_SIZE)
    c.call(MEMCPY)
    c.lwz(7, 1, 8)
    c.cmp(7, SIZE)
    c.j(LT, "legacy")
    c.addi(31, 31, SUPPORT_SIZE)
    signature(0, 31, MAGIC, "legacy")
    c.addi(4, 31, 4)
    c.li(7, len(profiles))
    c.label("verify")
    c.lbz(0, 4, 0)
    c.cmp(0, GATES[-1])
    c.j(GT, "legacy")
    c.addi(4, 4, 1)
    c.d(13, 7, 7, -1)
    c.j(NE, "verify")
    if recruit_pid is None:
        c.lbz(0, 4, 0)
        c.cmp(0, 0)
        c.j(NE, "legacy")
    c.load_address(3, STATE)
    c.mr(4, 31)
    c.li(5, SIZE)
    c.call(ROYAL_RESTORE if royal_entry else MEMCPY)
    if recruit_pid is not None:
        c.call(RECRUIT_RESTORE_RANK)
    c.load_address(3, PENDING)
    c.li(0, 0)
    c.stw(0, 3, 0)
    c.jmp("read_done")
    c.label("clear_support")
    c.load_address(3, SUPPORT + 4)
    c.li(4, 0)
    c.li(5, SUPPORT_SIZE - 4)
    c.call(MEMSET)
    c.label("legacy")
    c.call(labels["migrate"])
    c.label("read_done")
    c.leave(31)
    words.update(c.finish())
    if royal_entry:
        restore = PPC(ROYAL_RESTORE, 0x817C0C00)
        restore.enter()
        restore.call(MEMCPY)
        restore.load_address(4, STATE)
        restore.li(5, ROYAL_PROGRESS)
        for offset, profile in enumerate(PROFILES, 4):
            if profile.initial == ROYAL_PROGRESS:
                restore.lbz(0, 4, offset)
                restore.cmp(0, ROYAL_PROGRESS)
                restore.j(GE, f"keep_{offset}")
                restore.stb(5, 4, offset)
                restore.label(f"keep_{offset}")
        restore.leave()
        words.update(restore.finish())

    c = PPC(PROLOGUE, LIMIT)
    # No supported Laguz is present in the Prologue. A newly started game
    # therefore always reestablishes the same initial state before recruitment.
    c.load_address(12, GAME)
    c.lbz(0, 12, 0x10)
    c.cmp(0, 1)
    c.j(NE, "prologue_done")
    c.tail(labels["defaults"])
    c.label("prologue_done")
    c.e(RET)
    words.update(c.finish())

    assert len(PROFILES) == SIZE - 5 and rom.u32(FLAG) == 0
    state = (MAGIC + bytes(p.initial for p in profiles)).ljust(SIZE, b"\0")
    rows = b"".join(bytes((p.id, p.initial, 0, 0)) for p in profiles)
    notice = encode_chinese("天然武器威力提升") + b"\0"
    for address, data in (
        (STATE, state + bytes(4)),
        (PROFILE_TABLE, rows),
        (DEFAULTS, state),
        (PROGRESS_TEXT, b"%c  %d/%d\0"),
        (SIGN_TEXT, b"+\0"),
        (NUMBER_TEXT, b"%d\0"),
        (NOTICE_TEXT, notice),
    ):
        assert not any(address + i in words for i in range(0, len(data), 4))
        words.update(
            {
                address + offset: int.from_bytes(data[offset : offset + 4].ljust(4, b"\0"), "big")
                for offset in range(0, len(data), 4)
            }
        )

    c = PPC(STATUS_DRAW, STATUS_DRAW_LIMIT)
    hook(DISPLAY_SITE, 0xC0228908, "status")
    flag(12, "status_done")
    # Status and weapon selection share the panel and its coordinate system.
    # Keep the native row when effectiveness text is present.
    assert rom.u32(WEAPON_PREVIEW_CALLER - 4) == branch(WEAPON_PREVIEW_CALLER - 4, 0x8008093C, True)
    c.lwz(0, 1, 0xA4)
    c.li(11, 0)
    c.load_address(12, STATUS_PANEL_CALLER)
    c.cmpw(0, 12)
    c.j(EQ, "label_row")
    c.load_address(12, WEAPON_PREVIEW_CALLER)
    c.cmpw(0, 12)
    c.j(NE, "status_done")
    c.li(11, 1)
    c.label("label_row")
    c.lhz(0, 30, 0x2AE)
    c.andi(0, 0, 0x1FE)
    c.j(NE, "status_done")
    c.enter()
    c.cmp(11, 0)
    c.j(EQ, "label_owner")
    c.lwz(4, 30, ITEM)
    c.call(labels["is_natural"])
    c.cmp(4, 0)
    c.j(EQ, "status_restore")
    c.label("label_owner")
    c.lwz(3, 30, MAP_UNIT)
    c.call(field_balance.VIEW if field_rules else labels["profile"])
    c.cmp(3, 0)
    c.j(EQ, "status_restore")
    c.stw(3, 1, 8)
    c.call(status_label.DRAW)
    c.lwz(3, 1, 8)
    c.call(labels["progress"])
    c.load_address(12, status_label.RANK_X)
    c.d(48, 0, 12, 0)  # Left edge of the original two-digit value column.
    c.e(0xEC3F002A)  # fadds f1,f31,f0
    for site in (0x80081600, 0x80081610, 0x8008160C, 0x800815F8):
        c.e(rom.u32(site))
    c.load_address(6, PROGRESS_TEXT)
    c.li(3, 2)
    c.li(4, 0)
    c.li(5, 0)
    c.e(rom.u32(0x8008161C))
    c.call(TEXT_DRAW)
    c.label("status_restore")
    c.leave(returns=False)
    c.label("status_done")
    c.e(preimages[DISPLAY_SITE])
    c.e(RET)

    words.update(c.finish())

    c = PPC(ATTACK_DRAW, ATTACK_DRAW_LIMIT)

    def draw_args(style):
        c.li(3, style)
        c.li(4, 0)
        c.li(5, 0)
        c.e(rom.u32(0x8008161C))

    def owner_bonus(done):
        c.call(field_balance.VIEW if field_rules else labels["profile"])
        c.cmp(3, 0)
        c.j(EQ, done)
        c.call(labels["progress"])
        c.cmp(6, 0)
        c.j(EQ, done)

    # The status pane comes through the same routine as the battle preview.
    # The original Attack already includes Strike, so split it for display.
    hook(ATTACK_DRAW_SITE, 0x3C608026, "attack_draw", False)
    flag(12, "attack_native")
    c.lwz(0, 1, 0xA4)
    c.load_address(12, STATUS_PANEL_CALLER)
    c.cmpw(0, 12)
    c.j(NE, "attack_native")
    c.enter()
    c.lwz(4, 30, ITEM)
    c.call(labels["is_natural"])
    c.cmp(4, 0)
    c.j(EQ, "attack_restore")
    c.lwz(3, 30, MAP_UNIT)
    owner_bonus("attack_restore")
    c.lbz(0, 30, 0x296)  # native Attack doubles for this target modifier
    c.cmp(0, 0)
    c.j(EQ, "attack_base")
    c.slwi(6, 6, 1)
    c.label("attack_base")
    c.sub(7, 28, 6)
    c.cmp(7, 0)
    c.j(LT, "attack_restore")
    c.stw(6, 1, 8)
    c.d(48, 0, 2, -0x7564)  # Attack starts after the baked two-character label
    c.e(0xEC3F002A)  # fadds f1,f31,f0
    c.d(48, 0, 2, -0x7600)  # numeric x = panel origin + 55
    c.e(0xEC21002A)
    c.d(48, 0, 2, -0x7564)
    c.e(0xEC5E002A)  # fadds f2,f30,f0
    c.d(48, 3, 2, -0x76F8)
    c.d(48, 4, 2, -0x7710)
    c.load_address(6, NUMBER_TEXT)
    draw_args(2)
    c.call(TEXT_DRAW)
    c.d(48, 0, 2, -0x7568)  # green sign at panel origin + 76, before Hit at +102
    c.e(0xEC3F002A)
    c.d(48, 0, 2, -0x7564)
    c.e(0xEC21002A)
    c.e(0xEC5E002A)
    c.lwz(7, 1, 8)
    c.call(GREEN_BONUS)
    c.leave(returns=False)
    c.tail(ATTACK_DRAW_END)
    c.label("attack_restore")
    c.leave(returns=False)
    c.label("attack_native")
    c.e(preimages[ATTACK_DRAW_SITE])
    c.tail(ATTACK_DRAW_SITE + 4)

    words.update(c.finish())

    c = PPC(HELP_MIGHT_DRAW, HELP_MIGHT_DRAW_LIMIT)
    # Native item Help stores the original inventory-slot pointer. Resolve its
    # owner only when the pointer addresses a real slot in the live unit pool.
    hook(HELP_MIGHT_DRAW_SITE, branch(HELP_MIGHT_DRAW_SITE, TEXT_DRAW, True), "help_might")
    flag(12, "help_native")
    c.lwz(11, 31, 0xC8)
    inventory_owner(c, "help_native")
    c.enter()
    for reg, offset in ((3, 8), (4, 12), (5, 16), (6, 20)):
        c.stw(reg, 1, offset)
    c.stw(9, 1, 24)
    c.lwz(4, 11, 0)
    c.call(labels["is_natural"])
    c.cmp(4, 0)
    c.j(EQ, "help_restore")
    c.lwz(3, 1, 24)
    owner_bonus("help_restore")
    c.stw(6, 1, 24)
    for reg, offset in ((3, 8), (4, 12), (5, 16), (6, 20)):
        c.lwz(reg, 1, offset)
    c.d(48, 0, 2, -0x7658)  # shift the base eight pixels left within its cell
    c.e(0xEC210028)
    c.call(TEXT_DRAW)
    c.e(0xFC20D890)  # fmr f1,f27, native center of the Might cell
    c.e(0xFC40C890)  # fmr f2,f25, native baseline
    c.lwz(7, 1, 24)
    c.call(GREEN_BONUS)
    c.leave()
    c.label("help_restore")
    for reg, offset in ((3, 8), (4, 12), (5, 16), (6, 20)):
        c.lwz(reg, 1, offset)
    c.leave(returns=False)
    c.label("help_native")
    c.tail(TEXT_DRAW)
    words.update(c.finish())

    # Draw the sign and digit separately on the native line, as for Boots.
    c = PPC(GREEN_BONUS, NOTICE_TEXT)
    c.enter()
    c.stw(7, 1, 8)
    c.d(54, 1, 1, 16)
    c.d(54, 2, 1, 24)
    c.d(48, 3, 2, -0x76F8)
    c.d(48, 4, 2, -0x7710)
    c.load_address(6, SIGN_TEXT)
    draw_args(GREEN_TEXT_STYLE)
    c.call(TEXT_DRAW)
    c.d(50, 1, 1, 16)
    c.d(50, 2, 1, 24)
    c.d(48, 0, 2, -0x76E4)
    c.e(0xEC21002A)
    c.d(48, 3, 2, -0x76F8)
    c.d(48, 4, 2, -0x7710)
    c.load_address(6, NUMBER_TEXT)
    c.lwz(7, 1, 8)
    draw_args(GREEN_TEXT_STYLE)
    c.leave(returns=False)
    c.tail(TEXT_DRAW)
    words.update(c.finish())
    label_words = status_label.build()
    assert not words.keys() & label_words.keys()
    words.update(label_words)
    if field_rules:
        code, sites, native = field_balance.build(labels)
        assert not words.keys() & code.keys() and not hooks.keys() & sites.keys()
        words.update(code)
        hooks.update(sites)
        preimages.update(native)
    return words, hooks, preimages
