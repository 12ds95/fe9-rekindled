"""Fit Kurthnaga's face, hair and legs into the native hood and cloak rig."""

import struct

from black_dragon_assets import GS_HEADER, TRIANGLE_COMMANDS
from black_dragon_battle_lab import skeleton_names
from black_dragon_human_motion import idle_sway
from laguz_assets import unpack


KURTHNAGA = "ymu/bl_kl"
HOOD_DONOR = "ymu/cathood"
DISPLAY_FIELDS = (0x5C, 0x60, 0x64)
VERTEX = struct.Struct(">BHHH")
HEAD = ("Face", "Hair")
LEGS = ("L_leg1", "L_leg2", "L_foot", "R_leg1", "R_leg2", "R_foot")
STOCK_WEARER = (*HEAD, *LEGS)


def indexed_arrays(mesh):
    counts = struct.unpack_from(">3H", mesh, 0x6C)
    arrays = []
    for field, count, stride in zip((0x44, 0x48, 0x4C), counts, (6, 3, 4), strict=True):
        start = GS_HEADER + struct.unpack_from(">I", mesh, field)[0]
        arrays.append(mesh[start : start + count * stride])
    return tuple(arrays)


def display_lists(mesh, field):
    link = struct.unpack_from(">I", mesh, field)[0]
    visited = set()
    while link:
        address = GS_HEADER + link
        assert address not in visited
        visited.add(address)
        row = struct.unpack_from(">8I", mesh, address)
        yield address, row
        link = row[1]


