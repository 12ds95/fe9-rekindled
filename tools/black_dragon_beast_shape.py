"""Shape Kurthnaga's private wyvern mesh and paint continuous ventral plates."""

from collections import defaultdict
from math import asinh, cos, exp, hypot, pi
import struct

from black_dragon_assets import GS_HEADER, split_primitives
from black_dragon_battle_lab import skeleton_names, split_draw_lists
from black_dragon_human_model import indexed_arrays, mesh_groups


BEARD_AND_TAIL = frozenset(("mustache", "top_thorn", "l_side_thorn", "r_side_thorn"))
SKIN_SET = struct.Struct(">4h4BIHBBHH")
SKIN_VERTEX = struct.Struct(">6h")
MAP_VERTEX = struct.Struct(">3h")
CHEST = frozenset(("Hips", "Spine", "Spine1", "Neck", "Neck1"))


def full_skin(mesh):
    start = GS_HEADER + struct.unpack_from(">I", mesh, 0x68)[0]
    table, data, count, slots, exponent = struct.unpack_from(">IIHHB", mesh, start)
    vertices = {}
    for i in range(count):
        row = SKIN_SET.unpack_from(mesh, start + table + i * SKIN_SET.size)
        offset, length, pad, joints, size, reserved = row[8:]
        assert 1 <= joints <= 4 and reserved == 0
        assert (offset + pad) % 12 == 0 and pad + size * 12 <= length
        influences = tuple(zip(row[:joints], row[4 : 4 + joints])) if joints > 1 else ((row[0], 256),)
        for j in range(size):
            index = (offset + pad) // 12 + j
            address = start + data + offset + pad + j * SKIN_VERTEX.size
            assert index < slots and index not in vertices
            position = tuple(v / (1 << exponent) for v in SKIN_VERTEX.unpack_from(mesh, address)[:3])
            vertices[index] = (address, position, influences)
    return vertices, 1 << exponent


def full_strips(mesh, group):
    cursor, end = group.offset, group.offset + group.length
    while cursor < end:
        opcode = mesh[cursor]
        cursor += 1
        if opcode == 0:
            continue
        (count,) = struct.unpack_from(">H", mesh, cursor)
        cursor += 2
        finish = cursor + 6 * count
        assert finish <= end
        yield (
            opcode,
            tuple(
                (position, uv) for position, normal, uv in struct.iter_unpack(">3H", mesh[cursor:finish])
            ),
        )
        cursor = finish


def smooth(value):
    value = min(1, max(0, value))
    return value * value * (3 - 2 * value)


def taper(value, limit, strength, softness=1):
    """Compress the tip progressively while keeping face order and the root."""
    excess = max(0, value - limit)
    compressed = excess / (1 + 2.5 * excess / softness)
    return value - strength * (excess - compressed)


