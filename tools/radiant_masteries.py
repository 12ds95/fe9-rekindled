"""RFEJ01 Colossus and Roar effects with GFEJ01 damage and proc rates."""

import struct

from fe9_text import encode_map_help
from laguz_status_labels_lab import Code
from laguz_transform_lab import branch, rom
from patch_ppc import PPC

FLAG = 0x80003EA0
RUMBLE_GATE, RUMBLE_ROLL, RUMBLE_HIT, ROAR_HIT, SNARL_MENU = (
    0x801A3700,
    0x801A3770,
    0x801A377C,
    0x801A3AEC,
    0x80075754,
)
GATE, ROLL, RUMBLE, ROAR, MENU, BIORHYTHM = (
    0x817E1B40,
    0x817E1B80,
    0x817E1C10,
    0x817E1CF0,
    0x817E1E40,
    0x817E1E80,
)
STRENGTH = 0x8003A548
HAS_SKILL, RAND_CHANCE = 0x80103538, 0x8000CE38
STATUS_IMMUNE = 0x8003BAC0  # native Snarl and Lethality: SID_BOSS or SID_FINAL
ROAR_MIN_CHANCE = 8
MOVE_SITE, MOVE = 0x80039688, 0x817E1F00
HELP_SITES = (0x8010318C, 0x801031E4)
HELP_BASE, HELP_DATA = 0x817E1F40, 0x817E2000

HELP_TEXT = {
    56: "命中后技巧×1/2+节律判定\n力量按3/2计算\n力量超过守备，差×1/2加算",
    70: (
        f"化身命中，力量×1/2+节律\n最低{ROAR_MIN_CHANCE}%，追加力量×1/4伤害\n一回合禁行动、反击，首领除外"
    ),
}

# Both activation paths share native Snarl. Keep explicit native words in
# both groups to undo the old movement-only overrides, including the
# defender accuracy check at 0x801A694C. The zero-Move display is separate.
SNARL_ACTION_TESTS = (
    0x800278B4,
    0x800A89B8,
    0x800A8A10,
    0x800A8A74,
    0x800AB75C,
    0x800F0C84,
    0x800FC37C,
    0x800FE490,
    0x801A1DB0,
    0x801A1F48,
    0x801A22A8,
    0x801A42D0,
    0x801A694C,
)


def action_tests():
    native = {a: 0x5400077F for a in SNARL_ACTION_TESTS}
    native[0x80101F04] = 0x5463077E  # combined status predicate, final Snarl check
    assert all(rom.u32(a) == w for a, w in native.items())
    return native.copy(), native


