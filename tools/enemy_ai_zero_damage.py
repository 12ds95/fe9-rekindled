"""Prefer damaging ordinary attacks and yield a contested tile in enemy AI."""

from laguz_transform_lab import branch, rom
from patch_ppc import PPC

FLAG = 0x80003A9C
DATA, SEQUENCE_NAME = 0x817D8A00, 0x817D8AE0
GAME, WORK, CTX, BATTLE, MAP = 0x8032E788, 0x80329460, 0x802ED5C8, 0x8032EEFC, 0x802C8618
FOE, FIGHT, NATIVE_EQUIP = 0x800F8F84, 0x800F2EC0, 0x80093734
SORT, BEGIN, CELL, SCORE, WIN, EQUIP, SETTLE = (
    0x800FC5C8,
    0x800F2EF8,
    0x800F5C44,
    0x800F5CA4,
    0x800F31A0,
    0x800F3248,
    0x800F9BE8,
)
RUN_ATTACK_RETURN = 0x800F84A4
DISPATCH_ATTACK_RETURN = 0x800F317C
NO_ACTION = 0x800F9C30
MAX_LOOKAHEAD, MAX_PROBES_PER_ZERO, MAX_PROBES_PER_PHASE = 8, 2, 8
UNKNOWN, ZERO, POSITIVE = 0, 1, 2
DRY, LAST, BEST, PENDING, SLOT, OTHER_TILE, SEQUENCE, PROBES, SWAPS, TARGET, X, Y = range(0, 48, 4)
DEFERRED = 0x40  # one byte per 1-based native unit index, cleared at phase sort
EQ, NE, LE, GT, LT, GE = 0x41820000, 0x40820000, 0x40810000, 0x41810000, 0x41800000, 0x40800000


def reset_phase(c):
    c.load_address(12, FLAG)
    c.lwz(12, 12, 0)
    c.cmp(12, 1)
    c.j(NE, "native")
    c.load_address(11, DATA)
    c.li(0, 0)
    for field in (DRY, PENDING, PROBES, SWAPS, SEQUENCE):
        c.stw(0, 11, field)
    c.addi(12, 11, DEFERRED)
    c.li(11, 40)
    c.label("clear")
    c.stw(0, 12, 0)
    c.addi(12, 12, 4)
    c.addi(11, 11, -1)
    c.cmp(11, 0)
    c.j(NE, "clear")
    c.label("native")
    c.e(rom.u32(SORT))
    c.tail(SORT + 4)


def begin(c):
    c.load_address(12, DATA)
    c.li(11, UNKNOWN)
    c.stw(11, 12, BEST)
    c.e(rom.u32(BEGIN))
    c.tail(BEGIN + 4)


def ordinary_candidate(c, end):
    # Saved LR and saved parent r23 identify the normal weapon loop and target filter.
    c.lwz(11, 1, 0x34)
    c.load_address(10, DISPATCH_ATTACK_RETURN)
    c.cmpw(11, 10)
    c.j(NE, end)
    c.lwz(11, 1, 0x0C)
    c.load_address(10, FOE)
    c.cmpw(11, 10)
    c.j(NE, end)


def score(c, candidate_filter):
    c.e(rom.u32(SCORE))
    c.load_address(12, DATA)
    c.li(11, UNKNOWN)
    c.stw(11, 12, LAST)
    c.load_address(11, FLAG)
    c.lwz(11, 11, 0)
    c.cmp(11, 1)
    c.j(NE, "native")
    c.load_address(10, GAME)
    c.lbz(10, 10, 17)
    c.cmp(10, 1)
    c.j(NE, "native")
    ordinary_candidate(c, "native")
    c.load_address(10, CTX)
    c.lbz(10, 10, 8)
    c.cmp(10, 15)
    c.j(NE, "native")
    c.load_address(10, BATTLE)
    c.d(42, 11, 10, 0x298)  # attacker attack
    c.d(42, 9, 10, 0x57A)  # defender damage mitigation
    c.cmpw(11, 9)
    c.j(GT, "check_hit")
    c.li(11, ZERO)
    c.stw(11, 12, LAST)
    c.jmp("native")
    c.label("check_hit")
    c.d(42, 9, 10, 0x2A2)
    c.cmp(9, 0)
    c.j(LE, "native")
    c.li(11, POSITIVE)
    c.stw(11, 12, LAST)
    c.d(15, 11, 0, 0x10)
    c.add(0, 0, 11)  # same native order within the two damage groups
    c.label("native")
    c.tail(candidate_filter or SCORE + 4)


