"""ID120 laboratory conversion from accessory category to passive consumable.
No release ID allocation, no resource rename, and no installer. This follows
GFEJ01 native constructor80019920/960 and classifier8001db14; it does not
borrow Vulnerary's healing callback or make the charm manually usable.
"""

import struct
from laguz_charm_item_lab import record_candidate, RECORD_SIZE
from laguz_arena_reservation_lab import rom

TYPE1 = 0x12
TYPE2 = 0x13
CATEGORY = 0x3C


def verify_native():
    for a, v in {
        0x80019920: 0x987E0012,
        0x80019960: 0x987E0013,
        0x8001DB14: 0x88030012,
        0x8001DB98: 0x8003003C,
        0x8001DB9C: 0x60000010,
        0x8001DBA8: 0x8003003C,
        0x8001DBAC: 0x60000008,
    }.items():
        assert rom.u32(a) == v, f"Unknown constructor/classifier {a:08x}"


def convert_initialized(original):
    """Require exact laboratory initialization; reject unknown accessory flags."""
    verify_native()
    assert len(original) == RECORD_SIZE
    assert struct.unpack_from(">H", original, 0xE)[0] == 120
    assert original[TYPE1 : TYPE2 + 1] == b"\x0b\x0b"
    assert struct.unpack_from(">I", original, CATEGORY)[0] == 0x10
    assert struct.unpack_from(">H", original, 0x10)[0] == 500 and original[0x18] == 5
    assert original[0x2A:0x32] == bytes(8)
    assert struct.unpack_from(">I", original, 0x38)[0] == 0, "Unknown trait flags"
    assert original[0x40:0x48] == bytes(8), "Unexpected manual-use effect pointers"
    out = bytearray(original)
    out[TYPE1 : TYPE2 + 1] = b"\x0a\x0a"
    struct.pack_into(">I", out, CATEGORY, 8)
    return bytes(out)


def from_native(original):
    return convert_initialized(record_candidate(original))


def build_runtime(entry, limit, charm_icon=False):
    """Leaf native conversion. Returns1 only for validated old/new lab records.
    Uses volatile r3-r6/CR0 only; preserves LR/r12 for the activation caller.
    """
    from laguz_charm_bundle_lab import BASE

    verify_native()
    words = {}
    fix = []
    labels = {}
    pc = entry

    def e(w):
        nonlocal pc
        words[pc] = w
        pc += 4

    def j(op, n):
        fix.append((pc, op, n))
        e(0)

    def guard(load, value):
        e(load)
        e(0x28050000 | value)
        j(0x40820000, "fail")

    guard(0x80AD8440, 189)
    e(0x808D8444)
    e(0x70850003)
    j(0x40820000, "fail")
    e(0x3CA08000)
    e(0x7C042840)
    j(0x41800000, "fail")
    top = BASE - 189 * 72
    e(0x3CA00000 | (top >> 16))
    e(0x60A50000 | (top & 65535))
    e(0x7C042840)
    j(0x41810000, "fail")
    e(0x38842178)
    for load, value in (
        (0xA0A4000E, 120),
        (0xA0A40010, 500),
        (0x88A40018, 5),
        (0xA0A4002A, 0),
        (0x80A4002C, 0),
        (0xA0A40030, 0),
        (0x80A40038, 0),
        (0x80A40040, 0),
        (0x80A40044, 0),
    ):
        guard(load, value)
    e(0xA0A40012)
    e(0x28050B0B)
    j(0x41820000, "accessory")
    e(0x28050A0A)
    j(0x40820000, "fail")
    e(0x38C00008)
    j(0x48000000, "category")
    labels["accessory"] = pc
    e(0x38C00010)
    labels["category"] = pc
    e(0x80A4003C)
    e(0x7C053000)
    j(0x40820000, "fail")
    if charm_icon:
        from laguz_charm_icon_lab import ENTRY
        from laguz_transform_lab import branch

        e(branch(pc, ENTRY))
    else:
        e(0x38A00A0A)
        e(0xB0A40012)
        e(0x38A00008)
        e(0x90A4003C)
        e(0x38600001)
        e(0x4E800020)
    labels["fail"] = pc
    e(0x38600000)
    e(0x4E800020)
    for a, op, n in fix:
        words[a] = op | ((labels[n] - a) & (0x3FFFFFC if op >> 26 == 18 else 0xFFFC))
    assert max(words) + 4 <= limit, (hex(max(words) + 4), hex(limit))
    return words
