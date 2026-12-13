"""A private green copy of the native Barrier staff effect."""

from functools import lru_cache
import struct

from fe9_boss_audit import Gcz, files, metadata
from laguz_assets import decompress
from laguz_item_extension_init_probe import LOOKUP, REGISTER
from laguz_transform_lab import rom
from patch_ppc import PPC

SOURCE, KEY = "EID_MSHIELD", "EID_WINGGRD"
SOURCE_RECORD = 0x00200500
ID = 17
DATA, VARIANT, PACK, BLEND = 0x817D4700, 0x817D4800, 0x817D4880, 0x817D49C0
DVD_PATH, PACK_DISPATCH = 0x817D4848, 0x817D4868
VERIFY, PUBLISH, END = 0x817D4B00, 0x817D4B60, 0x817D4BC0
RECORD, PATH, ALIAS, LAYERS = DATA + 16, DATA + 28, DATA + 56, DATA + 84
PALETTES = ((4, 32, 8), (12, 32, 18), (18, 32, 5), (7, 32, 19), (12, 32, 7))
EQ, NE, LE = 0x41820000, 0x40820000, 0x40810000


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
        assert struct.unpack_from(">II", raw, rows[SOURCE] + 4) == (SOURCE_RECORD, 0)
        assert KEY not in rows and f"yme/{KEY}.cmp" not in entries
        pack = decompress(disc.read(*entries[f"yme/{SOURCE}.cmp"]))
        assert pack[:8] == b"pack\x00\x04\x00\x00"
        names = []
        for i, suffix in enumerate((".g", ".ga", ".gs", ".tpl")):
            name, start, length = struct.unpack_from(">III", pack, 12 + 16 * i)
            assert pack[name:].split(b"\0", 1)[0] == (SOURCE + suffix).encode()
            assert start + length <= len(pack)
            names.append(name)
        assert start + length == len(pack)
        assert struct.unpack_from(">III", pack, start) == (0x0020AF30, len(PALETTES), 12)
        layers, end = [], 256
        for i in range(len(PALETTES)):
            header, palette = struct.unpack_from(">II", pack, start + 12 + 8 * i)
            height, width, fmt, address = struct.unpack_from(">HHII", pack, start + header)
            assert (palette, fmt, address) == (0, 5, end)  # RGB5A3, untinted alpha
            assert height % 4 == width % 4 == 0
            layers.append((start + address, width * height))
            end += 2 * width * height
        assert end == length
        return len(pack), tuple(names), tuple(layers)
    finally:
        disc.f.close()


