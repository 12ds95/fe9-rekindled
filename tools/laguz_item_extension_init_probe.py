"""Build-only guarded item190 initialization and native hash registration.

Requires the separately verified190-slot allocation and all189 native records
already parsed. No live installer, release cave or save compatibility claim.
Rejects repeat publication rather than duplicating native hash entries.
"""

import struct
from laguz_status_labels_lab import Code
from laguz_transform_lab import rom
from laguz_charm_consumable_lab import from_native
from laguz_charm_text_preview import encode_chinese, TEXT

KEYS = ("IID_FE9P_GUARDCHARM", "MIID_FE9P_GUARDCHARM", "MH_FE9P_GUARDCHARM")
LOOKUP = 0x8000D330
REGISTER = 0x8000D3C8
REGISTRY = 0x802ABCE0
POOL_SLOTS = 0x2800
PRICE_PER_USE = 100  # Native shop multiplies by remaining uses: 5/5 costs500G.


def resources(base):
    raw = bytearray()
    ptrs = {}
    values = [(key, key.encode()) for key in KEYS]
    values += [
        ("source", b"IID_SOLDIERRING"),
        ("name", encode_chinese(TEXT["MIID_SOLDIERRING"])),
        ("help", encode_chinese(TEXT["MH_I_SOLDIERRING"])),
    ]
    for key, value in values:
        ptrs[key] = base + len(raw)
        raw.extend(value + b"\0")
    raw.extend(b"\0" * (-len(raw) % 4))
    return bytes(raw), ptrs


def expected_record(original, pointers):
    out = bytearray(from_native(original))
    struct.pack_into(">3I", out, 0, *(pointers[k] for k in KEYS))
    struct.pack_into(">H", out, 14, 190)
    struct.pack_into(">H", out, 16, PRICE_PER_USE)
    out[21] = 136
    return bytes(out)


def build(entry, data_base, allocation_count=190):
    assert entry % 4 == data_base % 4 == 0
    assert 190 <= allocation_count <= 202
    assert rom.u32(LOOKUP) == 0x28030000
    assert rom.u32(REGISTER) == 0x39000000
    raw, ptrs = resources(data_base)
    c = Code(entry, entry + 0x600)

    def const(r, v):
        c.e(0x3C000000 | r << 21 | v >> 16)
        c.e(0x60000000 | r << 21 | r << 16 | (v & 65535))

    def equal(load, value):
        c.e(load)
        c.e(0x28000000 | value)
        c.j(0x40820000, "fail")

    for w in (0x9421FFE0, 0x7C0802A6, 0x90010024, 0x93A10014, 0x93C10018, 0x93E1001C):
        c.e(w)
    equal(0x800D8440, 189)
    c.e(0x83CD8444)  # table in r30
    const(4, 0x80000010)
    c.e(0x7C1E2040)
    c.j(0x41800000, "fail")
    const(4, 0x81800000 - allocation_count * 72)
    c.e(0x7C1E2040)
    c.j(0x41810000, "fail")
    c.e(0x73C00003)
    c.j(0x40820000, "fail")
    equal(0x801EFFF0, 72)
    equal(0x801EFFF4, allocation_count)
    c.e(0x3BFE3528)  # r31 = new record, table+189*72
    c.e(0x3BBE2178)  # r29 = original Soldier Band, table+119*72
    for load, value in (
        (0xA01D000E, 120),
        (0xA01D0010, 4000),
        (0xA01D0012, 0x0B0B),
        (0x881D0015, 119),
        (0x881D0018, 1),
        (0xA01D002A, 0x0500),
        (0x801D002C, 0),
        (0xA01D0030, 0x0500),
        (0x801D0038, 0),
        (0x801D003C, 0x10),
        (0x801D0040, 0),
        (0x801D0044, 0),
    ):
        equal(load, value)
    const(3, ptrs["source"])
    c.call(LOOKUP)
    c.e(0x7C03E840)
    c.j(0x40820000, "fail")
    for key in KEYS:
        const(3, ptrs[key])
        c.call(LOOKUP)
        c.e(0x28030000)
        c.j(0x40820000, "fail")
    # The registry scans a fixed10240-node pool, not an allocating container.
    # Prove three free nodes before any mutation to avoid its full-pool loop.
    const(4, REGISTRY)
    c.e(0x80040000)
    c.e(0x28002800)
    c.j(0x40800000, "fail")
    c.e(0x80E40004)
    const(4, 0x80000000)
    c.e(0x7C072040)
    c.j(0x41800000, "fail")
    const(4, 0x81800000 - POOL_SLOTS * 16)
    c.e(0x7C072040)
    c.j(0x41810000, "fail")
    c.e(0x70E00003)
    c.j(0x40820000, "fail")
    c.e(0x38A02800)
    c.e(0x38C00000)
    c.label("free_scan")
    c.e(0x80070008)
    c.e(0x28000000)
    c.j(0x40820000, "used")
    c.e(0x38C60001)
    c.e(0x28060003)
    c.j(0x41820000, "copy")
    c.label("used")
    c.e(0x38E70010)
    c.e(0x34A5FFFF)
    c.j(0x40820000, "free_scan")
    c.j(0x48000000, "fail")
    c.label("copy")
    for w in (0x7FA5EB78, 0x7FE6FB78, 0x38000012, 0x7C0903A6):
        c.e(w)
    c.label("copy_loop")
    for w in (0x80050000, 0x90060000, 0x38A50004, 0x38C60004):
        c.e(w)
    c.j(0x42000000, "copy_loop")
    for offset, key in enumerate(KEYS):
        const(4, ptrs[key])
        c.e(0x909F0000 + offset * 4)
    for value, store in (
        (190, 0xB09F000E),
        (PRICE_PER_USE, 0xB09F0010),
        (0x0A0A, 0xB09F0012),
        (136, 0x989F0015),
        (5, 0x989F0018),
        (0, 0xB09F002A),
        (0, 0x909F002C),
        (0, 0xB09F0030),
        (8, 0x909F003C),
    ):
        c.e(0x38800000 | value)
        c.e(store)
    for key, target in zip(KEYS, (None, "name", "help")):
        const(3, ptrs[key])
        if target is None:
            c.e(0x7FE4FB78)
        else:
            const(4, ptrs[target])
        c.call(REGISTER)
    c.e(0x380000BE)
    c.e(0x900D8440)  # publish count only after full record/keys
    c.e(0x38600001)
    c.j(0x48000000, "done")
    c.label("fail")
    c.e(0x38600000)
    c.label("done")
    for w in (0x83A10014, 0x83C10018, 0x83E1001C, 0x80010024, 0x7C0803A6, 0x38210020, 0x4E800020):
        c.e(w)
    words = c.finish()
    assert not (entry <= data_base < c.pc or data_base <= entry < data_base + len(raw))
    return words, raw, ptrs