def full_vertex(point, influences, names):
    x, y, z = point
    side = -1 if x < 0 else 1
    ax = abs(x)
    parts = defaultdict(float)
    total = sum(w for _, w in influences)
    for node, weight in influences:
        parts[names[node].removeprefix("prefix_")] += weight / total

    # The skull keeps its crown and cheek spines. Trim the ridge that continues
    # down the neck, which belongs to a separate set of skin weights.
    neck = parts["Neck"] + parts["Neck1"]
    y += neck * (taper(point[1], 9.38, 0.95, 0.35) - point[1])

    arm = sum(parts[key] for key in ("LeftForeArm", "RightForeArm"))
    barb = smooth((y - 3.5) / 1.12) * smooth((3.51 - z) / 0.95)
    x += side * arm * barb * (taper(ax, 1.72, 0.97, 0.30) - ax)
    y += arm * barb * (taper(y, 4.14, 0.93, 0.42) - y)
    z += 0.74 * arm * barb * max(0, 2.97 - z)

    shoulder = sum(parts[key] for key in ("LeftShoulder", "RightShoulder", "LeftArm", "RightArm"))
    x += 0.07 * shoulder * point[0]
    chest = parts["Spine1"] + parts["Spine"] + 0.68 * parts["Hips"] + 0.55 * parts["Neck"]
    x *= 1 - 0.06 * chest * smooth((3.0 - ax) / 1.5)
    # Blend the front of the rib cage into the neck and upper abdomen. Low Y
    # points face forward when the horizontal bind pose stands up.
    front = smooth((8.1 - point[1]) / 2.5) * smooth((2.45 - ax) / 1.4)
    depth = 5.64 - 0.33 * smooth((z + 2) / 4.7) + 0.53 * smooth((z - 2.6) / 2.9)
    depth += 0.58 * smooth((z - 1.8) / 2.4) * smooth((5.85 - z) / 1.50)
    y += 0.91 * chest * front * (depth - point[1]) * smooth((z + 5.1) / 2.4)

    tail = sum(parts[key] for key in ("Tail3", "Tail4", "TailTip"))
    end = tail * smooth((-z - 24) / 6)
    x *= 1 - 0.84 * end
    y += (7.43 - y) * end * 0.84
    back = (parts["Hips"] + parts["Tail1"] + parts["Tail2"]) * smooth((-z - 0.7) / 1.40)
    y += back * (taper(point[1], 9.63, 0.90, 0.73) - point[1])

    wing = sum(part for name, part in parts.items() if "wing_bone" in name)
    claw = wing * smooth((ax - 8) / 3) * smooth((z - 1.28) / 1.8)
    z -= 0.81 * claw * max(0, z - 1.4)
    x += wing * 0.06 * smooth((ax - 4) / 12) * point[0]
    return x, y, z


def shaped_normal(position, shaped, normal, weights, names):
    # A normal transforms by the inverse transpose of the position transform.
    # The columns of its cofactor matrix give the direction without division.
    step = 1 / 64
    columns = []
    for axis in range(3):
        nearby = tuple(value + (step if i == axis else 0) for i, value in enumerate(position))
        moved = full_vertex(nearby, weights, names)
        columns.append(tuple(a - b for a, b in zip(moved, shaped)))
    cofactors = []
    for left, right in zip(columns[1:] + columns[:1], columns[2:] + columns[:2]):
        a, b, c = left
        x, y, z = right
        cofactors.append((b * z - c * y, c * x - a * z, a * y - b * x))
    changed = tuple(sum(a * b for a, b in zip(normal, column)) for column in zip(*cofactors))
    length = hypot(*changed)
    return tuple(round(value * hypot(*normal) / length) for value in changed) if length > 1e-9 else normal


def triangles(opcode, vertices):
    if opcode == 0x98:
        for i, (a, b, c) in enumerate(zip(vertices, vertices[1:], vertices[2:])):
            yield (b, a, c) if i % 2 else (a, b, c)
    elif opcode == 0x90:
        yield from zip(vertices[::3], vertices[1::3], vertices[2::3], strict=True)
    else:
        assert opcode == 0xA0
        yield from ((vertices[0], b, c) for b, c in zip(vertices[1:], vertices[2:]))


def ventral_faces(mesh, groups, vertices, names, upright):
    """Collect UV triangles with the model-space direction of their belly."""
    uv_start = GS_HEADER + struct.unpack_from(">I", mesh, 0x4C)[0]
    uv_scale = 1 << mesh[0x7E]
    plates = defaultdict(list)
    for group in groups:
        if group.owner != "adra_model|body":
            continue
        for opcode, strip in full_strips(mesh, group):
            for triangle in triangles(opcode, strip):
                face = []
                for position, uv in triangle:
                    _, (x, y, z), influences = vertices[position]
                    u, v = (p / uv_scale for p in struct.unpack_from(">2h", mesh, uv_start + 4 * uv))
                    axial = sum(w for bone, w in influences if _body_bone(names[bone]))
                    weight = axial / sum(w for _, w in influences)
                    tail = smooth((z + 28) / 24)
                    neck = smooth((z - 3.6) / 3.4)
                    width = (0.27 + 1.85 * tail) * (1 - 0.47 * neck)
                    underside = 7.67 + 0.52 * tail - 0.55 * neck
                    mask = smooth((width - abs(x)) / (0.12 + 0.60 * tail))
                    mask *= smooth((underside - y) / (0.38 + 0.96 * tail)) * weight
                    across, along = upright[position]
                    chest_width = 1.26 + 1.26 * smooth((along - 2.85) / 1.7)
                    seam = z + 3.4
                    face.append(
                        (
                            u,
                            v,
                            mask * smooth(seam / 0.8),
                            3.9 * asinh((6.1 - z) / 5),
                            across / chest_width,
                            along,
                            seam,
                        )
                    )
                if any(vertex[2] > 0.06 or vertex[-1] <= 0 for vertex in face):
                    tile = round(sum(p[0] for p in face) / 3 - 0.5)
                    plates[tile + 2].append(tuple((u - tile, v, *surface) for u, v, *surface in face))
    return plates