def build(resume_pack, *, publish_more=None):
    import fear_effect_assets as fear

    def string(address, value, limit):
        data = (value.encode() + b"\0").ljust(limit - address, b"\0")
        assert address + len(data) == limit
        return {address + i * 4: word for i, (word,) in enumerate(struct.iter_unpack(">I", data))}

    size, names, layers = source_layout()
    assert len(SOURCE) == len(KEY)
    words = string(DATA, KEY, RECORD)
    words.update({RECORD: DATA, RECORD + 4: SOURCE_RECORD, RECORD + 8: 0})
    words.update(string(PATH, f"yme/{SOURCE.lower()}.cmp", ALIAS))
    words.update(string(ALIAS, f"yme/{KEY.lower()}.cmp", LAYERS))
    for i, ((start, count), peaks) in enumerate(zip(layers, PALETTES, strict=True)):
        address = LAYERS + i * 12
        words.update(
            {address: start, address + 4: count, address + 8: int.from_bytes(bytes((*peaks, 0)), "big")}
        )
    assert max(words) < VARIANT

    c = PPC(VARIANT, DVD_PATH)
    c.mr(5, 3)
    c.load_address(8, ALIAS)
    c.label("byte")
    c.lbz(6, 8, 0)
    c.lbz(7, 5, 0)
    c.cmpw(6, 7)
    c.j(NE, "other")
    c.cmp(6, 0)
    c.j(EQ, "match")
    c.addi(8, 8, 1)
    c.addi(5, 5, 1)
    c.jmp("byte")
    c.label("match")
    c.li(3, ID)
    c.e(0x4E800020)
    c.label("other")
    c.tail(fear.VARIANT)
    words.update(c.finish())

    c = PPC(DVD_PATH, PACK_DISPATCH)
    c.cmp(3, ID)
    c.load_address(3, PATH)
    c.e(0x4D820020)  # beqlr
    c.load_address(3, fear.PATH)
    c.e(0x4E800020)
    words.update(c.finish())

    c = PPC(PACK_DISPATCH, PACK)
    c.cmp(3, ID)
    c.j(EQ, "wing")
    c.tail(fear.PACK)
    c.label("wing")
    c.tail(PACK)
    words.update(c.finish())

    c = PPC(PACK, BLEND)
    c.load_address(4, size)
    c.cmpw(29, 4)
    c.j(NE, "done")
    c.lwz(4, 30, names[0] + 4)
    c.load_address(6, int.from_bytes(SOURCE[4:8].encode(), "big"))
    c.cmpw(4, 6)
    c.j(NE, "done")
    # All four members retain their geometry, animation and native flags.
    for offset, char in enumerate(KEY.encode()[4:], 4):
        c.li(6, char)
        for name in names:
            c.stb(6, 30, name + offset)
    c.load_address(25, LAYERS)
    c.li(26, len(PALETTES))
    c.label("layer")
    c.lwz(28, 25, 0)
    c.add(28, 30, 28)
    c.lwz(27, 25, 4)
    for i in range(3):
        c.lbz(9 + i, 25, 8 + i)
    c.label("pixel")
    c.lhz(3, 28, 0)
    c.call(BLEND)
    c.d(44, 3, 28, 0)
    c.addi(28, 28, 2)
    c.d(13, 27, 27, -1)
    c.j(NE, "pixel")
    c.addi(25, 25, 12)
    c.d(13, 26, 26, -1)
    c.j(NE, "layer")
    c.mr(3, 30)
    c.mr(4, 29)
    c.call(0x801FFA38)
    c.label("done")
    c.tail(resume_pack)
    words.update(c.finish())

    c = PPC(BLEND, VERIFY)
    c.andi(0, 3, 0x8000)
    c.j(EQ, "alpha")
    for label, channel_bits, alpha in (("opaque", 5, 0x8000), ("alpha", 4, 0x7000)):
        c.label(label)
        mask = (1 << channel_bits) - 1
        # Keep each texel's neutral component and peak intensity. Remap only
        # the color range, so white highlights and subtle gradients survive.
        c.srwi(4, 3, 2 * channel_bits)
        c.andi(4, 4, mask)
        c.srwi(5, 3, channel_bits)
        c.andi(5, 5, mask)
        c.andi(6, 3, mask)
        c.mr(7, 4)
        for other in (5, 6):
            c.cmpw(other, 4)
            c.j(LE, f"{label}_max_{other}")
            c.mr(4, other)
            c.label(f"{label}_max_{other}")
            c.cmpw(7, other)
            c.j(LE, f"{label}_min_{other}")
            c.mr(7, other)
            c.label(f"{label}_min_{other}")
        c.sub(4, 4, 7)
        c.andi(3, 3, alpha)
        for i, peak in enumerate((9, 10, 11)):
            c.x(235, 5, 4, peak)  # mullw r5,r4,peak
            c.addi(5, 5, 16)
            c.srwi(5, 5, 5)
            c.add(5, 5, 7)
            if i < 2:
                c.slwi(5, 5, (2 - i) * channel_bits)
            c.add(3, 3, 5)
        c.e(0x4E800020)
    words.update(c.finish())

    c = PPC(VERIFY, PUBLISH)
    c.enter()
    c.call(fear.VERIFY)
    c.cmp(3, 0)
    c.j(NE, "verified")
    c.load_address(3, DATA)
    c.call(LOOKUP)
    c.label("verified")
    c.leave()
    words.update(c.finish())

    c = PPC(PUBLISH, END)
    c.enter()
    c.call(fear.PUBLISH)
    if publish_more is not None:
        c.call(publish_more)
    c.load_address(3, DATA)
    c.load_address(4, RECORD)
    c.leave(returns=False)
    c.tail(REGISTER)
    words.update(c.finish())
    return words
