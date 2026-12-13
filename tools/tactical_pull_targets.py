"""Build Pull's native target-list collector (r3=actor).

No menu hook installed here. Reuses the native selection list format, so normal
selection/cancel UI can be shared without changing Shove/Smite's collector.
A separate caller must reject Canto/repeated action contexts. Returns count.
"""

from laguz_status_labels_lab import Code
from laguz_transform_lab import rom
from tactical_pull_predicate import MAP

LIST = 0x802ED5E0
UNITS = 0x802AF5E4


def build(entry, predicate):
    for a, v in {
        0x8002EA38: 0x81430000,
        0x8002EA78: 0x38800000,
        0x8002AF7C: 0x3C60802B,
        0x8002AF80: 0x1C800280,
    }.items():
        assert rom.u32(a) == v, hex(a)
    c = Code(entry, entry + 0x600)
    e = c.e

    def mr(d, s):
        e(0x7C000378 | s << 21 | d << 16 | s << 11)

    def const(r, v):
        e(0x3C000000 | r << 21 | v >> 16)
        e(0x60000000 | r << 21 | r << 16 | v & 65535)

    def lb(d, b, o):
        e(0x88000000 | d << 21 | b << 16 | o)

    for w in (0x9421FFE0, 0x7C0802A6, 0x90010024, 0xBF61000C):
        e(w)  # r27..31
    mr(31, 3)
    const(3, LIST)
    c.call(0x8002EA78)
    e(0x387F01BC)
    e(0x38800044)
    c.call(0x80103538)
    e(0x2C030000)
    c.j(0x41820000, "done")
    mr(3, 31)
    c.call(0x80004E00)
    e(0x2C030001)
    c.j(0x40820000, "collect")
    lb(0, 31, 0x19C)
    e(0x2C000000)
    c.j(0x41820000, "done")
    c.label("collect")
    lb(30, 31, 0x19E)
    lb(29, 31, 0x19F)
    const(27, MAP)
    for i, (dx, dy) in enumerate(((0, -1), (1, 0), (0, 1), (-1, 0))):
        skip = f"next{i}"
        e(0x389E0000 | (dx & 65535))
        e(0x38BD0000 | (dy & 65535))
        for r in (4, 5):
            e(0x2800003F | r << 16)
            c.j(0x41810000, skip)
        e(0x54A03032)
        e(0x7C040214)
        e(0x7C7B0214)
        lb(3, 3, 13)
        e(0x2C030000)
        c.j(0x41820000, skip)
        e(0x3803FFFF)
        e(0x1C000280)
        const(28, UNITS)
        e(0x7F9C0214)
        mr(3, 31)
        mr(4, 28)
        c.call(predicate)
        e(0x2C030000)
        c.j(0x41820000, skip)
        const(3, LIST)
        lb(4, 28, 0x19E)
        lb(5, 28, 0x19F)
        lb(6, 28, 0x198)
        e(0x38E00000)
        c.call(0x8002EA38)
        c.label(skip)
    c.label("done")
    const(3, LIST)
    e(0x80630000)
    for w in (0xBB61000C, 0x80010024, 0x7C0803A6, 0x38210020, 0x4E800020):
        e(w)
    return c.finish()
