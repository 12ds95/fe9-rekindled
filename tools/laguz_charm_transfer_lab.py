"""Isolated native Trade/Discard inventory reconciliation. No global removal hook.
Both inventories have been written back before800a99c4. Reconcile both actors
before native equipment cleanup. Missing last charm on living g0 ordinary beast
schedules native form animation then logical toggle; leaves native movement accounting intact.
"""

from laguz_charm_bundle_lab import bundle, branch, rom

ENTRY = 0x817E3200
SITE = 0x800A99C4
DISCARD_SITE = 0x80074460


def build(item_id=120):
    _, _, _, core = bundle(item_id)
    w = {}
    labels = {}
    fix = []
    pc = ENTRY

    def e(v):
        nonlocal pc
        a = pc
        w[a] = v
        pc += 4
        return a

    def call(a):
        p = e(0)
        w[p] = branch(p, a, True)

    def j(op, n):
        fix.append((e(0), op, n))

    def label(n):
        labels[n] = pc

    label("reconcile")
    for v in (
        0x9421FFE0,
        0x7C0802A6,
        0x90010024,
        0x93E1001C,
        0x90810008,
        0x38000000,
        0x9001000C,
        0x7C7F1B78,
        0x281F0000,
    ):
        e(v)
    j(0x41820000, "done")
    e(0x881F01A8)
    e(0x28000000)
    j(0x41820000, "done")
    e(0x881F019C)
    e(0x28000000)
    j(0x40820000, "done")
    call(core["eligible"])
    e(0x2C030000)
    j(0x41800000, "done")
    e(0x7FE3FB78)
    call(0x800902D8)
    e(0x28030000)
    j(0x40820000, "done")
    e(0x7FE3FB78)
    call(core["find"])
    e(0x2C030000)
    j(0x40800000, "done")
    e(0x3C60817E)
    e(0x606335C0)
    e(0x80810008)
    e(0x80840018)
    call(0x8000CA34)
    e(0x93E30034)
    e(0x38000001)
    e(0x9001000C)
    label("done")
    for v in (0x8061000C, 0x83E1001C, 0x80010024, 0x7C0803A6, 0x38210020, 0x4E800020):
        e(v)
    label("trade")
    # Preserve the original callsite integer state while scheduling the child.
    for v in (
        0x9421FFB0,
        0x90010008,
        0x7C0802A6,
        0x90010054,
        0x7C000026,
        0x9001000C,
        0x7C0102A6,
        0x90010010,
        0x7C0902A6,
        0x90010014,
    ):
        e(v)
    for r in range(3, 13):
        e(0x90010000 | (r << 21) | (0x18 + (r - 3) * 4))
    e(0x807F0030)
    e(0x7FE4FB78)
    call(labels["reconcile"])
    e(0x807F0034)
    e(0x7FE4FB78)
    call(labels["reconcile"])
    for v in (0x80010010, 0x7C0103A6, 0x80010014, 0x7C0903A6, 0x8001000C, 0x7C0FF120):
        e(v)
    for r in range(3, 13):
        e(0x80010000 | (r << 21) | (0x18 + (r - 3) * 4))
    for v in (0x80010054, 0x7C0803A6, 0x80010008, 0x38210050, 0x807F0030):
        e(v)
    e(branch(pc, SITE + 4))
    label("start")
    for v in (0x9421FFF0, 0x7C0802A6, 0x90010014, 0x7C641B78, 0x80630034):
        e(v)
    call(0x801814FC)
    for v in (0x80010014, 0x7C0803A6, 0x38210010, 0x4E800020):
        e(v)
    label("commit")
    for v in (0x9421FFE0, 0x7C0802A6, 0x90010024, 0x93E1001C, 0x7C7F1B78, 0x80630034):
        e(v)
    call(0x8003B140)
    for v in (0x83E1001C, 0x80010024, 0x7C0803A6, 0x38210020, 0x4E800020):
        e(v)
    label("discard")
    for v in (
        0x9421FFB0,
        0x90010008,
        0x7C0802A6,
        0x90010054,
        0x7C000026,
        0x9001000C,
        0x7C0102A6,
        0x90010010,
        0x7C0902A6,
        0x90010014,
    ):
        e(v)
    for r in range(3, 13):
        e(0x90010000 | (r << 21) | (0x18 + (r - 3) * 4))
    # Native discard completed inventory compaction. r30 is confirmation menu.
    # Its parent is item commands, grandparent is the item list.
    # Native menu cancel result9 closes the menus without consuming an action.
    e(0x3C60802F)
    e(0x8063D5C8)
    e(0x809E0018)
    e(0x80840018)
    call(labels["reconcile"])
    e(0x2C030000)
    j(0x41820000, "discard_restore")
    e(0x38000009)
    e(0x90010018)
    e(0x38000000)
    e(0x809E0018)
    e(0x90040010)
    e(0x80840018)
    e(0x90040010)
    label("discard_restore")
    for v in (0x80010010, 0x7C0103A6, 0x80010014, 0x7C0903A6, 0x8001000C, 0x7C0FF120):
        e(v)
    for r in range(3, 13):
        e(0x80010000 | (r << 21) | (0x18 + (r - 3) * 4))
    for v in (0x80010054, 0x7C0803A6, 0x80010008, 0x38210050, 0x2C030009):
        e(v)
    j(0x40820000, "discard_native")
    e(branch(pc, 0x800744D4))
    label("discard_native")
    e(0x5460063F)
    e(branch(pc, DISCARD_SITE + 4))
    for a, op, n in fix:
        w[a] = op | ((labels[n] - a) & 0xFFFC)
    assert max(w) < 0x817E35C0
    # Native proc creation eagerly executes callbacks; yield before storing unit+34.
    w.update(
        {
            0x817E35C0 + i * 4: v
            for i, v in enumerate((0x100A, 0x200F, labels["start"], 0x100A, 0x200F, labels["commit"], 0))
        }
    )
    assert rom.u32(SITE) == 0x807F0030
    assert max(w) < 0x817E3600
    assert rom.u32(0x80074450) == 0x3C60802F and rom.u32(0x80074454) == 0x3863D5C8
    assert rom.u32(DISCARD_SITE) == 0x5460063F
    return (
        w,
        {SITE: branch(SITE, labels["trade"]), DISCARD_SITE: branch(DISCARD_SITE, labels["discard"])},
        labels,
    )
