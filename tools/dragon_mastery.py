"""Dragon-only Ire and the fixed Earth Blessing in GFEJ01."""

import struct

from fe9_text import encode_chinese, encode_map_help
from laguz_transform_lab import branch, rom
from patch_ppc import PPC

FLAG = 0x80004FDC
BASE, END = 0x817CF800, 0x817CFC00
RECORD, DATA, RECORD_END = END, END + 40, 0x817CFD40
SKILL_INIT, INIT_END = RECORD_END, 0x817CFE00
REFUND_GUARD, REFUND_END = 0x80004EB8, 0x80004ED8
BOON, IRE, IRE_NOTICE = 73, 100, 0x30
RENEWAL, RENEWAL_CP = 12, 10
BOON_CP, IRE_CP, MIN_RATE = 15, 20, 8
IRE_ICON, IRE_SCROLL = 95, 156  # IID_ESOTERIC
IRE_HELP = f"化身龙息命中后判定\n发动率为技巧/2+节律，最低{MIN_RATE}%\n追加一次普通伤害"
ENA, NASIR = 49, 58
OWNED_GRANT, OWNED_GRANT_END = 0x817C0A80, 0x817C0C00
CONVOY, CONVOY_CAPACITY = 0x8032E16C, 200
DRAGON_JOBS = (
    "JID_BLACKDRAGON",
    "JID_WHITEDRAGON",
    "JID_REDDRAGON",
    "JID_REDDRAGON/F",
    "JID_DRAGON_W",
    "JID_DRAGON_R",
    "JID_DRAGON_R/F",
    "JID_DRAGON_B",
)
BREATHS = (69, 70)
BIT, GRANTED = 1 << (IRE % 32), 0x80000000
ROSTER_SITE, NATIVE_ASSIGN = 0x80014F00, 0x8003A9B4
LOAD_SITE, NATIVE_LOAD_END = 0x8003BD60, 0x8003A98C
DEPLOY_SITE, NATIVE_REFRESH_MODEL = 0x80104F64, 0x8004FF4C
FIXED_ROW_CP_LOADS = {
    0x801782DC: 26,  # cursor movement
    0x8017847C: 28,  # help highlight offset
    0x80178578: 28,  # help highlight count
    0x801788C4: 26,  # fixed personal rows
    0x80178A00: 24,  # removable personal rows
    0x80179138: 30,  # selected-record count
    0x801791EC: 30,  # selected record
    0x801792D0: 29,  # position used by the help window
    0x801793C4: 30,  # initial cursor bounds
    0x801794C4: 31,  # removal panel availability
    0x8007CB90: 30,  # fixed personal entries in status
    0x8007CC44: 30,  # remaining personal entries in status
}
FIXED_ROW_ICON = 0x80178F68
SKILL_WORD = 0x1C8
EQ, NE, LT, GE, LE = 0x41820000, 0x40820000, 0x41800000, 0x40800000, 0x40810000
BLR = 0x4E800020


def enabled(c, fallback):
    c.load_address(12, FLAG)
    c.lwz(12, 12, 0)
    c.cmp(12, 1)
    c.j(NE, fallback)


def resources():
    data = bytearray()

    def store(raw):
        address = DATA + len(data)
        data.extend(raw + b"\0")
        return address

    key = store(b"SID_FE9P_IRE")
    name = store(encode_chinese("逆鳞"))
    help_ = store(encode_map_help(IRE_HELP))
    scroll = store(b"IID_ESOTERIC")
    jobs = [store(job.encode("ascii")) for job in DRAGON_JOBS]
    data.extend(bytes(-len(data) % 4))
    prerequisites = DATA + len(data)
    data.extend(struct.pack(">I", scroll))
    restrictions = DATA + len(data)
    data.extend(struct.pack(f">{len(jobs)}I", *jobs))
    record = bytearray(40)
    struct.pack_into(">5I", record, 0, key, name, 0, help_, help_)
    record[0x18:0x1E] = bytes((IRE, IRE_ICON, IRE_CP, 1, len(jobs), 0))
    struct.pack_into(">2I", record, 0x20, prerequisites, restrictions)
    assert DATA + len(data) <= RECORD_END
    return {RECORD + i * 4: v for i, (v,) in enumerate(struct.iter_unpack(">I", record + data))}


