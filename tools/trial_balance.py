"""Tactical Trial Maps. Match original deployment rows, not current map positions."""
from patch_ppc import PPC, branch

ENTRY, RANK, TABLE, END = 0x817C5000, 0x817C5300, 0x817C5400, 0x817C6000
SITE, CREATE = 0x80104F5C, 0x8003DDC0
# (chapter, unmodified deployment level): (Hard, Maniac) growth levels.
# C96 keeps opening and siege levels. Only the two western wyvern
# reinforcement groups get one level on Maniac (native Dispos origin).
WYVERN_STARTS = ((20, 20), (20, 32))
LEVELS = {(91, 12): (1, 2), (91, 13): (0, 1), (91, 16): (1, 2),
          (95, 15): (0, 1)}
# chapter, minimum difficulty, person, job, start/destination, SID, source IID, new IID
# SID 49 Astra, 52 Corrosion, 48 Luna, 44 Cancel, 67 Vortex, 57 Stun,
# 70 Roar, 41 Vantage. No new drop flags or changes to the spawn script.
ROWS = (
    (91, 1, 322, 6, (3, 10, 3, 10), 0, 4, 196),
    (91, 2, 322, 6, (10, 1, 10, 1), 49, 0, 0),
    (91, 2, 322, 6, (2, 1, 2, 1), 0, 4, 196),
    (91, 1, 322, 10, (11, 2, 11, 2), 0, 23, 24),
    (91, 2, 322, 10, (13, 2, 13, 2), 0, 23, 24),
    (91, 1, 322, 13, (13, 6, 13, 6), 0, 36, 37),
    (91, 2, 322, 13, (5, 0, 5, 0), 0, 36, 37),
    (91, 2, 322, 13, (9, 3, 9, 3), 52, 0, 0),
    (91, 2, 322, 17, (3, 14, 3, 14), 48, 0, 0),
    (91, 1, 323, 17, (4, 2, 4, 2), 44, 0, 0),
    (91, 2, 322, 17, (15, 14, 15, 13), 0, 23, 24),
    (92, 1, 322, 98, (5, 1, 5, 1), 67, 0, 0),
    (92, 2, 322, 98, (23, 2, 23, 2), 67, 0, 0),
    (92, 2, 322, 41, (21, 23, 21, 23), 52, 0, 0),
    (92, 1, 322, 41, (20, 28, 20, 28), 57, 0, 0),
    (93, 1, 325, 6, (2, 2, 2, 2), 0, 5, 197),
    (93, 2, 325, 13, (7, 7, 7, 7), 52, 0, 0),
    (94, 2, 326, 90, (11, 17, 11, 17), 70, 0, 0),
    (94, 1, 326, 91, (31, 22, 31, 22), 41, 0, 0),
    (94, 1, 326, 6, (11, 30, 11, 30), 0, 5, 197),
    (94, 2, 326, 6, (25, 16, 25, 16), 0, 5, 197),
    (94, 2, 326, 6, (13, 19, 13, 19), 49, 0, 0),
    (94, 2, 326, 13, (32, 15, 32, 15), 52, 0, 0),
    (95, 1, 248, 6, (11, 2, 11, 2), 0, 5, 197),
    (95, 2, 256, 17, (7, 2, 7, 2), 48, 0, 0),
    (95, 1, 250, 10, (3, 18, 3, 18), 52, 0, 0),
    (95, 2, 248, 6, (15, 13, 15, 13), 41, 0, 0),
    (96, 1, 328, 6, (34, 29, 34, 29), 49, 0, 0),
    (96, 2, 328, 6, (28, 37, 28, 37), 0, 5, 197),
    (96, 1, 328, 6, (30, 20, 30, 20), 0, 5, 197),
    (96, 2, 328, 13, (39, 31, 39, 31), 52, 0, 0),
    (96, 2, 328, 17, (29, 24, 29, 24), 48, 0, 0),
    (96, 2, 328, 6, (35, 21, 36, 21), 0, 5, 197),
)


