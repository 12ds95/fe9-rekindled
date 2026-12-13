"""Inspect the GFEJ01 map wyvern and identify rider-only GX primitives."""

from dataclasses import dataclass
import struct

from laguz_assets import unpack
from laguz_item_reference_audit import files

GS_HEADER = 0x20
NODE_SIZE = 0xF4
MODEL_FOLDERS = ("dragon_2as", "dragon_2as2")
TRIANGLE_COMMANDS = (0x90, 0x98, 0xA0)
# Both gameplay map meshes use these six separate dorsal vertices for the
# transverse tack strip. Its border duplicates vertices of the neck mesh.
SADDLE_VERTICES = frozenset(range(441, 447))


@dataclass(frozen=True)
class Primitive:
    offset: int
    length: int
    vertices: int


def rider_nodes(skeleton):
    names, count, start = struct.unpack_from(">3I", skeleton, 4)
    assert start + count * NODE_SIZE == names
    rider = set()
    for index in range(count):
        entry = start + index * NODE_SIZE
        parent = struct.unpack_from(">i", skeleton, entry)[0]
        bone, _, name = struct.unpack_from(">HHI", skeleton, entry + 0xEC)
        assert bone == index and -1 <= parent < index
        key = skeleton[names + name : skeleton.index(0, names + name)]
        if key == b"Ash_hip" or parent in rider:
            rider.add(index)
    assert rider and len(rider) < count
    return rider