def owned_grant(dispatch):
    c = PPC(OWNED_GRANT, OWNED_GRANT_END)
    c.lwz(0, 3, 0x1C4)
    c.d(24, 0, 0, 1 << (BOON % 32))
    c.stw(0, 3, 0x1C4)
    c.lwz(0, 3, SKILL_WORD)
    c.cmp(0, 0)
    c.j(LT, "assign")  # bit 31 marks the prior grant
    c.cmp(11, ENA)
    c.j(EQ, "ena_book")
    c.d(25, 0, 0, GRANTED >> 16)
    c.d(24, 0, 0, BIT)
    c.stw(0, 3, SKILL_WORD)
    c.jmp("assign")

    c.label("ena_book")
    c.andi(0, 0, BIT)
    c.j(NE, "mark_book")  # A previously learned mastery is already a settled grant.
    c.lwz(8, 13, -0x7BC0)  # Native ItemData count and table.
    c.cmp(8, IRE_SCROLL)
    c.j(LT, "assign")
    c.lwz(8, 13, -0x7BBC)
    c.cmp(8, 0)
    c.j(EQ, "assign")
    c.addi(8, 8, (IRE_SCROLL - 1) * 72)
    c.lhz(11, 8, 0x0E)
    c.cmp(11, IRE_SCROLL)
    c.j(NE, "assign")
    c.addi(12, 3, 0x1EC)  # Ordinary carried items, after the four weapon slots.
    c.li(9, 4)
    c.li(10, 0)
    c.label("scan_items")
    c.lwz(11, 12, 0)
    c.cmpw(11, 8)
    c.j(EQ, "mark_book")
    c.cmp(11, 0)
    c.j(NE, "next_item")
    c.cmp(10, 0)
    c.j(NE, "next_item")
    c.mr(10, 12)
    c.label("next_item")
    c.addi(12, 12, 8)
    c.d(13, 9, 9, -1)
    c.j(NE, "scan_items")
    c.cmp(10, 0)
    c.j(NE, "write_book")
    c.load_address(10, CONVOY)
    c.li(9, CONVOY_CAPACITY)
    c.label("scan_convoy")
    c.lwz(11, 10, 0)
    c.cmp(11, 0)
    c.j(EQ, "write_book")
    c.addi(10, 10, 8)
    c.d(13, 9, 9, -1)
    c.j(NE, "scan_convoy")
    c.jmp("assign")  # Retry on the next roster/load hook if both are full.
    c.label("write_book")
    c.d(15, 0, 0, 0x0100)  # One use, with ordinary item flags.
    c.stw(0, 10, 4)
    c.stw(8, 10, 0)
    c.label("mark_book")
    c.lwz(0, 3, SKILL_WORD)
    c.d(25, 0, 0, GRANTED >> 16)
    c.stw(0, 3, SKILL_WORD)
    c.label("assign")
    c.tail(dispatch)
    return c.finish()


