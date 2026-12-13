"""Pull menu/selection/settlement routing prototype. Caller owns all addresses.

Uses Shove's selection UI and action13 only while a matching actor token exists.
Native Shove explicitly clears that token; generic target cancel clears it too.
No global action ID is invented (0x35 is already used by native game).
Not installed or allocated by this module; optional animation dispatch is owned
by the combined candidate image.
"""

from laguz_status_labels_lab import Code
from laguz_transform_lab import rom, branch

CTX = 0x802ED5C8
SHOVE_ACTION = 0x13


def build_header(entry, marker, text, flag):
    """Resolve only native Shove header key during this actor's Pull selection."""
    site = 0x80077C80
    native = 0x8000D8EC
    assert rom.u32(site) == branch(site, native, True)
    c = Code(entry, entry + 0x100)
    e = c.e

    def const(r, v):
        e(0x3C000000 | r << 21 | v >> 16)
        e(0x60000000 | r << 21 | r << 16 | v & 65535)

    const(12, 0x80265BC4)
    e(0x7C036000)
    c.j(0x40820000, "native")
    const(12, flag)
    e(0x800C0000)
    e(0x2C000000)
    c.j(0x41820000, "native")
    const(12, marker)
    e(0x800C0000)
    e(0x2C000000)
    c.j(0x41820000, "native")
    const(12, CTX)
    e(0x818C0000)
    e(0x7C006000)
    c.j(0x40820000, "native")
    const(3, text)
    e(0x4E800020)
    c.label("native")
    e(branch(c.pc, native))
    return c.finish(), {site: branch(site, entry, True)}, {site: rom.u32(site)}


def build(entry, marker, text, collector, commit, flag, animation_dispatch=None):
    c = Code(entry, entry + 0x800)
    e = c.e

    def const(r, v):
        e(0x3C000000 | r << 21 | v >> 16)
        e(0x60000000 | r << 21 | r << 16 | v & 65535)

    def pro():
        for w in (0x9421FFF0, 0x7C0802A6, 0x90010014):
            e(w)

    def epi():
        for w in (0x80010014, 0x7C0803A6, 0x38210010, 0x4E800020):
            e(w)

    def jump(dest):
        e(branch(c.pc, dest))

    def clear():
        const(12, marker)
        e(0x38000000)
        e(0x900C0000)

    def gate(ctx_reg, fall):
        const(12, flag)
        e(0x800C0000)
        e(0x2C000000)
        c.j(0x41820000, fall)
        const(12, marker)
        e(0x818C0000)
        e(0x2C0C0000)
        c.j(0x41820000, fall)
        e(0x80000000 | ctx_reg << 16)
        e(0x7C006000)
        c.j(0x40820000, fall)

    c.label("name")
    const(3, text)
    e(0x4E800020)
    c.label("help")
    const(3, text + 8)
    e(0x4E800020)
    c.label("available")
    pro()
    const(12, flag)
    e(0x800C0000)
    e(0x2C000000)
    c.j(0x41820000, "hide")
    const(3, CTX)
    e(0x88030012)
    e(0x2C000000)
    c.j(0x40820000, "hide")
    e(0x80630000)
    c.call(collector)
    e(0x2C030000)
    c.j(0x41820000, "hide")
    e(0x38600000)
    c.j(0x48000000, "avail_end")
    c.label("hide")
    e(0x38600003)
    c.label("avail_end")
    epi()
    c.label("action")
    pro()
    c.call(c.labels["available"])
    e(0x2C030000)
    c.j(0x40820000, "action_no")
    const(4, CTX)
    e(0x80040000)
    const(12, marker)
    e(0x900C0000)
    e(0x38000000 | SHOVE_ACTION)
    e(0x98040008)
    e(0x38600005)
    c.j(0x48000000, "action_end")
    c.label("action_no")
    e(0x38600000)
    c.label("action_end")
    epi()
    # Collector call already has actor in r3. Original Shove selector setup follows.
    c.label("selection")
    const(12, flag)
    e(0x800C0000)
    e(0x2C000000)
    c.j(0x41820000, "selection_native")
    const(12, marker)
    e(0x818C0000)
    e(0x7C036000)
    c.j(0x40820000, "selection_native")
    jump(collector)
    c.label("selection_native")
    jump(0x8002AEC4)
    # Use the optional dual-model animation, never native forward-push animation.
    c.label("dispatch")
    gate(31, "dispatch_native")
    jump(animation_dispatch or 0x80027348)
    c.label("dispatch_native")
    e(0x807F0004)
    jump(0x80026624)
    # Replace native Shove's final coordinate commit ONLY for matching Pull actor.
    c.label("settle")
    gate(31, "settle_native")
    e(0x807F0000)
    e(0x809F0004)
    c.call(commit)
    e(0x2C030000)
    c.j(0x41820000, "settle_reject")
    e(0x809F0000)
    e(0x8804019E)
    e(0x981F000D)
    e(0x8804019F)
    e(0x981F000E)
    # Keep the committed Shove action so the native Canto gate sees it and
    # uses the movement allowance left over from before the displacement.
    c.j(0x48000000, "settle_end")
    c.label("settle_reject")
    e(0x38000007)  # return to command menu, no action spent
    e(0x981F0008)
    c.label("settle_end")
    clear()
    jump(0x80026528)
    c.label("settle_native")
    e(0x807F0000)
    jump(0x800263F4)
    # Native Shove chosen after cancel may never have passed through our row again.
    c.label("native_shove")
    clear()
    e(0x3C60802F)
    jump(0x80076E54)
    c.label("cancel")
    clear()
    e(0x3C608033)
    jump(0x8002E7BC)
    words = c.finish()
    sites = {
        0x8003130C: ("selection", True),
        0x80026620: ("dispatch", False),
        0x800263F0: ("settle", False),
        0x80076E50: ("native_shove", False),
        0x8002E7B8: ("cancel", False),
    }
    pre = {
        0x8003130C: branch(0x8003130C, 0x8002AEC4, True),
        0x80026620: 0x807F0004,
        0x800263F0: 0x807F0000,
        0x80076E50: 0x3C60802F,
        0x8002E7B8: 0x3C608033,
    }
    for a, v in pre.items():
        assert rom.u32(a) == v, hex(a)
    hooks = {a: branch(a, c.labels[n], lk) for a, (n, lk) in sites.items()}
    return words, dict(c.labels), hooks, pre
