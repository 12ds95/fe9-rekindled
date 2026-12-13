"""Private copies of Wrath with recolored warm CMPR endpoints."""

from functools import lru_cache
import struct

from fe9_boss_audit import Gcz, files, metadata
from laguz_assets import decompress
from laguz_item_extension_init_probe import LOOKUP, REGISTER
from laguz_transform_lab import rom
from patch_ppc import PPC

SOURCE = "EID_ANGER"
KEYS = ("EID_ANGH1", "EID_ANGH2", "EID_ANGH3")
FIRST_VARIANT = 12
DATA, DATA_END = 0x817DE498, 0x817DE518
# The tactical loader's hook table ends just before the prefix loop.
ENTRY, ENTRY_END = 0x817E39B8, 0x817E39C8
PREFIX_LOOP, END = 0x817D5E18, 0x817D6080
REGISTRY = 0x817D6000
COLOR, COLOR_END = 0x817D5680, 0x817D5740
PALETTE_DATA = COLOR_END
VERIFY, PUBLISH = 0x817D60E0, 0x817D610C
BEQ, BNE, BGT = 0x41820000, 0x40820000, 0x41810000
# Relative to the native red channel. Green uses six bits.
PALETTES = ((8, 47), (21, 26), (32, 12))


@lru_cache(maxsize=1)
def source_layout():
    disc = Gcz(rom.WIDE)
    try:
        entries = {name: (offset, size) for name, offset, size in files(disc)}
        raw = disc.read(*entries["FE8Effect.bin"])
        sections, reference, _ = metadata(raw)
        table = sections["EffectData"]
        (count,) = struct.unpack_from(">I", raw, table)
        rows = {reference(pos): pos for pos in range(table + 4, table + 4 + 12 * count, 12)}
        assert raw[rows[SOURCE] + 4 : rows[SOURCE] + 12] == bytes.fromhex("0400050000000000")
        assert all(key not in rows for key in KEYS)
        pack = decompress(disc.read(*entries[f"yme/{SOURCE}.cmp"]))
        assert pack[:8] == b"pack\x00\x04\x00\x00"
        names = []
        for i, suffix in enumerate((".g", ".ga", ".gs", ".tpl")):
            name, _, _ = struct.unpack_from(">3I", pack, 12 + 16 * i)
            assert pack[name:].split(b"\0", 1)[0] == (SOURCE + suffix).encode()
            names.append(name)
        (texture,) = struct.unpack_from(">I", pack, 64)
        assert struct.unpack_from(">3I", pack, texture) == (0x0020AF30, 4, 12)
        start = end = 192
        for i in range(4):
            header, palette = struct.unpack_from(">2I", pack, texture + 12 + 8 * i)
            height, width, fmt, offset = struct.unpack_from(">HHII", pack, texture + header)
            assert (palette, fmt, offset) == (0, 14, end)
            assert width % 8 == height % 8 == 0
            end += width * height // 2
        assert end == 13632 and texture + end == len(pack)
        return len(pack), tuple(names), texture + start, (end - start) // 8
    finally:
        disc.f.close()


def resources():
    raw = bytearray()
    keys = []
    for key in KEYS:
        keys.append(DATA + len(raw))
        raw.extend(key.encode() + b"\0")
    raw.extend(bytes(-len(raw) % 4))
    records = DATA + len(raw)
    for key in keys:
        raw.extend(struct.pack(">3I", key, 0x04000500, 0))
    prefix = DATA + len(raw)
    raw.extend(b"yme/eid_angh\0")
    dvd = DATA + len(raw)
    raw.extend(b"yme/eid_anger.cmp\0")
    raw.extend(bytes(-len(raw) % 4))
    assert DATA + len(raw) <= DATA_END
    return raw, keys, records, prefix, dvd


