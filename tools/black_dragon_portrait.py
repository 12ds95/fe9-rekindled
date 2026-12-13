"""Build the cloaked Kurt portrait from the local FE09 portrait atlas."""

from functools import lru_cache
from struct import pack, pack_into, unpack_from

from laguz_assets import decompress
from laguz_item_reference_audit import files
from laguz_transform_lab import rom
from rom_patch import Gcz


LOAD = 0x8006E19C
SMALL, LARGE = "entrance", "ending"
SIGNATURE = {
    SMALL: {0: 0x0020AF30, 4: 8, 12: 0x480, 0x100: 0x90A58000, 0x104: 0x80008863, 0x108: 0x84429085},
    LARGE: {0: 0x0020AF30, 4: 13, 12: 0x280, 0x100: 0xB12BA4A7, 0x104: 0xA4A8B10B, 0x108: 0x8C43EB5A},
}
PORTRAITS = {
    SMALL: ("KURTHNAGA2", "LETHE2", (192, 128)),
    LARGE: ("L_KURTHNAGA", "L_LETHE2", (232, 296)),
}
HOOD_OPENING = {
    SMALL: (
        (49, 66, 111),
        (57, 66, 112),
        (67, 66, 110),
        (74, 70, 107),
        (81, 75, 104),
        (87, 80, 102),
        (90, 83, 100),
    ),
    LARGE: ((104, 86, 134), (114, 86, 133), (126, 88, 130), (138, 92, 125), (151, 98, 119)),
}
# Follow the lower edge of the two native hood textures in the target atlas.
# The staggered edge lets the hair and face shading follow the drape.
BRIM = {
    SMALL: ((66, 57), (73, 54), (82, 52), (91, 51), (102, 50), (112, 53)),
    LARGE: ((86, 114), (93, 111), (103, 110), (112, 111), (123, 110), (132, 107), (135, 110)),
}
MOUTH = {SMALL: (range(80, 96), range(75, 106)), LARGE: (range(101, 117), range(133, 157))}
ANIMATION_WINDOWS = {
    SMALL: (((80, 75, 96, 107), range(1, 7)),),
    LARGE: (
        ((100, 134, 116, 158), range(1, 7)),
        ((90, 112, 106, 128), range(7, 10)),
        ((111, 112, 127, 128), range(10, 13)),
    ),
}
CLOTH_LEVELS = 24
# The small donor still contains lit skin around its eye and mouth cutouts.
# Kurt's shaded opening is narrower, so those donor pixels fall on the lining.
ENTRANCE_LINING = ((53, 65, 111), (68, 65, 113), (76, 66, 115), (85, 68, 112), (94, 73, 107), (98, 79, 105))
HOOD_ROWS = {SMALL: range(46, 108), LARGE: range(100, 161)}


