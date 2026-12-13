"""Check for a high-confidence first-hit kill before ordinary red AI recovery."""

from enemy_ai_zero_damage import BATTLE, CTX, DATA, FIGHT, FOE, GAME, SCORE, SEQUENCE_NAME, WORK
from laguz_active_rewards import SHIELD_ID
from laguz_masteries import FLAG as LAGUZ_MASTERY_FLAG
from laguz_transform_lab import branch, rom
from patch_ppc import PPC

FLAG, ACTIVE = 0x800039A8, 0x30
RECOVERY = 0x80109B98
NATIVE_PROLOGUE = 0x9421FFC0
DIFFICULTY = GAME + 0xA6
ENTRY, SEQUENCE, PROBE, FINISH = 0x817DFA68, 0x817DB58C, 0x817E40A0, 0x817E1C88
LETHAL, FILTER = 0x817D4500, 0x817D45A0
NATIVE, STATIONARY, STATIONARY_NAME = 0x817D9FB4, 0x817D9FBC, 0x817E61B0
RECOVER_CALL = STATIONARY + 0x24
RNG = 0x80364B50
MIN_HIT = 85
STATIONARY_BIT = 2  # native FIGHT checks this bit in WORK+1
WORK_HIGH = (WORK + 0x8000) >> 16
WORK_FLAGS = WORK + 1 - (WORK_HIGH << 16)
STACK = 0x30
EQ, NE, LT, GT = 0x41820000, 0x40820000, 0x41800000, 0x41810000


def gate(c):
    c.load_address(12, FLAG)
    c.lwz(12, 12, 0)
    c.cmp(12, 1)
    c.j(NE, "native")
    c.load_address(12, GAME)
    c.lbz(11, 12, 0x11)
    c.cmp(11, 1)  # enemy phase
    c.j(NE, "native")
    # The phase and difficulty share the same high half. Accept exactly
    # Hard (1) and Maniac (2) before touching any native planner state.
    c.lbz(12, 12, DIFFICULTY - GAME)
    c.addi(12, 12, -1)
    c.d(10, 0, 12, 1)  # cmplwi r12,1
    c.j(GT, "native")
    c.lwz(12, 3, 0x190)
    c.lbz(12, 12, 8)
    c.cmp(12, 1)  # enemy actor
    c.j(NE, "native")
    c.lwz(12, 3, 0x1BC)
    c.andi(12, 12, 1 << 6)  # Boss
    c.j(NE, "native")
    c.lwz(12, 3, 0x1C4)
    c.andi(12, 12, 1 << (67 - 64))  # Native planner can also try Vortex
    c.j(NE, "native")
    c.tail(SEQUENCE)
    c.label("native")
    c.tail(NATIVE)


def native(c):
    c.e(NATIVE_PROLOGUE)
    c.tail(RECOVERY + 4)


def check_sequence(c):
    c.enter(30, STACK)
    c.mr(31, 3)
    c.load_address(3, SEQUENCE_NAME)
    c.call(0x8000D330)
    c.lwz(0, 3, 20)  # canonical sequence key
    c.lwz(4, 31, 0x238)
    c.cmpw(0, 4)
    c.j(NE, "stationary")
    c.li(4, 0)
    c.tail(PROBE)
    c.label("stationary")
    c.tail(STATIONARY)


def check_stationary(c):
    c.load_address(3, STATIONARY_NAME)
    c.call(0x8000D330)
    c.lwz(0, 3, 20)
    c.lwz(4, 31, 0x238)
    c.cmpw(0, 4)
    c.j(NE, "native")
    c.li(4, STATIONARY_BIT)
    c.tail(PROBE)
    assert c.pc == RECOVER_CALL
    c.label("native")
    c.mr(3, 31)
    c.leave(30, STACK, returns=False)
    c.tail(NATIVE)


def probe(c):
    c.d(15, 12, 0, WORK_HIGH)
    c.lbz(0, 12, WORK_FLAGS)
    c.stw(0, 1, 20)
    c.x(444, 0, 0, 4)  # or r0,r0,r4
    c.stb(0, 12, WORK_FLAGS)
    c.load_address(30, DATA)
    c.load_address(11, CTX)
    c.lwz(0, 11, 8)  # action type and adjacent queue fields
    c.stw(0, 1, 8)
    c.load_address(11, RNG)
    for offset in (0, 4):
        c.lwz(0, 11, offset)
        c.stw(0, 1, 12 + offset)
    c.li(0, 1)
    c.stw(0, 30, ACTIVE)
    c.load_address(3, FOE)
    c.li(4, 15)
    c.call(FIGHT)
    c.tail(FINISH)


