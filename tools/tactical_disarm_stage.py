"""Stage post-combat Disarm in native battle item snapshot (unhooked).

r3=target BattleUnit -> bool. Caller proves successful hit and skill RNG.
Native801a7860 copies +28c back through +284, applies remaining durability,
then writes slot+294 to map unit+280. Do not alter +2c8: it gates current
combat weapon access as well as durability. This policy preserves remaining
rounds and only unequips after battle. Repeated staging is a no-op.
"""

from laguz_status_labels_lab import Code
from laguz_transform_lab import rom


def build(entry, guard):
    for a, w in {
        0x801A78D4: 0x387F0284,
        0x801A78D8: 0x389F028C,
        0x801A78EC: 0x889F0294,
        0x801A78F4: 0x807F0280,
    }.items():
        assert rom.u32(a) == w, hex(a)
    c = Code(entry, entry + 0x180)
    e = c.e
    for w in (0x9421FFE0, 0x7C0802A6, 0x90010024, 0x93E1001C, 0x7C7F1B78):
        e(w)
    e(0x28030000)
    c.j(0x41820000, "no")
    e(0x80030280)
    e(0x28000000)
    c.j(0x41820000, "no")
    e(0x88030294)
    e(0x28000003)
    c.j(0x41810000, "no")
    e(0x880302C8)
    e(0x7C000774)
    e(0x2C000000)
    c.j(0x40810000, "no")
    e(0x80030284)
    e(0x8083028C)
    e(0x7C002000)
    c.j(0x40820000, "no")
    e(0x389F028C)
    c.call(guard)
    e(0x28030000)
    c.j(0x41820000, "no")
    e(0x881F0291)
    e(0x7000007F)
    e(0x981F0291)
    e(0x38600001)
    c.j(0x48000000, "exit")
    c.label("no")
    e(0x38600000)
    c.label("exit")
    for w in (0x83E1001C, 0x80010024, 0x7C0803A6, 0x38210020, 0x4E800020):
        e(w)
    return c.finish()
