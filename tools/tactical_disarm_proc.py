"""Unhooked successful-hit Disarm proc: r3=attacker BattleUnit,r4=defender.
Skill ID is supplied by later item/skill integration, never guessed here.
Returns 0/1. Native skill-suppression bit4000 blocks RNG and mutation.
No cosmetic event yet. Normal/critical hits both eligible; miss never rolls.
"""

from laguz_status_labels_lab import Code
from laguz_transform_lab import rom

FLAGS = 0x8032FBA8


def build(entry, guard, stage, skill_id):
    if not 0 <= skill_id < 128:
        raise ValueError("Skill bit outside native 128-bit set")
    assert rom.u32(0x801A37DC) == 0x4BE96A3D  # native skill getter
    assert rom.u32(0x801A37F0) == 0x54000463  # native proc suppression bit
    c = Code(entry, entry + 0x200)
    e = c.e
    for w in (0x9421FFE0, 0x7C0802A6, 0x90010024, 0x93E1001C, 0x93C10018, 0x7C7F1B78, 0x7C9E2378):
        e(w)
    e(0x3C608033)
    e(0x8003FBA8)
    e(0x70004000)
    c.j(0x40820000, "no")
    e(0x881F0295)
    e(0x28000050)
    c.j(0x41820000, "hit")
    e(0x28000051)
    c.j(0x40820000, "no")
    c.label("hit")
    e(0x387F01BC)
    e(0x38800000 | skill_id)
    c.call(0x80103538)
    e(0x28030000)
    c.j(0x41820000, "no")
    e(0x7FC3F378)
    e(0x389E028C)
    c.call(guard)
    e(0x28030000)
    c.j(0x41820000, "no")
    # Avoid consuming RNG for snapshots that stage would reject.
    e(0x801E0280)
    e(0x28000000)
    c.j(0x41820000, "no")
    e(0x881E0294)
    e(0x28000003)
    c.j(0x41810000, "no")
    e(0x881E02C8)
    e(0x7C000774)
    e(0x2C000000)
    c.j(0x40810000, "no")
    e(0x801E0284)
    e(0x809E028C)
    e(0x7C002000)
    c.j(0x40820000, "no")
    e(0x7FE3FB78)
    c.call(0x8003A218)
    e(0x7C630774)  # signed native Skl
    e(0x2C030001)
    c.j(0x40810000, "no")
    e(0x5463F87E)
    c.call(0x8000CE38)  # floor(Skl/2), native percent RNG
    e(0x28030000)
    c.j(0x41820000, "no")
    e(0x7FC3F378)
    c.call(stage)
    c.j(0x48000000, "exit")
    c.label("no")
    e(0x38600000)
    c.label("exit")
    for w in (0x83C10018, 0x83E1001C, 0x80010024, 0x7C0803A6, 0x38210020, 0x4E800020):
        e(w)
    return c.finish()
