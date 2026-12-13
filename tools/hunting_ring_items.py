"""Build guarded Hunting Ring records and register their native item keys."""

import struct
from fe9_text import encode_chinese as encode
from laguz_status_labels_lab import Code
from laguz_item_extension_init_probe import LOOKUP, REGISTER, REGISTRY, POOL_SLOTS

GROUND = GENERIC = 191
PERSONAL = 192
FLYING = 198
ITEMS = ((GENERIC, "HUNTRING"), (PERSONAL, "LETHE_HUNTRING"))
FLYING_KEY = "IID_FE9P_FLYING_HUNTRING"
VARIANTS_BASE = 0x817D9600
FLYING_INIT = 0x817DA600
FLYING_DATA = 0x817DA8C0
TEXT = {GENERIC: ("追猎环", "持有生效"), PERSONAL: ("追猎环", "蕾迪专属、持有生效")}
EFFECT_HELP = "可再移动\n主动击杀后可再攻击"
VARIANT_TEXT = {
    GROUND: ("追猎环", f"地面化身专属、持有生效\n{EFFECT_HELP}"),
    PERSONAL: ("追猎环", f"蕾迪专属、化身时持有生效\n{EFFECT_HELP}"),
    FLYING: ("追猎环", "空中化身持有生效\n可再移动\n主动击杀后可再攻击"),
}
# Same silver band silhouette, with green, orange and blue gems respectively.
ICONS = {GROUND: 128, PERSONAL: 127, FLYING: 70}
STAGES = {
    "legacy": (ITEMS, TEXT, 190, 192),
    "typed": (ITEMS, VARIANT_TEXT, 190, 192),
    "flying": (((FLYING, "FLYING_HUNTRING"),), VARIANT_TEXT, 197, FLYING),
}


def icon(iid, stage):
    return 70 if stage == "legacy" else ICONS[iid]


def resources(base, *, stage="legacy"):
    raw = bytearray()
    p = {}
    items, text, _, _ = STAGES[stage]

    def store(key, value):
        p[key] = base + len(raw)
        raw.extend(value + b"\0")

    names = {}
    for iid, key in items:
        item_key = f"IID_FE9P_{key}"
        name_key = f"M{item_key}"
        help_key = f"MH_FE9P_{key}"
        if stage == "legacy":
            store(item_key, item_key.encode("ascii"))
        store(name_key, name_key.encode("ascii"))
        if stage != "legacy":
            p[item_key] = p[name_key] + 1  # IID is a suffix of MIID
        store(help_key, help_key.encode("ascii"))
        name, help_text = text[iid]
        if stage == "legacy" or name not in names:
            store(f"name{iid}", encode(name))
            names[name] = p[f"name{iid}"]
        else:
            p[f"name{iid}"] = names[name]
        store(f"help{iid}", encode(help_text))
    store("source", b"IID_SOLDIERRING")
    raw.extend(b"\0" * (-len(raw) % 4))
    return bytes(raw), p


def expected_record(original, p, iid, *, stage="legacy"):
    b = bytearray(original)
    key = dict(STAGES[stage][0])[iid]
    struct.pack_into(">3I", b, 0, *(p[f"{prefix}_FE9P_{key}"] for prefix in ("IID", "MIID", "MH")))
    struct.pack_into(">H", b, 14, iid)
    struct.pack_into(">H", b, 16, 0 if iid == PERSONAL else 4000)
    b[0x12:0x14] = b"\x0a\x0a"
    b[42:50] = bytes(8)
    b[0x15] = icon(iid, stage)
    # High-word bit8 is native unbreakable. No Knight Ring bit2: conditional
    # eligibility is supplied by the unit-aware hook, never by equipment flags.
    struct.pack_into(">I", b, 56, 0x300 if iid == PERSONAL else 0x100)
    # The native item category uses the same inventory slots and disallows Equip.
    struct.pack_into(">I", b, 60, 0x208 if iid == PERSONAL else 0x08)
    return bytes(b)