def color(word):
    if word & 0x8000:
        return (*(255 * ((word >> shift) & 31) // 31 for shift in (10, 5, 0)), 255)
    return (*(17 * ((word >> shift) & 15) for shift in (8, 4, 0)), (word >> 12) * 255 // 7)


def atlas(raw, dimensions):
    texture, palette = unpack_from(">II", raw, 12)
    y, x, image_format, image = unpack_from(">HHII", raw, texture)
    colors, palette_format, table = unpack_from(">H2xII", raw, palette)
    assert (x, y) == dimensions and (image_format, colors, palette_format) == (9, 256, 2)
    return image, tuple(color(w) for w in unpack_from(">256H", raw, table))


def tile(x, y, width):
    return ((y // 4) * (width // 8) + x // 8) * 32 + y % 4 * 8 + x % 8


def in_opening(x, y, opening):
    for (top, left, right), (bottom, next_left, next_right) in zip(opening, opening[1:]):
        if top <= y < bottom:
            step = y - top
            rise = bottom - top
            return (
                left * rise + (next_left - left) * step
                <= x * rise
                <= right * rise + (next_right - right) * step
            )
    return False


def brim_height(x, points):
    for (left, top), (right, bottom) in zip(points, points[1:]):
        if left <= x < right:
            return top + (bottom - top) * (x - left) / (right - left)
    return points[-1][1]


def cloth_color(r, g, b):
    return (r * 54 + g * 183 + b * 19) // 256


def animation_pixels(raw, kind):
    """Pixels occupied in at least one native eye or mouth frame."""
    (table,) = unpack_from(">I", raw, 8)
    covered = set()
    for (left, top, right, bottom), frames in ANIMATION_WINDOWS[kind]:
        for frame in frames:
            texture, palette = unpack_from(">2I", raw, table + 8 * frame)
            height, width, fmt, start = unpack_from(">HHII", raw, texture)
            assert (width, height, fmt) == (right - left, bottom - top, 9)
            count, _, colors = unpack_from(">H2xII", raw, palette)
            opaque = {i for i, word in enumerate(unpack_from(f">{count}H", raw, colors)) if word & 0xF000}
            covered.update(
                (left + x, top + y)
                for y in range(height)
                for x in range(width)
                if raw[start + tile(x, y, width)] in opaque
            )
    return covered


def animated_palette_indexes(raw):
    """Indexes used by the native eye, mouth and other auxiliary textures."""
    count, table = unpack_from(">2I", raw, 4)
    _, portrait_palette = unpack_from(">2I", raw, table)
    used = set()
    for row in range(1, count):
        texture, palette = unpack_from(">2I", raw, table + 8 * row)
        if palette != portrait_palette:
            continue
        height, width, image_format, image = unpack_from(">HHII", raw, texture)
        assert image_format == 9
        used.update(raw[image : image + width * height])
    return used


@lru_cache(maxsize=3)
def changes(kind=SMALL, *, shade=False):
    target, source, dimensions = PORTRAITS[kind]
    width, height = dimensions
    disc = Gcz(rom.WIDE)
    try:
        portraits = {name: (offset, size) for name, offset, size in files(disc) if name.startswith("Face/")}
        kurt = decompress(disc.read(*portraits[f"Face/{target}.cms"]))
        cloak = decompress(disc.read(*portraits[f"Face/{source}.cms"]))
    finally:
        disc.f.close()

    assert all(unpack_from(">I", kurt, offset)[0] == word for offset, word in SIGNATURE[kind].items())
    original, palette = atlas(kurt, dimensions)
    donor, donor_palette = atlas(cloak, dimensions)
    clear = kurt[original]
    assert palette[clear][3] == 0
    mouth_x, mouth_y = MOUTH[kind]
    opening = HOOD_OPENING[kind]
    brim = tuple(brim_height(x, BRIM[kind]) for x in range(width))
    animated = animation_pixels(kurt, kind)

    def face_pixel(x, y):
        return (x in mouth_x and y in mouth_y) or (y >= brim[x] and in_opening(x, y, opening))

    used = animated_palette_indexes(kurt) | {clear}
    used.update(
        kurt[original + tile(x, y, width)] for y in range(height) for x in range(width) if face_pixel(x, y)
    )
    _, palette_header = unpack_from(">2I", kurt, 12)
    (table,) = unpack_from(">I", kurt, palette_header + 8)
    signature_indexes = set()
    for offset in SIGNATURE[kind]:
        if table <= offset < table + 512:
            signature_indexes.update(((offset - table) // 2, (offset - table) // 2 + 1))
    used.update(signature_indexes)
    new_indices = tuple(i for i in range(256) if i not in used)[:CLOTH_LEVELS]
    assert len(new_indices) == CLOTH_LEVELS
    reserved = set(new_indices)
    opaque = tuple((i, rgb[:3]) for i, rgb in enumerate(palette) if rgb[3] == 255 and i not in reserved)

    result = bytearray(kurt)
    for level, index in enumerate(new_indices):
        tone = round(174 * level / (CLOTH_LEVELS - 1))
        r, g, b = (min(31, round(tone * factor / 8)) for factor in (1.21, 0.72, 0.43))
        pack_into(">H", result, table + 2 * index, 0x8000 | r << 10 | g << 5 | b)

    @lru_cache(maxsize=None)
    def nearest(rgb):
        return min(opaque, key=lambda row: sum((a - b) ** 2 for a, b in zip(row[1], rgb)))[0]

    tint = {}
    for i, (r, g, b, a) in enumerate(donor_palette):
        if a < 128:
            tint[i] = clear
            continue
        level = min(CLOTH_LEVELS - 1, round(cloth_color(r, g, b) * (CLOTH_LEVELS - 1) / 174))
        tint[i] = new_indices[level]

    for y in range(height):
        # Bring the large hood up to Kurt's native eyeline, then taper the
        # vertical offset so the full-height portrait still reaches the floor.
        source_y = y + min(27, (height - 1 - y) // 3) if kind == LARGE else y
        for x in range(width):
            off = original + tile(x, y, width)
            if (x in mouth_x and y in mouth_y) or (x, y) in animated:
                continue
            source_x = x if kind == LARGE else x + 2
            depth = y - brim[x]
            if depth >= 0 and in_opening(x, y, opening):
                r, g, b, a = palette[result[off]]
                if not a and kind == SMALL:
                    result[off] = new_indices[3]
                elif a and depth < 5:
                    # The shadow fades across the top of the original hair. Eye
                    # and mouth cutouts remain clear for the native animations.
                    darkness = 0.52 + 0.096 * depth
                    result[off] = nearest(tuple(round(v * darkness) for v in (r, g, b)))
                continue
            if source_x >= width:
                result[off] = clear
                continue
            index = cloak[donor + tile(source_x, source_y, width)]
            r, g, b, a = donor_palette[index]
            if kind == SMALL and (a < 128 or r >= 145) and in_opening(source_x, source_y, ENTRANCE_LINING):
                # Retain the detail in the fold at the brightness of the lining.
                level = min(8, round(cloth_color(r, g, b) / 22)) if a >= 128 else 3
                result[off] = new_indices[level]
            else:
                result[off] = tint[index]

    # Close fabric holes between the silhouette and the animation frames,
    # including areas where the edge of every mouth frame is transparent.
    backing = new_indices[3]
    opaque_indices = reserved | {i for i, (_, _, _, alpha) in enumerate(palette) if alpha == 255}
    for y in HOOD_ROWS[kind]:
        offsets = [original + tile(x, y, width) for x in range(width)]
        edges = [x for x, offset in enumerate(offsets) if result[offset] in opaque_indices]
        if edges:
            for x in range(edges[0], edges[-1] + 1):
                offset = offsets[x]
                if result[offset] not in opaque_indices and (x, y) not in animated:
                    result[offset] = backing

    if shade:
        assert kind == LARGE
        # The camp conversation uses the same cloak as the farewell, with a
        # darkened face and matching eyes and mouth throughout the animation.
        unshaded = bytes(result)
        for i in used - signature_indexes:
            (word,) = unpack_from(">H", unshaded, table + 2 * i)
            if color(word)[3]:
                mask, shifts = (31, (10, 5, 0)) if word & 0x8000 else (15, (8, 4, 0))
                prefix = word & (0x8000 if mask == 31 else 0xF000)
                dark = sum(round(((word >> shift) & mask) * 0.52) << shift for shift in shifts)
                pack_into(">H", result, table + 2 * i, prefix | dark)
        return records(unshaded, result)
    return records(kurt, result)


def records(original, result):
    runs = []
    for offset, value in enumerate(result):
        if value == original[offset]:
            continue
        # A few unchanged bytes cost less than another run header and alignment.
        if runs and offset - runs[-1][1] <= 7:
            runs[-1][1] = offset
        else:
            runs.append([offset, offset])
    payload = bytearray()
    for first, last in runs:
        data = result[first : last + 1]
        payload.extend(pack(">II", first, len(data)) + data + bytes(-len(data) % 4))
    return bytes(payload) + bytes(8)