def build(block, decline, variant_fallback):
    raw, _, records, prefix, _ = resources()
    words = {DATA + 4 * i: value for i, (value,) in enumerate(struct.iter_unpack(">I", raw))}
    palette = bytes(channel for pair in PALETTES for channel in pair).ljust(8, b"\0")
    words.update(
        {PALETTE_DATA + 4 * i: value for i, (value,) in enumerate(struct.iter_unpack(">I", palette))}
    )

    c = PPC(ENTRY, ENTRY_END)
    c.mr(12, 3)
    c.load_address(8, prefix)
    c.tail(PREFIX_LOOP)
    words.update(c.finish())

    c = PPC(PREFIX_LOOP, REGISTRY)
    c.label("prefix")
    c.lbz(5, 8, 0)
    c.cmp(5, 0)
    c.j(BEQ, "ordinal")
    c.lbz(6, 3, 0)
    c.cmpw(5, 6)
    c.j(BNE, "fallback")
    c.addi(3, 3, 1)
    c.addi(8, 8, 1)
    c.jmp("prefix")
    c.label("ordinal")
    c.lbz(7, 3, 0)
    c.addi(7, 7, -ord("1"))
    c.d(10, 0, 7, len(KEYS) - 1)
    c.j(BGT, "fallback")
    for offset, char in enumerate(b".cmp\0", 1):
        c.lbz(6, 3, offset)
        c.cmp(6, char)
        c.j(BNE, "fallback")
    c.addi(3, 7, FIRST_VARIANT)
    c.e(0x4E800020)
    c.label("fallback")
    c.mr(3, 12)
    c.tail(variant_fallback)

    c.label("pack")
    size, names, texture, blocks = source_layout()
    c.load_address(4, size)
    c.cmpw(29, 4)
    c.j(BNE, "decline")
    c.addi(7, 3, ord("1") - FIRST_VARIANT)
    c.li(6, ord("H"))
    for name in names:
        c.stb(6, 30, name + len(SOURCE) - 2)
        c.stb(7, 30, name + len(SOURCE) - 1)
    c.addi(28, 30, texture)
    c.li(27, blocks)
    c.addi(3, 3, -FIRST_VARIANT)
    c.load_address(11, PALETTE_DATA)
    c.slwi(3, 3, 1)
    c.add(11, 11, 3)
    c.lbz(9, 11, 0)
    c.lbz(10, 11, 1)
    c.li(7, 2)
    c.load_address(24, 0x55555555)
    c.tail(block)
    c.label("decline")
    c.tail(decline)
    labels = {"variant": ENTRY, **c.labels, "color": COLOR}
    words.update(c.finish())

    c = PPC(COLOR, COLOR_END)
    # Preserve neutral highlights, black, and cool details. Keep the native
    # brightness variation by deriving each replacement from its own endpoint.
    c.srwi(4, 3, 11)
    c.srwi(6, 3, 5)
    c.andi(6, 6, 63)
    c.srwi(5, 6, 1)
    c.addi(5, 5, 3)
    c.cmpw(4, 5)
    c.e(0x4C810020)  # blelr
    c.andi(11, 3, 31)
    c.x(235, 5, 4, 9)
    c.srwi(5, 5, 5)
    c.cmpw(5, 11)
    c.j(0x40800000, "red")
    c.mr(5, 11)
    c.label("red")
    c.slwi(3, 5, 11)
    c.x(235, 5, 4, 10)
    c.srwi(5, 5, 5)
    c.cmpw(5, 6)
    c.j(0x40800000, "green")
    c.mr(5, 6)
    c.label("green")
    c.slwi(5, 5, 5)
    c.add(3, 3, 5)
    c.cmp(4, 31)
    c.j(BNE, "blue")
    c.li(4, 30)  # Leave one step for an opaque CMPR endpoint tie.
    c.label("blue")
    c.cmp(9, PALETTES[2][0])
    c.j(BNE, "store_blue")
    c.srwi(4, 4, 2)  # Ire keeps red as its dominant channel.
    c.label("store_blue")
    c.add(3, 3, 4)
    c.e(0x4E800020)

    words.update(c.finish())
    c = PPC(REGISTRY, END)
    c.enter(29)
    c.mr(29, 3)
    c.load_address(31, records)
    c.li(30, len(KEYS))
    c.label("record")
    c.lwz(3, 31, 0)
    c.cmp(29, 0)
    c.j(BEQ, "verify")
    c.mr(4, 31)
    c.call(REGISTER)
    c.jmp("next")
    c.label("verify")
    c.call(LOOKUP)
    c.cmp(3, 0)
    c.j(BNE, "done")
    c.label("next")
    c.addi(31, 31, 12)
    c.d(13, 30, 30, -1)
    c.j(BNE, "record")
    c.li(3, 0)
    c.label("done")
    c.leave(29)
    words.update(c.finish())

    import pursuit_effect_assets as pursuit

    c = PPC(VERIFY, 0x817D6140)
    c.enter()
    c.call(pursuit.CHECK)
    c.cmp(3, 0)
    c.j(BNE, "verified")
    c.call(REGISTRY)
    c.label("verified")
    c.leave()
    assert c.pc == PUBLISH
    c.enter()
    c.call(pursuit.PUBLISH)
    c.li(3, 1)
    c.call(REGISTRY)
    c.leave()
    words.update(c.finish())
    return words, labels