def build(notice_marker=None, *, dual_use=False):
    original = {
        RUMBLE_GATE: 0x7FC3F378,  # mr r3,r30
        RUMBLE_ROLL: branch(RUMBLE_ROLL, RAND_CHANCE, True),
        RUMBLE_HIT: 0x7FE3FB78,  # mr r3,r31
        ROAR_HIT: 0x387E01BC,  # addi r3,r30,0x1bc
        SNARL_MENU: 0x9421FFF0,  # stwu r1,-0x10(r1)
        MOVE_SITE: 0x9421FFF0,
    }
    assert all(rom.u32(a) == v for a, v in original.items())
    assert rom.u32(FLAG) == 0
    assert rom.u32(0x801A788C) == 0xB00301A4  # copies battle status into map unit
    assert rom.u32(0x8002567C) == 0x980301A5  # native Snarl status storage
    assert rom.u32(0x801A34E4) == 0x28000052  # native missed-strike gate
    assert rom.u32(0x801A352C) == branch(0x801A352C, STATUS_IMMUNE, True)  # Lethality immunity
    words = {}

    def emit(c, *seq):
        for w in seq:
            c.e(w)

    def flag(c, label):
        emit(c, 0x3D808000, 0x818C0000 | (FLAG & 65535), 0x2C0C0001)
        c.j(0x40820000, label)

    def jump(c, target):
        c.e(branch(c.pc, target))

    def fallback(c, site):
        c.label("vanilla")
        c.e(original[site])
        jump(c, site + 4)
        words.update(c.finish())

    def add_strength_damage(c):
        # r3 is the strength rider. Keep the existing zero-damage threshold
        # against high defense, then apply the increase to the resolved strike.
        c.d(42, 4, 31, 0x298)
        c.d(42, 6, 30, 0x29A)
        c.x(40, 4, 6, 4, rc=True)  # subf. r4,r6,r4
        c.j(0x40800000, "add_bonus")
        c.x(266, 3, 3, 4, rc=True)  # add. r3,r3,r4
        c.j(0x40800000, "add_bonus")
        c.li(3, 0)
        c.label("add_bonus")
        c.d(42, 0, 31, 0x2AA)
        c.add(0, 0, 3)
        c.d(44, 0, 31, 0x2AA)

    c = Code(GATE, ROLL)
    flag(c, "vanilla")
    jump(c, 0x801A3734)  # retain native Nihil checks, skip Build and Str >= 4
    fallback(c, RUMBLE_GATE)

    c = Code(ROLL, RUMBLE)
    flag(c, "vanilla")
    emit(c, 0x9421FFF0, 0x7C0802A6, 0x90010014, 0x7C630E70, 0x90610008, 0x7FE3FB78)  # floor(Skill/2)
    c.call(BIORHYTHM)
    emit(c, 0x80810008, 0x7C632214, 0x80010014, 0x7C0803A6, 0x38210010)
    jump(c, RAND_CHANCE)
    c.label("vanilla")
    jump(c, RAND_CHANCE)
    words.update(c.finish())

    c = PPC(RUMBLE, ROAR)
    flag(c, "vanilla")
    c.e(0x7FE3FB78)
    c.call(STRENGTH)
    emit(c, 0x7C630774, 0xA89E029A, 0x7CA41851)  # bonus = max(Str - Def, 0)
    c.j(0x40800000, "damage")
    c.e(0x38A00000)
    c.label("damage")
    emit(c, 0x7CA50E70, 0x7C630E70)  # floor(Str/2) + floor(max(Str - Def, 0)/2)
    c.add(3, 3, 5)
    add_strength_damage(c)
    emit(c, 0x387D08A0, 0x38800042, 0x38A00000)
    jump(c, 0x801A37AC)  # use the native Rumble battle event
    fallback(c, RUMBLE_HIT)

    c = PPC(ROAR, MENU)
    flag(c, "vanilla")
    emit(c, 0x387F01BC, 0x38800046)
    c.call(HAS_SKILL)
    c.e(0x5460063F)
    c.j(0x41820000, "vanilla")
    emit(c, 0x801F01BC, 0x70000200)  # active beast form, native Laguz flag
    c.j(0x41820000, "vanilla")
    for skill in (95, 23):  # SID_WEAK_A and SID_HANDI
        c.addi(3, 30, 0x1BC)
        c.li(4, skill)
        c.call(HAS_SKILL)
        c.andi(0, 3, 0xFF)
        c.j(0x40820000, "vanilla")
    emit(c, 0x3D808033, 0x818CFBA8, 0x71804000)
    c.j(0x40820000, "vanilla")
    # Keep the Japanese Strength dependency at half rate for FE9.
    c.e(0x7FE3FB78)
    c.call(STRENGTH)
    emit(c, 0x7C7A0774, 0x7F5A0E70, 0x7FE3FB78)
    c.call(BIORHYTHM)
    c.e(0x7C63D214)
    c.e(0x2C030000 | ROAR_MIN_CHANCE)  # cmpwi r3, minimum, after rhythm
    c.j(0x40800000, "roll_roar")
    c.e(0x38600000 | ROAR_MIN_CHANCE)  # li r3, minimum
    c.label("roll_roar")
    c.call(RAND_CHANCE)
    c.e(0x5460063F)
    c.j(0x41820000, "vanilla")
    c.e(0x7F430E70)  # srawi r3,r26,1; r26 already holds floor(Str/2)
    add_strength_damage(c)
    if notice_marker is not None:
        emit(c, 0x387D08A0, 0x38800001)
        c.call(notice_marker)
    # Boss immunity only blocks the action lock. Keep damage and notice.
    c.mr(3, 30)
    c.call(STATUS_IMMUNE)
    c.cmp(3, 0)
    c.j(0x40820000, "vanilla")
    # FE9 decrements Snarl at the affected faction's phase end. One charge
    # is enough even when the defender's faction has yet to act this turn.
    c.lbz(0, 30, 0x1A5)
    c.andi(4, 0, 7)
    c.j(0x40820000, "vanilla")
    emit(c, 0x60000001, 0x981E01A5)  # set one charge, preserving other status bits
    fallback(c, ROAR_HIT)

    c = Code(MENU, BIORHYTHM)
    flag(c, "vanilla")
    if dual_use:
        from laguz_masteries import FLAG as dual_flag

        emit(c, 0x3D808000, 0x818C0000 | dual_flag & 0xFFFF, 0x2C0C0001)
        c.j(0x41820000, "vanilla")
    emit(c, 0x38600003, 0x4E800020)  # hide the old adjacency command
    fallback(c, SNARL_MENU)

    c = Code(BIORHYTHM, MOVE)
    emit(c, 0x9421FFF0, 0x7C0802A6, 0x90010014, 0x3880FFFF)
    c.call(0x80036BF4)  # same native normalized rhythm as the FE9 status display
    # Retain the Japanese rhythm bands with smaller FE9 bonuses.
    for offset, value, jump_op in (
        (0x9E38, -5, 0x40810000),
        (0x9E3C, -2, 0x40810000),
        (0x9E40, 0, 0x41800000),
        (0x9E44, 2, 0x41800000),
    ):
        emit(c, 0xC0020000 | offset, 0xFC010040, 0x38600000 | (value & 65535))
        c.j(jump_op, "return")
    c.e(0x38600005)
    c.label("return")
    emit(c, 0x80010014, 0x7C0803A6, 0x38210010, 0x4E800020)
    words.update(c.finish())

    c = Code(MOVE, 0x817E1F40)
    flag(c, "vanilla")
    emit(c, 0x880301A5, 0x70000007)
    c.j(0x41820000, "vanilla")
    emit(c, 0x38600000, 0x4E800020)
    fallback(c, MOVE_SITE)

    entries = GATE, ROLL, RUMBLE, ROAR, MENU, MOVE
    hooks = {a: branch(a, target, a == RUMBLE_ROLL) for a, target in zip(original, entries)}
    raw = bytearray()
    pointers = {}
    for sid, help_text in HELP_TEXT.items():
        pointers[sid] = HELP_DATA + len(raw)
        raw.extend(encode_map_help(help_text) + b"\0")
    raw.extend(bytes(-len(raw) % 4))
    assert HELP_DATA + len(raw) <= 0x817E2098
    words.update({HELP_DATA + 4 * i: word for i, (word,) in enumerate(struct.iter_unpack(">I", raw))})

    for site, entry in zip(HELP_SITES, (HELP_BASE, HELP_BASE + 0x60)):
        original[site] = 0x9421FFF0
        assert rom.u32(site) == original[site]
        c = Code(entry, entry + 0x60)
        flag(c, "vanilla")
        c.e(0x88030018)  # SkillData ID, for both forms of skill help
        for sid, address in pointers.items():
            c.e(0x28000000 | sid)
            c.j(0x40820000, f"after_{sid}")
            emit(c, 0x3C600000 | address >> 16, 0x60630000 | (address & 65535), 0x4E800020)
            c.label(f"after_{sid}")
        fallback(c, site)
        hooks[site] = branch(site, entry)
    return words, hooks, original