def build(profile):
    from field_balance import GAME, ELITES, RANKS, EQ, NE, LT, GT, RET
    from laguz_transform_lab import rom
    from ranged_swords import switch, STRIDE
    # The native caller holds the raw Dispos in r30, the unit in r31 and a
    # private decoded row in r4. Never write the source row (waves reuse it).
    assert rom.u32(SITE) == branch(SITE, CREATE, True)
    c = PPC(ENTRY, RANK)
    c.lbz(0, 4, 9)
    c.cmp(0, 1)
    c.j(NE, 'native')
    c.load_address(12, GAME)
    c.lbz(9, 12, 16)
    c.cmp(9, 91)
    c.j(LT, 'native')
    c.cmp(9, 96)
    c.j(GT, 'native')
    c.lbz(0, 12, 0x9F)
    c.andi(0, 0, 8)
    c.j(EQ, 'native')
    c.lbz(10, 12, 0xA6)
    c.cmp(10, 1)
    c.j(LT, 'native')
    c.cmp(10, 2)
    c.j(GT, 'native')
    # Change the input to native autolevel, preserving class growth, RNG
    # and the built-in difficulty bonus to unpromoted growth.
    c.lbz(8, 4, 0xA)
    for (ch, lv), (hard, maniac) in LEVELS.items():
        skip = f'next_{ch}_{lv}'
        assert maniac == hard+1 and lv+maniac <= 20
        c.cmp(9, ch)
        c.j(NE, skip)
        c.cmp(8, lv)
        c.j(NE, skip)
        c.addi(0, 10, lv+hard-1)
        c.stb(0, 4, 0xA)
        c.jmp('create')
        c.label(skip)
    for reg, value in ((9, 96), (10, 2), (8, 15)):
        c.cmp(reg, value)
        c.j(NE, 'create')
    c.lhz(6, 30, 0x5C)
    for x, y in WYVERN_STARTS:
        c.cmp(6, (x << 8) | y)
        c.j(EQ, 'wyvern')
    c.jmp('create')
    c.label('wyvern')
    c.li(0, 16)
    c.stb(0, 4, 0xA)
    c.label('create')
    c.enter(29)
    c.slwi(29, 9, 8)
    c.add(29, 29, 10)
    c.call(CREATE)
    c.srwi(9, 29, 8)
    c.andi(10, 29, 255)
    for offset, field, reg in ((0x190, 8, 0), (0x188, 0x18, 11), (0x18C, 0x38, 8)):
        c.lwz(12, 31, offset)
        c.cmp(12, 0)
        c.j(EQ, 'done')
        if reg:
            c.lhz(reg, 12, field)
        else:
            c.lbz(0, 12, field)
            c.cmp(0, 1)
            c.j(NE, 'done')
    c.lwz(7, 30, 0x5C)
    c.load_address(6, TABLE)
    c.li(5, len(ROWS))
    c.label('row')
    for offset, register in ((0, 9), (1, 10), (2, 11), (4, 7), (8, 8)):
        (c.lwz if offset == 4 else c.lhz if offset == 2 else c.lbz)(0, 6, offset)
        c.cmpw(register, 0)
        c.j(LT if offset == 1 else NE, 'next')
    c.lbz(5, 6, 9)
    c.cmp(5, 0)
    c.j(EQ, 'item')
    c.cmp(8, 90)
    c.j(LT, 'skill')
    switch(c, 'done', ELITES)
    c.label('skill')
    c.srwi(7, 5, 5)
    c.slwi(7, 7, 2)
    c.add(7, 7, 31)
    c.andi(5, 5, 31)
    c.li(8, 1)
    c.x(24, 8, 8, 5)
    c.lwz(0, 7, 0x1BC)
    c.x(444, 8, 8, 0)
    c.stw(8, 7, 0x1BC)
    c.jmp('done')
    c.label('item')
    c.lbz(5, 6, 11)
    c.cmp(5, 195)
    c.j(LT, 'ordinary')
    switch(c, 'done')
    c.label('ordinary')
    c.lbz(0, 31, 0x1D1)
    c.andi(0, 0, 0x40)
    c.j(NE, 'done')
    c.lwz(7, 31, 0x1CC)
    c.cmp(7, 0)
    c.j(EQ, 'done')
    c.lhz(8, 7, 14)
    c.lbz(0, 6, 10)
    c.cmpw(8, 0)
    c.j(NE, 'done')
    c.lbz(11, 7, 0x12)
    c.lwz(7, 13, -0x7BBC)
    c.addi(8, 5, -1)
    c.d(7, 8, 8, STRIDE)
    c.add(7, 7, 8)
    c.lhz(8, 7, 14)
    c.cmpw(8, 5)
    c.j(NE, 'done')
    # CREATE already finished native rank initialization. Upgrade only
    # the existing weapon type, never teach a new one or lower a rank.
    c.lbz(5, 7, 0x12)
    c.cmp(5, 2)
    c.j(GT, 'done')
    c.cmpw(5, 11)
    c.j(NE, 'done')
    c.add(6, 31, 5)
    c.lbz(8, 6, 0x20C)
    c.cmp(8, 0)
    c.j(EQ, 'done')
    c.lbz(5, 7, 0x16)
    c.cmpw(8, 5)
    c.j(GT, 'equip')
    c.stb(5, 6, 0x20C)
    c.label('equip')
    c.stw(7, 31, 0x1CC)
    c.lbz(0, 7, 0x18)
    c.stb(0, 31, 0x1D0)
    c.jmp('done')
    c.label('next')
    c.addi(6, 6, 12)
    c.d(13, 5, 5, -1)
    c.j(NE, 'row')
    c.label('done')
    c.leave(29)
    c.label('native')
    c.tail(CREATE)
    words = c.finish()

    # Enter from the read-only enemy Strike projection after army and
    # feature checks. No personal proficiency, kill history or save writes.
    c = PPC(RANK, TABLE)
    c.load_address(12, GAME)
    c.lbz(9, 12, 16)
    c.lbz(10, 12, 0xA6)
    c.cmp(10, 1)
    c.j(LT, 'original')
    c.cmp(10, 2)
    c.j(GT, 'original')
    c.lbz(0, 12, 0x9F)
    c.andi(0, 0, 8)
    c.j(EQ, 'original')
    c.lwz(7, 3, 0x18C)
    c.cmp(7, 0)
    c.j(EQ, 'original')
    c.lhz(7, 7, 0x38)
    for ch, pid, jobs in ((92, 322, (98,)), (94, 326, (90, 91))):
        c.cmp(9, ch)
        c.j(NE, str(ch))
        c.cmp(8, pid)
        c.j(NE, 'original')
        if ch == 92:
            # Keep the fourteen lv15 crows arriving together on turn 8 at C.
            c.cmp(10, 2)
            c.j(NE, 'original')
            c.lbz(0, 3, 0x19A)
            c.cmp(0, 16)
            c.j(LT, 'original')
        for job in jobs:
            c.cmp(7, job)
            c.j(EQ, 'boost')
        c.label(str(ch))
    c.label('original')
    c.tail(profile)
    c.label('boost')
    c.load_address(3, RANKS+1)
    c.e(RET)
    words.update(c.finish())
    assert len({(ch, pid, job, coords) for ch, _, pid, job, coords, *_ in ROWS}) == len(ROWS)
    for i, (ch, diff, pid, job, coords, sid, old, new) in enumerate(ROWS):
        assert bool(sid) != bool(new) and bool(old) == bool(new)
        row = bytes((ch, diff, pid >> 8, pid & 255, *coords, job, sid, old, new))
        for k in range(0, 12, 4):
            words[TABLE+i*12+k] = int.from_bytes(row[k:k+4], 'big')
    assert max(words) < END
    return words, {SITE: branch(SITE, ENTRY, True)}, {SITE: rom.u32(SITE)}
