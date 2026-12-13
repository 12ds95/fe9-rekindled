"""Private native choreography with an original Fear vortex texture."""

from functools import lru_cache
import struct

from fe9_boss_audit import Gcz, files, metadata
from laguz_assets import decompress, unpack
from laguz_item_extension_init_probe import LOOKUP, REGISTER
from laguz_transform_lab import rom
from patch_ppc import PPC
import fear_vortex_texture as vortex

FIRST_VARIANT = 15
BOSS_VARIANT = FIRST_VARIANT + 1
KEY_ADDRESS = 0x817D3460
BOSS_KEY_ADDRESS, BOSS_TEXTURE = 0x817D34B0, 0x817D3040
REGISTRY, VARIANT, PACK = 0x817D3AC0, 0x817D3B20, 0x817D3BA0
VERIFY, PUBLISH = 0x817D3D80, 0x817D3DB8
SOURCE, KEY = "EID_CURSESONG", "EID_FEARWAVES"
BOSS_KEY = "EID_FEARBLAZE"
KEYS = (KEY, BOSS_KEY)
RECORD = KEY_ADDRESS + 16
PATH = RECORD + 12
ALIAS_PATH = PATH + 24
BOSS_ALIAS_PATH = BOSS_KEY_ADDRESS + 28
NE, EQ = 0x40820000, 0x41820000


@lru_cache(maxsize=1)
def source_layout():
    disc = Gcz(rom.WIDE)
    try:
        entries = {name: (offset, size) for name, offset, size in files(disc)}
        data = disc.read(*entries["FE8Effect.bin"])
        sections, reference, _ = metadata(data)
        table = sections["EffectData"]
        rows = {
            reference(a): a
            for a in range(table + 4, table + 4 + 12 * struct.unpack_from(">I", data, table)[0], 12)
        }
        assert data[rows[SOURCE] + 4 : rows[SOURCE] + 12] == bytes.fromhex("0414050000000000")
        assert all(key not in rows for key in KEYS)
        pack = decompress(disc.read(*entries[f"yme/{SOURCE}.cmp"]))
        members = unpack(pack)
        texture = struct.unpack_from(">I", pack, 64)[0]
        names = tuple(struct.unpack_from(">I", pack, 12 + i * 16)[0] for i in range(4))
        assert tuple(members) == tuple(SOURCE + suffix for suffix in (".g", ".ga", ".gs", ".tpl"))
        tpl = members[SOURCE + ".tpl"]
        assert len(pack) == 57856 and texture == 0xBB40 and len(tpl) == 9920
        assert struct.unpack_from(">III", tpl) == (0x0020AF30, 4, 12)
        for index, expected in enumerate((192, 8384, 8896, 9408)):
            header, palette = struct.unpack_from(">II", tpl, 12 + 8 * index)
            assert header == 44 + 36 * index and palette == 0
            assert struct.unpack_from(">II", tpl, header + 4) == (14, expected)
        return len(pack), names, texture + 192
    finally:
        disc.f.close()


