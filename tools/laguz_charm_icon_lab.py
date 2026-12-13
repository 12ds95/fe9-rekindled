"""Guarded consumable finalizer with native Talisman icon, experimental ID120.
Only appearance is borrowed; no stat booster callback or effect flags are copied.
Called after the loader has checked record identity, category and all other fields.
"""

from laguz_status_labels_lab import Code
from laguz_transform_lab import rom

ENTRY = 0x817E30A0
LIMIT = 0x817E3100
ICON_OFFSET = 0x15
ORIGINAL_ICON = 119
TALISMAN_ICON = 136


def build():
    assert rom.u32(0x80019CA8) == 0x981E0015
    assert rom.u32(0x8008FB38) == 0x8BE30015
    c = Code(ENTRY, LIMIT)
    for w in (0x88A40015, 0x28050077):
        c.e(w)
    c.j(0x41820000, "write")
    c.e(0x28050088)
    c.j(0x40820000, "fail")
    c.label("write")
    for w in (
        0x38A00A0A,
        0xB0A40012,
        0x38A00008,
        0x90A4003C,
        0x38A00088,
        0x98A40015,
        0x38600001,
        0x4E800020,
    ):
        c.e(w)
    c.label("fail")
    c.e(0x38600000)
    c.e(0x4E800020)
    return c.finish()