def win(c):
    c.load_address(12, DATA)
    c.lwz(11, 12, LAST)
    c.stw(11, 12, BEST)
    c.e(rom.u32(WIN))
    c.tail(WIN + 4)


def record_alternative(c):
    # This point has already passed native terrain, occupancy and reach checks.
    c.load_address(12, DATA)
    c.lwz(11, 12, DRY)
    c.cmp(11, 0)
    c.j(EQ, "native")
    c.lwz(11, 12, X)
    c.cmpw(11, 26)
    c.j(NE, "alternative")
    c.lwz(11, 12, Y)
    c.cmpw(11, 27)
    c.j(EQ, "native")
    c.label("alternative")
    c.li(11, 1)
    c.stw(11, 12, OTHER_TILE)
    c.label("native")
    c.e(rom.u32(CELL))
    c.tail(CELL + 4)


def equip(c):
    c.load_address(12, DATA)
    c.lwz(11, 12, DRY)
    c.cmp(11, 0)
    c.j(NE, "return")
    c.lwz(11, 12, BEST)
    c.cmp(11, ZERO)
    c.j(NE, "native")
    c.lwz(11, 1, 0x74)
    c.load_address(10, RUN_ATTACK_RETURN)
    c.cmpw(11, 10)
    c.j(NE, "native")
    c.lbz(10, 3, 0x19E)
    c.cmpw(10, 28)
    c.j(NE, "delay")
    c.lbz(10, 3, 0x19F)
    c.cmpw(10, 27)
    c.j(EQ, "native")
    c.label("delay")
    # 80093734 can reorder inventory slots. Delay it until this attack is accepted.
    c.stw(3, 12, PENDING)
    c.stw(4, 12, SLOT)
    c.label("return")
    c.e(0x4E800020)
    c.label("native")
    c.tail(NATIVE_EQUIP)


def finish_plan(c, yield_tile):
    c.load_address(12, DATA)
    c.lwz(11, 12, PENDING)
    c.cmpw(11, 30)
    c.j(NE, "native")
    c.enter()
    c.li(0, 0)
    c.stw(0, 12, PENDING)
    c.lwz(4, 12, SLOT)
    c.stw(4, 1, 8)
    c.call(yield_tile)
    c.cmp(3, 0)
    c.j(NE, "defer")
    c.mr(3, 30)
    c.lwz(4, 1, 8)
    c.call(NATIVE_EQUIP)
    c.leave(returns=False)
    c.label("native")
    c.e(rom.u32(SETTLE))
    c.tail(SETTLE + 4)
    c.label("defer")
    c.leave(returns=False)
    c.tail(NO_ACTION)


def distance_to_attack_tile(c):
    for coordinate, unit_offset, delta in ((X, 0x19E, 9), (Y, 0x19F, 10)):
        c.lwz(delta, 26, coordinate)
        c.lbz(11, 31, unit_offset)
        c.sub(delta, delta, 11)
        c.cmp(delta, 0)
        c.j(GE, f"absolute_{delta}")
        c.x(104, delta, delta, 0)
        c.label(f"absolute_{delta}")
    c.add(9, 9, 10)
    c.cmp(9, 0)
    c.j(EQ, "next")
    c.cmpw(9, 3)  # 80039688 supplies the native current movement limit
    c.j(GT, "next")


