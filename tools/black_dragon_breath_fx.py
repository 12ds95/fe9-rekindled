"""Private charcoal texture variants of the native dragon breath projectiles."""

from dataclasses import dataclass
import struct

from fe9_boss_audit import files
from black_dragon_breath_clip import KEY, TRACK
from laguz_assets import decompress
from laguz_transform_lab import branch, rom
from patch_ppc import PPC
import wing_guard_assets as wing

SOURCE, ALIAS = "EID_BREATHWHITE", "EID_BREATHSMOKE"
FULL_SOURCE, FULL_ALIAS = "EID_K_BREATHWHITE", "EID_K_BREATHSMOKE"
NATIVE_EFFECT, EFFECT_SITE = 0x8005449C, 0x8009744C
VARIANT = wing.ID + 1
EQ, NE = 0x41820000, 0x40820000


@dataclass(frozen=True)
class TextureVariant:
    pack_size: int
    names: tuple[int, ...]
    texture: int
    data: bytes
    near_plume: tuple[int, bytes] | None = None


def full_overlay(variant):
    """Rename the loaded full-battle pack before publishing its members."""
    assert variant.near_plume is not None
    return [(offset, FULL_ALIAS.encode()) for offset in variant.names] + [
        (variant.texture, variant.data),
        variant.near_plume,
    ]


def near_plume_keys(clip):
    """Shape the stock sprites into a plume that widens away from the muzzle."""
    emitter = struct.unpack_from(">I", clip, 0x50)[0]
    (magic,) = struct.unpack_from(">I", clip, emitter)
    count, _, _, table, keys = struct.unpack_from(">5I", clip, emitter + 0x24)
    assert magic == 0x12345678 and count == 741
    assert keys - table == count * 7 * TRACK.size
    result = bytearray(clip[keys:])
    # Keep the stock interval between births. Distribute each set of births
    # along the shot axis so small sprites link the muzzle to the wider cloud.
    lanes = (
        (0.035, 0.22),
        (0.14, 0.30),
        (0.27, 0.38),
        (0.42, 0.48),
        (0.58, 0.59),
        (0.74, 0.70),
        (0.89, 0.80),
        (1, 0.88),
    )
    opacity = (1.8, 1.55, 1.25, 1.0, 0.9, 0.85, 0.8, 0.8)
    for particle in range(count):
        lane = particle % len(lanes)
        depth, width = lanes[lane]
        for track_index, axis, factor in (
            (0, 0, width),
            (1, 1, width),
            (2, 2, depth),
            (3, 8, width),
            (4, 9, width),
            (5, 4, opacity[lane]),
        ):
            offset = table + (particle * 7 + track_index) * TRACK.size
            channel, precision, _, _, length, first = TRACK.unpack_from(clip, offset)
            assert channel == axis
            for index in range(first, first + length):
                offset = index * KEY.size
                frame, value = KEY.unpack_from(result, offset)
                changed = round(factor * value)
                if axis == 4:
                    changed = min(changed, 1 << precision)
                KEY.pack_into(result, offset, frame, changed)
    return keys, bytes(result)


def full_weapon_override(archive):
    """Find the effect ID in the full-battle white breath weapon descriptor."""
    assert archive[:4] == b"pack"
    count = struct.unpack_from(">H", archive, 4)[0]
    for _, name, offset, size in struct.iter_unpack(">4I", archive[8 : 8 + count * 16]):
        if archive[name : archive.index(0, name)] == b"xwp/WHITEBREATH.dbx":
            field = b"effectId\t" + FULL_SOURCE.encode()
            payload = archive[offset : offset + size]
            assert payload.count(field) == 1
            return offset + payload.index(field) + len(b"effectId\t")
    raise ValueError("Missing full-battle breath weapon descriptor")


def charcoal(endpoint):
    red, green, blue = endpoint >> 11, (endpoint >> 5) & 63, endpoint & 31
    intensity = (2 * red * 54 + green * 183 + 2 * blue * 19) / (63 * 256)
    # Keep the luminous center separable from the dim outer wisps.
    red = round(intensity * 9)
    green = round(intensity * 17)
    blue = round(intensity * 11)
    return (red << 11) | (green << 5) | blue


def recolor_block(block, palette=charcoal):
    first, second, selectors = struct.unpack(">HHI", block)
    a, b = palette(first), palette(second)
    # CMPR's endpoint comparison also encodes transparency. Keep its mode and
    # remap selectors if the two endpoints have to trade places.
    if first > second:
        if a < b:
            a, b = b, a
            selectors ^= 0x55555555
        elif a == b:
            a += 1
    elif a > b:
        a, b = b, a
        selectors ^= (~(selectors >> 1)) & 0x55555555
    return struct.pack(">HHI", a, b, selectors)


