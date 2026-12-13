"""Retint the cyan parts of independent copies of the native Adept effect."""

from functools import lru_cache
import struct

from fe9_boss_audit import Gcz, files, metadata
from laguz_assets import decompress
from laguz_item_extension_init_probe import LOOKUP, REGISTER
from laguz_transform_lab import rom
from patch_ppc import PPC

SOURCE = "EID_RENZOKU"
KEYS = tuple(f"EID_RENZOK{i}" for i in range(1, 4))
FIRST_VARIANT = 9  # ranged weapon effects occupy 1–4 and 5–8
DATA, DATA_END = 0x817DBF68, 0x817DC000
VARIANT, VARIANT_END = 0x817E307C, 0x817E3100
CHECK, PUBLISH, REGISTRY_END = 0x817E352C, 0x817E3534, 0x817E35C0
PACK, PACK_END = 0x817E3F84, 0x817E4000
COLOR, COLOR_END = 0x817E60BC, 0x817E6190
# RGB565 peaks for the colored parts, with neutral cores kept as authored.
PALETTES = ((31, 38, 12), (18, 63, 15), (16, 48, 31))


@lru_cache(maxsize=1)
def source_layout():
    disc = Gcz(rom.WIDE)
    try:
        entries = {name: (offset, size) for name, offset, size in files(disc)}
        raw = disc.read(*entries["FE8Effect.bin"])
        sections, reference, _ = metadata(raw)
        table = sections["EffectData"]
        (count,) = struct.unpack_from(">I", raw, table)
        records = {reference(pos): pos for pos in range(table + 4, table + 4 + 12 * count, 12)}
        assert raw[records[SOURCE] + 4 : records[SOURCE] + 12] == bytes.fromhex("0400050000000000")
        assert all(key not in records for key in KEYS)
        pack = decompress(disc.read(*entries[f"yme/{SOURCE}.cmp"]))
        assert pack[:8] == b"pack\x00\x04\x00\x00"
        names = []
        for i, suffix in enumerate((".g", ".ga", ".gs", ".tpl")):
            name, _, _ = struct.unpack_from(">3I", pack, 12 + 16 * i)
            assert pack[name:].split(b"\0", 1)[0] == (SOURCE + suffix).encode()
            names.append(name)
        texture = struct.unpack_from(">I", pack, 64)[0]
        assert struct.unpack_from(">3I", pack, texture) == (0x0020AF30, 4, 12)
        start = end = 192
        for i in range(4):
            header, palette = struct.unpack_from(">2I", pack, texture + 12 + 8 * i)
            height, width, fmt, offset = struct.unpack_from(">2H2I", pack, texture + header)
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
    records = DATA + len(raw)
    for key in keys:
        raw.extend(struct.pack(">3I", key, 0x04000500, 0))
    prefix = DATA + len(raw)
    raw.extend(b"yme/eid_renzok\0")
    dvd = DATA + len(raw)
    raw.extend(b"yme/eid_renzoku.cmp\0")
    palettes = DATA + len(raw)
    raw.extend(bytes(value for color in PALETTES for value in (*color, 0)))
    raw.extend(bytes(-len(raw) % 4))
    assert DATA + len(raw) <= DATA_END
    return raw, keys, records, prefix, dvd, palettes


def build(block, decline):
    raw, _, records, prefix, _, palettes = resources()
    words = {DATA + 4 * i: value for i, (value,) in enumerate(struct.iter_unpack(">I", raw))}

    c = PPC(VARIANT, VARIANT_END)
    c.load_address(8, prefix)
    c.label("compare")
    c.lbz(5, 8, 0)
    c.cmp(5, 0)
    c.j(0x41820000, "ordinal")
    c.lbz(6, 3, 0)
    c.cmpw(5, 6)
    c.j(0x40820000, "no")
    c.addi(3, 3, 1)
    c.addi(8, 8, 1)
    c.jmp("compare")
    c.label("ordinal")
    c.lbz(7, 3, 0)
    c.addi(7, 7, -ord("1"))
    c.d(10, 0, 7, len(KEYS) - 1)  # cmplwi
    c.j(0x41810000, "no")
    c.addi(8, 8, 1 + len("yme/" + SOURCE))
    c.label("extension")
    c.d(35, 6, 3, 1)  # lbzu
    c.lbz(5, 8, 0)
    c.cmpw(5, 6)
    c.j(0x40820000, "no")
    c.addi(8, 8, 1)
    c.cmp(5, 0)
    c.j(0x40820000, "extension")
    c.addi(3, 7, FIRST_VARIANT)
    c.e(0x4E800020)
    c.label("no")
    c.li(3, 0)
    c.e(0x4E800020)
    words.update(c.finish())

    c = PPC(CHECK, REGISTRY_END)
    c.li(3, 0)
    c.jmp("iterate")
    assert c.pc == PUBLISH
    c.li(3, 1)
    c.label("iterate")
    c.enter(29)
    c.mr(29, 3)
    c.load_address(31, records)
    c.li(30, len(KEYS))
    c.label("record")
    c.lwz(3, 31, 0)
    c.cmp(29, 0)
    c.j(0x41820000, "verify")
    c.mr(4, 31)
    c.call(REGISTER)
    c.jmp("next")
    c.label("verify")
    c.call(LOOKUP)
    c.cmp(3, 0)
    c.j(0x40820000, "done")
    c.label("next")
    c.addi(31, 31, 12)
    c.d(13, 30, 30, -1)
    c.j(0x40820000, "record")
    c.li(3, 0)
    c.label("done")
    c.leave(29)
    words.update(c.finish())

    size, names, texture, blocks = source_layout()
    c = PPC(PACK, PACK_END)
    c.load_address(4, size)
    c.cmpw(29, 4)
    c.j(0x40820000, "decline")
    c.addi(7, 3, ord("1") - FIRST_VARIANT)
    for name in names:
        c.stb(7, 30, name + len(SOURCE) - 1)
    c.addi(28, 30, texture)
    c.li(27, blocks)
    c.load_address(11, palettes)
    c.addi(3, 3, -FIRST_VARIANT)
    c.slwi(3, 3, 2)
    c.add(11, 11, 3)
    for register, offset in ((9, 0), (10, 1), (11, 2)):
        c.lbz(register, 11, offset)
    c.li(7, 1)  # Select chromatic endpoints in the shared CMPR loop.
    c.load_address(24, 0x55555555)
    c.tail(block)
    c.label("decline")
    c.tail(decline)
    words.update(c.finish())

    c = PPC(COLOR, COLOR_END)
    c.cmp(7, 0)
    c.j(0x41820000, "color")
    # The stock effect uses cyan-green edges around neutral highlights.
    # Compare both channels in five-bit units. Keep neutral and warm endpoints.
    c.srwi(5, 3, 11)
    c.srwi(6, 3, 6)
    c.andi(6, 6, 31)
    c.addi(5, 5, 3)
    c.cmpw(6, 5)
    c.e(0x4C810020)  # blelr
    c.label("color")
    c.andi(4, 3, 31)
    c.srwi(3, 3, 6)
    c.andi(3, 3, 31)
    c.add(4, 3, 4)
    for channel, out, shift in ((9, 5, 11), (10, 6, 5), (11, 3, 0)):
        c.x(235, out, 4, channel)  # mullw
        c.srwi(out, out, 6)
        if shift:
            c.slwi(out, out, shift)
    c.add(3, 3, 5)
    c.add(3, 3, 6)
    c.e(0x4E800020)
    words.update(c.finish())
    return words