def yield_tile(c, preview):
    c.enter(22, 0x40)
    c.load_address(26, DATA)
    c.lbz(0, 28, 0x31)  # first native pass only
    c.cmp(0, 0)
    c.j(NE, "none")
    c.lbz(0, 28, 0x30)  # native recovery sequence keeps priority
    c.cmp(0, 0)
    c.j(NE, "none")
    c.lwz(0, 26, PROBES)
    c.cmp(0, MAX_PROBES_PER_PHASE)
    c.j(GE, "none")
    c.lbz(0, 30, 0x198)
    c.addi(22, 26, DEFERRED)
    c.add(22, 22, 0)
    c.lbz(0, 22, 0)
    c.cmp(0, 0)
    c.j(NE, "none")
    c.lwz(0, 26, SEQUENCE)
    c.cmp(0, 0)
    c.j(NE, "sequence")
    c.load_address(3, SEQUENCE_NAME)
    c.call(0x8000D330)
    c.cmp(3, 0)
    c.j(EQ, "none")
    c.lwz(0, 3, 20)
    c.stw(0, 26, SEQUENCE)
    c.label("sequence")
    c.lwz(11, 30, 0x238)
    c.cmpw(11, 0)
    c.j(NE, "none")
    c.lbz(0, 29, 8)
    c.cmp(0, 15)
    c.j(NE, "none")
    c.lwz(11, 29, 4)
    c.cmp(11, 0)
    c.j(EQ, "none")
    c.lwz(12, 11, 0x190)
    c.lbz(0, 12, 8)
    c.cmp(0, 0)  # blue target
    c.j(NE, "none")
    c.stw(11, 26, TARGET)
    for coordinate, context_offset in ((X, 0xD), (Y, 0xE)):
        c.lbz(0, 29, context_offset)
        c.stw(0, 26, coordinate)
    c.lwz(25, 27, 0x218)
    c.addi(24, 25, -4)
    c.lwz(0, 24, 0)
    c.cmpw(0, 30)
    c.j(NE, "none")
    c.addi(23, 25, 4 * MAX_LOOKAHEAD)
    c.li(28, MAX_PROBES_PER_ZERO)

    c.label("scan")
    c.lwz(31, 25, 0)
    c.cmp(31, 0)
    c.j(EQ, "none")
    c.lwz(11, 31, 0x190)
    c.lbz(0, 11, 8)
    c.cmp(0, 1)
    c.j(NE, "next")
    c.lwz(0, 31, 0x1A0)
    c.andi(0, 0, 0x9D)
    c.j(NE, "next")
    c.lwz(0, 31, 0x254)
    c.d(29, 0, 0, 0x0300)  # native fixed-position flags
    c.j(NE, "next")
    c.lwz(0, 31, 0x238)
    c.lwz(11, 26, SEQUENCE)
    c.cmpw(0, 11)
    c.j(NE, "next")
    c.lbz(0, 31, 0x198)
    c.addi(11, 26, DEFERRED)
    c.x(87, 0, 11, 0)  # lbzx r0,r11,r0
    c.cmp(0, 0)
    c.j(NE, "next")
    c.lwz(0, 31, 0x1C0)
    c.d(29, 0, 0, 0x1000)  # SID 60 Steal in the second skill word
    c.j(NE, "next")
    for i in range(4):
        c.lwz(11, 31, 0x1CC + 8 * i)
        c.cmp(11, 0)
        c.j(EQ, "movement")
        c.lwz(0, 11, 0x3C)
        c.andi(0, 0, 4)  # native staff flag
        c.j(NE, "next")
    c.label("movement")
    c.mr(3, 31)
    c.call(0x80039688)
    distance_to_attack_tile(c)
    c.mr(3, 31)
    c.call(preview)
    c.cmp(3, 0)
    c.j(NE, "advance")
    c.addi(28, 28, -1)
    c.cmp(28, 0)
    c.j(EQ, "none")
    c.lwz(0, 26, PROBES)
    c.cmp(0, MAX_PROBES_PER_PHASE)
    c.j(GE, "none")
    c.label("next")
    c.addi(25, 25, 4)
    c.cmpw(25, 23, unsigned=True)
    c.j(LT, "scan")

    c.label("none")
    c.li(3, 0)
    c.leave(22, 0x40)
    c.label("advance")
    # Insert the rival at the current cursor, keeping every other unit in order.
    c.lwz(0, 25, -4)
    c.stw(0, 25, 0)
    c.addi(25, 25, -4)
    c.cmpw(25, 24)
    c.j(NE, "advance")
    c.stw(31, 24, 0)
    c.stw(24, 27, 0x218)
    c.li(3, 1)
    c.stb(3, 22, 0)
    c.lwz(12, 26, SWAPS)
    c.addi(12, 12, 1)
    c.stw(12, 26, SWAPS)
    c.leave(22, 0x40)


def occupancy_address(c, output, unit):
    c.lbz(11, unit, 0x19E)
    c.lbz(12, unit, 0x19F)
    c.slwi(12, 12, 6)
    c.add(11, 11, 12)
    c.load_address(output, MAP + 0xD)
    c.add(output, output, 11)


