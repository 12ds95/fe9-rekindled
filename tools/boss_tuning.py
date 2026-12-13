"""Adjust selected GFEJ01 story enemies just before native HP initialization."""

import struct
from typing import NamedTuple

from laguz_charm_distribution import CHAPTER
from laguz_transform_lab import branch, rom
from patch_ppc import PPC

FLAG, ENTRY, TABLE = 0x80003EAC, 0x817E2140, 0x817E22C0
SITE, MAX_HP, ADD_STATS, USED_CP = 0x8003E36C, 0x8003A5C0, 0x8003637C, 0x801033D4
IMPACT_SITE, IMPACT_ENTRY, CHANCE = 0x801A38C0, 0x817E2344, 0x8000CE38
FINAL_FORM_ID, IMPACT_RATE_DIVISOR = 281, 3
RECORD = struct.Struct(">I8BBB2x")


class Boss(NamedTuple):
    chapter: int
    person_id: int
    pid: str
    job_id: int
    jid: str
    stats: tuple[int, ...]  # HP, Str, Mag, Skl, Spd, Lck, Def, Res
    skill: int = 0
    cost: int = 0


BOSSES = (
    Boss(21, 91, "PID_SIHARAMU", 41, "JID_DRAGONMASTER", (3, 0, 0, 0, 0, 0, 0, 1), 41, 10),
    Boss(22, 49, "PID_ENA", 96, "JID_REDDRAGON/F", (3, 0, 0, 0, 0, 0, 0, 1)),
    Boss(24, 47, "PID_PRAGUE", 31, "JID_PALADIN_L/F", (2, 0, 1, 0, 0, 0, 0, 0), 47, 20),
    Boss(27, 48, "PID_BEUFORRES", 26, "JID_PALADIN_S", (2, 0, 0, 0, 0, 0, 0, 1), 47, 20),
    Boss(29, 25, "PID_BLACKKNIGHT", 115, "JID_BKNIGHT", (0, 0, 0, 0, 0, 0, 0, 0), 59, 10),
    Boss(31, 100, "PID_BURAISU", 17, "JID_GENERAL", (2, 0, 0, 0, 0, 0, 0, 0)),
    Boss(31, 46, "PID_ASHNARD", 43, "JID_DRAGONMASTER_A", (3, 0, 0, 0, 0, 0, 0, 1)),
    Boss(31, FINAL_FORM_ID, "PID_ASHNARD2", 43, "JID_DRAGONMASTER_A", (0, 0, 0, 0, 0, 0, 0, 0), 57, 20),
)


def key(boss):
    return boss.chapter << 24 | boss.job_id << 16 | boss.person_id


