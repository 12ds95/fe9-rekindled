"""Silver impact layers for the black dragon's private breath effect."""

from functools import partial
import struct

from black_dragon_breath_fx import TextureVariant, recolor_block
from fe9_boss_audit import files, metadata
from laguz_assets import decompress
from laguz_transform_lab import branch, rom
from patch_ppc import PPC

FULL_HIT = 0x800D0134
MAP_HIT, SPAWN_EFFECT = 0x80098A0C, 0x80052EEC
REGISTER_PACK = 0x8005CCCC
NAMES = (
    ("EID_BREATHWHITE_HIT", "EID_BREATHSMOKE_HIT"),
    ("EID_BREATHWHITE_HIT_2D", "EID_BREATHSMOKE_HIT_2D"),
)
MAP_NAME = ("EID_ATTACK", "EID_SMKIMP")
MAP_CRITICAL_NAME = ("EID_SP_ATTACK", "EID_SMOK_CRIT")
MAP_KEYS = (0x80266ECA, 0x80266EE4)
CRITICAL_TEXTURE = 0x81785000


def silver(endpoint, *, level):
    r, g, b = (endpoint >> 11) / 31, ((endpoint >> 5) & 63) / 63, (endpoint & 31) / 31
    value = (0.21 * r + 0.72 * g + 0.07 * b) * level
    return round(31 * value) << 11 | round(63 * value) << 5 | round(31 * value)


