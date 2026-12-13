"""Synchronous Pull coordinate/model commit prototype. No release hook.

r3 actor/r4 target. Revalidate before either move, then native coordinate setters
and model refresh for both, then rebuild map exactly as native move cancellation.
Menu settlement handles the action and native Canto checks after this commit.
Candidate animation runs before this commit; optional rollback restores models
when final validation rejects the move.
"""

from laguz_status_labels_lab import Code
from laguz_transform_lab import rom
from tactical_pull_predicate import MAP


def build(entry, predicate, restore_visuals=False):
    for a, v in {
        0x80037468: 0x9883019E,
        0x8003746C: 0x98A3019F,
        0x80027464: 0x4800FFF9,
        0x8002746C: 0x48028AE1,
        0x80027478: 0x4BFFA8FD,
    }.items():
        assert rom.u32(a) == v, hex(a)
    c = Code(entry, entry + 0x180)
    e = c.e
    for w in (0x9421FFE0, 0x7C0802A6, 0x90010024, 0xBF810010, 0x7C7F1B78, 0x7C9E2378):
        e(w)
    c.call(predicate)
    e(0x2C030000)
    c.j(0x41820000, "done")
    # Source occupancy must still match the units; reject stale selection safely.
    for unit in (31, 30):
        e(0x8800019E | unit << 16)
        e(0x8880019F | unit << 16)
        e(0x54843032)
        e(0x7C840214)
        e(0x3C600000 | MAP >> 16)
        e(0x60630000 | MAP & 65535)
        e(0x7C632214)
        e(0x8863000D)
        e(0x88000198 | unit << 16)
        e(0x7C030000)
        if unit == 31:
            # Native movement removes the selected actor from occupancy until
            # action finalization. Only accept that empty cell for this exact
            # active actor at the action context's current destination.
            c.j(0x41820000, "actor_present")
            e(0x2C030000)
            c.j(0x40820000, "no")
            e(0x3C60802E)
            e(0x6063D5C8)
            e(0x80030000)
            e(0x7C00F800)
            c.j(0x40820000, "no")
            for off, coord in ((0xD, 0x19E), (0xE, 0x19F)):
                e(0x88030000 | off)
                e(0x889F0000 | coord)
                e(0x7C002000)
                c.j(0x40820000, "no")
            c.label("actor_present")
        else:
            c.j(0x40820000, "no")
    e(0x8BBF019E)
    e(0x8B9F019F)  # A old x/y
    e(0x7C9DEA14)
    e(0x881E019E)
    e(0x7C802050)  # r4=2Ax-Bx
    e(0x7CBCE214)
    e(0x881E019F)
    e(0x7CA02850)  # r5=2Ay-By
    e(0x7FE3FB78)
    c.call(0x8003745C)
    e(0x7FC3F378)
    e(0x7FA4EB78)
    e(0x7F85E378)
    c.call(0x8003745C)
    e(0x7FE3FB78)
    c.call(0x8004FF4C)
    e(0x7FC3F378)
    c.call(0x8004FF4C)
    e(0x3C600000 | MAP >> 16)
    e(0x60630000 | MAP & 65535)
    c.call(0x80021D74)
    e(0x38600001)
    c.j(0x48000000, "done")
    c.label("no")
    e(0x38600000)
    c.label("done")
    if restore_visuals:
        # Animation has not committed logical coordinates. If final revalidation
        # fails, restore both models to their still-authoritative tile positions.
        e(0x2C030000)
        c.j(0x40820000, "return")
        e(0x7FE3FB78)
        c.call(0x8004FF4C)
        e(0x7FC3F378)
        c.call(0x8004FF4C)
        e(0x38600000)
        c.label("return")
    for w in (0xBB810010, 0x80010024, 0x7C0803A6, 0x38210020, 0x4E800020):
        e(w)
    return c.finish()