def _body_bone(name):
    name = name.removeprefix("prefix_")
    return name in CHEST or name.startswith("Tail")


def ready_surface(skeleton, clip, vertices):
    from black_dragon_battle_lab import channels
    from black_dragon_grounded import Rig, rotate

    rig = Rig(skeleton, "prefix_adra_Reference")
    bind_matrices, bind_points = rig.world(rig.defaults)
    _, track = channels(clip)
    matrices, points = rig.world(rig.values(track, 0))
    inverse = {
        bone: tuple(tuple(v / sum(x * x for x in axis) for v in axis) for axis in zip(*matrix))
        for bone, matrix in bind_matrices.items()
    }
    hip_height = points[rig.nodes["Hips"]][1]
    result = {}
    for vertex, (_, bind, influences) in vertices.items():
        if any(bone not in matrices for bone, _ in influences):
            continue
        total = sum(weight for _, weight in influences)
        across = along = 0
        for bone, weight in influences:
            delta = tuple(v - origin for v, origin in zip(bind, bind_points[bone], strict=True))
            x, y, _ = rotate(matrices[bone], rotate(inverse[bone], delta))
            across += weight * (points[bone][0] + x)
            along += weight * (points[bone][1] + y)
        result[vertex] = across / total, along / total - hip_height
    return result


def full_shape(skeleton, mesh, atlas, ready):
    names = skeleton_names(skeleton)
    hide, keep = split_draw_lists(skeleton, mesh)
    vertices, scale = full_skin(mesh)
    result = bytearray(mesh)
    touched = set()
    for group in keep:
        if group.owner in BEARD_AND_TAIL:
            result[group.offset : group.offset + group.length] = bytes(group.length)
            continue
        touched.update(p for _, strip in full_strips(mesh, group) for p, _ in strip)
    for group in hide:
        result[group.offset : group.offset + group.length] = bytes(group.length)
    for position in touched:
        address, old, weights = vertices[position]
        new = full_vertex(old, weights, names)
        if new != old:
            normal = SKIN_VERTEX.unpack_from(mesh, address)[3:]
            SKIN_VERTEX.pack_into(
                result,
                address,
                *(round(v * scale) for v in new),
                *shaped_normal(old, new, normal, weights, names),
            )
    upright = ready_surface(skeleton, ready, full_skin(result)[0])
    return bytes(result), paint_plates(atlas, ventral_faces(mesh, keep, vertices, names, upright))


