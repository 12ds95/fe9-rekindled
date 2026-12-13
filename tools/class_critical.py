"""FE9 innate critical bonus, using the native JobData skill bitmap."""

import struct

from fe9_text import encode_chinese
from laguz_transform_lab import branch, rom
from patch_ppc import PPC

FLAG = 0x800043C0
SKILL_ID = 99
SWORDMASTER, SWORDMASTER_F, SNIPER = 6, 7, 15
ASSASSIN, ASSASSIN_F, BERSERKER = 72, 73, 75
BONUSES = {
    SWORDMASTER: 15,
    SWORDMASTER_F: 15,
    SNIPER: 10,
    ASSASSIN: 25,
    ASSASSIN_F: 25,
    BERSERKER: 20,
}
JOBS = tuple(BONUSES)
SKILL_ACCESS, JOB_INIT = 0x817DE560, 0x817DE5B0
CRIT_ENTRY, CRIT_END = 0x817DB128, 0x817DB1B0
JOB_LIST = 0x817DE640
RECORD, TEXT, END = 0x817DE660, 0x817DE688, 0x817DE700
SITE, ORIGINAL = 0x801A70B8, 0xB01E02A4
JOB_STRIDE, JOB_SKILLS = 100, 0x1C
JOB_SKILL_WORD = JOB_SKILLS + 4 * (SKILL_ID // 32)
SKILL_BIT = 1 << (SKILL_ID % 32)
EQ, NE, BLR = 0x41820000, 0x40820000, 0x4E800020


def build():
    # JobData is loaded before the item extension invokes this initializer.
    assert rom.u32(0x80019E28) == 0x906D843C  # JobData pointer in SDA
    assert rom.u32(0x80019E40) == 0xB01E0038  # JobData ID
    c = PPC(JOB_INIT, JOB_LIST)
    c.cmp(3, 1)
    c.j(NE, "done")
    c.load_address(12, FLAG)
    c.lwz(12, 12, 0)
    c.cmp(12, 1)
    c.j(NE, "done")
    c.lwz(12, 13, -0x7BC4)
    c.cmp(12, 0)
    c.j(EQ, "done")
    c.lwz(0, 13, -0x7BC8)
    c.cmp(0, max(JOBS))
    c.j(0x41800000, "done")
    c.load_address(11, JOB_LIST)
    c.label("job")
    c.lhz(9, 11, 0)
    c.cmp(9, 0)
    c.j(EQ, "done")
    c.addi(11, 11, 4)
    c.d(7, 10, 9, JOB_STRIDE)
    c.add(10, 12, 10)
    c.lhz(0, 10, 0x38 - JOB_STRIDE)
    c.cmpw(0, 9)
    c.j(NE, "job")
    c.lwz(0, 10, JOB_SKILL_WORD - JOB_STRIDE)
    c.d(24, 0, 0, SKILL_BIT)
    c.stw(0, 10, JOB_SKILL_WORD - JOB_STRIDE)
    c.jmp("job")
    c.label("done")
    c.e(BLR)
    words = c.finish()

    # The same native Crit calculation is used for status, forecast and actual strikes.
    # Add before the original weapon/target restrictions and crit-avoid deduction.
    assert rom.u32(SITE) == ORIGINAL
    c = PPC(CRIT_ENTRY, CRIT_END)
    c.lwz(12, 30, 0x18C)
    c.cmp(12, 0)
    c.j(EQ, "store")
    c.lwz(11, 12, JOB_SKILL_WORD)
    c.andi(11, 11, SKILL_BIT)
    c.j(EQ, "store")
    c.lhz(12, 12, 0x38)
    c.load_address(11, JOB_LIST)
    c.label("find")
    c.lhz(10, 11, 0)
    c.cmp(10, 0)
    c.j(EQ, "store")
    c.cmpw(10, 12)
    c.j(EQ, "bonus")
    c.addi(11, 11, 4)
    c.jmp("find")
    c.label("bonus")
    c.lhz(11, 11, 2)
    c.add(0, 0, 11)  # addi with r0 as input would treat it as zero.
    c.label("store")
    c.e(ORIGINAL)
    c.tail(SITE + 4)
    words.update(c.finish())

    raw_jobs = b"".join(struct.pack(">HH", job, value) for job, value in BONUSES.items()) + bytes(4)
    assert JOB_LIST + len(raw_jobs) <= RECORD
    words.update({JOB_LIST + 4 * i: value for i, (value,) in enumerate(struct.iter_unpack(">I", raw_jobs))})

    key = b"SID_FE9P_SWORDMASTER_CRITICAL\0"
    name = encode_chinese("必杀补正") + b"\0"
    # Use the translated game's original MJID glyphs for the class names.
    swordmaster, sniper, berserker, assassin = map(
        bytes.fromhex,
        (
            "97f78d8b",
            "915f97d78ee8",
            "8bad9390",
            "88c38e458ed2",
        ),
    )
    help_text = (
        swordmaster
        + f"+{BONUSES[SWORDMASTER]} ".encode()
        + berserker
        + f"+{BONUSES[BERSERKER]}\n".encode()
        + sniper
        + f"+{BONUSES[SNIPER]} ".encode()
        + assassin
        + f"+{BONUSES[ASSASSIN]}".encode()
        + b"\0"
    )
    # Both native help accessors fall back to their literal when no message key exists.
    help_ptr = TEXT + len(key) + len(name)
    record = bytearray(40)
    struct.pack_into(">5I", record, 0, TEXT, TEXT + len(key), 0, help_ptr, help_ptr)
    record[0x18:0x1C] = bytes((SKILL_ID, 0x13, 0, 0))  # Gamble icon, no CP or scroll.
    raw = key + name + help_text
    raw += bytes(-len(raw) % 4)
    assert RECORD + len(record) == TEXT and TEXT + len(raw) <= END
    words.update(
        {RECORD + 4 * i: value for i, (value,) in enumerate(struct.iter_unpack(">I", record + raw))}
    )
    return words, {SITE: branch(SITE, CRIT_ENTRY)}, {SITE: ORIGINAL}
