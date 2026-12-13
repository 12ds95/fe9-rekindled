"""Build development-only full-battle assets from a local GFEJ01 disc."""

from dataclasses import dataclass
import struct

from black_dragon_assets import GS_HEADER, NODE_SIZE
from black_dragon_breath_clip import BONE, KEY, TRACK, interpolate, tracks
from laguz_assets import unpack
from laguz_item_reference_audit import files

WYVERNS = ("asnd", "asn2")
DRAGON = "wht1"
DRAW_CHAIN_FIELDS = (0x5C, 0x60, 0x64)
TACK = {"seat", "back_pad1", "back_pad2", "back_pad3"}
FLIGHT_END, LAND_END = 38, 64
AIR_CLEARANCE = 8
BREATH_FRAME = {"at1": 106, "cr1": 244}


@dataclass(frozen=True)
class DrawList:
    owner: str
    descriptor: int
    offset: int
    length: int


def skeleton_names(skeleton):
    strings, count, start = struct.unpack_from(">3I", skeleton, 4)
    assert start + count * NODE_SIZE == strings
    bones = {}
    for index in range(count):
        at = start + index * NODE_SIZE
        name = strings + struct.unpack_from(">I", skeleton, at + 0xF0)[0]
        bones[index] = skeleton[name : skeleton.index(b"\0", name)].decode("ascii")
    return bones


def split_draw_lists(skeleton, mesh):
    """Full battle draws indexed skin groups, unlike the map matrix palette."""
    names = skeleton_names(skeleton)
    parents = tuple(
        (name, struct.unpack_from(">i", skeleton, 0x10 + index * NODE_SIZE)[0])
        for index, name in names.items()
    )
    rider = set()
    mount = set()
    for index, (name, parent) in enumerate(parents):
        if name == "asnd_model" or parent in rider or name in TACK:
            rider.add(index)
        elif name == "adra_model" or parent in mount:
            mount.add(index)
    assert rider and mount

    hidden, kept, seen = [], [], set()
    for field in DRAW_CHAIN_FIELDS:
        link = struct.unpack_from(">I", mesh, field)[0]
        while link:
            pos = link + GS_HEADER
            assert pos not in seen and pos + 32 <= len(mesh)
            seen.add(pos)
            _, link, _, owner, _, draw, size, matrix = struct.unpack_from(">8I", mesh, pos)
            assert matrix == 0 and owner & 0xFFFF == 0
            owner >>= 16
            assert owner in rider or owner in mount, names[owner]
            draw += GS_HEADER
            assert draw % 32 == 0 and size % 32 == 0
            assert size > 0 and draw + size <= len(mesh)
            (hidden if owner in rider else kept).append(DrawList(names[owner], pos, draw, size))
    assert hidden and kept
    return tuple(hidden), tuple(kept)


def clean_mesh(skeleton, mesh):
    hidden, _ = split_draw_lists(skeleton, mesh)
    result = bytearray(mesh)
    for block in hidden:
        # Keep every material setup and matrix upload in the native order.
        result[block.offset : block.offset + block.length] = bytes(block.length)
    return bytes(result)


def channels(clip):
    _, _, last, _, _, nodes, parts = tracks(clip)
    return last, {
        (node, axis): (parts[index][1], parts[index][4])
        for node, axes in nodes.items()
        for axis, index in axes.items()
    }


def sample(parts, key, frame, fallback=0):
    if key not in parts:
        return fallback
    precision, samples = parts[key]
    return interpolate(samples, frame) / (1 << precision)