def map_shape(skeleton, mesh, atlas):
    names = skeleton_names(skeleton)
    arrays = indexed_arrays(mesh)
    scale = 1 << mesh[0x7C]
    raw = bytearray(arrays[0])
    positions = [tuple(v / scale for v in p) for p in MAP_VERTEX.iter_unpack(raw)]
    membership = defaultdict(set)
    plates = defaultdict(list)
    hidden, _ = split_primitives(skeleton, mesh)
    hidden_faces = {item.offset for item in hidden}
    uv_scale = 1 << mesh[0x7E]
    for _, row, palette, strips in mesh_groups(mesh):
        cursor = row[5] + GS_HEADER
        for opcode, strip in strips:
            while not mesh[cursor]:
                cursor += 1
            start = cursor
            cursor += 3 + len(strip) * 7
            if start in hidden_faces:
                continue
            for bone, position, _, _ in strip:
                membership[position].add(names[bone])
            for triangle in triangles(opcode, strip):
                face = []
                for bone, position, _, uv in triangle:
                    x, y, z = positions[position]
                    u, v = (v / uv_scale for v in struct.unpack_from(">2h", arrays[2], 4 * uv))
                    name = names[bone]
                    if name == "Hip_J" or name.startswith("Tail_J"):
                        mask = smooth((9.7 - y) / 2.8) * smooth((2.1 - abs(x)) / 1.4)
                    elif name.startswith("Body_J"):
                        mask = smooth((2.5 - abs(x)) / 1.6) * smooth((z - 0.8) / 4.2)
                    else:
                        mask = 0
                    along = y + 0.85 * z
                    seam = z + 3.24
                    face.append(
                        (
                            u,
                            v,
                            mask * smooth(seam / 0.8),
                            3.5 * asinh((11 - along) / 4.5),
                            x / 2.3,
                            (along - 7) * 0.82,
                            seam,
                        )
                    )
                if any(vertex[2] > 0.06 or vertex[-1] <= 0 for vertex in face):
                    plates[0].append(tuple(face))
    for position, parts in membership.items():
        x, y, z = positions[position]
        if any(part.startswith("Tail_J") for part in parts):
            tip = smooth((-z - 11.3) / 7.0)
            x *= 1 - 0.73 * tip
            y += (7.6 - y) * 0.69 * tip
        elif any("|L_arm" in part or "|R_arm" in part for part in parts):
            x *= 1.06
            y += 0.21 * smooth((9 - y) / 6)
        elif any(part.startswith(("L_wing", "R_wing")) for part in parts):
            x *= 1.07
        elif any("leg" in part or "foot" in part or "claw" in part for part in parts):
            x *= 1.19
            y -= 0.75 * smooth((8.5 - y) / 6.4)
        elif parts & {"Body_J1", "Body_J2"}:
            z -= 0.32 * smooth((2.3 - abs(x)) / 1.3) * smooth((z - 1.6) / 2.4)
        MAP_VERTEX.pack_into(raw, MAP_VERTEX.size * position, *(round(v * scale) for v in (x, y, z)))
    return bytes(raw), paint_plates(atlas, plates)


def plate_pixels(faces, width, height):
    pixels = {}
    tail_blocks = set()
    for a, b, c in faces:
        au, av, aw, *_ = a
        bu, bv, bw, *_ = b
        cu, cv, cw, *_ = c
        ax, bx, cx = (u * width for u in (au, bu, cu))
        ay, by, cy = (v * height for v in (av, bv, cv))
        area = (bx - ax) * (cy - ay) - (cx - ax) * (by - ay)
        if abs(area) < 0.01 or (max(aw, bw, cw) < 0.06 and min(a[-1], b[-1], c[-1]) > 0):
            continue
        for y in range(max(0, int(min(ay, by, cy))), min(height, int(max(ay, by, cy)) + 1)):
            for x in range(max(0, int(min(ax, bx, cx))), min(width, int(max(ax, bx, cx)) + 1)):
                f = ((x + 0.5 - ax) * (cy - ay) - (cx - ax) * (y + 0.5 - ay)) / area
                g = ((bx - ax) * (y + 0.5 - ay) - (x + 0.5 - ax) * (by - ay)) / area
                e = 1 - f - g
                if min(e, f, g) < 0:
                    continue
                if a[-1] * e + b[-1] * f + c[-1] * g <= 0:
                    tail_blocks.add((x & ~3, y & ~3))
                    continue
                weight = aw * e + bw * f + cw * g
                if weight > pixels.get((x, y), (0, 0))[0]:
                    pixels[x, y] = (
                        weight,
                        *(
                            first * e + second * f + third * g
                            for first, second, third in zip(a[3:-1], b[3:-1], c[3:-1], strict=True)
                        ),
                    )
    return pixels, tail_blocks


