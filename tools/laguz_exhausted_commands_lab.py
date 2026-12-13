"""Isolated 力竭 action whitelist: Item, Trade, Drop off, Wait and existing Revert only.
Shared menu callsites are scoped to the 29 native unit action objects.
"""

from pathlib import Path
from laguz_charm_bundle_lab import bundle, branch, rom

ROOT = Path(__file__).resolve().parents[1]
ENTRY = 0x817E2D20
AVAIL_SITE = 0x80023774
ACTION_SITE = 0x80023FE0
ITEM = 0x80364DA8
WAIT = 0x80364D98
TRADE = 0x80364DF8
DROP_OFF = 0x80364DC8


def build(item_id=120, *, exhausted_unit=None):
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

    def label(n):
        labels[n] = pc

    def j(op, n):
        fix.append((e(0), op, n))

    def call(a):
        p = e(0)
        w[p] = branch(p, a, True)

    def pro():
        for v in (0x9421FFE0, 0x7C0802A6, 0x90010024, 0x93E1001C, 0x93C10018):
            e(v)

    def epi():
        for v in (0x83C10018, 0x83E1001C, 0x80010024, 0x7C0803A6, 0x38210020):
            e(v)

    label("blocked")
    pro()
    e(0x7C7F1B78)
    # Only native action singletons. Unknown menu objects and custom Revert pass.
    e(0x3C808036)
    e(0x60844D98)
    e(0x7C032040)
    j(0x41800000, "no")
    e(0x38840078)
    e(0x7C032040)
    j(0x41810000, "no")
    e(0x70600003)
    j(0x40820000, "no")
    for low in (0x4D98, 0x4DA8, 0x4DF8, 0x4DC8, 0x4E00, 0x4E04):
        e(0x3C808036)
        e(0x60840000 | low)
        e(0x7C032000)
        j(0x41820000, "no")
    if exhausted_unit is None:
        e(0x3C60802F)
        e(0x83E3D5C8)
        e(0x281F0000)
        j(0x41820000, "no")
        e(0x881F019C)
        e(0x28000000)
        j(0x40820000, "no")
        e(0x7FE3FB78)
        call(core["eligible"])
        e(0x2C030000)
        j(0x41800000, "no")
        e(0x7FE3FB78)
        call(0x800902D8)
        e(0x28030000)
        j(0x40820000, "no")
        e(0x38600001)
    else:
        e(0x3C60802F)
        e(0x8063D5C8)
        call(exhausted_unit)
    j(0x48000000, "pred_done")
    label("no")
    e(0x38600000)
    label("pred_done")
    epi()
    e(0x4E800020)
    label("availability")
    pro()
    e(0x7C7F1B78)
    e(0x4E800421)
    e(0x7C7E1B78)
    # Native hidden/disabled entries remain so; don't reveal unrelated commands.
    e(0x28030002)
    j(0x40800000, "avail_done")
    e(0x7FE3FB78)
    call(labels["blocked"])
    e(0x28030000)
    j(0x41820000, "avail_done")
    e(0x3BC00002)
    label("avail_done")
    e(0x7FC3F378)
    epi()
    e(0x4E800020)
    label("action")
    pro()
    # r3=entry, r4=menu, r5=row; r12=original callback at the audited callsite.
    for v in (0x90610008, 0x9081000C, 0x90A10010, 0x91810014):
        e(v)
    call(labels["blocked"])
    e(0x28030000)
    j(0x41820000, "action_native")
    e(0x38600000)
    epi()
    e(0x4E800020)
    label("action_native")
    for v in (0x80610008, 0x8081000C, 0x80A10010, 0x81810014, 0x7D8903A6):
        e(v)
    epi()
    e(0x4E800420)
    for a, op, n in fix:
        w[a] = op | ((labels[n] - a) & (0x3FFFFFC if op >> 26 == 18 else 0xFFFC))
    hooks = {
        AVAIL_SITE: branch(AVAIL_SITE, labels["availability"], True),
        ACTION_SITE: branch(ACTION_SITE, labels["action"], True),
    }
    for a in hooks:
        assert rom.u32(a) == 0x4E800421
    assert max(w) < 0x817E4000
    return w, hooks, labels