def preview(c):
    c.enter(23, 0x70)
    c.mr(23, 3)
    c.load_address(24, DATA)
    c.load_address(25, CTX)
    c.load_address(26, WORK)
    c.load_address(27, 0x80364B50)  # forecast RNG
    for reg, off, count in ((25, 8, 6), (26, 32, 2), (27, 40, 2)):
        for i in range(count):
            c.lwz(0, reg, i * 4)
            c.stw(0, 1, off + i * 4)
    c.lbz(0, 26, 0x21C)
    c.stb(0, 1, 48)
    c.lwz(3, 25, 0)
    occupancy_address(c, 28, 3)
    c.lbz(29, 28, 0)
    c.lbz(0, 3, 0x198)
    c.stb(0, 28, 0)
    occupancy_address(c, 30, 23)
    c.lbz(31, 30, 0)
    c.mr(3, 25)
    c.mr(4, 23)
    c.call(0x80027790)  # this removes the hypothetical actor from its own square
    c.lbz(0, 26, 1)
    c.d(28, 0, 0, 0xFD)
    c.stb(0, 26, 1)
    c.li(0, 0)
    c.stb(0, 26, 0x21C)
    c.stw(0, 24, OTHER_TILE)
    c.li(0, 1)
    c.stw(0, 24, DRY)
    c.lwz(12, 24, PROBES)
    c.addi(12, 12, 1)
    c.stw(12, 24, PROBES)
    c.load_address(3, FOE)
    c.li(4, 15)
    c.call(FIGHT)
    c.cmp(3, 0)
    c.j(EQ, "invalid")
    for field, offset, word in (
        (BEST, None, False),
        (OTHER_TILE, None, False),
        (TARGET, 4, True),
        (X, 0xD, False),
        (Y, 0xE, False),
    ):
        c.lwz(11, 24, field)
        if offset is None:
            c.cmp(11, POSITIVE if field == BEST else 0)
        else:
            (c.lwz if word else c.lbz)(12, 25, offset)
            c.cmpw(11, 12)
        c.j(NE, "invalid")
    c.lbz(0, 25, 8)
    c.cmp(0, 15)
    c.j(NE, "invalid")
    c.lbz(0, 25, 0xA)
    c.cmp(0, 4)
    c.j(GE, "invalid")
    c.li(3, 1)
    c.jmp("restore")
    c.label("invalid")
    c.li(3, 0)
    c.label("restore")
    c.li(0, 0)
    c.stw(0, 24, DRY)
    for reg, off, count in ((25, 8, 6), (26, 32, 2), (27, 40, 2)):
        for i in range(count):
            c.lwz(0, 1, off + i * 4)
            c.stw(0, reg, i * 4)
    c.lbz(0, 1, 48)
    c.stb(0, 26, 0x21C)
    c.stb(29, 28, 0)
    c.stb(31, 30, 0)
    c.leave(23, 0x70)


def build(*, candidate_filter=None):
    assert rom.u32(FLAG) == 0
    originals = {
        SORT: 0x9421FFF0,
        BEGIN: 0x98940008,
        CELL: 0x7C03E000,
        SCORE: 0x80190008,
        WIN: 0x83A1001C,
        EQUIP: branch(EQUIP, NATIVE_EQUIP, True),
        SETTLE: 0x881B021C,
    }
    for site, word in originals.items():
        assert rom.u32(site) == word, hex(site)
    preview_entry, yield_entry = 0x817D8F00, 0x817D9120
    blocks = (
        (0x817D7FB0, 0x817D8020, reset_phase, SORT, ()),
        (0x817D8020, 0x817D8040, begin, BEGIN, ()),
        (0x817D8040, 0x817D8130, score, SCORE, (candidate_filter,)),
        (0x817D8130, 0x817D8150, win, WIN, ()),
        (0x817D8150, 0x817D81C0, record_alternative, CELL, ()),
        (0x817D8930, 0x817D89B0, equip, EQUIP, ()),
        (0x817D8DC0, 0x817D8F00, finish_plan, SETTLE, (yield_entry,)),
        (preview_entry, yield_entry, preview, None, ()),
        (yield_entry, 0x817D9600, yield_tile, None, (preview_entry,)),
    )
    words = {a: 0 for a in range(DATA, SEQUENCE_NAME, 4)}
    name = b"SEQ_ALLUNITATTACK100\0".ljust(24, b"\0")
    words.update(
        {SEQUENCE_NAME + i: int.from_bytes(name[i : i + 4], "big") for i in range(0, len(name), 4)}
    )
    hooks = {}
    for start, end, emit, site, args in blocks:
        code = PPC(start, end)
        emit(code, *args)
        generated = code.finish()
        assert not words.keys() & generated.keys()
        words.update(generated)
        if site is not None:
            hooks[site] = branch(site, start, site == EQUIP)
    return words, hooks, originals
