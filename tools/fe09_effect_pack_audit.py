"""Inventory native GFEJ01 effect packs and their CMPR alpha coverage."""

from hashlib import sha256
import struct

from laguz_assets import decompress
from laguz_item_reference_audit import files
from rom_patch import Gcz

try:
    import numpy as np
except ImportError:
    np = None

EFFECTS = (
    "BREATHRED",
    "BREATHWHITE",
    "K_BREATHRED",
    "K_BREATHWHITE",
    "BREATHRED_HIT",
    "BREATHWHITE_HIT",
    "BREATHRED_HIT_2D",
    "BREATHWHITE_HIT_2D",
    "K_FIRE2",
    "K_FIRE2_WP",
    "K_FIRE_LONG",
    "FIRE_LONG",
    "FIRE_LONG_2D",
    "K_WIND2",
    "K_WIND2_WP",
    "K_WIND_LONG",
    "WIND_LONG",
    "K_THUNDER2",
    "K_THUNDER2_WP",
    "K_THUNDER_LONG",
    "THUNDER_LONG",
    "THUNDER_LONG_2D",
    "K_LIGHT2",
    "K_LIGHT2_WP",
    "K_LIGHT_LONG",
    "LIGHT_LONG",
    "LIGHT_LONG_2D",
)
EMITTER_MARKER = bytes.fromhex("12345678")


def pack_members(raw):
    assert raw[:4] == b"pack"
    (count,) = struct.unpack_from(">H", raw, 4)
    for _, name, start, size in struct.iter_unpack(">4I", raw[8 : 8 + count * 16]):
        assert 8 + count * 16 <= name < start <= len(raw) - size
        yield raw[name : raw.index(0, name)].decode("ascii"), raw[start : start + size]


def emitter_records(clip):
    records = []
    offset = clip.find(EMITTER_MARKER)
    while offset != -1:
        if offset % 4 == 0 and len(clip) - offset >= 0x38:
            count, _, _, tracks, keys = struct.unpack_from(">5I", clip, offset + 0x24)
            if count and offset + 0x38 <= tracks < keys <= len(clip):
                records.append({"offset": offset, "record_count": count})
        offset = clip.find(EMITTER_MARKER, offset + 1)
    return records


def cmpr_coverage(texture, width, height):
    if np is not None:
        return cmpr_coverage_array(texture, width, height)
    transparent = 0
    black = 0
    alpha_bounds = None
    rgb_bounds = None
    blocks = iter(struct.iter_unpack(">HHI", texture))

    def include(bounds, x, y):
        if bounds is None:
            return [x, y, x + 1, y + 1]
        left, top, right, bottom = bounds
        return [min(left, x), min(top, y), max(right, x + 1), max(bottom, y + 1)]

    for tile_y in range(0, height, 8):
        for tile_x in range(0, width, 8):
            for block_x, block_y in ((0, 0), (4, 0), (0, 4), (4, 4)):
                first, second, indices = next(blocks)
                # A nonzero RGB565 channel expands to at least 4, so every
                # interpolated CMPR color stays nonzero if either endpoint is.
                both_black = (first | second) == 0
                black_palette = (first == 0, second == 0, both_black, both_black)
                for i in range(16):
                    x, y = tile_x + block_x + i % 4, tile_y + block_y + i // 4
                    if x >= width or y >= height:
                        continue
                    index = (indices >> (30 - 2 * i)) & 3
                    if first <= second and index == 3:
                        transparent += 1
                    else:
                        alpha_bounds = include(alpha_bounds, x, y)
                    if black_palette[index]:
                        black += 1
                    else:
                        rgb_bounds = include(rgb_bounds, x, y)
    return {
        "transparent_texels": transparent,
        "nonzero_alpha_bounds": alpha_bounds,
        "black_texels": black,
        "nonzero_rgb_bounds": rgb_bounds,
    }