def finish(c):
    c.d(15, 12, 0, WORK_HIGH)
    c.lwz(0, 1, 20)
    c.stb(0, 12, WORK_FLAGS)
    c.load_address(11, RNG)
    for offset in (0, 4):
        c.lwz(0, 1, 12 + offset)
        c.stw(0, 11, offset)
    c.li(0, 0)
    c.stw(0, 30, ACTIVE)
    c.cmp(3, 0)
    c.j(EQ, "no_kill")
    c.leave(30, STACK)
    c.label("no_kill")
    c.load_address(11, CTX)
    c.lwz(0, 1, 8)
    c.stw(0, 11, 8)
    c.tail(RECOVER_CALL)


def filter_candidate(c):
    c.load_address(11, DATA)
    c.lwz(11, 11, ACTIVE)
    c.cmp(11, 1)
    c.j(NE, "native")
    c.andi(11, 3, 0xFF)  # Native forecast accepted the target and weapon.
    c.j(EQ, "native")
    c.lwz(12, 18, 0x190)
    c.lbz(12, 12, 8)
    c.cmp(12, 0)
    c.j(NE, "reject")
    c.load_address(10, BATTLE)
    c.lwz(12, 10, 0x564)  # Usable weapon. The original weapon at +0x56C can survive cancellation.
    c.cmp(12, 0)
    c.j(EQ, "lethal")
    c.lbz(12, 10, 0x5A8)
    c.e(0x7D8C0774)  # extsb r12,r12, same signed uses as native 801A5D84
    c.cmp(12, 0)
    c.j(GT, "reject")
    c.label("lethal")
    c.tail(LETHAL)
    c.label("reject")
    c.li(3, 0)
    c.label("native")
    c.tail(SCORE + 4)


def require_lethal(c):
    c.d(42, 12, 10, 0x2A2)  # signed net hit
    c.cmp(12, MIN_HIT)
    c.j(LT, "reject")
    c.d(42, 12, 10, 0x298)  # attack
    c.d(42, 11, 10, 0x57A)  # defense or resistance
    c.sub(12, 12, 11)
    c.lbz(11, 18, 0x1A8)  # current HP
    c.cmpw(12, 11)
    c.j(LT, "reject")
    c.lwz(12, 10, 0x4A0)  # Prepared defender skills.
    c.andi(12, 12, (1 << (44 - 32)) | (1 << (46 - 32)))  # Guard, Miracle
    c.j(NE, "reject")
    c.lwz(12, 10, 0x4A4)
    c.d(29, 12, 12, 1 << (92 - 80))  # andis. Immortal
    c.j(NE, "reject")
    c.load_address(11, LAGUZ_MASTERY_FLAG)
    c.lwz(11, 11, 0)
    c.cmp(11, 1)
    c.j(NE, "native_shield")
    c.lwz(12, 10, 0x4A8)
    c.andi(12, 12, 1 << (SHIELD_ID - 96))
    c.j(NE, "reject")
    c.jmp("allow")
    c.label("native_shield")
    c.lwz(12, 10, 0x4A0)
    c.andi(12, 12, 1 << (45 - 32))
    c.j(NE, "reject")
    c.label("allow")
    c.tail(SCORE + 4)
    c.label("reject")
    c.li(3, 0)
    c.tail(SCORE + 4)


def build():
    assert rom.u32(FLAG) == 0
    # Both recovery dispatchers enter this native routine first, then
    # continue to borrowing medicine or seeking a recovery route on failure.
    assert all(rom.u32(site) == branch(site, RECOVERY, True) for site in (0x800F95E4, 0x8017FEF4))
    preimages = {RECOVERY: NATIVE_PROLOGUE}
    for site, value in preimages.items():
        assert rom.u32(site) == value
    sequence = b"SEQ_NOMOVEATTACK100\0".ljust(24, b"\0")
    words = {
        STATIONARY_NAME + offset: int.from_bytes(sequence[offset : offset + 4], "big")
        for offset in range(0, len(sequence), 4)
    }
    for start, end, emit in (
        (ENTRY, 0x817DFAD0, gate),
        (SEQUENCE, 0x817DB5E0, check_sequence),
        (PROBE, 0x817E4100, probe),
        (FINISH, 0x817E1CF0, finish),
        (LETHAL, FILTER, require_lethal),
        (FILTER, 0x817D4640, filter_candidate),
        (NATIVE, STATIONARY, native),
        (STATIONARY, 0x817DA000, check_stationary),
    ):
        code = PPC(start, end)
        emit(code)
        words.update(code.finish())
    return words, {RECOVERY: branch(RECOVERY, ENTRY)}, preimages
