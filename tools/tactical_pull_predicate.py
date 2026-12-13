"""Pull candidate predicate, not installed in release.

r3=actor, r4=target; returns 0/1 without moving either unit. Caller must enforce
native Shove menu eligibility and EXH restriction. Uses native faction/weight,
class terrain setup and directional map edges for BOTH legs. Terrain scratch is
updated like native Shove; unit state and occupancy are never changed.
"""

from laguz_status_labels_lab import Code
from laguz_transform_lab import rom

MAP = 0x802C8618


def build(entry):
    pre = {
        0x8003CFC8: 0x9421FFF0,
        0x80014DD4: 0x88030008,
        0x8001EC54: 0x7CE00774,
        0x80021BF0: 0x9421FFF0,
        0x8002075C: 0x8804100D,
        0x80020770: 0xA0044214,
    }
    for a, v in pre.items():
        assert rom.u32(a) == v, hex(a)
    c = Code(entry, entry + 0x500)
    e = c.e

    def mr(d, s):
        e(0x7C000378 | s << 21 | d << 16 | s << 11)

    def lw(d, b, o):
        e(0x80000000 | d << 21 | b << 16 | o)

    def lb(d, b, o):
        e(0x88000000 | d << 21 | b << 16 | o)

    def cmp(r, v):
        e(0x2C000000 | r << 16 | v)

    def fail_if(op):
        c.j(op, "no")

    def maparg():
        mr(3, 24)

    def edge(x, y, dx, dy):
        maparg()
        mr(4, x)
        mr(5, y)
        mr(6, dx)
        mr(7, dy)
        c.call(0x8001EC54)
        cmp(3, 0)
        fail_if(0x41820000)

    for w in (0x9421FFC0, 0x7C0802A6, 0x90010044, 0xBEC10018):
        e(w)  # save22..31
    mr(31, 3)
    mr(30, 4)
    lw(3, 31, 0x190)
    lw(4, 30, 0x190)
    c.call(0x80014DD4)
    cmp(3, 1)
    fail_if(0x41820000)  # hostile, native relation
    mr(3, 31)
    mr(4, 30)
    c.call(0x8003CFC8)
    cmp(3, 0)
    fail_if(0x41820000)
    lb(29, 31, 0x19E)
    lb(28, 31, 0x19F)
    lb(27, 30, 0x19E)
    lb(26, 30, 0x19F)
    # Retreat=2*A-B. Bound all source/destination coordinates before indexing.
    # add r23,r29,r29; subf r23,r27,r23
    e(0x7C000214 | 23 << 21 | 29 << 16 | 29 << 11)
    e(0x7C000050 | 23 << 21 | 27 << 16 | 23 << 11)
    e(0x7C000214 | 22 << 21 | 28 << 16 | 28 << 11)
    e(0x7C000050 | 22 << 21 | 26 << 16 | 22 << 11)
    for r in (29, 28, 27, 26, 23, 22):
        e(0x2800003F | r << 16)
        fail_if(0x41810000)  # unsigned>63 also rejects negative
    e(0x3F000000 | MAP >> 16)
    e(0x63180000 | MAP & 65535)
    edge(27, 26, 29, 28)
    edge(29, 28, 23, 22)
    # Retreat must be empty in both native occupancy layers.
    e(0x54003032 | 22 << 21 | 25 << 16)  # slwi r25,r22,6
    e(0x7C000214 | 25 << 21 | 25 << 16 | 23 << 11)
    e(0x7C000214 | 25 << 21 | 24 << 16 | 25 << 11)
    for off in (0xD, 0x300D):
        lb(0, 25, off)
        cmp(0, 0)
        fail_if(0x40820000)
    # Native terrain22 excludes Shove at either source (ledges/doors etc).
    for x, y in ((29, 28), (27, 26)):
        e(0x54003032 | y << 21 | 25 << 16)
        e(0x7C000214 | 25 << 21 | 25 << 16 | x << 11)
        e(0x7C000214 | 25 << 21 | 24 << 16 | 25 << 11)
        lb(0, 25, 0x100D)
        cmp(0, 0x16)
        fail_if(0x41820000)
    # Read terrain costs directly after native class setup: target's destination
    # is actor's occupied square; occupancy is expected and must NOT be cleared.
    for unit, x, y in ((31, 23, 22), (30, 29, 28)):
        maparg()
        lw(4, unit, 0x18C)
        c.call(0x80021BF0)
        e(0x54003032 | y << 21 | 25 << 16)
        e(0x7C000214 | 25 << 21 | 25 << 16 | x << 11)
        e(0x7C000214 | 25 << 21 | 24 << 16 | 25 << 11)
        lb(0, 25, 0x100D)
        e(0x5400083C)  # slwi r0,r0,1
        e(0x3C780001)  # addis r3,r24,1
        e(0x7C630214)  # add r3,r3,r0
        e(0xA8634214)  # lha r3,0x4214(r3)
        cmp(3, 30000)
        fail_if(0x41810000)
    e(0x38600001)
    c.j(0x48000000, "end")
    c.label("no")
    e(0x38600000)
    c.label("end")
    for w in (0xBAC10018, 0x80010044, 0x7C0803A6, 0x38210040, 0x4E800020):
        e(w)
    return c.finish()