def split_primitives(skeleton, body):
    """Keep the GX command stream length, indices and all mount primitives."""
    rider = rider_nodes(skeleton)
    names, _, start = struct.unpack_from(">3I", skeleton, 4)
    neck_base = start + 12 * NODE_SIZE
    name_offset = names + struct.unpack_from(">I", skeleton, neck_base + 0xF0)[0]
    assert skeleton[name_offset : skeleton.index(0, name_offset)] == b"Body_J1"
    descriptor = struct.unpack_from(">I", body, 0x60)[0] + GS_HEADER
    seen = set()
    hidden, kept = [], []
    saddle_strips = 0
    while descriptor:
        assert descriptor not in seen
        seen.add(descriptor)
        _, successor, layout, _, _, draw, length, matrix = struct.unpack_from(">8I", body, descriptor)
        assert layout in (0x50020000, 0x58020000, 0x580E0000)
        matrix += GS_HEADER
        assert body[matrix] == 0x10
        palette = body[matrix + 2 : matrix + 2 + body[matrix + 1]]
        cursor = draw + GS_HEADER
        end = cursor + length
        assert end <= len(body)
        while cursor < end:
            opcode = body[cursor]
            if opcode == 0:
                cursor += 1
                continue
            assert opcode in TRIANGLE_COMMANDS, (hex(cursor), hex(opcode))
            count = struct.unpack_from(">H", body, cursor + 1)[0]
            following = cursor + 3 + 7 * count
            assert count >= 3 and following <= end
            slots = body[cursor + 3 : following : 7]
            assert all(slot % 3 == 0 and slot // 3 < len(palette) for slot in slots)
            bones = {palette[slot // 3] for slot in slots}
            ownership = {bone in rider for bone in bones}
            assert len(ownership) == 1, f"Mixed rider and mount vertices at {cursor:#x}"
            saddle = (
                bones == {12}
                and {index for _, index, _, _ in struct.iter_unpack(">BHHH", body[cursor + 3 : following])}
                == SADDLE_VERTICES
            )
            saddle_strips += saddle
            target = hidden if True in ownership or saddle else kept
            target.append(Primitive(cursor, following - cursor, count))
            cursor = following
        # The disk's successor field points at the current record without
        # the 0x20-byte header, which is also the next record's file offset.
        assert successor in (0, descriptor)
        descriptor = successor + GS_HEADER if successor else 0
    assert len(seen) == 11 and saddle_strips == 1 and hidden and kept
    return hidden, kept


def without_rider(skeleton, body):
    hidden, _ = split_primitives(skeleton, body)
    result = bytearray(body)
    for command in hidden:
        result[command.offset : command.offset + command.length] = bytes(command.length)
    return bytes(result)


def without_gold_tack(atlas):
    """Darken the yellow saddle and trim baked into the wyvern map atlas."""
    assert struct.unpack_from(">III", atlas) == (0x0020AF30, 1, 12)
    height, width, fmt, pixels = struct.unpack_from(">HHII", atlas, 0x14)
    assert (height, width, fmt, pixels) == (128, 128, 14, 0x40)
    result = bytearray(atlas)
    for y in range(88, 124, 4):
        for x in range(64, 104, 4):
            tile = (y // 8 * 16 + x // 8) * 32
            block = pixels + tile + (y % 8 // 4 * 2 + x % 8 // 4) * 8
            first, second, selectors = struct.unpack_from(">HHI", atlas, block)
            a, b = (_darken_gold(endpoint) for endpoint in (first, second))
            if (a, b) == (first, second):
                continue
            if first > second:
                if a < b:
                    a, b = b, a
                    selectors ^= 0x55555555
                elif a == b:
                    a += 1
            elif a > b:
                a, b = b, a
                selectors ^= (~(selectors >> 1)) & 0x55555555
            struct.pack_into(">HHI", result, block, a, b, selectors)
    return bytes(result)


def black_dragon_atlas(atlas):
    """Tint the mount's CMPR materials towards the Radiant Dawn black dragon."""
    from black_dragon_breath_fx import recolor_block

    result = bytearray(without_gold_tack(atlas))
    for y in range(0, 128, 4):
        for x in range(28, 128, 4):
            offset = 0x40 + (y // 8 * 16 + x // 8) * 32 + (y % 8 // 4 * 2 + x % 8 // 4) * 8
            wing = (x >= 64 and y < 32) or (56 <= y < 92)
            horn = (x >= 112 and y >= 92) or (56 <= x < 64 and 32 <= y < 56)
            scale = x >= 28 and 32 <= y < 96
            if not (wing or horn or scale):
                continue

            def tint(endpoint):
                r, g, b = (endpoint >> 11) / 31, ((endpoint >> 5) & 63) / 63, (endpoint & 31) / 31
                intensity = 0.21 * r + 0.72 * g + 0.07 * b
                if wing and max(r, g) - b > 0.18 and abs(r - g) > 0.14:
                    strength = max(r, g)
                    color = 0.66 * strength + 0.04, 0.32 * strength + 0.03, 0.27 * strength + 0.03
                elif horn and max(r, g, b) - min(r, g, b) < 0.16 and intensity > 0.38:
                    color = 1.04 * intensity, 0.91 * intensity, 0.75 * intensity
                elif scale and max(r, g, b) - min(r, g, b) < 0.18:
                    color = 0.91 * intensity, 1.01 * intensity, 1.05 * intensity
                else:
                    return endpoint
                r, g, b = (
                    round(min(component, 1) * limit) for component, limit in zip(color, (31, 63, 31))
                )
                return r << 11 | g << 5 | b

            result[offset : offset + 8] = recolor_block(result[offset : offset + 8], tint)
    return bytes(result)


def black_dragon_battle_atlas(atlas):
    """Change only the two wyvern layers of the full battle material set."""
    from black_dragon_breath_fx import recolor_block

    assert struct.unpack_from(">III", atlas) == (0x0020AF30, 4, 12)
    result = bytearray(atlas)

    def tint(endpoint, wing, bridle):
        r, g, b = (endpoint >> 11) / 31, ((endpoint >> 5) & 63) / 63, (endpoint & 31) / 31
        intensity = 0.21 * r + 0.72 * g + 0.07 * b
        strength = max(r, g)
        if bridle and r > 0.40 and r - b > 0.27 and g - b > 0.17:
            color = 0.035 + 0.19 * intensity, 0.045 + 0.20 * intensity, 0.05 + 0.22 * intensity
        elif r - b > 0.26 and g - b > 0.23 and r > 0.45:
            color = 0.50 * intensity, 0.47 * intensity, 0.42 * intensity
        elif strength - b > 0.11 and abs(r - g) > 0.11:
            if wing:
                color = 0.66 * strength + 0.04, 0.32 * strength + 0.03, 0.27 * strength + 0.03
            else:
                color = 0.70 * strength + 0.08, 0.55 * strength + 0.07, 0.39 * strength + 0.06
        else:
            color = 0.89 * intensity, 1.00 * intensity, 1.03 * intensity
        r, g, b = (round(min(component, 1) * limit) for component, limit in zip(color, (31, 63, 31)))
        return r << 11 | g << 5 | b

    for layer in (2, 3):
        header, pal = struct.unpack_from(">II", atlas, 12 + layer * 8)
        height, width, fmt, start = struct.unpack_from(">HHII", atlas, header)
        assert pal == 0 and (fmt, width, height) == (14, 256, 256)
        # The bridle is painted onto the body strips that also carry the neck scales.
        # Treat the gold on that part of layer 3 as scales, keeping the CMPR alpha.
        for y in range(0, height, 4):
            for x in range(0, width, 4):
                block = (y // 8) * (width // 8) + x // 8
                subblock = (y % 8 // 4) * 2 + x % 8 // 4
                offset = start + block * 32 + subblock * 8
                bridle = layer == 3 and 104 <= x < 180 and y < 28
                result[offset : offset + 8] = recolor_block(
                    atlas[offset : offset + 8], lambda value: tint(value, layer == 2, bridle)
                )
    return bytes(result)


def _darken_gold(endpoint):
    red, green, blue = endpoint >> 11, endpoint >> 5 & 63, endpoint & 31
    if red > 15 and green > 18 and red * 2 >= green - 8 and blue < 17:
        # Match the adjacent dark scales while keeping some light and shade.
        tone = round((2 * red + green) / 20)
        return (tone << 11) | ((tone * 2 + 1) << 5) | tone
    return endpoint


def inspect(disc):
    entries = {name: (offset, size) for name, offset, size in files(disc)}
    for folder in MODEL_FOLDERS:
        pack = unpack(disc.read(*entries[f"ymu/{folder}/pack.cmp"]))
        hidden, kept = split_primitives(pack["skeleton.g"], pack["body.gs"])
        yield (
            folder,
            {
                "removed_primitives": len(hidden),
                "mount_primitives": len(kept),
                "removed_vertices": sum(p.vertices for p in hidden),
                "mount_vertices": sum(p.vertices for p in kept),
            },
        )