def plate_shade(phase, across, along):
    """Paired chest and abdominal planes that fade into the tail scutes."""
    side = abs(across)
    seam = exp(-(((phase - round(phase)) / 0.19) ** 2))
    base = 0.72 + 0.055 * cos(2 * pi * (phase - 0.32)) - 0.085 * seam
    abdomen = smooth((along + 0.66) / 0.84) * smooth((4.55 - along) / 0.64)
    row = min(3, max(0, round((along - 0.36) / 1.06)))
    center = 0.36 + 1.06 * row - 0.14 * side * side
    abs_distance = abs((side - 0.46) / 0.49) ** 3 + abs((along - center) / 0.52) ** 3
    abs_light = 0.51 + 0.41 * smooth(1 - abs_distance)
    belly = base + abdomen * (abs_light - base)
    pectoral = smooth((along - 3.8) / 0.70) * smooth((7.2 - along) / 1.35)
    pec_distance = ((side - 0.45) / 0.54) ** 2 + ((along - 5.33 + 0.46 * side) / 1.16) ** 2
    groove = exp(-((side / 0.10) ** 2)) * smooth((along - 4.15) / 0.36)
    pec_light = 0.53 + 0.39 * smooth(1 - pec_distance) - 0.048 * groove
    return belly + pectoral * (pec_light - belly)


def color565(color):
    r, g, b = (round(min(1, max(0, value)) * levels) for value, levels in zip(color, (31, 63, 31)))
    return r << 11 | g << 5 | b


def cmpr_palette(a, b):
    unpack = lambda c: ((c >> 11) / 31, (c >> 5 & 63) / 63, (c & 31) / 31)
    p, q = unpack(a), unpack(b)
    if a > b:
        return (
            p,
            q,
            tuple((2 * x + y) / 3 for x, y in zip(p, q)),
            tuple((x + 2 * y) / 3 for x, y in zip(p, q)),
        )
    return p, q, tuple((x + y) / 2 for x, y in zip(p, q)), None


def cmpr_fit(colors, opaque_mode):
    opaque = [c for c in colors if c is not None]
    lightness = lambda c: 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]
    a, b = sorted(
        (color565(max(opaque, key=lightness)), color565(min(opaque, key=lightness))), reverse=opaque_mode
    )
    if opaque_mode and a == b:
        a, b = (a + 1, b) if a < 65535 else (a, b - 1)
    palette = cmpr_palette(a, b)
    selection = 0
    for pixel in colors:
        index = (
            3
            if pixel is None
            else min(
                range(4 if opaque_mode else 3),
                key=lambda i: sum((p - q) ** 2 for p, q in zip(pixel, palette[i])),
            )
        )
        selection = selection << 2 | index
    return struct.pack(">HHI", a, b, selection)


def paint_plates(atlas, layers):
    """Repaint selected belly texels in the native UVs and keep CMPR coverage."""
    result = bytearray(atlas)
    for layer, faces in layers.items():
        (count,) = struct.unpack_from(">I", atlas, 4)
        if not 0 <= layer < count:
            continue
        (header,) = struct.unpack_from(">I", atlas, 12 + 8 * layer)
        height, width, fmt, start = struct.unpack_from(">HHII", atlas, header)
        assert fmt == 14 and width % 8 == height % 8 == 0
        pixels, tail_blocks = plate_pixels(faces, width, height)
        # A CMPR block shares its palette. Keep even partly covered tail blocks byte-identical.
        edit_blocks = {(x & ~3, y & ~3) for x, y in pixels} - tail_blocks
        for bx, by in sorted(edit_blocks):
            offset = start + 32 * (by // 8 * (width // 8) + bx // 8) + 8 * (by % 8 // 4 * 2 + bx % 8 // 4)
            a, b, selectors = struct.unpack_from(">HHI", atlas, offset)
            palette = cmpr_palette(a, b)
            original = [palette[(selectors >> (30 - 2 * i)) & 3] for i in range(16)]
            colors = original.copy()
            for i, value in enumerate(original):
                if value is None:
                    continue
                weight, phase, across, along = pixels.get((bx + i % 4, by + i // 4), (0, 0, 0, 0))
                r, g, blue = value
                if weight <= 0.015:
                    continue
                # The center gets one palette across all UV islands. Retain
                # a little source shading so the edges meet the dark scales.
                shade = plate_shade(phase, across, along)
                shade += 0.11 * (0.24 * r + 0.65 * g + 0.11 * blue - 0.35)
                target = (shade, 0.88 * shade, 0.70 * shade)
                colors[i] = tuple(c + weight * (p - c) for c, p in zip(value, target))
            if colors != original:
                result[offset : offset + 8] = cmpr_fit(colors, a > b)
    return bytes(result)