def build(entry, data_base, allocation_count=192, *, stage="legacy"):
    assert entry % 4 == data_base % 4 == 0
    items, _, previous_count, published_count = STAGES[stage]
    assert published_count <= allocation_count <= 202
    raw, p = resources(data_base, stage=stage)
    c = Code(entry, entry + 0x600)

    def const(r, v):
        c.e(0x3C000000 | r << 21 | v >> 16)
        c.e(0x60000000 | r << 21 | r << 16 | (v & 65535))

    def check(load, v):
        c.e(load)
        c.e(0x28000000 | v)
        c.j(0x40820000, "fail")

    for w in (0x9421FFE0, 0x7C0802A6, 0x90010024, 0x93A10014, 0x93C10018, 0x93E1001C):
        c.e(w)
    check(0x800D8440, previous_count)
    c.e(0x83CD8444)
    const(4, 0x80000010)
    c.e(0x7C1E2040)
    c.j(0x41800000, "fail")
    const(4, 0x81800000 - allocation_count * 72)
    c.e(0x7C1E2040)
    c.j(0x41810000, "fail")
    c.e(0x73C00003)
    c.j(0x40820000, "fail")
    check(0x801EFFF0, 72)
    check(0x801EFFF4, allocation_count)
    c.e(0x3BBE2178)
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
        check(load, value)
    const(3, p["source"])
    c.call(LOOKUP)
    c.e(0x7C03E840)
    c.j(0x40820000, "fail")
    keys = [f"{prefix}_FE9P_{key}" for _, key in items for prefix in ("IID", "MIID", "MH")]
    for key in keys:
        const(3, p[key])
        c.call(LOOKUP)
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
    c.e(0x28060000 | len(keys))
    c.j(0x41820000, "copy")
    c.label("used")
    c.e(0x38E70010)
    c.e(0x34A5FFFF)
    c.j(0x40820000, "scan")
    c.j(0x48000000, "fail")
    c.label("copy")
    for iid, key in items:
        c.e(0x3BFE0000 | ((iid - 1) * 72))
        for w in (0x7FA5EB78, 0x7FE6FB78, 0x38000012, 0x7C0903A6):
            c.e(w)
        c.label(f"copy{iid}")
        for w in (0x80050000, 0x90060000, 0x38A50004, 0x38C60004):
            c.e(w)
        c.j(0x42000000, f"copy{iid}")
        for off, prefix in enumerate(("IID", "MIID", "MH")):
            const(4, p[f"{prefix}_FE9P_{key}"])
            c.e(0x909F0000 + off * 4)
        for value, store in (
            (icon(iid, stage), 0x989F0015),
            (iid, 0xB09F000E),
            (0 if iid == PERSONAL else 4000, 0xB09F0010),
            (0x0A0A, 0xB09F0012),
            (0, 0xB09F002A),
            (0, 0x909F002C),
            (0, 0xB09F0030),
            (0x300 if iid == PERSONAL else 0x100, 0x909F0038),
            (0x208 if iid == PERSONAL else 0x08, 0x909F003C),
        ):
            c.e(0x38800000 | value)
            c.e(store)
        for prefix, target in (("IID", None), ("MIID", f"name{iid}"), ("MH", f"help{iid}")):
            const(3, p[f"{prefix}_FE9P_{key}"])
            if target:
                const(4, p[target])
            else:
                c.e(0x7FE4FB78)
            c.call(REGISTER)
    c.e(0x38000000 | published_count)
    c.e(0x900D8440)
    c.e(0x38600001)
    c.j(0x48000000, "done")
    c.label("fail")
    c.e(0x38600000)
    c.label("done")
    for w in (0x83A10014, 0x83C10018, 0x83E1001C, 0x80010024, 0x7C0803A6, 0x38210020, 0x4E800020):
        c.e(w)
    code = c.finish()
    assert not set(code) & set(range(data_base, data_base + len(raw), 4))
    return code, raw, p
