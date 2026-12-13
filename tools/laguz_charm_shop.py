"""Build-only native item-shop append hook; not installed by the playtest bundle.

The native constructor builds a fresh item list. Append through its existing
item constructor/list insertion/destructor, preserving every original entry.
Only the item-shop call site is hooked, never weapons, forging or selling.
"""

from laguz_transform_lab import rom, branch
from laguz_status_labels_lab import Code

SITE = 0x8016CAE4
NATIVE = 0x8018E9D8
CHAPTER = 0x8032E798
ENTRY = 0x817E4E00
KEY = 0x817E4F80


def build(first_chapter=13):
    # Native ChapterData: prologue=C01; player chapter12=C13.
    assert 0 <= first_chapter <= 31
    assert rom.u32(SITE) == branch(SITE, NATIVE, True)
    # Verified caller forms ISHOP_ITEMS_C%02d from this chapter byte.
    for a, v in {
        0x8016CAAC: 0x3C608033,
        0x8016CAB4: 0x3863E788,
        0x8016CABC: 0x88A30010,
        0x8018EB04: branch(0x8018EB04, 0x80191AB0, True),
    }.items():
        assert rom.u32(a) == v, hex(a)
    c = Code(ENTRY, KEY)
    e = c.e

    def call(a):
        e(branch(c.pc, a, True))

    def const(r, v):
        e(0x3C000000 | r << 21 | v >> 16)
        e(0x60000000 | r << 21 | r << 16 | (v & 65535))

    for w in (0x9421FFC0, 0x7C0802A6, 0x90010044, 0x93E1003C, 0x93C10038, 0x7C9E2378):
        e(w)  # Save original list; native constructor owns no input storage.
    call(NATIVE)
    e(0x7C7F1B78)
    e(0x2C030000)
    c.j(0x41820000, "done")
    e(0x2C1E0000)
    c.j(0x41820000, "done")
    e(0x801E0000)
    e(0x2C000000)
    c.j(0x41820000, "done")  # Empty chapter stays empty.
    const(4, CHAPTER)
    e(0x88040000)
    e(0x28000000 | first_chapter)
    c.j(0x41800000, "done")
    e(0x2800001F)
    c.j(0x41810000, "done")
    const(3, KEY)
    call(0x8000D330)
    e(0x2C030000)
    c.j(0x41820000, "done")
    # Native stack item, then native vector insertion at its end sentinel.
    e(0x38610020)
    call(0x8001BF18)
    e(0x38610020)
    const(4, KEY)
    call(0x8001CCF0)
    e(0x381F0044)
    e(0x90010014)
    e(0x38610008)
    e(0x389F0040)
    e(0x38A10014)
    e(0x38C10020)
    call(0x80191AB0)
    e(0x38610020)
    e(0x3880FFFF)
    call(0x8001BDA4)
    c.label("done")
    for w in (0x7FE3FB78, 0x83C10038, 0x83E1003C, 0x80010044, 0x7C0803A6, 0x38210040, 0x4E800020):
        e(w)
    words = c.finish()
    raw = b"IID_FE9P_GUARDCHARM\0"
    raw += bytes((-len(raw)) % 4)
    words.update({KEY + i: int.from_bytes(raw[i : i + 4], "big") for i in range(0, len(raw), 4)})
    return words, {SITE: branch(SITE, ENTRY, True)}, {SITE: rom.u32(SITE)}
