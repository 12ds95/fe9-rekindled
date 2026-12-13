"""Read appended 40-byte SkillData records without moving the native table."""

from laguz_status_labels_lab import Code
from laguz_transform_lab import rom, branch

SID = 97
SITE = 0x800195B4
# These loops consume skill records via801035d4/800195b4, not arrays indexed
# by a preallocated97-slot buffer. Native per-unit visible-skill limits remain.
BOUND_GROUPS = {
    "status_lists": (0x8007CB18, 0x8007CBAC, 0x8007CBB4, 0x8007CBCC, 0x8007CC60, 0x8007CC68, 0x8007CC7C),
    "debug_skill_selection": (0x8009DF84, 0x8009E014, 0x8009E0A8),
    "capacity_and_key": (0x8010350C, 0x801037DC),
    "map_status": (0x8012E0F0, 0x8012E19C),
    "base_skill_menu": (
        0x80178304,
        0x801784A4,
        0x801785A0,
        0x80178858,
        0x80178930,
        0x80178BD4,
        0x80179160,
        0x8017922C,
        0x801792F8,
        0x801793EC,
        0x801794EC,
        0x80179588,
        0x801796DC,
        0x80179A98,
    ),
    "learning_menu": (0x801B7AA8, 0x801B8864, 0x801BC300),
}


def build(entry, record, *, shield_record=None, critical_record=None, ire_record=None):
    if record % 4 or not 0x80000000 <= record <= 0x81800000 - 40:
        raise ValueError("record outside aligned MEM1")
    records = [record]
    if shield_record is not None:
        records.append(shield_record)
    if critical_record is not None:
        assert shield_record is not None
        records.append(critical_record)
    if ire_record is not None:
        assert critical_record is not None
        records.append(ire_record)
    assert all(address % 4 == 0 and 0x80000000 <= address <= 0x81800000 - 40 for address in records[1:])
    assert rom.u32(SITE) == 0x5460063E
    c = Code(
        entry, entry + (0x60 if ire_record is not None else 0x50 if critical_record is not None else 0x40)
    )
    e = c.e
    e(rom.u32(SITE))
    for sid in range(SID, SID + len(records)):
        e(0x28000000 | sid)
        c.j(0x41820000, f"skill_{sid}")
    e(branch(c.pc, SITE + 4))
    for sid, address in enumerate(records, SID):
        c.label(f"skill_{sid}")
        e(0x3C600000 | address >> 16)
        e(0x60630000 | address & 65535)
        e(0x4E800020)
    hooks = {SITE: branch(SITE, entry)}
    pre = {SITE: rom.u32(SITE)}
    for group, addresses in BOUND_GROUPS.items():
        for a in addresses:
            w = rom.u32(a)
            assert w >> 26 in (10, 11) and w & 65535 == 97, (group, hex(a), hex(w))
            assert a not in hooks
            pre[a] = w
            hooks[a] = w + len(records)
    return c.finish(), hooks, pre
