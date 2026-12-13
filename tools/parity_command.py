"""Use native FE9 Parity effects as a selectable attack for the player."""

from laguz_transform_lab import branch, rom
from patch_ppc import PPC

FLAG = 0x80003CF0
BASE = 0x817D9B68
OBJECT, VTABLE, SELECTED = BASE, BASE + 4, BASE + 0x58
NAME, HELP_KEY = BASE + 0x5C, BASE + 0x68
CONTEXT = 0x802ED5C8
ATTACK_ENTRY = 0x80364DAC
ATTACK_ACTION = 15
ATTACK_SELECT = 0x80077560
FORECAST = 0x801A4CC4
EXECUTE = 0x801A301C
FAIRNESS_WORD = 0x1C4
SKILL_ID = 65
FAIRNESS_BIT = 1 << (SKILL_ID % 32)
DISARM_WORD = 0x1C8
DISARM_BIT = 2  # SID 97

BEQ, BNE = 0x41820000, 0x40820000
BLR, BCTR = 0x4E800020, 0x4E800420


def build(*, ire=False):
    c = PPC(BASE + 0x84, 0x817D9E00)
    c.label("name")
    c.load_address(3, NAME)
    c.e(BLR)
    c.label("help")
    c.load_address(3, HELP_KEY)
    c.tail(0x8000D8EC)

    c.label("available")
    c.load_address(12, FLAG)
    c.lwz(0, 12, 0)
    c.cmp(0, 1)
    c.j(BNE, "hidden")
    c.load_address(11, CONTEXT)
    c.lwz(11, 11, 0)
    c.cmp(11, 0)
    c.j(BEQ, "hidden")
    c.lwz(0, 11, FAIRNESS_WORD)
    c.andi(0, 0, FAIRNESS_BIT)
    c.j(BEQ, "hidden")
    # Use the current Attack availability callback, including the
    # existing exhaustion and pursuit restrictions.
    c.load_address(12, ATTACK_ENTRY)
    c.lwz(12, 12, 0)
    c.lwz(12, 12, 0x20)
    c.load_address(3, ATTACK_ENTRY)
    c.e(0x7D8903A6)  # mtctr r12
    c.e(BCTR)
    c.label("hidden")
    c.li(3, 3)
    c.e(BLR)

    c.label("choose")
    c.enter()
    c.call(c.labels["available"])
    c.cmp(3, 0)
    c.j(BNE, "reject")
    c.load_address(4, CONTEXT)
    c.lwz(0, 4, 0)
    c.load_address(12, SELECTED)
    c.stw(0, 12, 0)
    c.li(0, ATTACK_ACTION)
    c.stb(0, 4, 8)
    c.li(3, 5)
    c.leave()
    c.label("reject")
    c.li(3, 0)
    c.leave()

    c.label("ordinary_attack")
    c.load_address(12, SELECTED)
    c.li(0, 0)
    c.stw(0, 12, 0)
    c.e(0x3C60802F)  # native Attack callback's displaced first instruction
    c.tail(ATTACK_SELECT + 4)

    c.label("battle_copy")
    c.stw(31, 30, 0x280)  # native BattleUnit back-pointer
    c.load_address(12, FLAG)
    c.lwz(0, 12, 0)
    c.cmp(0, 1)
    c.j(BNE, "copy_done")
    c.lwz(0, 30, FAIRNESS_WORD)
    c.li(11, FAIRNESS_BIT)
    c.x(60, 0, 0, 11)  # andc r0,r0,r11
    c.stw(0, 30, FAIRNESS_WORD)
    c.label("copy_done")
    c.tail(0x801A7A44)

    # Only the native player weapon forecast and committed Attack carry
    # the selection. Neither the map Unit nor the defending copy is armed.
    for label, target, consume in (
        ("forecast", FORECAST, False),
        ("execute", EXECUTE, True),
    ):
        c.label(label)
        c.load_address(12, SELECTED)
        c.lwz(10, 12, 0)
        if consume:
            c.li(0, 0)
            c.stw(0, 12, 0)
        c.cmp(10, 0)
        c.j(BEQ, label + "_native")
        c.cmp(4, ATTACK_ACTION)
        c.j(BNE, label + "_native")
        c.lwz(0, 3, 0x280)
        c.cmpw(10, 0)
        c.j(BNE, label + "_native")
        c.load_address(12, FLAG)
        c.lwz(0, 12, 0)
        c.cmp(0, 1)
        c.j(BNE, label + "_native")
        c.lwz(0, 3, FAIRNESS_WORD)
        c.d(24, 0, 0, FAIRNESS_BIT)  # ori
        c.stw(0, 3, FAIRNESS_WORD)
        c.label(label + "_native")
        c.tail(target)

    c.label("suppress_disarm")
    c.load_address(12, FLAG)
    c.lwz(0, 12, 0)
    c.cmp(0, 1)
    c.j(BNE, "report")
    if ire:
        from dragon_mastery import BIT as IRE_BIT
    c.li(11, DISARM_BIT | IRE_BIT if ire else DISARM_BIT)
    for offset in (DISARM_WORD, 0x2E0 + DISARM_WORD):
        c.lwz(0, 30, offset)
        c.x(60, 0, 0, 11)
        c.stw(0, 30, offset)
    c.label("report")
    c.tail(0x80033358)

    words = c.finish()
    words.update({OBJECT: VTABLE, SELECTED: 0})
    for i in range(21):
        overrides = {3: "name", 4: "help", 8: "available", 11: "choose"}
        words[VTABLE + i * 4] = c.labels[overrides[i]] if i in overrides else rom.u32(0x80283394 + i * 4)
    # Native GFEJ01 name glyphs and the original effect description.
    for address, raw in (
        (NAME, bytes.fromhex("945c97cd8f9f958900")),
        (HELP_KEY, b"Mess_Help_skill_Fairness\0"),
    ):
        raw += bytes(-len(raw) % 4)
        words.update({address + i: int.from_bytes(raw[i : i + 4], "big") for i in range(0, len(raw), 4)})
    pre = {
        ATTACK_SELECT: 0x3C60802F,
        0x801A7A40: 0x93FE0280,
        0x80032220: branch(0x80032220, FORECAST, True),
        0x800269FC: branch(0x800269FC, EXECUTE, True),
        0x801A4BC0: branch(0x801A4BC0, 0x80033358, True),
    }
    for site, expected in pre.items():
        assert rom.u32(site) == expected, hex(site)
    hooks = {
        site: branch(site, c.labels[label], link)
        for site, label, link in (
            (ATTACK_SELECT, "ordinary_attack", False),
            (0x801A7A40, "battle_copy", False),
            (0x80032220, "forecast", True),
            (0x800269FC, "execute", True),
            (0x801A4BC0, "suppress_disarm", True),
        )
    }
    return words, hooks, pre
