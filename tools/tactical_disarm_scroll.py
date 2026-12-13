"""Build-only Disarm scroll194 and independent SID97 learning metadata.

Must run after Pass193 in a proven194 allocation; record storage is caller-reserved.
Does not assign skills, install hooks, or change the refund table by itself.
Chinese glyph appearance still requires isolated UI verification.
"""

import struct
from laguz_status_labels_lab import Code
from laguz_item_extension_init_probe import LOOKUP, REGISTER, REGISTRY, POOL_SLOTS
from fe9_text import encode_chinese

ITEM_ID, SKILL_ID, CAPACITY = 194, 97, 10
KEYS = ("IID_FE9P_DISARM", "MIID_FE9P_DISARM", "MH_FE9P_DISARM")
# Captured GFEJ01 Counter scroll for tests. Bytes0x32..0x37 are opaque,
# allocation-dependent in existing item captures; never use them as preimages.
TEMPLATE_TAIL = bytes.fromhex(
    "000000a707d00a0a0ca600000100000000010100000000000000000000040000"
    "00000000000051ff210fdc0600000100000000080000000000000000"
)


def resources(base):
    data, pointers = bytearray(), {}
    for key, value in [
        *((k, k) for k in KEYS),
        ("source", "IID_COUNTER"),
        ("skill", "SID_FE9P_DISARM"),
        ("name", "武装解除之书"),
        ("skill_name", "武装解除"),
        ("help", "命中后判技巧/2\n战后卸下武器"),
    ]:
        pointers[key] = base + len(data)
        data.extend(encode_chinese(value) + b"\0")
    data.extend(bytes(-len(data) % 4))
    pointers["prerequisite"] = base + len(data)
    data.extend(pointers[KEYS[0]].to_bytes(4, "big"))
    return bytes(data), pointers


def expected_record(source, pointers):
    record = bytearray(source)
    struct.pack_into(">3I", record, 0, *(pointers[k] for k in KEYS))
    struct.pack_into(">H", record, 14, ITEM_ID)
    return bytes(record)


def build(entry, data_base, skill_record, allocation_count=194, *, icon=35):
    assert 194 <= allocation_count <= 255
    assert skill_record % 4 == 0 and 0x80000000 <= skill_record <= 0x81800000 - 40
    assert len(TEMPLATE_TAIL) == 60
    raw, pointers = resources(data_base)
    c = Code(entry, entry + 0x800)

    def const(r, value):
        c.e(0x3C000000 | r << 21 | value >> 16)
        c.e(0x60000000 | r << 21 | r << 16 | value & 65535)

    def check(load, value):
        c.e(load)
        # The tactical profile reserves more of this region for hook guards.
        if allocation_count > ITEM_ID and value <= 0xFFFF:
            c.e(0x28000000 | value)  # cmplwi r0,value
        else:
            const(4, value)
            c.e(0x7C002040)  # cmplw r0,r4
        c.j(0x40820000, "fail")

    def lookup(key):
        const(3, pointers[key])
        c.call(LOOKUP)

    for value in (0x9421FFE0, 0x7C0802A6, 0x90010024, 0x93810010, 0x93A10014, 0x93C10018, 0x93E1001C):
        c.e(value)
    check(0x800D8440, 193)
    c.e(0x83CD8444)  # item table
    const(4, 0x80000010)
    c.e(0x7C1E2040)
    c.j(0x41800000, "fail")
    const(4, 0x81800000 - ITEM_ID * 72)
    c.e(0x7C1E2040)
    c.j(0x41810000, "fail")
    c.e(0x73C00003)
    c.j(0x40820000, "fail")
    check(0x801EFFF0, 72)
    check(0x801EFFF4, allocation_count)
    lookup("source")
    c.e(0x3BBE2EB0)  # template table +166*72
    c.e(0x7C03E840)
    c.j(0x40820000, "fail")
    for offset in (*range(12, 48, 4), *range(56, 72, 4)):
        check(0x801D0000 | offset, int.from_bytes(TEMPLATE_TAIL[offset - 12 : offset - 8], "big"))
    check(0xA01D0030, 0)  # final two growth bytes, not adjacent opaque bytes
    const(28, skill_record)
    for offset in range(0, 40, 4):
        check(0x801C0000 | offset, 0)
    for key in (*KEYS, "skill"):
        lookup(key)
        c.e(0x28030000)
        c.j(0x40820000, "fail")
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
    c.label("scan")
    c.e(0x80070008)
    c.e(0x28000000)
    c.j(0x40820000, "used")
    c.e(0x38C60001)
    c.e(0x28060004)
    c.j(0x41820000, "copy")
    c.label("used")
    c.e(0x38E70010)
    c.e(0x34A5FFFF)
    c.j(0x40820000, "scan")
    c.j(0x48000000, "fail")
    c.label("copy")
    c.e(0x3BFE3648)  # new slot table+193*72
    for value in (0x7FA5EB78, 0x7FE6FB78, 0x38000012, 0x7C0903A6):
        c.e(value)
    c.label("copy_word")
    for value in (0x80050000, 0x90060000, 0x38A50004, 0x38C60004):
        c.e(value)
    c.j(0x42000000, "copy_word")
    for offset, key in enumerate(KEYS):
        const(4, pointers[key])
        c.e(0x909F0000 | offset * 4)
    c.e(0x38800000 | ITEM_ID)
    c.e(0xB09F000E)
    for key, target in zip(KEYS, (None, "name", "help")):
        const(3, pointers[key])
        if target:
            const(4, pointers[target])
        else:
            c.e(0x7FE4FB78)
        c.call(REGISTER)
    # Only populate/register the independent skill after item registration.
    const(4, pointers["skill"])
    c.e(0x909C0000)
    c.e(0x38800061)
    c.e(0x989C0018)
    for offset, key in ((4, "skill_name"), (12, KEYS[2]), (16, KEYS[2]), (32, "prerequisite")):
        const(4, pointers[key])
        c.e(0x909C0000 | offset)
    c.e(0x38800000 | icon)
    c.e(0x989C0019)
    c.e(0x38800000 | CAPACITY)
    c.e(0x989C001A)
    c.e(0x38800001)
    c.e(0x989C001B)
    const(3, pointers["skill"])
    c.e(0x7F84E378)
    c.call(REGISTER)
    c.e(0x38000000 | ITEM_ID)
    c.e(0x900D8440)
    c.e(0x38600001)
    c.j(0x48000000, "done")
    c.label("fail")
    c.e(0x38600000)
    c.label("done")
    for value in (
        0x83810010,
        0x83A10014,
        0x83C10018,
        0x83E1001C,
        0x80010024,
        0x7C0803A6,
        0x38210020,
        0x4E800020,
    ):
        c.e(value)
    code = c.finish()
    assert not code.keys() & set(range(data_base, data_base + len(raw), 4))
    assert not (set(code) | set(range(data_base, data_base + len(raw), 4))) & set(
        range(skill_record, skill_record + 40, 4)
    )
    return code, raw, pointers
