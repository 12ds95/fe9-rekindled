"""Verified story-art edge anchors, published only by the reserved-image loader."""

import struct

from laguz_status_labels_lab import Code
from laguz_transform_lab import branch, rom

ENTRY = 0x817E4D10
LIMIT = 0x817E4E00
SITE = 0x80108444
PREIMAGE = 0xEC802028

# Layouts verified against s/rect.bin, chapter scripts and texture edges.
# s/umv remains in the base dispatcher so it also works outside tactical.
ANCHORS = {
    "s/hlj": -1,  # C05 Renning
    "s/26o": 1,  # C11 Ike
    "s/te2": -1,  # C13 hawk
    "s/k1s": 1,  # C13 raven
    "s/l19": -1,  # C15 Sanaki
    "s/aeo": -1,  # C19 Ike
    "s/mky": -1,  # C19 Leanne
    "s/od2": -1,  # C19 Reyson
    "s/swz": -1,  # C31 Ashnard
}


def build(*, continuation=SITE + 4):
    assert rom.u32(SITE) == PREIMAGE
    table = LIMIT - 8 * len(ANCHORS)
    c = Code(ENTRY, table)
    c.e(PREIMAGE)  # Preserve native y2 before changing x1 and x2.
    c.e(0x3D608000)
    c.e(0x800B3C20)
    c.e(0x3D404398)
    c.e(0x7C005000)  # Baked widescreen sentinel, center constant 304.0.
    c.j(0x40820000, "done")
    c.e(0x800B3964)
    c.e(0x2C000000)
    c.j(0x41820000, "done")
    c.e(0x819E0008)
    c.e(0x2C0C0000)
    c.j(0x41820000, "done")
    c.e(0xC00B3968)  # Existing horizontal shift (608/6).
    c.e(0x814C0000)  # First four bytes of the resource name.
    c.e(0x3D600000 | table >> 16)
    c.e(0x616B0000 | (table & 0xFFFF))
    c.e(0x38000000 | len(ANCHORS))
    c.e(0x7C0903A6)  # mtctr r0
    c.label("row")
    c.e(0x800B0000)
    c.e(0x7C005000)
    c.j(0x40820000, "next")
    c.e(0xA00B0004)
    c.e(0xA14C0004)
    c.e(0x7C005000)
    c.j(0x41820000, "matched")
    c.e(0x814C0000)
    c.label("next")
    c.e(0x396B0008)
    c.j(0x42000000, "row")
    c.j(0x48000000, "done")
    c.label("matched")
    c.e(0xA80B0006)
    c.e(0x2C000000)
    c.j(0x40800000, "shift")
    c.e(0xFC000050)  # fneg f0,f0 for left anchors.
    c.label("shift")
    c.e(0xEC21002A)
    c.e(0xEC63002A)
    c.label("done")
    c.e(branch(c.pc, continuation))

    words = c.finish()
    for i, (resource, side) in enumerate(ANCHORS.items()):
        name = resource.encode("ascii")
        assert len(name) == 5 and name.startswith(b"s/") and side in (-1, 1)
        first, last = struct.unpack(">II", name + b"\0" + struct.pack(">h", side))
        words[table + i * 8] = first
        words[table + i * 8 + 4] = last
    return words, {SITE: branch(SITE, ENTRY)}, {SITE: PREIMAGE}