def load(disc, *, map_mode=False):
    """Read both textures and the flags for the native hit-to-overlay link."""
    entries = {name: (offset, size) for name, offset, size in files(disc)}
    table = disc.read(*entries["FE8Effect.bin"])
    sections, reference, _ = metadata(table)
    first = sections["EffectData"]
    (count,) = struct.unpack_from(">I", table, first)
    records = {reference(pos): pos for pos in range(first + 4, first + 4 + 12 * count, 12)}
    assert reference(records[NAMES[0][0]] + 8) == NAMES[1][0]
    result = []
    sources = (
        ((MAP_NAME, (14,) * 4, 0.82), (MAP_CRITICAL_NAME, (14,) * 7 + (5,), 0.82))
        if map_mode
        else ((NAMES[0], (14,) * 2, 0.68), (NAMES[1], (14,), 0.47))
    )
    for (source, alias), formats, level in sources:
        (flags,) = struct.unpack_from(">I", table, records[source] + 4)
        assert len(source) == len(alias) and alias not in records
        pack = decompress(disc.read(*entries[f"yme/{source}.cmp"]))
        assert pack[:8] == b"pack\x00\x04\x00\x00"
        names = []
        for i, suffix in enumerate((".g", ".ga", ".gs", ".tpl")):
            mode, name, start, size = struct.unpack_from(">4I", pack, 8 + 16 * i)
            assert mode == int(map_mode and i == 2)
            assert pack[name : pack.index(0, name)] == (source + suffix).encode()
            names.append(name)
        tpl = pack[start : start + size]
        magic, layers, header = struct.unpack_from(">3I", tpl)
        assert (magic, layers, header, start + size) == (0x0020AF30, len(formats), 12, len(pack))
        payload = bytearray(tpl)
        palette = partial(silver, level=level)
        for i, expected_format in enumerate(formats):
            desc, pal = struct.unpack_from(">II", tpl, header + 8 * i)
            height, width, fmt, pixels = struct.unpack_from(">HHII", tpl, desc)
            assert pal == 0 and fmt == expected_format
            if fmt == 14:
                length = ((width + 7) // 8) * ((height + 7) // 8) * 32
                assert pixels + length <= len(tpl)
                for off in range(pixels, pixels + length, 8):
                    payload[off : off + 8] = recolor_block(tpl[off : off + 8], palette)
            else:
                length = ((width + 3) // 4) * ((height + 3) // 4) * 32
                assert pixels + length <= len(tpl)
                # RGB5A3 has different channel widths in its opaque and alpha modes.
                for off in range(pixels, pixels + length, 2):
                    (color,) = struct.unpack_from(">H", tpl, off)
                    if color & 0x8000:
                        mask, maximum, bits = 0x8000, 31, 5
                    else:
                        mask, maximum, bits = color & 0x7000, 15, 4
                    r, g, b = (color >> (2 * bits)) & maximum, (color >> bits) & maximum, color & maximum
                    gray = round((0.21 * r + 0.72 * g + 0.07 * b) * level)
                    struct.pack_into(">H", payload, off, mask | gray << (2 * bits) | gray << bits | gray)
        result.append((flags, TextureVariant(len(pack), tuple(names), start, bytes(payload))))
    return tuple(result)


def full_hit(entry, clip_state, alias, critical_clip_state=None):
    """Choose silver only when the attacking model is playing the private clip."""
    expected = 0x3884060C
    assert rom.u32(FULL_HIT) == expected
    code = PPC(entry, entry + 0x70)
    code.lwz(11, 31, 0x9C)
    code.cmp(11, 0)
    code.j(0x41820000, "native")
    code.lwz(11, 11, 0xE0)
    code.cmp(11, 0)
    code.j(0x41820000, "native")
    code.lwz(11, 11, 0x44)
    code.cmp(11, 0)
    code.j(0x41820000, "native")
    for address in (clip_state, critical_clip_state):
        if address is not None:
            code.load_address(12, address)
            code.lwz(12, 12, 0)
            code.cmpw(11, 12)
            code.j(0x41820000, "private")
    code.jmp("native")
    code.label("private")
    code.load_address(4, alias)
    code.tail(FULL_HIT + 4)
    code.label("native")
    code.e(expected)
    code.tail(FULL_HIT + 4)
    return code.finish(), (expected, branch(FULL_HIT, entry))


def map_hit(entry, alias, critical_alias):
    """Choose the impact from the weapon in the current strike's source slot."""
    from black_dragon_breath_item import ITEM_ID

    original = branch(MAP_HIT, SPAWN_EFFECT, True)
    assert rom.u32(MAP_HIT) == original
    for key, (source, _) in zip(MAP_KEYS, (MAP_NAME, MAP_CRITICAL_NAME), strict=True):
        assert rom.D[rom.fo(key) : rom.fo(key) + len(source) + 1] == source.encode() + b"\0"
    code = PPC(entry, entry + 0xA0)
    code.load_address(12, MAP_KEYS[0])
    code.cmpw(3, 12)
    code.j(0x41820000, "check_weapon")
    code.load_address(12, MAP_KEYS[1])
    code.cmpw(3, 12)
    code.j(0x40820000, "spawn")
    code.label("check_weapon")
    code.mr(11, 4)
    for offset in (0x38, 0, 0x28C):
        code.cmp(11, 0)
        code.j(0x41820000, "spawn")
        code.lwz(11, 11, offset)
    code.cmp(11, 0)
    code.j(0x41820000, "spawn")
    code.lhz(11, 11, 0x0E)
    code.cmp(11, ITEM_ID)
    code.j(0x40820000, "spawn")
    code.load_address(11, MAP_KEYS[1])
    code.cmpw(12, 11)
    code.j(0x40820000, "normal")
    code.load_address(3, critical_alias)
    code.jmp("spawn")
    code.label("normal")
    code.load_address(3, alias)
    code.label("spawn")
    code.tail(SPAWN_EFFECT)
    return code.finish(), (original, branch(MAP_HIT, entry, True))


def register_packs(entry, variants, *, names, compressed=None):
    """Publish the converted textures only under the private hit paths."""
    assert len(variants) == len(names)
    code = PPC(entry, entry + 0x380)
    for index, (path, *_) in enumerate(variants):
        code.mr(8, 3)
        code.load_address(9, path)
        code.label(f"path_{index}")
        code.lbz(11, 8, 0)
        code.lbz(12, 9, 0)
        code.cmpw(11, 12)
        code.j(0x40820000, f"next_{index}")
        code.cmp(11, 0)
        code.j(0x41820000, f"pack_{index}")
        code.addi(8, 8, 1)
        code.addi(9, 9, 1)
        code.jmp(f"path_{index}")
        code.label(f"next_{index}")
    code.jmp("native")

    for index, ((_, name), (_, alias, texture, witness, variant)) in enumerate(
        zip(names, variants, strict=True)
    ):
        code.label(f"pack_{index}")
        code.lwz(10, 3, 0x3C)
        code.load_address(11, variant.pack_size)
        code.cmpw(10, 11, unsigned=True)
        code.j(0x41800000, "native")
        code.enter(first=30, size=0x30)
        code.mr(31, 3)
        code.lwz(30, 3, 0x38)
        for offset in variant.names:
            code.addi(3, 30, offset)
            code.load_address(4, alias)
            code.li(5, len(name))
            code.call(0x800054F4)
        code.load_address(3, variant.texture)
        code.add(3, 30, 3)
        code.load_address(4, texture)
        code.load_address(5, len(variant.data))
        code.call(compressed[1] if compressed and texture == compressed[0] else 0x800054F4)
        code.mr(3, 30)
        code.load_address(4, variant.pack_size)
        code.call(0x801FFA38)
        code.load_address(12, witness)
        code.stw(30, 12, 0)
        code.mr(3, 31)
        code.leave(first=30, size=0x30, returns=False)
        code.jmp("native")
    code.label("native")
    expected = 0x83DB0038  # lwz r30,0x38(r27), after the native pack prologue.
    assert rom.u32(REGISTER_PACK) == expected
    code.e(expected)
    code.tail(REGISTER_PACK + 4)
    return code.finish(), (expected, branch(REGISTER_PACK, entry))