def load(disc, *, full=False):
    source = FULL_SOURCE if full else SOURCE
    entry = next((offset, size) for name, offset, size in files(disc) if name == f"yme/{source}.cmp")
    pack = decompress(disc.read(*entry))
    assert pack[:8] == b"pack\0\x04\0\0"
    names = []
    near_plume = None
    for index, suffix in enumerate((".g", ".ga", ".gs", ".tpl")):
        mode, name, start, size = struct.unpack_from(">4I", pack, 8 + index * 16)
        assert mode == (not full and index == 2)
        assert pack[name:].split(b"\0", 1)[0] == (source + suffix).encode()
        names.append(name)
        if full and suffix == ".ga":
            first, keys = near_plume_keys(pack[start : start + size])
            near_plume = start + first, keys
    assert start + size == len(pack)
    tpl = pack[start : start + size]
    count, first = (1, 64) if full else (2, 128)
    assert struct.unpack_from(">III", tpl) == (0x0020AF30, count, 12)
    end = first
    for i in range(count):
        header, palette = struct.unpack_from(">II", tpl, 12 + 8 * i)
        height, width, fmt, texture = struct.unpack_from(">HHII", tpl, header)
        assert (palette, fmt, texture, width % 8, height % 8) == (0, 14, end, 0, 0)
        end += width * height // 2
    assert end == len(tpl)
    payload = b"".join(recolor_block(tpl[i : i + 8]) for i in range(first, end, 8))
    return TextureVariant(len(pack), tuple(names), start + first, payload, near_plume)


def build(entry, texture_data, status, variant):
    """Add a cache alias without replacing the white pack or its consumers."""
    from black_dragon_map_lab import BLACK_DRAGON

    key, record, virtual_path, disc_path = status + 4, status + 20, status + 32, status + 56
    assert len(SOURCE) == len(ALIAS) == 15
    data = (
        bytes(4)
        + ALIAS.encode()
        + b"\0"
        + struct.pack(">III", key, 0x04000500, 0)
        + f"yme/{ALIAS.lower()}.cmp".encode()
        + b"\0"
        + f"yme/{SOURCE.lower()}.cmp".encode()
        + b"\0"
    )
    assert len(data) == 80
    code = PPC(entry, entry + 0x1C0)
    code.label("projectile")
    # r3 points at the battle copy, while r30 is the original map emitter.
    code.lwz(11, 30, 0x18C)
    code.lhz(11, 11, 0x38)
    code.cmp(11, BLACK_DRAGON)
    code.j(NE, "native_weapon")
    code.load_address(3, key)
    code.e(0x4E800020)
    code.label("native_weapon")
    code.tail(NATIVE_EFFECT)

    code.label("variant")
    code.mr(5, 3)
    code.load_address(8, virtual_path)
    code.label("letter")
    code.lbz(6, 5, 0)
    code.lbz(7, 8, 0)
    code.cmpw(6, 7)
    code.j(NE, "native_variant")
    code.cmp(6, 0)
    code.j(EQ, "matched")
    code.addi(5, 5, 1)
    code.addi(8, 8, 1)
    code.jmp("letter")
    code.label("matched")
    code.li(3, VARIANT)
    code.e(0x4E800020)
    code.label("native_variant")
    code.mr(5, 3)  # first instruction at wing.VARIANT
    code.tail(wing.VARIANT + 4)

    code.label("dvd")
    code.cmp(3, VARIANT)
    code.j(NE, "native_dvd")
    code.load_address(3, disc_path)
    code.e(0x4E800020)
    code.label("native_dvd")
    code.cmp(3, wing.ID)
    code.tail(wing.DVD_PATH + 4)

    code.label("pack")
    code.cmp(3, VARIANT)
    code.j(NE, "native_pack")
    code.load_address(4, variant.pack_size)
    code.cmpw(29, 4)
    code.j(NE, "native_pack")
    for index, char in enumerate(ALIAS.encode()[10:], 10):
        code.li(6, char)
        for name in variant.names:
            code.stb(6, 30, name + index)
    code.load_address(3, variant.texture)
    code.add(3, 30, 3)
    code.load_address(4, texture_data)
    code.li(5, len(variant.data))
    code.call(0x800054F4)  # memcpy
    code.mr(3, 30)
    code.mr(4, 29)
    code.call(0x801FFA38)  # Flush the cloned resource before publication.
    code.load_address(4, status)
    code.stw(30, 4, 0)
    code.li(3, VARIANT)
    code.label("native_pack")
    code.cmp(3, wing.ID)
    code.tail(wing.PACK_DISPATCH + 4)

    hooks = {
        EFFECT_SITE: (
            branch(EFFECT_SITE, NATIVE_EFFECT, True),
            branch(EFFECT_SITE, code.labels["projectile"], True),
        ),
        wing.VARIANT: (0x7C651B78, branch(wing.VARIANT, code.labels["variant"])),
        wing.DVD_PATH: (0x2C030011, branch(wing.DVD_PATH, code.labels["dvd"])),
        wing.PACK_DISPATCH: (0x2C030011, branch(wing.PACK_DISPATCH, code.labels["pack"])),
    }
    assert rom.u32(EFFECT_SITE) == hooks[EFFECT_SITE][0]
    return code.finish(), hooks, data, (key, record)
