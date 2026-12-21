"""Tactical enemy Strike tiers, opening skills and weapon-specific Shatter."""
from fe9_text import encode_map_help
from laguz_strike_rules import GATES, NATURAL_IDS
from patch_ppc import PPC, branch

SHATTER, STRIKE, ELITES = 0x80261B58, 0x80261B5C, 0x80261B9C
GROUPS = {'Weapon destruction': SHATTER, 'Enemy Strike': STRIKE, 'Laguz elites': ELITES}
VIEW, REDUCE, TABLE, RANKS, HELP, END = (
    0x816E0000, 0x816E0180, 0x816E0E00, 0x816E0F00, 0x816E0F10, 0x816E1000)
DESCRIPTION = '命中后技巧%发动\n敌武器威力减半，最多减6\n敌下次行动后解除'
GAME = 0x8032E788
PLAYER_SETTLE = VIEW + 0xD00
EQ, NE, LT, GE, GT, RET = 0x41820000, 0x40820000, 0x41800000, 0x40800000, 0x41810000, 0x4E800020
# Fourth status byte. Bit 0 belongs to Vortex. Bits 1..4 encode affected
# weapon slots on suspend. During play each item carries its own owner tag.
STATUS, SLOTS, NATURAL, DELAY, HIGH = 0x1A7, 0x1E, 0x20, 0x40, 0x80
TAG = 0xB300
IMMUNE = (18, 19, 20)
TIGER, CAT, RED, HAWK, CROW = 90, 91, 95, 97, 98
VANTAGE, ROAR, GUARD, VORTEX, IRE, A_RANK = 41, 70, 45, 67, 100, 0
# Internal chapter, difficulty, class, effect, both original coordinate
# pairs from bmapNN_first. Never match on the unit's current position.
OPENING = (
    (30, 2, HAWK, GUARD, (9, 10, 11, 9)),
    (30, 2, CROW, VORTEX, (6, 11, 6, 20)),
    (30, 2, CAT, VANTAGE, (11, 11, 14, 16)),
    (30, 2, TIGER, ROAR, (12, 11, 17, 14)),
    (30, 2, RED, A_RANK, (8, 7, 8, 9)),
    (30, 2, CROW, VORTEX, (12, 18, 23, 18)),
    (30, 2, CAT, VANTAGE, (24, 12, 27, 7)),
    (30, 2, TIGER, ROAR, (25, 9, 28, 5)),
    (30, 2, HAWK, GUARD, (13, 4, 22, 4)),
    (30, 1, HAWK, GUARD, (10, 11, 15, 12)),
    (30, 1, CAT, VANTAGE, (14, 15, 15, 19)),
    (30, 1, TIGER, ROAR, (23, 12, 22, 7)),
    (30, 1, CROW, VORTEX, (11, 10, 17, 9)),
    (31, 2, RED, A_RANK, (36, 23, 36, 23)),
    (31, 2, RED, IRE, (31, 28, 31, 28)),
    (31, 2, RED, A_RANK, (26, 23, 26, 23)),
    (31, 2, CAT, VANTAGE, (23, 29, 23, 29)),
    (31, 2, CAT, VANTAGE, (38, 29, 38, 29)),
    (31, 2, TIGER, ROAR, (29, 35, 29, 35)),
    (31, 2, TIGER, ROAR, (33, 35, 33, 35)),
    (31, 1, TIGER, ROAR, (37, 41, 37, 41)),
    (31, 1, CAT, VANTAGE, (23, 29, 23, 29)),
)


def add(definitions, enabled):
    for group, flag in GROUPS.items():
        for state, value in (('ON', 1), ('OFF', 0)):
            name = f'$FE09 - {group} {state}'
            definitions[name] = [f'0x{flag:08X}:dword:0x{value:08X}:0x{1-value:08X}']
            if value:
                enabled.append(name)


