"""Spent player commander: native Orders/Demand only; never clear action bits.
Entered only from native A-click classification5. Cancel returns to map label1,
not the normal action-menu cancellation path into movement selection.
"""

from laguz_status_labels_lab import Code
from laguz_transform_lab import branch, rom

FLAG = 0x80003E0C
CLICK, ROUTE, MENU, CANCEL = 0x817E1800, 0x817E18A0, 0x817E18F0, 0x817E1950
MARK, CONTAINER, LIST = 0x817E19D0, 0x817E19D4, 0x817E19DC
CONTEXT = 0x802ED5C8
HIDE_MAP_HUD, SHOW_MAP_HUD = 0x800A67F4, 0x800A681C


def build():
    pre = {0x8027F7E4: 0x80028874, 0x8002876C: 0x38800002, 0x80072BBC: 0x386D8674, 0x80028184: 0x9421FFF0}
    for a, v in pre.items():
        assert rom.u32(a) == v, hex(a)
    words = {MARK: 0, CONTAINER: LIST, CONTAINER + 4: 0x80282AC8}
    # Same container vtable as native80364e14; obtain constructor assignment.
    # Native menu-list vtable is initialized from80282ac8 at80072db8/80072dec.
    entries = [rom.u32(0x80281CF8 + 4 * i) for i in (26, 27)]
    words.update({LIST + 4 * i: v for i, v in enumerate(entries + [0])})
    c = Code(CLICK, ROUTE)
    e = c.e
    for w in (0x3D80817E, 0x38000000, 0x900C19D0, 0x3D608000, 0x816B3E0C, 0x2C0B0000):
        e(w)
    c.j(0x41820000, "native")
    # Native class5 has already restricted to the current player army.
    e(0x801E01BC)
    e(0x70000001)
    c.j(0x41820000, "native")
    e(0x93CC19D0)
    e(branch(c.pc, 0x80028718))
    c.label("native")
    e(branch(c.pc, 0x80028874))
    words.update(c.finish())
    c = Code(ROUTE, MENU)
    e = c.e
    for w in (0x38800002, 0x3D80817E, 0x816C19D0, 0x7C0BF000):
        e(w)
    c.j(0x40820000, "clear")
    e(0x801E01A0)
    e(0x70000001)
    c.j(0x41820000, "clear")
    # The spent shortcut skips native movement confirmation (80027490).
    # Commit only the stationary return coordinates used by Orders/Demand.
    e(0x3D80802F)  # lis r12,0x802f
    for unit_offset, context_offset in ((0x19E, 0xD), (0x19F, 0xE)):
        e(0x881E0000 | unit_offset)  # lbz r0,Unit coordinate(r30)
        e(0x980C0000 | ((CONTEXT + context_offset) & 0xFFFF))  # stb r0,Context coordinate(r12)
    # Label 6 skips the native pre-menu HUD transition in label 5.
    e(branch(c.pc, HIDE_MAP_HUD, True))
    e(0x7FA3EB78)  # mr r3,r29 (player-phase process)
    e(0x38800006)
    c.j(0x48000000, "end")
    c.label("clear")
    e(0x38000000)
    e(0x900C19D0)
    c.label("end")
    e(branch(c.pc, 0x80028770))
    words.update(c.finish())
    c = Code(MENU, CANCEL)
    e = c.e
    for w in (0x386D8674, 0x3D80817E, 0x818C19D0, 0x2C0C0000):
        e(w)
    c.j(0x41820000, "end")
    e(0x3D60802F)
    e(0x816BD5C8)
    e(0x7C0B6000)
    c.j(0x40820000, "end")
    e(0x3C60817E)
    e(0x606319D4)
    c.label("end")
    e(branch(c.pc, 0x80072BC0))
    words.update(c.finish())
    c = Code(CANCEL, MARK)
    e = c.e
    # Intercept only B cancellation in our command-only menu. Orders32/33 use
    # the complete native dispatch and its existing return-to-label6 loop.
    for w in (0x3D80817E, 0x816C19D0, 0x2C0B0000):
        e(w)
    c.j(0x41820000, "native")
    e(0x3D40802F)
    e(0x814AD5C8)
    e(0x7C0A5800)
    c.j(0x40820000, "native")
    e(0x3D40802F)
    e(0x894AD5D0)
    e(0x2C0A0000)
    c.j(0x40820000, "native")
    for w in (0x38000000, 0x900C19D0):
        e(w)
    # The map loop at label 1 assumes its HUD is already active. Restore it
    # as native label 0 does before entering label 1, without its audio setup.
    for w in (0x9421FFF0, 0x7C0802A6, 0x90010014, 0x90610008):
        e(w)
    e(branch(c.pc, SHOW_MAP_HUD, True))
    for w in (0x80610008, 0x80010014, 0x7C0803A6, 0x38210010, 0x38800001):
        e(w)
    e(branch(c.pc, 0x8000C040))  # tail-call goto, preserve caller LR
    c.label("native")
    e(0x9421FFF0)
    e(branch(c.pc, 0x80028188))
    words.update(c.finish())
    hooks = {
        0x8027F7E4: CLICK,
        0x8002876C: branch(0x8002876C, ROUTE),
        0x80072BBC: branch(0x80072BBC, MENU),
        0x80028184: branch(0x80028184, CANCEL),
    }
    return words, hooks, pre