def build(*, next_init, black_dragon=False):
    import radiant_masteries as native
    from mastery_balance import ADD_DAMAGE_BONUS
    from roar_presentation import MARK_ROAR

    c = PPC(BASE, END)
    c.label("hit")
    # This runs after the native miss gate and before Miracle. Breath item
    # identity excludes both the human claw surrogate and ordinary weapons.
    enabled(c, "hit_done")
    c.lwz(0, 31, 0x1BC)
    c.andi(0, 0, 0x200)
    c.j(EQ, "hit_done")
    c.lwz(0, 31, SKILL_WORD)
    c.andi(0, 0, BIT)
    c.j(EQ, "hit_done")
    c.lwz(12, 31, 0x28C)
    c.cmp(12, 0)
    c.j(EQ, "hit_done")
    c.lhz(0, 12, 0x0E)
    breaths = BREATHS
    if black_dragon:
        from black_dragon_breath_item import ITEM_ID

        breaths += (ITEM_ID,)
    for item in breaths[:-1]:
        c.cmp(0, item)
        c.j(EQ, "check_class")
    c.cmp(0, breaths[-1])
    c.j(NE, "hit_done")
    c.label("check_class")
    c.lwz(12, 31, 0x18C)
    c.cmp(12, 0)
    c.j(EQ, "hit_done")
    c.lhz(0, 12, 0x38)
    c.cmp(0, 93)
    c.j(LT, "hit_done")
    c.cmp(0, 96)
    c.j(0x41810000, "hit_done")
    c.lwz(0, 29, 0xCAC)
    c.andi(0, 0, 0x4000)
    c.j(NE, "hit_done")
    c.lwz(0, 30, 0x1BC)
    c.d(29, 0, 0, 1 << (23 - 16))  # Handi
    c.j(NE, "hit_done")
    c.lwz(0, 30, 0x1C4)
    c.d(29, 0, 0, 0x8000)  # Nihil
    c.j(NE, "hit_done")
    c.enter()
    c.mr(3, 31)
    c.call(0x8003A218)
    c.e(0x7C630774)  # extsb r3,r3
    c.srwi(3, 3, 1)
    c.stw(3, 1, 8)
    c.mr(3, 31)
    c.call(native.BIORHYTHM)
    c.lwz(4, 1, 8)
    c.add(3, 3, 4)
    c.cmp(3, MIN_RATE)
    c.j(GE, "roll")
    c.li(3, MIN_RATE)
    c.label("roll")
    c.call(native.RAND_CHANCE)
    c.andi(0, 3, 255)
    c.j(EQ, "restore")
    c.li(3, 0)
    c.li(4, 0x7FFF)
    c.li(7, 0)
    c.call(ADD_DAMAGE_BONUS)
    c.addi(3, 29, 0x8A0)
    c.li(4, IRE_NOTICE)
    c.call(MARK_ROAR)
    c.label("restore")
    c.leave(returns=False)
    c.label("hit_done")
    c.e(0x881C0060)  # displaced native lbz at the Miracle gate
    c.tail(0x801A3A58)

    c.label("roster")
    c.li(5, 0)
    c.jmp("eligible_roster")
    c.label("load")
    c.lwz(4, 3, 0x190)  # saved army already decoded by the native reader
    c.li(5, 1)
    c.jmp("eligible_roster")
    c.label("deploy")
    # Fresh map deployment assigns the army before rebuilding the skill bitmap.
    c.lwz(4, 3, 0x190)
    c.li(5, 2)
    c.label("eligible_roster")
    # Only the owned army and base lists receive the one-time grant. Ena
    # receives a book. Nasir learns Ire directly. The marker survives loading.
    enabled(c, "assign")
    c.load_address(12, 0x802C8364)
    c.cmpw(4, 12)
    c.j(EQ, "owner")
    c.addi(12, 12, 60)
    c.cmpw(4, 12)
    c.j(NE, "assign")
    c.label("owner")
    c.lwz(12, 3, 0x188)
    c.cmp(12, 0)
    c.j(EQ, "assign")
    c.lhz(11, 12, 0x18)
    c.cmp(11, ENA)
    c.j(EQ, "grant")
    c.cmp(11, NASIR)
    c.j(NE, "assign")
    c.label("grant")
    c.tail(OWNED_GRANT)
    c.label("assign")
    c.cmp(5, 0)
    c.j(NE, "initialized")
    c.tail(NATIVE_ASSIGN)
    c.label("initialized")
    c.cmp(5, 1)
    c.j(NE, "refresh_model")
    c.tail(NATIVE_LOAD_END)
    c.label("refresh_model")
    c.tail(NATIVE_REFRESH_MODEL)

    # The native menu identifies fixed personal skills by their zero CP cost.
    # Use that classification in every list and cursor calculation, while
    # keeping the actual SkillData cost for capacity and the numeric display.
    for register in sorted(set(FIXED_ROW_CP_LOADS.values())):
        c.label(f"fixed_row_{register}")
        c.mr(12, register)
        c.jmp("fixed_row_cp")
    c.label("fixed_row_cp")
    c.lbz(0, 12, 0x1A)
    c.lbz(11, 12, 0x18)
    c.cmp(11, BOON)
    c.e(0x4C820020)  # bnelr
    c.load_address(11, FLAG)
    c.lwz(11, 11, 0)
    c.cmp(11, 1)
    c.e(0x4C820020)
    c.li(0, 0)
    c.e(BLR)

    c.label("fixed_row_cost")
    c.lbz(0, 28, 0x18)  # SkillData passed to the native yellow-row renderer
    c.cmp(0, BOON)
    c.j(NE, "fixed_row_icon")
    enabled(c, "fixed_row_icon")
    # Reuse the removable row's number printer, alignment, and font scale.
    c.li(3, 6)
    c.call(0x80007898)
    c.mr(3, 31)  # The same text color index already used for this row.
    c.call(0x8018B218)
    c.lwz(0, 3, 0)
    c.stw(0, 1, 8)
    c.addi(3, 1, 8)
    c.call(0x80007668)
    c.d(48, 1, 2, -0x5EA0)
    c.li(3, 1)
    c.call(0x80007220)
    c.lbz(7, 28, 0x1A)
    c.mr(4, 30)
    c.addi(3, 29, 0x8C)
    c.li(5, 0)
    c.li(6, 0)
    c.call(0x80006B18)
    c.call(0x80007884)
    c.label("fixed_row_icon")
    c.e(0x3C60802F)  # displaced lis r3,0x802f
    c.tail(FIXED_ROW_ICON + 4)
    words = c.finish()
    words.update(owned_grant(c.labels["assign"]))

    init = PPC(SKILL_INIT, INIT_END)
    init.cmp(3, 1)  # item extension succeeded and native SkillData is ready
    init.j(NE, "next")
    enabled(init, "next")
    init.lwz(12, 13, -0x7BB8)
    init.cmp(12, 0)
    init.j(EQ, "next")
    init.addi(12, 12, BOON * 40)
    init.lbz(0, 12, 0x18)
    init.cmp(0, BOON)
    init.j(NE, "next")
    init.li(0, BOON_CP)
    init.stb(0, 12, 0x1A)
    init.li(0, 0)
    init.stb(0, 12, 0x1B)
    init.stb(0, 12, 0x1C)
    init.stw(0, 12, 0x20)
    init.stw(0, 12, 0x24)
    init.addi(12, 12, (RENEWAL - BOON) * 40)
    init.lbz(0, 12, 0x18)
    init.cmp(0, RENEWAL)
    init.j(NE, "next")
    init.li(0, RENEWAL_CP)
    init.stb(0, 12, 0x1A)
    init.label("next")
    init.tail(next_init)
    words.update(init.finish())
    words.update(resources())
    rewrites = {
        ROSTER_SITE: (NATIVE_ASSIGN, "roster"),
        LOAD_SITE: (NATIVE_LOAD_END, "load"),
        DEPLOY_SITE: (NATIVE_REFRESH_MODEL, "deploy"),
    }
    pre = {site: branch(site, old, True) for site, (old, _) in rewrites.items()}
    hooks = {site: branch(site, c.labels[label], True) for site, (_, label) in rewrites.items()}
    for site, register in FIXED_ROW_CP_LOADS.items():
        pre[site] = 0x8800001A | (register << 16)
        hooks[site] = branch(site, c.labels[f"fixed_row_{register}"], True)
    pre[FIXED_ROW_ICON] = 0x3C60802F
    hooks[FIXED_ROW_ICON] = branch(FIXED_ROW_ICON, c.labels["fixed_row_cost"])
    assert all(rom.u32(site) == old for site, old in pre.items())
    assert c.labels["hit"] == BASE
    return words, hooks, pre


def protect_refund(words):
    from skills import ENTRY as REFUND

    c = PPC(REFUND_GUARD, REFUND_END)
    original = 0x3D808000  # lis r12,0x8000 in the native-menu refund adapter
    assert words[REFUND] == original
    c.e(original)
    c.cmp(4, BOON)
    c.j(NE, "native")
    c.lwz(0, 12, FLAG & 0xFFFF)
    c.cmp(0, 1)
    c.e(0x4D820020)  # beqlr
    c.label("native")
    c.tail(REFUND + 4)
    guard = c.finish()
    assert not words.keys() & guard.keys()
    assert all(rom.u32(address) == 0 for address in guard)
    return {**words, **guard, REFUND: branch(REFUND, REFUND_GUARD)}
