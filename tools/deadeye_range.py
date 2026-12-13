"""Read Deadeye from the bow user's current skill set on every range query."""

from laguz_strike import inventory_owner
from laguz_transform_lab import branch, rom
from mastery_balance import DEADEYE, FLAG
from patch_ppc import PPC

ENTRY, LIMIT = 0x817D6200, 0x817D6440
UNIT_MAX, RAW_MAX, HELP_RAW_MAX = 0x8001D2C4, 0x8001D32C, 0x8001D324
BOW = 3
BONUS, MAX_RANGE = 1, 3
SKILLS = 0x1BC
UNIT_SITES = {
    0x8002B334: 4,  # Range at the selected tile
    0x8002B460: 4,  # Range at the selected tile, alternate command
    0x80075390: 29,  # Player weapon selector and attack mask
    0x80081364: 30,  # Combat stats panel
    0x800A8C7C: 27,  # Movement plus attack range
    0x800A8F24: 31,  # Stationary attack range
    0x8012BC44: 27,  # Map unit display data
    0x801A7678: 31,  # Weapon distance check for attack and counterattack
}
# Attack masks keep the target as their center. Counter checks use the
# defender's battle copy and weapon slot.
AI_RANGE_OWNERS = {
    0x800F0E30: (31, 22, 0),
    0x800F2A58: (18, 19, 0),
    0x800F2DBC: (18, 19, 0),
    0x800F3120: (18, 31, 0),
    0x80108B5C: (27, 29, 0),
    0x800F456C: (29, 30, 0),
    0x800F4E2C: (28, 29, -0x284),  # 801A5D84 returned the defender's battle weapon slot.
}
HELP_SITES = {
    0x80165884: HELP_RAW_MAX,
    0x801658DC: HELP_RAW_MAX,
    0x80165908: HELP_RAW_MAX,
    0x80165F94: RAW_MAX,
    0x80166014: RAW_MAX,
}
EQ, NE, LT, GE, RET = 0x41820000, 0x40820000, 0x41800000, 0x40800000, 0x4E800020


def ai_range_owner_words():
    native, fixed = {}, {}
    for address, (wrong, owner, offset) in AI_RANGE_OWNERS.items():
        assert rom.u32(address + 4) == branch(address + 4, UNIT_MAX, True)
        for register, bias, words in ((wrong, 0, native), (owner, offset, fixed)):
            code = PPC(address, address + 4)
            if bias:
                code.addi(4, register, bias)
            else:
                code.mr(4, register)
            words.update(code.finish())
        assert rom.u32(address) == native[address]
    return fixed, native


def build():
    c = PPC(ENTRY, LIMIT)
    hooks, preimages = {}, {}

    def hook(site, expected, link=True):
        assert rom.u32(site) == expected, hex(site)
        preimages[site] = expected
        hooks[site] = branch(site, c.pc, link)

    # AI and attack target enumeration already pass the candidate weapon
    # and its unit here. Preserve the native magic-scaled staff range.
    hook(UNIT_MAX, 0x9421FFF0, False)
    c.lbz(0, 3, 0x1E)
    c.cmp(0, 255)
    c.j(NE, "unit_range")
    c.e(preimages[UNIT_MAX])
    c.tail(UNIT_MAX + 4)

    for register in dict.fromkeys(UNIT_SITES.values()):
        for site, owner in UNIT_SITES.items():
            if owner == register:
                hook(site, branch(site, RAW_MAX, True))
        c.mr(12, register)
        c.jmp("maximum")

    # Catalog and convoy Help keep their base data. Only a real live item
    # slot gives the tooltip a concrete owner. Return the base for a null item.
    for site, native in HELP_SITES.items():
        hook(site, branch(site, native, True))
    c.cmp(3, 0)
    c.e(0x4D820020)  # beqlr
    c.lbz(0, 3, 0x12)
    c.cmp(0, BOW)
    c.j(NE, "base")
    c.lwz(11, 31, 0xC8)
    inventory_owner(c, "base")
    c.mr(12, 9)
    c.jmp("maximum")

    c.label("unit_range")
    c.mr(12, 4)
    c.label("maximum")
    c.lbz(0, 3, 0x1E)
    c.cmp(0, MAX_RANGE)
    c.j(GE, "base")
    c.cmp(0, 1)
    c.j(LT, "base")
    c.lbz(0, 3, 0x12)
    c.cmp(0, BOW)
    c.j(NE, "base")
    c.cmp(12, 0)
    c.j(EQ, "base")
    c.load_address(11, FLAG)
    c.lwz(0, 11, 0)
    c.cmp(0, 1)
    c.j(NE, "base")
    # Native unit skill mask at Unit+1BC, as read by 80103538. SID 53 is
    # always defined. This is the live equipped bit, even on a battle copy.
    c.lwz(0, 12, SKILLS + 4 * (DEADEYE // 32))
    c.d(29, 0, 0, 1 << (DEADEYE % 32 - 16))  # andis.
    c.j(EQ, "base")
    c.lbz(3, 3, 0x1E)
    c.addi(3, 3, BONUS)
    c.e(RET)
    c.label("base")
    c.lbz(3, 3, 0x1E)
    c.e(RET)
    return c.finish(), hooks, preimages