def build():
    preimage = branch(SITE, MAX_HP, True)
    assert rom.u32(SITE) == preimage and rom.u32(FLAG) == 0
    assert rom.u32(SITE - 4) == 0x7F83E378  # mr r3,r28
    assert rom.u32(SITE + 4) == 0x7C640774  # extsb r4,r3
    assert rom.u32(0x80105628) == 0x987C0009  # deployment faction byte
    impact_preimage = branch(IMPACT_SITE, CHANCE, True)
    assert rom.u32(IMPACT_SITE) == impact_preimage
    assert rom.u32(IMPACT_SITE + 4) == 0x5460063F
    assert len({key(boss) for boss in BOSSES}) == len(BOSSES)
    records = b"".join(RECORD.pack(key(boss), *boss.stats, boss.skill, boss.cost) for boss in BOSSES)
    assert TABLE + len(records) + 4 <= IMPACT_ENTRY

    c = PPC(ENTRY, TABLE)
    c.load_address(12, FLAG)
    c.lwz(0, 12, 0)
    c.cmp(0, 1)
    c.j(0x40820000, "native")
    # At this call site r29 is the native deployment descriptor. An army
    # pointer has not necessarily been assigned to the newly built unit.
    c.lbz(0, 29, 9)
    c.cmp(0, 1)
    c.j(0x40820000, "native")
    c.load_address(12, CHAPTER)
    c.lbz(7, 12, 0)
    c.slwi(7, 7, 24)
    c.lwz(6, 3, 0x18C)
    c.lhz(8, 6, 0x38)
    c.slwi(8, 8, 16)
    c.add(7, 7, 8)
    c.lwz(5, 3, 0x188)
    c.lhz(8, 5, 0x18)
    c.add(7, 7, 8)
    c.load_address(4, TABLE)
    c.label("find")
    c.lwz(0, 4, 0)
    c.cmp(0, 0)
    c.j(0x41820000, "native")
    c.cmpw(7, 0)
    c.j(0x41820000, "match")
    c.addi(4, 4, RECORD.size)
    c.jmp("find")

    c.label("match")
    c.enter(26, 48)
    c.mr(31, 3)
    c.mr(30, 4)
    c.mr(29, 6)
    c.lwz(7, 30, 4)
    c.lwz(8, 30, 8)
    c.x(444, 7, 7, 8, True)
    c.j(0x41820000, "skill")
    c.addi(4, 4, 4)
    c.call(ADD_STATS)
    c.label("skill")
    c.lbz(5, 30, 12)
    c.cmp(5, 0)
    c.j(0x41820000, "restore")
    # Unit's four native skill words use 1 << (SID mod 32).
    c.srwi(28, 5, 5)
    c.slwi(28, 28, 2)
    c.addi(28, 28, 0x1BC)
    c.add(28, 31, 28)
    c.andi(5, 5, 31)
    c.li(26, 1)
    c.x(24, 26, 26, 5)
    c.lwz(5, 28, 0)
    c.x(28, 5, 5, 26, True)
    c.j(0x40820000, "restore")
    # Match the native status calculation. Class skills are included in
    # the unit bitset but are free. Respect the currently loaded class cap.
    c.addi(3, 31, 0x1BC)
    c.call(USED_CP)
    c.mr(27, 3)
    c.addi(3, 29, 0x1C)
    c.call(USED_CP)
    c.sub(27, 27, 3)
    c.lbz(4, 30, 13)
    c.lbz(5, 29, 0x40)
    c.add(27, 27, 4)
    c.cmpw(27, 5)
    c.j(0x41810000, "restore")
    c.lwz(5, 28, 0)
    c.x(444, 5, 5, 26)
    c.stw(5, 28, 0)
    c.label("restore")
    c.mr(3, 31)
    c.leave(26, 48, returns=False)
    c.label("native")
    c.tail(MAX_HP)

    words = c.finish()
    words.update(
        {TABLE + i * 4: value for i, (value,) in enumerate(struct.iter_unpack(">I", records + bytes(4)))}
    )

    # Native Impact passes floor(Skl/2) in r3, with the attacker in r31.
    # Only the final form's rate changes. The native RNG and event stay in place.
    rate = PPC(IMPACT_ENTRY, 0x817E2440)
    rate.load_address(12, FLAG)
    rate.lwz(12, 12, 0)
    rate.cmp(12, 1)
    rate.j(0x40820000, "roll")
    rate.load_address(12, CHAPTER)
    rate.lbz(12, 12, 0)
    rate.cmp(12, 31)
    rate.j(0x40820000, "roll")
    rate.lwz(12, 31, 0x188)
    rate.lhz(12, 12, 0x18)
    rate.cmp(12, FINAL_FORM_ID)
    rate.j(0x40820000, "roll")
    rate.li(12, IMPACT_RATE_DIVISOR)
    rate.x(459, 3, 3, 12)  # divwu r3,r3,r12
    rate.label("roll")
    rate.tail(CHANCE)
    words.update(rate.finish())
    hooks = {SITE: branch(SITE, ENTRY, True), IMPACT_SITE: branch(IMPACT_SITE, IMPACT_ENTRY, True)}
    return words, hooks, {SITE: preimage, IMPACT_SITE: impact_preimage}