def texture_records(tpl):
    magic, count, table = struct.unpack_from(">III", tpl)
    assert magic == 0x0020AF30
    result = []
    for header, _ in struct.iter_unpack(">II", tpl[table : table + count * 8]):
        height, width, fmt, offset = struct.unpack_from(">HHII", tpl, header)
        wrap_s, wrap_t, min_filter, mag_filter = struct.unpack_from(">4I", tpl, header + 12)
        texture = {
            "size": [width, height],
            "format": fmt,
            "wrap": [wrap_s, wrap_t],
            "filter": [min_filter, mag_filter],
        }
        if fmt == 14:
            size = ((width + 7) // 8) * ((height + 7) // 8) * 32
            assert offset + size <= len(tpl)
            texture.update(cmpr_coverage(tpl[offset : offset + size], width, height))
        if fmt == 5:
            size = ((width + 3) // 4) * ((height + 3) // 4) * 32
            assert offset + size <= len(tpl)
            texture.update(rgb5a3_coverage(tpl[offset : offset + size], width, height))
        result.append(texture)
    return result


def rgb5a3_coverage(texture, width, height):
    if np is not None:
        pixels = np.frombuffer(texture, dtype=">u2").reshape((height + 3) // 4, (width + 3) // 4, 4, 4)
        pixels = pixels.transpose(0, 2, 1, 3).reshape((height + 3) // 4 * 4, (width + 3) // 4 * 4)
        pixels = pixels[:height, :width]
        return mask_coverage(pixels & 0xF000 != 0, pixels & np.where(pixels & 0x8000, 0x7FFF, 0xFFF) != 0)
    transparent = black = 0
    left, top, right, bottom = width, height, 0, 0
    rgb_left, rgb_top, rgb_right, rgb_bottom = width, height, 0, 0
    pixels = iter(struct.iter_unpack(">H", texture))
    for tile_y in range(0, height, 4):
        for tile_x in range(0, width, 4):
            for i in range(16):
                (value,) = next(pixels)
                x, y = tile_x + i % 4, tile_y + i // 4
                if x >= width or y >= height:
                    continue
                if value & 0xF000:
                    left, top = min(left, x), min(top, y)
                    right, bottom = max(right, x + 1), max(bottom, y + 1)
                else:
                    transparent += 1
                mask = 0x7FFF if value & 0x8000 else 0xFFF
                if value & mask:
                    rgb_left, rgb_top = min(rgb_left, x), min(rgb_top, y)
                    rgb_right, rgb_bottom = max(rgb_right, x + 1), max(rgb_bottom, y + 1)
                else:
                    black += 1
    return {
        "transparent_texels": transparent,
        "black_texels": black,
        "nonzero_alpha_bounds": [left, top, right, bottom] if right else None,
        "nonzero_rgb_bounds": [rgb_left, rgb_top, rgb_right, rgb_bottom] if rgb_right else None,
    }


def cmpr_coverage_array(texture, width, height):
    block = np.dtype([("first", ">u2"), ("second", ">u2"), ("indices", ">u4")])
    encoded = np.frombuffer(texture, dtype=block)
    first = encoded["first"][:, None]
    second = encoded["second"][:, None]
    selectors = (encoded["indices"][:, None] >> np.arange(30, -1, -2, dtype=np.uint32)) & 3
    alpha = (first > second) | (selectors != 3)
    rgb = np.where(selectors == 0, first != 0, np.where(selectors == 1, second != 0, (first | second) != 0))
    tiles_y, tiles_x = (height + 7) // 8, (width + 7) // 8

    def untile(values):
        blocks = values.reshape(tiles_y, tiles_x, 2, 2, 4, 4)
        return blocks.transpose(0, 2, 4, 1, 3, 5).reshape(tiles_y * 8, tiles_x * 8)[:height, :width]

    return mask_coverage(untile(alpha), untile(rgb))


def mask_coverage(alpha, rgb):
    def bounds(mask):
        y, x = np.nonzero(mask)
        if x.size:
            return [int(x.min()), int(y.min()), int(x.max()) + 1, int(y.max()) + 1]
        return None

    return {
        "transparent_texels": int(alpha.size - np.count_nonzero(alpha)),
        "black_texels": int(rgb.size - np.count_nonzero(rgb)),
        "nonzero_alpha_bounds": bounds(alpha),
        "nonzero_rgb_bounds": bounds(rgb),
    }


def audit(path):
    disc = Gcz(path)
    try:
        assert disc.read(0, 6) == b"GFEJ01"
        index = {name: (offset, size) for name, offset, size in files(disc)}
        result = {}
        for effect in EFFECTS:
            name = f"EID_{effect}"
            raw = index.get(f"yme/{name}.cmp")
            if raw is None:
                continue
            pack = dict(pack_members(decompress(disc.read(*raw))))
            result[name] = {
                "members": {key: len(value) for key, value in pack.items()},
                "geometry_sha256": sha256(pack[f"{name}.g"]).hexdigest(),
                "emitter_records": emitter_records(pack[f"{name}.ga"]),
                "textures": texture_records(pack[f"{name}.tpl"]),
            }
        return result
    finally:
        disc.f.close()
