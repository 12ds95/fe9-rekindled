"""Build-only Hunting Ring eligibility added to native Knight Ring Canto gate.
No ID publication, reservation, installer or inventory edits. IDs are supplied
by the eventual guarded item extension. Retains native downstream action rules.
"""

import json
from pathlib import Path
from laguz_status_labels_lab import Code
from laguz_transform_lab import rom, branch

ROOT = Path(__file__).resolve().parents[1]
SITE = 0x800275E0
NATIVE_SKILL_TEST = 0x80103538
CANTO = 0x800275BC
CALLERS = (0x80027FF0, 0x8007546C, 0x800F9AEC)


def build(
    entry,
    generic_id,
    personal_id,
    *,
    lethe_id=61,
    royal_ids=(60, 64, 67),
    enabled_flag=None,
    match_entry=None,
):
    assert entry % 4 == 0 and 190 < generic_id < 256 and 190 < personal_id < 256
    assert generic_id != personal_id
    assert rom.u32(SITE) == branch(SITE, NATIVE_SKILL_TEST, True)
    for a in CALLERS:
        assert rom.u32(a) == branch(a, CANTO, True)
    c = Code(entry, entry + 0x600)
    # Original r3=unit+1bc, r4=3. Return unchanged true for native cavalry.
    for w in (0x9421FFE0, 0x7C0802A6, 0x90010024, 0x93E1001C, 0x3BE3FE44):
        c.e(w)
    c.call(NATIVE_SKILL_TEST)
    c.e(0x2C030000)
    c.j(0x40820000, "done")
    if enabled_flag is not None:
        assert enabled_flag % 4 == 0
        c.e(0x3D600000 | (enabled_flag >> 16))
        c.e(0x616B0000 | (enabled_flag & 65535))
        c.e(0x800B0000)
        c.e(0x28000001)
        c.j(0x40820000, "no")
    c.e(0x801F01BC)
    c.e(0x70000300)
    c.e(0x28000300)
    c.j(0x40820000, "no")
    c.e(0x881F019C)
    c.e(0x28000000)
    c.j(0x41820000, "no")
    c.e(0x801F01A0)
    c.e(0x74004000)
    c.j(0x40820000, "no")
    if match_entry is None:
        c.e(0x811F018C)
        c.e(0x28080000)
        c.j(0x41820000, "no")
        c.e(0xA0080038)
        classes = json.loads((ROOT / "docs/laguz-class-map.json").read_text())["classes"]
        for row in classes:
            if row["species"] in ("cat", "tiger", "hawk", "raven", "dragon"):
                c.e(0x28000000 | row["id"])
                c.j(0x41820000, "person")
        c.j(0x48000000, "no")
    c.label("person")
    c.e(0x811F0188)
    c.e(0x28080000)
    c.j(0x41820000, "no")
    c.e(0xA1280018)
    for pid in royal_ids:
        c.e(0x28090000 | pid)
        c.j(0x41820000, "no")
    # Permanent Demi/Laguz Band are not a normal full form. Native test also
    # rejects item-based permanent form without altering its native Canto path.
    c.e(0x91210008)
    c.e(0x7FE3FB78)
    c.call(0x800902D8)
    c.e(0x2C030000)
    c.j(0x40820000, "no")
    if match_entry is not None:
        c.e(0x7FE3FB78)
        c.call(match_entry)
        c.j(0x48000000, "done")
    else:
        c.e(0x81210008)
        c.e(0x391F01EC)
        c.e(0x38E00004)
        c.label("scan")
        c.e(0x80A80000)
        c.e(0x28050000)
        c.j(0x41820000, "next")
        c.e(0xA005000E)
        c.e(0x28000000 | generic_id)
        c.j(0x41820000, "yes")
        c.e(0x28000000 | personal_id)
        c.j(0x40820000, "next")
        c.e(0x28090000 | lethe_id)
        c.j(0x41820000, "yes")
        c.label("next")
        c.e(0x39080008)
        c.e(0x34E7FFFF)
        c.j(0x40820000, "scan")
        c.j(0x48000000, "no")
        c.label("yes")
        c.e(0x38600001)
        c.j(0x48000000, "done")
    c.label("no")
    c.e(0x38600000)
    c.label("done")
    for w in (0x83E1001C, 0x80010024, 0x7C0803A6, 0x38210020, 0x4E800020):
        c.e(w)
    return c.finish(), {SITE: branch(SITE, entry, True)}