def draw_strips(mesh, matrices, draw, size):
    cursor, end = GS_HEADER + draw, GS_HEADER + draw + size
    while cursor < end:
        opcode = mesh[cursor]
        if opcode == 0:
            cursor += 1
            continue
        assert opcode in TRIANGLE_COMMANDS
        count = struct.unpack_from(">H", mesh, cursor + 1)[0]
        finish = cursor + 3 + count * VERTEX.size
        assert finish <= end
        entries = VERTEX.iter_unpack(mesh[cursor + 3 : finish])
        vertices = tuple(
            (matrices[slot // 3], position, normal, coordinate)
            for slot, position, normal, coordinate in entries
        )
        yield cursor, finish, opcode, vertices
        cursor = finish


def mesh_groups(mesh):
    for field in DISPLAY_FIELDS:
        for address, row in display_lists(mesh, field):
            _, _, _, _, _, draw, size, matrix = row
            assert matrix and mesh[GS_HEADER + matrix] == 0x10
            start = GS_HEADER + matrix
            matrices = mesh[start + 2 : start + 2 + mesh[start + 1]]
            strips = [
                (opcode, vertices) for _, _, opcode, vertices in draw_strips(mesh, matrices, draw, size)
            ]
            yield address, row, matrices, strips


def combined_atlas(cloak, wearer):
    # Pair the native CMPR tile rows without recompressing the fabric or skin.
    for texture in (cloak, wearer):
        assert struct.unpack_from(">III", texture) == (0x0020AF30, 1, 12)
        assert struct.unpack_from(">HHII", texture, 0x14) == (128, 128, 14, 0x40)
        assert len(texture) == 0x2040
    atlas = bytearray(cloak[:0x40])
    struct.pack_into(">H", atlas, 0x16, 256)
    for row in range(0x40, len(cloak), 512):
        atlas.extend(cloak[row : row + 512])
        atlas.extend(wearer[row : row + 512])
    return bytes(atlas)


def fit_head(point):
    x, y, z = point
    return 0.92 * x, 0.92 * (y - 15.0) + 14.07, 0.92 * z - 0.20


def fit_legs(point):
    x, y, z = point
    return 0.86 * x, 0.92 * y, 0.82 * z


def hooded_mesh(cloak, wearer, cloak_bones, wearer_bones):
    length, data_size, relocations, labels = struct.unpack_from(">4I", cloak)
    assert length == len(cloak) and labels == 0
    relocation_at = GS_HEADER + data_size
    pointers = {
        relative
        for (relative,) in struct.iter_unpack(">I", cloak[relocation_at : relocation_at + relocations * 4])
    }
    result = bytearray(cloak[:relocation_at])

    def append(data, alignment=4):
        result.extend(bytes(-len(result) % alignment))
        relative = len(result) - GS_HEADER
        result.extend(data)
        return relative

    def set_pointer(address, relative):
        struct.pack_into(">I", result, address, relative)
        pointers.add(address - GS_HEADER)

    cloak_groups = tuple(mesh_groups(cloak))
    wearer_groups = tuple(mesh_groups(wearer))
    assert len(cloak_groups) == 3 and len(wearer_groups) == 6
    covered = {cloak_bones[name] for name in STOCK_WEARER}
    for _, row, matrices, _ in cloak_groups:
        for start, end, _, vertices in draw_strips(cloak, matrices, *row[5:7]):
            attached = {bone for bone, *_ in vertices}
            if attached & covered:
                assert attached <= covered
                result[start:end] = bytes(end - start)

    positions, normals, coordinates = map(bytearray, indexed_arrays(cloak))
    head_positions, head_normals, head_coordinates = indexed_arrays(wearer)
    assert cloak[0x7D:0x7F] == wearer[0x7D:0x7F] == bytes((6, 14))
    target_scale, source_scale = 1 << cloak[0x7C], 1 << wearer[0x7C]

    # The lower hood edge shares the collar's matrix. The upper hood follows
    # the head, and the seam can stretch as the head turns.
    _, hood_row, matrices, _ = cloak_groups[1]
    assert tuple(matrices) == (cloak_bones["Hair"], cloak_bones["hood"])
    result[GS_HEADER + hood_row[7] + 2] = cloak_bones["Body_J1"]
    for start, _, _, vertices in draw_strips(cloak, matrices, *hood_row[5:7]):
        if vertices[0][0] != cloak_bones["hood"]:
            continue
        for index, (_, position, _, _) in enumerate(vertices):
            (height,) = struct.unpack_from(">h", positions, 6 * position + 2)
            if height <= round(13.15 * target_scale):
                result[start + 3 + index * VERTEX.size] = 0

    def texture_coordinates(u, v, right=False):
        return struct.pack(">2h", round(u / 2) + (8192 if right else 0), v)

    coordinates = bytearray(
        b"".join(texture_coordinates(u, v) for u, v in struct.iter_unpack(">2h", coordinates))
    )
    used_normals, used_coordinates = {}, {}
    previous = cloak_groups[-1][0]
    for names, fit, template in (
        (HEAD, fit_head, cloak_groups[1][1]),
        (LEGS, fit_legs, cloak_groups[0][1]),
    ):
        joints = {wearer_bones[name]: slot * 3 for slot, name in enumerate(names)}
        used_positions = {}
        display = bytearray()
        for _, _, _, strips in wearer_groups:
            for opcode, triangles in strips:
                bones = {bone for bone, *_ in triangles}
                if bones.isdisjoint(joints):
                    continue
                assert bones <= joints.keys()
                display.extend(struct.pack(">BH", opcode, len(triangles)))
                for bone, position, normal, coordinate in triangles:
                    if position not in used_positions:
                        used_positions[position] = len(positions) // 6
                        point = struct.unpack_from(">3h", head_positions, position * 6)
                        point = fit(tuple(value / source_scale for value in point))
                        positions.extend(
                            struct.pack(">3h", *(round(value * target_scale) for value in point))
                        )
                    if normal not in used_normals:
                        used_normals[normal] = len(normals) // 3
                        normals.extend(head_normals[normal * 3 : normal * 3 + 3])
                    if coordinate not in used_coordinates:
                        used_coordinates[coordinate] = len(coordinates) // 4
                        uv = struct.unpack_from(">2h", head_coordinates, coordinate * 4)
                        coordinates.extend(texture_coordinates(*uv, right=True))
                    display.extend(
                        VERTEX.pack(
                            joints[bone],
                            used_positions[position],
                            used_normals[normal],
                            used_coordinates[coordinate],
                        )
                    )

        assert display
        material, _, layout, owner, flags, _, _, _ = template
        display.extend(bytes(-len(display) % 32))
        draw = append(display, 32)
        matrix = append(
            bytes((0x10, len(names), *(cloak_bones[name] for name in names))).ljust(32, b"\0"), 32
        )
        descriptor = append(
            struct.pack(">8I", material, 0, layout, owner, flags, draw, len(display), matrix)
        )
        set_pointer(previous + 4, descriptor)
        pointers.update((descriptor, descriptor + 20, descriptor + 28))
        previous = GS_HEADER + descriptor

    for field, data in zip((0x44, 0x48, 0x4C), (positions, normals, coordinates), strict=True):
        set_pointer(field, append(data, 32))
    struct.pack_into(">3H", result, 0x6C, len(positions) // 6, len(normals) // 3, len(coordinates) // 4)
    new_table = append(b"".join(struct.pack(">I", pointer) for pointer in sorted(pointers)))
    struct.pack_into(">3I", result, 0, len(result), new_table, len(pointers))
    return bytes(result)


def assets(disc, paths):
    cloak = unpack(disc.read(*paths[f"{HOOD_DONOR}/pack.cmp"]))
    wearer = unpack(disc.read(*paths[f"{KURTHNAGA}/pack.cmp"]))
    cloak_bones = {name: index for index, name in skeleton_names(cloak["skeleton.g"]).items()}
    wearer_bones = {name: index for index, name in skeleton_names(wearer["skeleton.g"]).items()}
    return {
        **cloak,
        "body.gs": hooded_mesh(cloak["body.gs"], wearer["body.gs"], cloak_bones, wearer_bones),
        "wait_N.ga": idle_sway(cloak["wait_N.ga"]),
        "tex_0.tpl": combined_atlas(cloak["tex_0.tpl"], wearer["tex_0.tpl"]),
    }