def build(decline, fallback):
    import bird_wrath_assets as bird

    def record(key, address):
        return key.encode().ljust(16, b"\0") + struct.pack(">III", address, 0x04000500, 0)

    def path(key):
        return f"yme/{key.lower()}.cmp\0".encode()

    raw = record(KEY, KEY_ADDRESS) + path(SOURCE).ljust(24, b"\0") + path(KEY)
    data_blocks = (
        (KEY_ADDRESS, raw),
        (BOSS_KEY_ADDRESS, record(BOSS_KEY, BOSS_KEY_ADDRESS) + path(BOSS_KEY)),
        (vortex.TEXTURE, vortex.data()),
        (BOSS_TEXTURE, vortex.data(vortex.BOSS_CRIMSON_COLORS, boss=True)),
    )
    words = {}
    for address, data in data_blocks:
        data += bytes(-len(data) % 4)
        words.update({address + i * 4: value for i, (value,) in enumerate(struct.iter_unpack(">I", data))})
    c = PPC(REGISTRY, VARIANT)
    for address, suffix in ((KEY_ADDRESS, ""), (BOSS_KEY_ADDRESS, "_boss")):
        for label, native in (("check", LOOKUP), ("publish", REGISTER)):
            c.label(label + suffix)
            c.load_address(3, address)
            c.load_address(4, address + 16)
            c.tail(native)
    labels = c.labels
    words.update(c.finish())

    c = PPC(VARIANT, PACK)
    c.mr(12, 3)
    c.li(7, FIRST_VARIANT)
    c.load_address(8, ALIAS_PATH)
    c.label("byte")
    c.lbz(5, 8, 0)
    c.lbz(6, 3, 0)
    c.cmpw(5, 6)
    c.j(NE, "mismatch")
    c.cmp(5, 0)
    c.j(EQ, "match")
    c.addi(3, 3, 1)
    c.addi(8, 8, 1)
    c.jmp("byte")
    c.label("match")
    c.mr(3, 7)
    c.e(0x4E800020)
    c.label("mismatch")
    c.cmp(7, BOSS_VARIANT)
    c.j(EQ, "fallback")
    c.li(7, BOSS_VARIANT)
    c.load_address(8, BOSS_ALIAS_PATH)
    c.mr(3, 12)
    c.jmp("byte")
    c.label("fallback")
    c.mr(3, 12)
    c.tail(fallback)
    words.update(c.finish())

    c = PPC(PACK, 0x817D3D80)
    size, names, texture = source_layout()
    c.load_address(4, size)
    c.cmpw(29, 4)
    c.j(NE, "decline")
    c.cmp(3, BOSS_VARIANT)
    c.load_address(25, KEY_ADDRESS)
    c.load_address(24, vortex.TEXTURE)
    c.j(NE, "rename")
    c.load_address(25, BOSS_KEY_ADDRESS)
    c.load_address(24, BOSS_TEXTURE)
    c.label("rename")
    assert len(SOURCE) == len(KEY) == len(BOSS_KEY)
    for offset in range(4, len(KEY)):
        c.lbz(6, 25, offset)
        for name in names:
            c.stb(6, 30, name + offset)
    c.load_address(28, texture - 192)
    c.add(28, 30, 28)
    # Replace the main plane and suppress the three detached point sprites.
    # The procedural CI4 vortex carries its own soft outer wisps.
    palette_header, palette_offset = 0x320, 0x340
    for offset, value in (
        (16, palette_header),
        (44, 0x00200020),
        (48, 8),
        (palette_header, 0x00100000),
        (palette_header + 4, 2),
        (palette_header + 8, palette_offset),
    ):
        c.load_address(4, value)
        c.stw(4, 28, offset)
    c.addi(3, 28, 192)
    c.mr(4, 24)
    c.li(5, 512)
    c.call(0x800054F4)  # Native memcpy.
    c.addi(3, 28, palette_offset)
    c.addi(4, 24, vortex.PALETTE - vortex.TEXTURE)
    c.li(5, 32)
    c.call(0x800054F4)
    particle_offset = 0x360
    c.addi(3, 28, particle_offset)
    c.li(4, 0)  # CI4 palette index 0 is transparent.
    c.li(5, 32)
    c.call(0x80006298)  # Native memset.
    for offsets, value in (
        ((24, 32, 40), palette_header),
        ((80, 116, 152), 0x00080008),
        ((84, 120, 156), 8),
        ((88, 124, 160), particle_offset),
    ):
        if value < 0x8000:
            c.li(4, value)
        else:
            c.load_address(4, value)
        for offset in offsets:
            c.stw(4, 28, offset)
    c.mr(3, 30)
    c.mr(4, 29)
    c.call(0x801FFA38)  # Flush the cloned archive before native publication.
    c.label("decline")
    c.tail(decline)
    labels.update(c.labels)
    words.update(c.finish())

    c = PPC(VERIFY, 0x817D3E00)
    c.enter()
    c.call(bird.VERIFY)
    c.cmp(3, 0)
    c.j(NE, "checked")
    c.call(labels["check"])
    c.cmp(3, 0)
    c.j(NE, "checked")
    c.call(labels["check_boss"])
    c.label("checked")
    c.leave()
    assert c.pc == PUBLISH
    c.enter()
    c.call(bird.PUBLISH)
    c.call(labels["publish"])
    c.leave(returns=False)
    c.tail(labels["publish_boss"])
    words.update(c.finish())
    return words, labels
