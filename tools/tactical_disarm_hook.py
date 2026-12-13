"""Wrap native hit-skill processing; preserve original call and r3 result."""

from laguz_status_labels_lab import Code
from laguz_transform_lab import rom, branch

SITE, NATIVE = 0x801A4664, 0x801A3388


def build(entry, proc, flag, notice_marker=None):
    assert rom.u32(SITE) == branch(SITE, NATIVE, True)
    c = Code(entry, entry + 0xC0)
    e = c.e
    for w in (0x9421FFE0, 0x7C0802A6, 0x90010024, 0x90810008, 0x90A1000C):
        e(w)
    c.call(NATIVE)
    e(0x90610010)
    e(0x3C600000 | flag >> 16)
    e(0x60630000 | flag & 65535)
    e(0x80030000)
    e(0x28000001)
    c.j(0x40820000, "done")
    e(0x80610008)
    e(0x8081000C)
    c.call(proc)
    if notice_marker is not None:
        e(0x2C030001)
        c.j(0x40820000, "done")
        e(0x387D08A0)
        e(0x38800002)
        c.call(notice_marker)
    c.label("done")
    for w in (0x80610010, 0x80010024, 0x7C0803A6, 0x38210020, 0x4E800020):
        e(w)
    return c.finish(), {SITE: branch(SITE, entry, True)}, {SITE: rom.u32(SITE)}