def emit_animation(source, motion):
    """Encode the full skeleton curves and keep the dragon event directory."""
    event, start, last, _, _, _, _ = tracks(source)
    assert start == 0
    pose_table, curve_table, key_table = bytearray(), bytearray(), bytearray()
    nodes = {}
    for (node, axis), sequence in sorted(motion.items()):
        nodes.setdefault(node, []).append((axis, sequence))
    track_index, key_index = 0, 0
    for node, axes in nodes.items():
        mask = sum({0x08 << (axis // 3) for axis, _ in axes})
        pose_table.extend(BONE.pack(node, mask, track_index, len(axes)))
        for axis, sequence in axes:
            max_abs = max(abs(value) for _, value in sequence)
            precision = max(p for p in range(16) if max_abs * (1 << p) < 32767)
            curve_table.extend(TRACK.pack(axis, precision, 0, last, len(sequence), key_index))
            for frame, value in sequence:
                key_table.extend(KEY.pack(frame, round(value * (1 << precision))))
            track_index += 1
            key_index += len(sequence)
    track_offset = 0x30 + len(pose_table)
    key_offset = track_offset + len(curve_table)
    end = key_offset + len(key_table)
    header = list(struct.unpack_from(">12I", source))
    header[0], header[7], header[9], header[11] = end if event else 0, len(nodes), track_offset, key_offset
    tail = bytearray(source[event:]) if event else bytearray()
    if tail:
        for at in range(0, 0x24, 4):
            pointer = struct.unpack_from(">I", tail, at)[0]
            if pointer:
                assert event <= pointer < len(source)
                struct.pack_into(">I", tail, at, pointer + end - event)
    return bytes(struct.pack(">12I", *header) + pose_table + curve_table + key_table + tail)


def native_mount_motion(skeleton, wyvern_clip, battle_clip, *, flight=None, lift=0):
    """Use the wyvern's unmodified poses with the breath script's time base."""
    wyvern_end, wyvern_keys = channels(wyvern_clip)
    battle_end, _ = channels(battle_clip)
    names = skeleton_names(skeleton)
    frames = sorted(set(range(0, battle_end + 1, 2)) | {battle_end})
    land_end = LAND_END if flight else 0
    flight_end, flight_keys = channels(flight) if flight else (0, {})
    motion = {}
    for key in wyvern_keys.keys() | flight_keys.keys():
        if not names[key[0]].startswith("prefix_"):
            continue
        sequence = []
        for frame in frames:
            native_frame = max(0, frame - land_end) * wyvern_end / (battle_end - land_end)
            native = sample(wyvern_keys, key, native_frame)
            if flight and frame < land_end:
                airborne = sample(flight_keys, key, frame * flight_end / (2 * land_end), native)
                blend = max(0.0, (frame - FLIGHT_END) / (land_end - FLIGHT_END))
                native = airborne + (native - airborne) * blend * blend * (3 - 2 * blend)
            sequence.append((frame, native))
        motion[key] = sequence
    assert motion and all(key[0] >= 94 for key in motion)
    if lift:
        base = next(node for node, name in names.items() if name == "prefix_Base")
        height = motion.get((base, 7), [(frame, 0) for frame in frames])
        motion[base, 7] = [(frame, value + lift) for frame, value in height]
    return emit_animation(battle_clip, motion)


def airborne_mount_motion(skeleton, flight, ready, battle_clip, release):
    """Keep the native flight pitch and wing strokes through the breath and pullout."""
    _, flight_keys = channels(flight)
    ready_end, ready_keys = channels(ready)
    _, start, finish, *_ = tracks(battle_clip)
    assert start == 0 and 0 < release < finish
    names = skeleton_names(skeleton)
    base = next(node for node, name in names.items() if name == "prefix_Base")
    hips = next(node for node, name in names.items() if name == "prefix_Hips")
    pullout = release + round((finish - release) * 0.42)
    frames = sorted(set(range(0, finish + 1, 2)) | {release, pullout, finish})

    # The original travels much farther than a breath exchange. Keep its
    # approach and dive posture, with a shorter run that stays in battle view.
    source = ((0, 0), (release, 148), (pullout, 174), (finish, 196))
    advance = ((0, 0), (round(release * 0.68), -4), (release, 8), (pullout, 12), (finish, 0))
    timing = []
    for frame in frames:
        settle = max(0, (frame - pullout) / (finish - pullout))
        weight = settle * settle * (3 - 2 * settle)
        timing.append((frame, interpolate(source, frame), ready_end * settle, weight))

    motion = {}
    for key in sorted(flight_keys.keys() | ready_keys.keys() | {(base, 7), (base, 8)}):
        if not names[key[0]].startswith("prefix_"):
            continue
        sequence = []
        for frame, native_frame, ready_frame, weight in timing:
            rest = sample(ready_keys, key, ready_frame)
            airborne = sample(flight_keys, key, native_frame, rest)
            if key == (hips, 7):
                airborne = rest + 0.40 * (airborne - rest)
            elif key == (hips, 8):
                airborne = rest + 0.08 * (airborne - rest)
            value = airborne + (rest - airborne) * weight
            if key == (base, 7):
                value = rest + AIR_CLEARANCE
            elif key == (base, 8):
                value = rest + interpolate(advance, frame)
            sequence.append((frame, value))
        motion[key] = sequence
    return emit_animation(battle_clip, motion)


def asset_bundle(disc, model="asnd", *, airborne=False):
    assert model in WYVERNS
    entries = {name: (offset, size) for name, offset, size in files(disc)}
    donor = unpack(disc.read(*entries["zu/wht1/wht1_br.pak"]))
    wyvern = unpack(disc.read(*entries[f"zu/{model}/{model}_sw.pak"]))
    skeleton = wyvern[model + ".g"]
    result = {
        "wht1.gs": clean_mesh(skeleton, wyvern[model + ".gs"]),
        "wht1.g": skeleton,
    }
    # Bind the same battle events while using the corresponding native mount
    # moves. Replacing geometry must not introduce a new standing pose.
    for action in ("poi", "at1", "cr1", "dam", "ded", "dog"):
        name = f"red1_{action}_no.ga"
        flight = wyvern["asnd_mov_sw.ga"] if action in BREATH_FRAME else None
        if airborne and flight:
            result[name] = airborne_mount_motion(
                skeleton, flight, wyvern["asnd_poi_sw.ga"], donor[name], BREATH_FRAME[action]
            )
        else:
            lift = AIR_CLEARANCE if airborne and action != "ded" else 0
            result[name] = native_mount_motion(
                skeleton, wyvern[f"asnd_{action}_sw.ga"], donor[name], flight=flight, lift=lift
            )
    return result


def build_resource_gate(entry, paths, status, native_open, *, mode=1):
    """Open source files for a private experiment without changing cache keys."""
    from laguz_transform_lab import branch
    from patch_ppc import PPC
    from ranged_sword_effects import OPEN_SITE

    reject, equal = 0x40820000, 0x41820000
    code = PPC(entry, entry + 0x240)
    code.label("open")
    code.load_address(11, status)
    code.lwz(0, 11, 0)
    code.cmp(0, mode)
    code.j(reject, "native_open")
    code.mr(12, 3)
    code.load_address(10, paths)
    code.label("texture")
    code.lwz(9, 10, 0)
    code.cmp(9, 0)
    code.j(equal, "native_open")
    code.mr(11, 12)
    code.lbz(5, 11, 0)
    code.cmp(5, ord("/"))
    code.j(reject, "char")
    code.addi(11, 11, 1)
    code.label("char")
    code.lbz(5, 11, 0)
    code.lbz(6, 9, 0)
    code.cmpw(5, 6)
    code.j(reject, "next_texture")
    code.cmp(5, 0)
    code.j(equal, "choose_texture")
    code.addi(11, 11, 1)
    code.addi(9, 9, 1)
    code.jmp("char")
    code.label("next_texture")
    code.addi(10, 10, 8)
    code.jmp("texture")
    code.label("choose_texture")
    code.lwz(3, 10, 4)
    code.label("native_open")
    code.tail(native_open)

    return code.finish(), {OPEN_SITE: branch(OPEN_SITE, entry, True)}


def overlay_battle(source, members, model="asnd", *, replace_skeleton=False):
    """Patch a native wyvern-sized archive before its members are registered."""
    assert source[:4] == b"pack"
    source_parts = {}
    count = int.from_bytes(source[4:6], "big")
    for i in range(count):
        mode, name, start, size = struct.unpack_from(">4I", source, 8 + 16 * i)
        assert mode == 0
        source_parts[source[name : source.index(0, name)].decode("ascii")] = start, size
    skeleton, size = source_parts[model + ".g"]
    native_skeleton = source[skeleton : skeleton + size]
    replacement = members["wht1.g"]
    assert len(replacement) == size and (replace_skeleton or replacement == native_skeleton)
    mesh, size = source_parts[model + ".gs"]
    original = source[mesh : mesh + size]
    cleaned = members["wht1.gs"]
    assert len(cleaned) == size
    ranges = []
    start = end = 0
    for offset, (before, after) in enumerate(zip(original, cleaned, strict=True)):
        if before == after:
            continue
        if offset - end > 20:
            if end > start:
                ranges.append((mesh + start, cleaned[start:end]))
            start = offset
        end = offset + 1
    if end > start:
        ranges.append((mesh + start, cleaned[start:end]))
    if replacement != native_skeleton:
        ranges.append((skeleton, replacement))
    cursor = (skeleton + len(members["wht1.g"]) + 31) & -32
    meta = bytearray(struct.pack(">4sHH", b"pack", len(members), 0) + bytes(16 * len(members)))
    for i, (name, payload) in enumerate(members.items()):
        name_at = len(meta)
        meta.extend(name.encode("ascii") + b"\0")
        if name == "wht1.gs":
            start = mesh
        elif name == "wht1.g":
            start = skeleton
        else:
            start = cursor
            ranges.append((cursor, payload))
            cursor = (cursor + len(payload) + 31) & -32
        struct.pack_into(">4I", meta, 8 + 16 * i, 0, name_at, start, len(payload))
    assert len(meta) <= mesh and cursor <= len(source)
    return [(0, bytes(meta)), *ranges]