def build(labels):
    import trial_balance
    from laguz_transform_lab import rom
    from laguz_human_counter import ITEM as HUMAN
    from black_dragon_breath_item import ITEM_ID
    hooks, pre = {}, {}
    assert all(rom.u32(a) == 0 for a in GROUPS.values())

    def hook(site, word, link=False):
        assert rom.u32(site) == word, hex(site)
        hooks[site] = branch(site, c.pc, link)
        pre[site] = word

    def enabled(flag, skip):
        c.load_address(12, flag)
        c.lwz(12, 12, 0)
        c.cmp(12, 1)
        c.j(NE, skip)

    def generic(unit, skip):
        c.cmp(unit, 0)
        c.j(EQ, skip)
        for offset, pos, value, half in ((0x190, 8, 1, False), (0x188, 0x18, 337, True)):
            c.lwz(8, unit, offset)
            c.cmp(8, 0)
            c.j(EQ, skip)
            (c.lhz if half else c.lbz)(8, 8, pos)
            c.cmp(8, value)
            c.j(NE, 'trial' if unit == 3 and half else skip)
        c.lwz(8, unit, 0x1BC)
        c.andi(8, 8, 64)
        c.j(NE, skip)
        c.lwz(8, unit, 0x18C)
        c.cmp(8, 0)
        c.j(EQ, skip)
        c.lhz(8, 8, 0x38)
        c.load_address(12, GAME)
        c.lbz(9, 12, 0x10)
        c.lbz(10, 12, 0xA6)

    # A read-only projection. Attempt accounting and save migration always
    # use the original profile function, never a pointer into RANKS.
    c = PPC(VIEW, REDUCE)
    enabled(STRIKE, 'original')
    generic(3, 'original')
    for job in (CAT, TIGER, HAWK, CROW, RED):
        c.cmp(8, job)
        c.j(EQ, 'laguz')
    c.label('original')
    c.tail(labels['profile'])
    c.label('trial')
    c.tail(trial_balance.RANK)
    c.label('laguz')
    c.lbz(7, 3, 0x19A)
    c.lbz(6, 3, STATUS)
    c.load_address(3, RANKS)
    c.cmp(10, 1)
    c.j(LT, 'rank')
    c.cmp(9, 24)
    c.j(LT, 'rank')
    c.cmp(9, 31)
    c.j(GT, 'rank')
    c.cmp(8, RED)
    c.j(NE, 'other')
    c.cmp(9, 30)
    c.j(LT, 'rank')
    c.andi(6, 6, HIGH)
    c.j(EQ, 'b')
    c.jmp('maniac')
    c.label('other')
    c.cmp(7, 12)
    c.j(LT, 'rank')
    c.cmp(7, 18)
    c.j(LT, 'b')
    c.cmp(9, 30)
    c.j(LT, 'b')
    c.label('maniac')
    c.cmp(10, 2)
    c.j(NE, 'b')
    c.addi(3, 3, 1)
    c.label('b')
    c.addi(3, 3, 1)
    c.label('rank')
    c.e(RET)
    words = c.finish()

    # REDUCE is called after native forge and Strike bonuses, before the
    # native effectiveness multiplier. r3 = Might, r4 = BattleUnit.
    c = PPC(REDUCE, TABLE)
    c.mr(4, 30)
    c.jmp('reduce', link=True)
    c.leave()
    c.label('reduce')
    enabled(SHATTER, 'unchanged')
    c.lbz(0, 4, STATUS)
    c.andi(0, 0, SLOTS | NATURAL)
    c.j(EQ, 'unchanged')
    c.enter()
    c.jmp('match', link=True)
    c.cmp(6, 0)
    c.j(EQ, 'return')
    c.jmp('loss', link=True)
    c.sub(3, 3, 7)
    c.label('return')
    c.leave(returns=False)
    c.label('unchanged')
    c.e(RET)

    c.label('loss')
    c.srwi(7, 3, 1)
    c.cmp(7, 6)
    c.j(LT, 'loss_done')
    c.li(7, 6)
    c.label('loss_done')
    c.e(RET)

    # Result r5 = eligibility/status bit, r6 = already penalized.
    c.label('match')
    c.li(5, 0)
    c.li(6, 0)
    c.lwz(8, 4, 0x284)
    c.cmp(8, 0)
    c.j(EQ, 'matched')
    c.load_address(9, HUMAN)
    c.cmpw(8, 9)
    c.j(EQ, 'matched')
    c.lhz(8, 8, 14)
    for item in IMMUNE:
        c.cmp(8, item)
        c.j(EQ, 'matched')
    c.lbz(9, 4, STATUS)
    for item in (*NATURAL_IDS, ITEM_ID):
        c.cmp(8, item)
        c.j(EQ, 'natural')
    c.lbz(8, 4, 0x294)
    # The forecast copies the equipped weapon before assigning its slot.
    # Read an existing tag there, but only real slots can receive a new one.
    c.cmp(8, 0xFF)
    c.j(EQ, 'check_tag')
    c.cmp(8, 4)
    c.j(GE, 'matched')
    c.li(5, 2)
    c.label('check_tag')
    c.andi(9, 9, SLOTS)
    c.j(EQ, 'matched')
    c.lbz(8, 4, 0x198)
    c.d(24, 8, 8, TAG)
    c.lhz(9, 4, 0x28A)
    c.cmpw(8, 9)
    c.j(NE, 'matched')
    c.li(6, 1)
    c.e(RET)
    c.label('natural')
    c.li(5, NATURAL)
    c.andi(6, 9, NATURAL)
    c.label('matched')
    c.e(RET)

    # Guard both the scripted and random paths. Leave vanilla skill checks,
    # suppression and the Skl roll intact. Never tag a live map unit here.
    hook(0x801A37B0, 0x881C0060)
    enabled(SHATTER, 'vanilla')
    c.lbz(0, 31, 0x295)
    c.cmp(0, 0x50)
    c.j(LT, 'skip')
    c.cmp(0, 0x51)
    c.j(GT, 'skip')
    c.mr(4, 30)
    c.jmp('match', link=True)
    c.cmp(5, 0)
    c.j(EQ, 'skip')
    c.label('vanilla')
    c.e(pre[0x801A37B0])
    c.tail(0x801A37B4)
    c.label('skip')
    c.tail(0x801A3864)

    hook(0x801A380C, 0x387D08A0)
    enabled(SHATTER, 'drain')
    c.mr(4, 30)
    c.jmp('match', link=True)
    c.cmp(5, 0)
    c.j(EQ, 'skip')
    c.cmp(6, 0)
    c.j(NE, 'refresh')
    c.addi(3, 30, 0x284)
    c.call(labels['might'])
    c.jmp('loss', link=True)
    c.lbz(0, 30, 0x296)
    c.cmp(0, 0)
    c.j(EQ, 'subtract')
    c.slwi(7, 7, 1)
    c.label('subtract')
    c.lhz(0, 30, 0x298)
    c.sub(0, 0, 7)
    c.d(44, 0, 30, 0x298)
    c.mr(4, 30)
    c.jmp('match', link=True)
    c.label('refresh')
    c.cmp(5, NATURAL)
    c.j(EQ, 'mark')
    c.lbz(8, 30, 0x198)
    c.d(24, 8, 8, TAG)
    for offset in (0x28A, 0x292):
        c.d(44, 8, 30, offset)
    c.label('mark')
    c.lbz(8, 30, STATUS)
    c.x(444, 8, 8, 5)
    c.cmpw(30, 29)  # struck by a counter during the target's current action
    c.j(NE, 'store')
    c.d(24, 8, 8, DELAY)
    c.label('store')
    c.stb(8, 30, STATUS)
    c.addi(3, 29, 0x8A0)
    c.li(4, 0x43)
    c.li(5, 0)
    c.call(0x80033358)
    c.jmp('skip')
    c.label('drain')
    c.e(pre[0x801A380C])
    c.tail(0x801A3810)

    # Both native item-copy routines omit the trailing two padding bytes.
    # Carry only our marker and clear stale ones, even for identical items.
    for site, word, dst in ((0x8001BCC8, 0x80040000, 31), (0x8001BE48, 0x80C40000, 3),
                            (0x8001CB08, 0x907F0000, 31)):
        hook(site, word)
        done = f'copy_{site}'
        if site != 0x8001CB08:
            c.lbz(11, 4, 6)
            c.cmp(11, TAG >> 8)
            c.j(NE, done + '_clear')
            c.lhz(11, 4, 6)
            c.jmp(done + '_write')
            c.label(done + '_clear')
        c.lbz(11, dst, 6)
        c.cmp(11, TAG >> 8)
        c.j(NE, done)
        c.li(11, 0)
        c.label(done + '_write')
        c.d(44, 11, dst, 6)
        c.label(done)
        c.e(word)
        c.tail(site + 4)

    def owner(unit):
        c.lbz(8, unit, 0x198)
        c.d(24, 8, 8, TAG)

    slots = range(0x1D2, 0x1F2, 8)
    # Player and AI actions have separate final callbacks. Chain the player
    # path after pursuit/Canto, so selecting a second move is not an action.
    hook(0x800F9924, 0x900301A0)
    c.e(pre[0x800F9924])
    c.mr(5, 3)
    c.label('expiry')
    expiry = c.pc
    c.lbz(7, 5, STATUS)
    c.andi(0, 7, DELAY)
    c.j(EQ, 'expire')
    c.andi(7, 7, 255 ^ DELAY)
    c.jmp('settle')
    c.label('expire')
    c.andi(0, 7, SLOTS | NATURAL)
    c.j(EQ, 'done')
    # The original weapon can be in any other unit's inventory or the
    # convoy when this action ends. Clear only this owner's exact tag.
    # Keep tags during the counterattack delay and while merely trading.
    c.andi(0, 7, SLOTS)
    c.andi(7, 7, HIGH | 1)
    c.cmp(0, 0)
    c.j(EQ, 'settle')
    owner(5)
    c.li(9, 0)
    from laguz_strike import UNIT_POOL, UNIT_STRIDE, ARMY
    assert UNIT_POOL + 159 * UNIT_STRIDE == ARMY
    for name, start, count, stride, offsets in (
        ('units', UNIT_POOL, 159, UNIT_STRIDE, slots),
        ('convoy', 0x8031E16C, 200, 8, (6,)),
    ):
        c.load_address(10, start)
        c.li(11, count)
        c.label(name)
        for offset in offsets:
            c.lhz(0, 10, offset)
            c.cmpw(0, 8)
            c.j(NE, f'next_{offset}')
            c.d(44, 9, 10, offset)
            c.label(f'next_{offset}')
        c.addi(10, 10, stride)
        c.d(13, 11, 11, -1)
        c.j(NE, name)
    c.label('settle')
    c.stb(7, 5, STATUS)
    c.label('done')
    c.e(RET)

    # Serialize the current slot set in the existing four-byte status,
    # not item data. No change to native item, save or forge formats.
    hook(0x8003BEC0, 0x480C5C5D, True)
    c.lbz(7, 30, STATUS)
    c.andi(0, 7, SLOTS)
    c.j(EQ, 'save')
    c.andi(7, 7, 255 ^ SLOTS)
    owner(30)
    for i, offset in enumerate(slots):
        c.lhz(0, 30, offset)
        c.cmpw(0, 8)
        c.j(NE, f'save_{i}')
        c.d(24, 7, 7, 2 << i)
        c.label(f'save_{i}')
    c.stb(7, 30, STATUS)
    c.label('save')
    c.tail(0x80101B1C)

    hook(0x8003BD50, 0x809F0004)
    owner(30)
    c.lbz(7, 30, STATUS)
    for i, offset in enumerate(slots):
        c.li(9, 0)
        c.andi(0, 7, 2 << i)
        c.j(EQ, f'load_{i}')
        c.mr(9, 8)
        c.label(f'load_{i}')
        c.d(44, 9, 30, offset)
    c.lwz(4, 31, 4)
    c.tail(0x8003BD54)

    # Native deployment still holds the raw record in r30. Apply skills
    # once before the normal refresh. A-rank red dragons never get Ire.
    hook(0x80104F60, 0x7FE3FB78)
    generic(31, 'deployed')
    c.lwz(7, 30, 0x5C)
    c.load_address(6, TABLE)
    c.li(5, len(OPENING))
    c.label('row')
    for pos, reg in enumerate((9, 10, 8)):
        c.lbz(0, 6, pos)
        c.cmpw(0, reg)
        c.j(NE, 'next')
    c.lwz(0, 6, 4)
    c.cmpw(0, 7)
    c.j(NE, 'next')
    c.lbz(5, 6, 3)
    c.cmp(5, A_RANK)
    c.j(NE, 'skill')
    c.lbz(0, 31, STATUS)
    c.d(24, 0, 0, HIGH)
    c.stb(0, 31, STATUS)
    c.jmp('deployed')
    c.label('skill')
    enabled(ELITES, 'deployed')
    c.srwi(6, 5, 5)
    c.slwi(6, 6, 2)
    c.add(6, 31, 6)
    c.andi(5, 5, 31)
    c.li(7, 1)
    c.x(24, 7, 7, 5)
    c.lwz(8, 6, 0x1BC)
    c.x(444, 8, 8, 7)
    c.stw(8, 6, 0x1BC)
    c.jmp('deployed')
    c.label('next')
    c.addi(6, 6, 8)
    c.d(13, 5, 5, -1)
    c.j(NE, 'row')
    c.label('deployed')
    c.mr(3, 31)
    c.tail(0x80104F64)
    assert c.pc <= PLAYER_SETTLE
    words.update(c.finish())
    from hunting_pursuit import CONTEXT, SETTLE
    c = PPC(PLAYER_SETTLE, TABLE)
    c.enter()
    c.load_address(5, CONTEXT)
    c.lwz(5, 5, 0)
    c.call(expiry)
    c.leave(returns=False)
    c.tail(SETTLE)
    words.update(c.finish())
    rows = b''.join(bytes((ch, diff, cls, skill, *xy)) for ch, diff, cls, skill, xy in OPENING)
    for base, data, limit in ((TABLE, rows, RANKS), (RANKS, bytes((0, *GATES)), HELP),
                              (HELP, encode_map_help(DESCRIPTION) + b'\0', END)):
        assert base + len(data) <= limit
        for i in range(0, len(data), 4):
            words[base+i] = int.from_bytes(data[i:i+4].ljust(4, b'\0'), 'big')
    code, sites, native = trial_balance.build(labels['profile'])
    assert not words.keys() & code.keys() and not hooks.keys() & sites.keys()
    words.update(code)
    hooks.update(sites)
    pre.update(native)
    return words, hooks, pre
