"""Stage a grounded wyvern with the native dragon battle event tracks."""

from math import atan2, ceil, cos, degrees, dist, hypot, pi, radians, sin, sqrt
import struct

from black_dragon_assets import NODE_SIZE
from black_dragon_battle_lab import (
    BREATH_FRAME,
    WYVERNS,
    channels,
    clean_mesh,
    emit_animation,
    sample,
    skeleton_names,
)
from black_dragon_breath_clip import interpolate, tracks
from laguz_assets import unpack
from laguz_item_reference_audit import files


NORMAL_RELEASE = 150
FULL_PLUME_FRAMES = 90
CAST_HOLD_FRAMES = FULL_PLUME_FRAMES + 3  # the native effect starts after the release event
RECOVERY_RATE = 1.5
# Recess the ribcage while keeping some depth below it through the upper abdomen.
TORSO = {"Hips": (-0.24, 0.95), "Spine": (-0.52, 0.84), "Spine1": (-1.68, 0.68), "Neck": (-0.48, 0.89)}
# Each pair gives local segment length and the resulting uniform skin scale.
FORELIMB = ((0.97, 0.92), (0.94, 0.88), (0.88, 0.88), (0.96, 0.86), (0.90, 0.86))
# Keep the thigh longer than the shank and the standing knee under the hip.
# Offsets are measured from the pelvis, hip socket or toe base in model space.
HIND_LEG = (
    ("UpLeg", (0.94, 0.86, 0.94), 0.91),
    ("Leg", (0.55, 1.23, 0.82), 0.87),
    ("Foot", (0.59, 1, 0.56), 0.80),
    ("ToeBase", (0.66, 1, 0.69), 0.75),
    ("Ball", (0.65, 1, 0.66), 0.72),
    ("Toe", (0.62, 1, 0.63), 0.72),
)
NORMAL_MOTION_END = 280
CRITICAL_APPROACH_START = 120
CRITICAL_RELEASE = CRITICAL_APPROACH_START + NORMAL_RELEASE
CRITICAL_RETREAT = 3.2


def recovery_frame(frame, release):
    return release + CAST_HOLD_FRAMES + ceil((frame - release) / RECOVERY_RATE)


NORMAL_FINISH = recovery_frame(NORMAL_MOTION_END, NORMAL_RELEASE)
CRITICAL_FINISH = CRITICAL_APPROACH_START + NORMAL_FINISH
APPROACH = (
    (0, 0),
    (34, 30),
    (51, 44),
    (113, 123),
    (NORMAL_RELEASE, 155),
    (174, 162),
    (209, 181),
    (244, 205),
)
# One complete moving wingbeat from asnd_mov_sw.ga, with matching endpoint poses.
WINGBEAT_SOURCE = (22, 76)
DODGE_DISTANCE = 0.48
TAKEOFF_RELEASE, TAKEOFF_END = 42, 69


def approach_keyframes(start=0):
    release = start + NORMAL_RELEASE
    return tuple(
        start + frame if frame <= NORMAL_RELEASE else recovery_frame(start + frame, release)
        for frame, _ in APPROACH
    ) + (release + CAST_HOLD_FRAMES,)


def motion_frame(frame, release, end):
    if frame <= release:
        return frame
    return min(end, release + max(0, frame - release - CAST_HOLD_FRAMES) * RECOVERY_RATE)


def normal_events(clip):
    """Move the cast and its sound together, leaving the opening shot in place."""
    event, _, finish, _, _, _, _ = tracks(clip)
    assert finish == 240
    directory = struct.unpack_from(">I", clip, event)[0]
    assert struct.unpack_from(">7H", clip, directory) == (3, 0, 0, 0, 14, 20, 26)
    cast, sound = directory + 20, directory + 26
    assert struct.unpack_from(">3H", clip, cast) == (BREATH_FRAME["at1"], 1, 2)
    assert struct.unpack_from(">4H", clip, sound) == (BREATH_FRAME["at1"] + 1, 2, 0xCCE, 0xB)
    paced = bytearray(clip)
    struct.pack_into(">I", paced, 0x18, NORMAL_FINISH)
    struct.pack_into(">H", paced, cast, NORMAL_RELEASE)
    struct.pack_into(">H", paced, sound, NORMAL_RELEASE + 1)
    return bytes(paced)


def critical_events(clip):
    """Keep both native roar cues and move the cast with the shared approach."""
    event, _, finish, _, _, _, _ = tracks(clip)
    assert finish == 420
    directory = struct.unpack_from(">I", clip, event)[0]
    assert struct.unpack_from(">7H", clip, directory) == (3, 0, 0, 0, 14, 22, 28)
    cast = directory + 28
    assert struct.unpack_from(">5H", clip, cast) == (BREATH_FRAME["cr1"], 3, 2, 0xCD1, 0xB)
    paced = bytearray(clip)
    struct.pack_into(">I", paced, 0x18, CRITICAL_FINISH)
    struct.pack_into(">H", paced, cast, CRITICAL_RELEASE)
    return bytes(paced)


def rotation(angles):
    """FE09 joint rotations are applied in ZYX matrix order."""
    x, y, z = map(radians, angles)
    sx, sy, sz = map(sin, (x, y, z))
    cx, cy, cz = map(cos, (x, y, z))
    return (
        (cz * cy, cz * sy * sx - sz * cx, cz * sy * cx + sz * sx),
        (sz * cy, sz * sy * sx + cz * cx, sz * sy * cx - cz * sx),
        (-sy, cy * sx, cy * cx),
    )


def product(a, b):
    return tuple(tuple(sum(x * y for x, y in zip(row, col)) for col in zip(*b)) for row in a)


def rotate(matrix, vector):
    return tuple(sum(x * y for x, y in zip(row, vector)) for row in matrix)


def near(value, reference):
    return reference + (value - reference + 180) % 360 - 180


def angles(matrix, reference):
    x, y, z = map(
        degrees,
        (
            atan2(matrix[2][1], matrix[2][2]),
            atan2(-matrix[2][0], hypot(matrix[0][0], matrix[1][0])),
            atan2(matrix[1][0], matrix[0][0]),
        ),
    )
    candidates = [(x, y, z), (x + 180, 180 - y, z + 180)]
    return min(
        (tuple(near(a, b) for a, b in zip(candidate, reference)) for candidate in candidates),
        key=lambda candidate: sum((a - b) ** 2 for a, b in zip(candidate, reference)),
    )


def swing(source, target, weight):
    """Turn one limb direction toward another without adding axial twist."""
    a, b = (tuple(v / hypot(*vector) for v in vector) for vector in (source, target))
    cross = (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
    sine = hypot(*cross)
    cosine = sum(x * y for x, y in zip(a, b))
    if sine < 1e-7:
        if cosine > 0:
            return rotation((0, 0, 0))
        cross = (0, a[2], -a[1]) if abs(a[0]) < 0.9 else (-a[2], 0, a[0])
    x, y, z = (v / hypot(*cross) for v in cross)
    theta = atan2(sine, cosine) * weight
    s, c = sin(theta), cos(theta)
    t = 1 - c
    return (
        (c + x * x * t, x * y * t - z * s, x * z * t + y * s),
        (y * x * t + z * s, c + y * y * t, y * z * t - x * s),
        (z * x * t - y * s, z * y * t + x * s, c + z * z * t),
    )


def cross(a, b):
    x, y, z = a
    u, v, w = b
    return y * w - z * v, z * u - x * w, x * v - y * u


def unit(vector):
    length = hypot(*vector)
    return tuple(v / length for v in vector)


def orientation(matrix):
    return tuple(zip(*(unit(axis) for axis in zip(*matrix))))


def local_vector(matrix, vector):
    a, b, c = zip(*matrix)
    rows = cross(b, c), cross(c, a), cross(a, b)
    determinant = sum(x * y for x, y in zip(a, rows[0]))
    return tuple(sum(x * y for x, y in zip(vector, row)) / determinant for row in rows)


def clear_tail(rig, pose, matrices, points, height, shift=0):
    tip_height = points[rig.nodes["TailTip"]][1] + shift
    if tip_height >= height:
        return
    tail = rig.nodes["Tail1"]
    x, y, z = direction(rig, points, "Tail1", "TailTip")
    raised = y + height - tip_height
    horizontal = sqrt(max(0, x * x + y * y + z * z - raised * raised)) / hypot(x, z)
    correction = swing((x, y, z), (x * horizontal, raised, z * horizontal), 1)
    rig.pin_rotation(pose, "Tail1", matrices[rig.bones[tail]], product(correction, matrices[tail]))


def clear_takeoff_tail(rig, pose, matrices, points, height):
    if points[rig.nodes["TailTip"]][1] >= height:
        return
    tail = rig.nodes["Tail1"]
    basis = product(matrices[rig.bones[tail]], rig.joints[tail])
    up = unit(basis[1])
    offset = local_vector(basis, direction(rig, points, "Tail1", "TailTip"))
    elevation = sum(a * b for a, b in zip(offset, up))
    horizontal = unit(tuple(a - elevation * b for a, b in zip(offset, up)))
    raised = (height - points[tail][1]) / hypot(*basis[1])
    reach = sqrt(max(0, hypot(*offset) ** 2 - raised**2))
    target = tuple(a * reach + b * raised for a, b in zip(horizontal, up))
    keys = [(tail, axis) for axis in range(3, 6)]
    current = tuple(pose[key] for key in keys)
    pose.update(zip(keys, angles(product(swing(offset, target, 1), rotation(current)), current)))


class Rig:
    def __init__(self, skeleton, root):
        self.nodes = {}
        self.joints = {}
        self.axes = {}
        self.defaults = {}
        self.bones = {}
        for number, name in skeleton_names(skeleton).items():
            offset = 0x10 + number * NODE_SIZE
            (parent,) = struct.unpack_from(">i", skeleton, offset)
            if name != root and parent not in self.bones:
                continue
            values = struct.unpack_from(">12f", skeleton, offset + 0x40)
            self.joints[number] = rotation(values[9:])
            # The white rig also applies a post-rotation on several joints.
            self.axes[number] = rotation(struct.unpack_from(">3f", skeleton, offset + 0xA0))
            self.defaults.update({(number, i): value for i, value in enumerate(values[:9])})
            self.nodes[name.removeprefix("prefix_")] = number
            self.bones[number] = parent

    def values(self, clip, frame):
        return {key: sample(clip, key, frame, default) for key, default in self.defaults.items()}

    def world(self, pose):
        mats, points = {}, {}
        for node, parent in self.bones.items():
            scale, orient, position = (tuple(pose[node, i] for i in range(j, j + 3)) for j in (0, 3, 6))
            local = product(product(self.joints[node], rotation(orient)), self.axes[node])
            local = tuple(tuple(a * b for a, b in zip(row, scale)) for row in local)
            if parent < 0:
                mats[node], points[node] = local, position
            else:
                mats[node] = product(mats[parent], local)
                points[node] = tuple(a + b for a, b in zip(points[parent], rotate(mats[parent], position)))
        return mats, points

    def pin_rotation(self, pose, name, parent_matrix, target):
        node = self.nodes[name]
        basis = product(parent_matrix, self.joints[node])
        local = product(product(tuple(zip(*basis)), target), tuple(zip(*self.axes[node])))
        axes = [(node, i) for i in range(3, 6)]
        pose.update(zip(axes, angles(local, tuple(pose[key] for key in axes))))


def direction(rig, points, joint, child):
    return tuple(b - a for a, b in zip(points[rig.nodes[joint]], points[rig.nodes[child]]))


def forelimbs():
    for side, short in (("Left", "l"), ("Right", "r")):
        yield (
            side + "Shoulder",
            side + "Arm",
            side + "ForeArm",
            "_" + short + "_hand",
            side + "Finger",
            side + "FingerTip",
        )


def ease(t):
    t = min(1, max(0, t))
    return t * t * (3 - 2 * t)


def breath_socket(skeleton, dragon, *, dragonkin=False):
    """Rebind the unused head locator to the full-battle script's muzzle."""
    names = {name: i for i, name in skeleton_names(skeleton).items()}
    donor = {name: i for i, name in skeleton_names(dragon).items()}
    strings, _, start = struct.unpack_from(">3I", skeleton, 4)
    node = start + names["prefix_Top"] * NODE_SIZE
    parent, sibling, child, _ = struct.unpack_from(">4i", skeleton, node)
    assert (parent, sibling, child) == (names["prefix_Head"], names["prefix_Mouth"], -1)
    slot = strings + struct.unpack_from(">I", skeleton, node + 0xF0)[0]
    assert skeleton[slot : slot + 11] == b"prefix_Top\0"
    donor_start = struct.unpack_from(">I", dragon, 0x0C)[0]
    marker = donor_start + donor["_mouth_"] * NODE_SIZE
    result = bytearray(skeleton)
    result[slot : slot + 11] = b"_mouth_\0" + bytes(3)
    result[node + 0x0C : node + 0x10] = dragon[marker + 0x0C : marker + 0x10]
    result[node + 0x58 : node + 0x70] = dragon[marker + 0x58 : marker + 0x70]
    # Express the opening between the lips in the native locator basis.
    # The locator's X and Z contributions cancel the sideways displacement.
    pivot = (-1.33, -0.74, -1.33) if dragonkin else (0, 0.2, 0)
    struct.pack_into(">6f", result, node + 0x70, *pivot, *pivot)
    result[node + 0xE4 : node + 0xE8] = dragon[marker + 0xE4 : marker + 0xE8]
    return bytes(result)


class GroundedMotion:
    def __init__(self, wyvern, donor, model, *, dragonkin=False):
        self.dragonkin = dragonkin
        self.mount = Rig(wyvern[model + ".g"], "prefix_adra_Reference")
        self.dragon = Rig(donor["wht1.g"], "Reference")
        self.bind_matrices, self.bind_points = self.mount.world(self.mount.defaults)
        self.ready_end, self.ready = channels(wyvern["asnd_poi_sw.ga"])
        wings = {index for name, index in self.mount.nodes.items() if "wing_bone" in name}
        self.wing_rest = {
            key: sample(self.ready, key, 0, value)
            for key, value in self.mount.defaults.items()
            if key[0] in wings
        }
        self.flight = channels(wyvern["asnd_mov_sw.ga"])
        self.wing_rotations = tuple(key for key in self.flight[1] if key[0] in wings and 3 <= key[1] < 6)
        self.dragon_idle_end, self.dragon_idle = channels(donor["red1_poi_no.ga"])
        _, self.dragon_hurt = channels(donor["red1_dam_no.ga"])
        _, self.hurt_rest = self.dragon.world(self.dragon.values(self.dragon_hurt, 0))
        dodge_end, self.dragon_dodge = channels(donor["red1_dog_no.ga"])
        _, self.dodge_rest = self.dragon.world(self.dragon.values(self.dragon_dodge, 0))
        _, self.dodge_finish = self.dragon.world(self.dragon.values(self.dragon_dodge, dodge_end))
        _, self.dragon_retreat = channels(donor["red1_ded_no.ga"])
        self.retreat_rest, self.retreat_points = self.dragon.world(
            self.dragon.values(self.dragon_retreat, 0)
        )
        _, self.dragon_critical = channels(donor["red1_cr1_no.ga"])
        _, self.critical_rest = self.dragon.world(self.dragon.values(self.dragon_critical, 0))
        self.base = self.mount.nodes["Base"]
        self.hips = self.mount.nodes["Hips"]
        self.reference = self.mount.bones[self.base]
        self.model_scale = self.mount.defaults[self.reference, 1]
        self.toes = tuple(
            self.mount.nodes[side + joint] for side in ("Left", "Right") for joint in ("Ball", "Toe")
        )
        self.stance = self.standing(0, 0)
        self.stance_matrices, self.stance_points = self.mount.world(self.stance)

    def standing(self, native_frame, donor_frame):
        rig = self.mount
        pose = rig.values(self.ready, native_frame)
        pose.update(self.wing_rest)
        rest, points = rig.world(pose)
        _, donor_points = self.dragon.world(self.dragon.values(self.dragon_idle, donor_frame))
        current = rest.copy()

        def orient(name, target):
            node = rig.nodes[name]
            rig.pin_rotation(pose, name, current[rig.bones[node]], target)
            current[node] = target

        def aim(name, child, target, weight, *, bind=False):
            reference_matrices, reference_points = (
                (self.bind_matrices, self.bind_points) if bind else (rest, points)
            )
            change = swing(direction(rig, reference_points, name, child), target, weight)
            orient(name, product(change, reference_matrices[rig.nodes[name]]))

        def donor_direction(name, child):
            return direction(self.dragon, donor_points, name, child)

        for name, child, weight in (
            ("Hips", "Spine", 0.86),
            ("Spine", "Spine1", 0.82),
            ("Spine1", "Neck", 0.65),
            ("Neck", "Neck1", 0.75),
            ("Neck1", "Head", 0.80),
        ):
            x, y, z = donor_direction(name, child)
            if self.dragonkin:
                if name in ("Hips", "Spine", "Spine1"):
                    # Keep the ribcage slightly ahead of the pelvis, with
                    # only a small contribution from the donor's breathing.
                    forward = 0.096 * y + 0.055 * z
                else:
                    forward = min(0.24 * y, max(0.06 * y, z))
                weight = 1
            else:
                forward = max(z, 0.22 * y)
            aim(name, child, (x, y, forward), weight)
        orient("Head", product(rotation((-8, 0, 0)), rest[rig.nodes["Head"]]))
        orient("Tail1", rest[rig.nodes["Tail1"]])

        # Average the white dragon's breathing motion across both sides.
        # Start from the mirrored bind matrices to discard the saddle pose's arm roll.
        def mirror_pair(left, right):
            a, b = (donor_direction(*pair) for pair in (left, right))
            return ((a[0] - b[0]) / 2, (a[1] + b[1]) / 2, (a[2] + b[2]) / 2)

        shoulder = mirror_pair(("LeftShoulder", "LeftArm"), ("RightShoulder", "RightArm"))
        x, y, z = mirror_pair(("LeftArm", "LeftForeArm"), ("RightArm", "RightForeArm"))
        upper_arm = (0.76 * x, y, 0.43 * z)
        if self.dragonkin:
            shoulder = (shoulder[0], -0.10, -0.18)
            upper_arm = (1.02 * x, y, 0.30 * z)
        x, y, z = mirror_pair(("LeftForeArm", "_l_hand_"), ("RightForeArm", "_r_hand_"))
        lower_arm = (0.30 * x - 0.35 * z, 0.03 * y, z)
        if self.dragonkin:
            lower_arm = (-0.17, min(-0.85, 0.95 * y), 0.77 * z)
        x, y, z = mirror_pair(("_l_hand_", "_l_hand_tip"), ("_r_hand_", "_r_hand_tip"))
        palm = (0.74 * x, 0.35 * y, z)
        finger = (-0.47, -0.68, -0.20)
        for sign, chain in zip((1, -1), forelimbs(), strict=True):
            for joint, child, (x, y, z) in zip(
                chain[:-1], chain[1:], (shoulder, upper_arm, lower_arm, palm, finger), strict=True
            ):
                aim(joint, child, (sign * x, y, z), 1, bind=True)

        for side, short, sign in (("Left", "l", 1), ("Right", "r", -1)):
            # Mirror the reference foot directions about the stance center.
            # This keeps the wyvern's two longer feet on the same floor.
            for name, child in (
                ("UpLeg", "Leg"),
                ("Leg", "Foot"),
                ("Foot", "ToeBase"),
                ("ToeBase", "Ball"),
                ("Ball", "Toe"),
            ):
                left_to = "lHoofEnd" if child == "Toe" else "Left" + child
                right_to = "rHoofEnd" if child == "Toe" else "Right" + child
                left = donor_direction("Left" + name, left_to)
                right = donor_direction("Right" + name, right_to)
                y = (left[1] + right[1]) / 2
                # Extend the wyvern's folded knee and hock to support the
                # raised torso at the height seen in the white dragon.
                if name == "UpLeg":
                    y *= 1.15 if self.dragonkin else 1.45
                elif name == "Leg":
                    y -= 0.85
                target = (sign * (left[0] - right[0]) / 2, y, (left[2] + right[2]) / 2)
                aim(side + name, side + child, target, 1)

            fold = (17 if self.dragonkin else 34) + 2 * sin(donor_frame / self.dragon_idle_end * 2 * pi)
            wing = short + "_wing_bone_base"
            pitch = 7 if self.dragonkin else 12
            orient(wing, product(rotation((0, sign * fold, sign * pitch)), rest[rig.nodes[wing]]))
        self.set_clearance(pose, 0.08)
        return pose

    def release_forelimbs(self, pose, frame):
        """Carry the bent arms along with the body during the hind-leg launch."""
        hold = ease((65 - frame) / 27)
        if not hold:
            return
        gather = ease(frame / 25) * hold
        rig = self.mount
        for chain in forelimbs():
            for name, child in zip(chain[1:], chain[2:]):
                matrices, points = rig.world(pose)
                node = rig.nodes[name]
                target = direction(rig, self.stance_points, name, child)
                if name.endswith("ForeArm"):
                    target = rotate(rotation((-15 * gather, 0, 0)), target)
                turn = swing(direction(rig, points, name, child), target, hold)
                rig.pin_rotation(pose, name, matrices[rig.bones[node]], product(turn, matrices[node]))

    def clearance(self, pose):
        _, points = self.mount.world(pose)
        return min(points[node][1] for node in self.toes)

    def set_clearance(self, pose, height):
        rig = self.mount
        matrices, points = rig.world(pose)
        shift = height - min(points[node][1] for node in self.toes)
        pose[self.base, 7] += shift / self.model_scale
        clear_tail(rig, pose, matrices, points, 0.10, shift)

    def blend(self, start, end, weight):
        return {
            key: a + weight * ((near(end[key], a) if 3 <= key[1] < 6 else end[key]) - a)
            for key, a in start.items()
        }

    def brace_in_air(self, pose, elapsed):
        # The projectile's origin is captured at launch. Let the wings carry
        # the hold without moving the body or muzzle away from that origin.
        if self.dragonkin:
            # The expanded wing span needs less flex than the stock mount.
            weight = 0.82 * ease(elapsed / 13) * ease((CAST_HOLD_FRAMES - elapsed) / 14)
            if weight == 0:
                return pose
            _, native = self.flight
            start, end = WINGBEAT_SOURCE
            fraction = (2 * elapsed / CAST_HOLD_FRAMES) % 1
            for key in self.wing_rotations:
                first = sample(native, key, start)
                last = near(sample(native, key, end), first)
                target = near(sample(native, key, start + (end - start) * fraction), first)
                # Remove the small end-to-start drift before repeating the clip.
                cyclic = target - (last - first) * fraction
                pose[key] += weight * (near(cyclic, pose[key]) - pose[key])
            return pose
        wingbeat = sin(elapsed * 2 * pi / 34) * ease(elapsed / 8) * ease((CAST_HOLD_FRAMES - elapsed) / 12)
        for side, sign in (("l", 1), ("r", -1)):
            pose[self.mount.nodes[side + "_wing_bone_base"], 5] += sign * 16 * wingbeat
        return pose

    def limit_forward_pitch(self, pose, limit):
        rig = self.mount
        matrices, points = rig.world(pose)
        _, up, forward = direction(rig, points, "Hips", "Neck")
        excess = degrees(atan2(forward, up)) - limit
        if excess <= 0:
            return
        corrected = product(rotation((-excess, 0, 0)), matrices[self.hips])
        rig.pin_rotation(pose, "Hips", matrices[rig.bones[self.hips]], corrected)
        # The wing roots inherit the chest pitch. Keep the head and tail aimed.
        corrected, _ = rig.world(pose)
        for name in ("Head", "Tail1"):
            joint = rig.nodes[name]
            rig.pin_rotation(pose, name, corrected[rig.bones[joint]], matrices[joint])

    def attack(self, finish, tick, *, retreat=0):
        assert finish == NORMAL_FINISH
        frame = motion_frame(tick, NORMAL_RELEASE, NORMAL_MOTION_END)
        rig = self.mount
        _, native = self.flight
        native_frame = interpolate(APPROACH, frame)
        flight = rig.values(native, native_frame)
        altitude = 0.40 * max(0, self.clearance(flight) - 0.08)
        for axis in range(9):
            flight[self.reference, axis] = self.stance[self.reference, axis]
        origin = sample(native, (self.hips, 8), 0)
        travel = flight[self.base, 8] + flight[self.hips, 8] - origin
        flight[self.base, 8] = self.stance[self.base, 8]
        flight[self.hips, 8] = self.stance[self.hips, 8]
        opening = ease(frame / 34)
        recovery = ease((244 - frame) / (244 - 190))
        pose = self.blend(self.stance, flight, opening * recovery)
        if self.dragonkin:
            flight_pitch = ease((frame - 16) / 43) * ease((244 - frame) / 41)
            self.limit_forward_pitch(pose, 13 + 54 * flight_pitch)
            self.release_forelimbs(pose, frame)

        # Load the legs in place. Carry the native rearward push into the
        # diagonal climb, then preserve the forward momentum of the dive.
        # Window the travel back to the original battle position on landing.
        _, points = rig.world(pose)
        plant = sum(self.stance_points[n][2] - points[n][2] for n in self.toes) / len(self.toes)
        lift = ease((frame - 33) / 22)
        lift *= ease((207 - frame) / 18)
        retreat_weight = ease((frame - 38) / 44) * ease((221 - frame) / 50)
        forward = 0.42 * travel * recovery - retreat * retreat_weight
        pose[self.base, 8] += (plant * (1 - lift) + forward * lift) / self.model_scale

        # Keep the jaw open and the feet airborne through the actual cast.
        cast = ease((frame - 134) / 16) * ease((190 - frame) / 19)
        jaw = rig.nodes["Mouth"], 5
        pose[jaw] += cast * (near(-42, pose[jaw]) - pose[jaw])
        self.set_clearance(pose, 0.08 + max(altitude, 5.8 * cast))
        return self.brace_in_air(pose, tick - NORMAL_RELEASE)

    def critical(self, finish, tick):
        """Roar in place, then fly the same attack path with more separation."""
        assert finish == CRITICAL_FINISH
        if tick >= CRITICAL_APPROACH_START:
            return self.attack(NORMAL_FINISH, tick - CRITICAL_APPROACH_START, retreat=CRITICAL_RETREAT)
        if tick == 0:
            return self.stance
        rig = self.mount
        white = self.dragon
        source = white.values(self.dragon_critical, tick)
        _, points = white.world(source)
        pose = self.stance.copy()
        current = self.stance_matrices.copy()

        def follow(name, child, weight, *, donor_name=None):
            donor_name = donor_name or name
            initial = direction(white, self.critical_rest, donor_name, child)
            animated = direction(white, points, donor_name, child)
            turn = swing(initial, animated, weight)
            node = rig.nodes[name]
            target = product(turn, self.stance_matrices[node])
            rig.pin_rotation(pose, name, current[rig.bones[node]], target)
            current[node] = target

        for name, child in (
            ("Hips", "Spine"),
            ("Spine", "Spine1"),
            ("Spine1", "Neck"),
            ("Neck", "Neck1"),
            ("Neck1", "Head"),
            ("Head", "Mouth"),
        ):
            follow(name, child, 0.85)
        for side, short in (("Left", "l"), ("Right", "r")):
            follow(side + "Shoulder", side + "Arm", 0.75)
            follow(side + "Arm", side + "ForeArm", 0.75)
            follow(side + "ForeArm", "_" + short + "_hand_", 0.75)
            follow(
                short + "_wing_bone_base",
                short + "_wing_bone_tip",
                0.68,
                donor_name=short + "_wing_bone_01",
            )
            # Keep the feet planted as the torso leans into the roar.
            thigh = rig.nodes[side + "UpLeg"]
            rig.pin_rotation(pose, side + "UpLeg", current[rig.bones[thigh]], self.stance_matrices[thigh])
        jaw = rig.nodes["Mouth"], 5
        white_jaw = white.nodes["Mouth"], 5
        pose[jaw] += 0.83 * (source[white_jaw] - sample(self.dragon_critical, white_jaw, 0))
        pose = self.blend(pose, self.stance, ease((tick - 104) / (CRITICAL_APPROACH_START - 104)))
        self.set_clearance(pose, 0.08)
        return pose

    def defense_pose(self, points, reference, weight=1):
        rig, white = self.mount, self.dragon
        pose = self.stance.copy()
        current = self.stance_matrices.copy()

        def follow(name, child, joint_weight, source_name=None, source_child=None):
            joint = source_name or name
            tip = source_child or child
            change = swing(
                direction(white, reference, joint, tip),
                direction(white, points, joint, tip),
                weight * joint_weight,
            )
            node = rig.nodes[name]
            target = product(change, self.stance_matrices[node])
            rig.pin_rotation(pose, name, current[rig.bones[node]], target)
            current[node] = target

        for name, child in (
            ("Hips", "Spine"),
            ("Spine", "Spine1"),
            ("Spine1", "Neck"),
            ("Neck", "Neck1"),
            ("Neck1", "Head"),
            ("Head", "Mouth"),
        ):
            follow(name, child, 0.90)
        for side, short in (("Left", "l"), ("Right", "r")):
            follow(side + "Shoulder", side + "Arm", 0.78)
            follow(side + "Arm", side + "ForeArm", 0.78)
            follow(side + "ForeArm", "_" + short + "_hand", 0.78, source_child="_" + short + "_hand_")
            follow(
                short + "_wing_bone_base",
                short + "_wing_bone_tip",
                0.74,
                source_name=short + "_wing_bone_01",
            )
            for name, child in (
                ("UpLeg", "Leg"),
                ("Leg", "Foot"),
                ("Foot", "ToeBase"),
                ("ToeBase", "Ball"),
                ("Ball", "Toe"),
            ):
                tip = short + "HoofEnd" if child == "Toe" else side + child
                follow(side + name, side + child, 0.80, source_child=tip)
        return pose

    def hurt(self, finish, frame):
        """Recoil into the supporting hind foot, then regain the grounded stance."""
        if frame in (0, finish):
            return self.stance
        rig, white = self.mount, self.dragon
        _, points = white.world(white.values(self.dragon_hurt, frame))
        pose = self.defense_pose(points, self.hurt_rest)
        # White's left hind foot supports the early recoil. Re-anchor the
        # retargeted foot after applying the shorter mount leg's rotations.
        _, moved = rig.world(pose)
        support = rig.nodes["LeftToe"]
        for axis in (0, 2):
            pose[self.base, 6 + axis] += (
                self.stance_points[support][axis] - moved[support][axis]
            ) / self.model_scale
        self.set_clearance(pose, 0.08)
        return pose

    def dodge(self, finish, frame):
        """Use the white dragon's staggered retreat at a shorter distance."""
        if frame in (0, finish):
            return self.stance
        white = self.dragon
        _, points = white.world(white.values(self.dragon_dodge, frame))
        regain = ease((frame - 39) / (finish - 39))
        pose = self.defense_pose(points, self.dodge_rest, 1 - regain)
        _, moved = self.mount.world(pose)
        hip = white.nodes["Hips"]
        back = (points[hip][2] - self.dodge_rest[hip][2]) - regain * (
            self.dodge_finish[hip][2] - self.dodge_rest[hip][2]
        )
        target = self.stance_points[self.hips][2] + DODGE_DISTANCE * back
        pose[self.base, 8] += (target - moved[self.hips][2]) / self.model_scale
        self.set_clearance(pose, 0.08)
        return pose

    def retreat(self, finish, frame):
        """Carry the white dragon's collapse from the black dragon's own stance."""
        if frame == 0:
            return self.stance
        rig, white = self.mount, self.dragon
        source, source_points = white.world(white.values(self.dragon_retreat, frame))
        pose = self.stance.copy()
        current = self.stance_matrices.copy()
        aliases = {
            "l_wing_bone_base": "l_wing_bone_01",
            "r_wing_bone_base": "r_wing_bone_01",
            "_l_hand": "_l_hand_",
            "_r_hand": "_r_hand_",
            "LeftFinger": "_l_hand_tip",
            "RightFinger": "_r_hand_tip",
            "LeftToe": "lHoofEnd",
            "RightToe": "rHoofEnd",
        }
        chains = [
            ("Hips", "Spine", "Spine1", "Neck", "Neck1", "Head", "Mouth", "MouthTip"),
            ("Tail1", "Tail2", "Tail3", "Tail4", "TailTip"),
        ]
        chains.extend(chain[:-1] for chain in forelimbs())
        chains.extend(
            tuple(side + segment for segment in ("UpLeg", "Leg", "Foot", "ToeBase", "Ball", "Toe"))
            for side in ("Left", "Right")
        )
        children = {parent: child for chain in chains for parent, child in zip(chain, chain[1:])}
        settle = ease(frame / (0.60 * finish))
        # Apply each donor joint's change in world rotation to the black dragon's
        # standing joint. The pelvis supplies the overall translation.
        for name, node in rig.nodes.items():
            donor_name = aliases.get(name, name)
            donor = white.nodes.get(donor_name)
            if node == self.base or donor is None:
                continue
            change = product(source[donor], tuple(zip(*self.retreat_rest[donor])))
            target = product(change, self.stance_matrices[node])
            if child := children.get(name):
                original = direction(rig, self.stance_points, name, child)
                collapsed = direction(white, source_points, donor_name, aliases.get(child, child))
                target = product(swing(rotate(change, original), collapsed, settle), target)
            rig.pin_rotation(pose, name, current[rig.bones[node]], target)
            current[node] = target

        donor_hips = white.nodes["Hips"]
        _, points = rig.world(pose)
        for axis, (now, start) in enumerate(
            zip(source_points[donor_hips], self.retreat_points[donor_hips])
        ):
            target = self.stance_points[self.hips][axis] + now - start
            pose[self.base, 6 + axis] += (target - points[self.hips][axis]) / self.model_scale

        # Preserve the incoming stance and allow the feet to lift as the body
        # lowers. Only correct floor penetration during the collapse.
        _, points = rig.world(pose)
        contacts = (
            *self.toes,
            *(
                rig.nodes[name]
                for name in (
                    "Hips",
                    "Spine1",
                    "Head",
                    "MouthTip",
                    "LeftFingerTip",
                    "RightFingerTip",
                    "TailTip",
                )
            ),
        )
        floor_shift = max(0, 0.08 - min(points[node][1] for node in contacts))
        pose[self.base, 7] += floor_shift / self.model_scale
        return pose

    def encode(self, donor_clip, pose_at, *, keyframes=(), step=3):
        finish, _ = channels(donor_clip)
        frames = sorted(set(range(0, finish + 1, step)) | {finish, *keyframes})
        motion = {}
        for frame in frames:
            for key, value in pose_at(finish, frame).items():
                seq = motion.setdefault(key, [])
                if seq and 3 <= key[1] < 6:
                    value = near(value, seq[-1][1])
                seq.append((frame, value))
        # The skeleton supplies its rest channels. Collapse static overrides
        # to a single key, so both attacks still fit in the mount archive.
        for key, seq in tuple(motion.items()):
            if all(abs(value - seq[0][1]) < 1 / 256 for _, value in seq):
                if abs(seq[0][1] - self.mount.defaults[key]) < 1 / 256:
                    del motion[key]
                else:
                    motion[key] = seq[:1]
        return emit_animation(donor_clip, motion)


def slender_mount_clip(skeleton, clip, *, dragonkin=False, takeoff_start=None):
    """Apply the dragon's battle proportions to a complete pose track."""
    rig = Rig(skeleton, "prefix_adra_Reference")
    root = rig.nodes["adra_Reference"]
    finish, tracks = channels(clip)
    motion = {
        key: [(frame, value / (1 << precision)) for frame, value in sequence]
        for key, (precision, sequence) in tracks.items()
    }
    for axis, factor in ((0, 0.94 if dragonkin else 0.88), (2, 0.96)):
        key = root, axis
        motion[key] = [
            (frame, value * factor) for frame, value in motion.get(key, ((0, rig.defaults[key]),))
        ]

    torso = (
        {"Hips": (-0.18, 0.98), "Spine": (0.08, 0.95), "Spine1": (-0.52, 0.89), "Neck": (-0.40, 0.91)}
        if dragonkin
        else TORSO
    )
    chest = {rig.nodes[name]: depth for name, (depth, _) in torso.items()}
    chest_scale = {rig.nodes[name]: scale for name, (_, scale) in torso.items()}
    moved = {
        node: chest.get(node, 0) - chest.get(parent, 0)
        for node, parent in rig.bones.items()
        if node in chest or parent in chest
    }
    legs_shape = (
        (
            ("UpLeg", (1.12, 0.95, 0.93), 1.01),
            ("Leg", (1.00, 1.15, 0.86), 0.98),
            ("Foot", (0.93, 1, 0.61), 0.93),
            ("ToeBase", (0.95, 1, 0.72), 0.83),
            ("Ball", (0.83, 1, 0.70), 0.79),
            ("Toe", (0.81, 1, 0.70), 0.78),
        )
        if dragonkin
        else HIND_LEG
    )
    legs = [
        tuple(
            (side + part, rig.nodes[side + part], proportions, scale)
            for part, proportions, scale in legs_shape
        )
        for side in ("Left", "Right")
    ]
    hips = rig.nodes["Hips"]
    leg_nodes = {node for leg in legs for _, node, _, _ in leg}
    frames = sorted({0, finish} | {frame for sequence in motion.values() for frame, _ in sequence})
    adjustments = {(node, axis): [] for node in moved.keys() - leg_nodes for axis in (0, 1, 2, 6, 7, 8)}
    adjustments.update({(node, axis): [] for node in leg_nodes for axis in range(9)})
    for frame in frames:
        pose = rig.values(tracks, frame)
        matrices, points = rig.world(pose)
        # The pelvis rises with extension of the thigh and shin. Derive the
        # lift from the current leg so it falls away as the dragon collapses
        # or tucks its knees in flight. Foot positions keep their native height.
        lift = advance = 0
        if dragonkin:
            planted = min(points[leg[-1][1]][1] for leg in legs)
            lift = 0.23 * max(0, points[hips][1] - planted)
            torso_height = points[rig.nodes["Neck"]][1] - points[hips][1]
            # Move the upright pelvis over its support while the feet stay planted.
            advance = 0.90 * ease((torso_height - 3) / 2.3) * (1 - ease((planted - 0.1) / 1.2))
        for node, depth in moved.items():
            if node in leg_nodes:
                continue
            parent = rig.bones[node]
            parent_scale = chest_scale.get(parent, 1)
            local_scale = chest_scale.get(node, 1) / parent_scale
            for axis in range(3):
                adjustments[node, axis].append((frame, pose[node, axis] * local_scale))
            # Convert a forward/back adjustment in model space to the parent's
            # local axes. The compensation restores the neck, wings and arms.
            for axis, basis in enumerate(zip(*matrices[parent]), 6):
                offset = depth * basis[2]
                if node == hips:
                    offset += lift * basis[1] + advance * basis[2]
                shift = offset / sum(value * value for value in basis)
                adjustments[node, axis].append((frame, (pose[node, axis] + shift) / parent_scale))
        for leg in legs:
            hip_position = tuple(
                v + offset for v, offset in zip(points[hips], (0, lift, chest[hips] + advance))
            )
            shape_leg(rig, pose, matrices, points, leg, hip_position, chest_scale[hips], lift=lift)
            for _, node, _, _ in leg:
                for axis in range(9):
                    adjustments[node, axis].append((frame, pose[node, axis]))
    for key, sequence in adjustments.items():
        motion[key] = (
            sequence[:1]
            if all(abs(value - sequence[0][1]) < 1 / 4096 for _, value in sequence)
            else sequence
        )

    # Scale each skin segment in relation to the previous one, keeping both
    # chains equal in every battle clip and tapering the long forearm and claw.
    for chain in forelimbs():
        parent_scale = 1
        segments = (
            ((1.10, 0.96), (0.90, 0.91), (0.83, 0.85), (0.95, 0.84), (0.90, 0.85))
            if dragonkin
            else FORELIMB
        )
        for name, (length, scale) in zip(chain[1:], segments, strict=True):
            node = rig.nodes[name]
            for first_axis, proportion in ((0, scale), (6, length)):
                factor = proportion / parent_scale
                for axis in range(first_axis, first_axis + 3):
                    key = (node, axis)
                    motion[key] = [
                        (frame, value * factor)
                        for frame, value in motion.get(key, ((0, rig.defaults[key]),))
                    ]
            parent_scale = scale
    shaped = emit_animation(clip, motion)
    if not dragonkin:
        return shaped

    if takeoff_start is not None:
        shaped = shape_takeoff(rig, shaped, motion, frames, takeoff_start, legs)
        shaped = takeoff_clearance(rig, shaped, motion, takeoff_start)

    # Segment rotations interpolate independently between keys. Check that
    # their composed pose keeps the toes above the floor during foot plants.
    _, shaped_tracks = channels(shaped)
    contacts = tuple(rig.nodes[side + tip] for side in ("Left", "Right") for tip in ("Toe", "Ball"))
    base_height = rig.nodes["Base"], 7
    corrections = {}
    for frame in range(finish + 1):
        _, points = rig.world(rig.values(shaped_tracks, frame))
        floor = min(points[node][1] for node in contacts)
        if floor < 0.070:
            corrections[frame] = (0.075 - floor) / rig.defaults[root, 1]
    if not corrections:
        return shaped
    original_frames = {frame for frame, _ in motion.get(base_height, ())}
    neighbours = {
        frame + offset for frame in corrections for offset in (-1, 0, 1) if 0 <= frame + offset <= finish
    }
    motion[base_height] = [
        (
            frame,
            sample(shaped_tracks, base_height, frame, rig.defaults[base_height])
            + corrections.get(frame, 0),
        )
        for frame in sorted(original_frames | neighbours | {0, finish})
    ]
    return emit_animation(clip, motion)


def shape_leg(rig, pose, matrices, points, leg, hip_position, hip_scale, *, lift=0):
    hip_socket, toe_base = leg[0][1], leg[3][1]
    hips = rig.bones[hip_socket]
    origins = (hips, hip_socket, hip_socket, hip_socket, toe_base, toe_base)
    targets = {}
    for i, ((_, node, factors, _), origin) in enumerate(zip(leg, origins, strict=True)):
        anchor = targets.get(origin, points[origin])
        x, y, z = (
            a + (v - b) * f
            for a, v, b, f in zip(anchor, points[node], points[origin], factors, strict=True)
        )
        targets[node] = (x, points[node][1] if i >= 2 else y, z)
    for (_, node, _, _), fraction in zip(leg, (1, 0.49, 0, 0, 0, 0), strict=True):
        x, y, z = targets[node]
        targets[node] = (x, y + lift * fraction, z)

    parent_position = hip_position
    parent_matrix = matrices[hips]
    parent_scale = hip_scale
    turn = None
    for i, (name, node, _, scale) in enumerate(leg):
        if i + 1 < len(leg):
            child = leg[i + 1][1]
            before = tuple(b - a for a, b in zip(points[node], points[child], strict=True))
            after = tuple(b - a for a, b in zip(targets[node], targets[child], strict=True))
            turn = swing(before, after, 1)
        target_matrix = product(turn, matrices[node])
        rig.pin_rotation(pose, name, orientation(parent_matrix), orientation(target_matrix))
        delta = tuple(v - a for v, a in zip(targets[node], parent_position, strict=True))
        for axis in range(3):
            pose[node, axis] *= scale / parent_scale
        for axis, basis in enumerate(zip(*parent_matrix), 6):
            position = sum(a * b for a, b in zip(delta, basis, strict=True)) / sum(v * v for v in basis)
            pose[node, axis] = position / parent_scale
        parent_position, parent_matrix, parent_scale = targets[node], target_matrix, scale


def shape_takeoff(rig, clip, motion, frames, start, legs):
    """Roll both feet over their planted forefeet before blending into flight."""
    _, tracks = channels(clip)
    _, stand = rig.world(rig.values(tracks, start))
    base, hips = (rig.nodes[name] for name in ("Base", "Hips"))
    scale = rig.defaults[rig.bones[base], 1]
    branches = tuple(tuple((name, node) for name, node, _, _ in leg) for leg in legs)
    keys = {(base, axis) for axis in (7, 8)}
    keys.update((node, axis) for leg in branches for _, node in leg for axis in range(3, 9))
    adjusted = {}
    for tick in frames:
        frame = tick - start
        if not 0 < frame < TAKEOFF_END:
            continue
        pose = rig.values(tracks, tick)
        _, original = rig.world(pose)
        flight = ease((frame - TAKEOFF_RELEASE) / (TAKEOFF_END - TAKEOFF_RELEASE))
        load = ease((frame - 4) / 24)
        airborne = max(0, frame - TAKEOFF_RELEASE)
        # Match the upward and rearward velocities on both sides of toe-off.
        push = min(1, max(0, (frame - 27) / (TAKEOFF_RELEASE - 27))) ** 2
        rise = 0.28 * airborne * ease(airborne / 9)
        y = stand[hips][1] - 0.95 * load + 2.15 * push + 0.28 * airborne
        z = stand[hips][2] - load - 0.85 * push - 0.12 * airborne
        pose[base, 7] += (y - original[hips][1]) * (1 - flight) / scale
        pose[base, 8] += (z - original[hips][2]) * (1 - flight) / scale
        pitch = radians(29) * ease((frame - 23) / 19)
        for leg in branches:
            plant_takeoff_leg(rig, pose, leg, stand, original, pitch, flight, rise, airborne)
        adjusted[tick] = {key: pose[key] for key in keys}

    for key in keys:
        ticks = sorted(
            set(adjusted)
            | {frame for frame, _ in motion.get(key, ())}
            | {start, start + TAKEOFF_RELEASE, start + TAKEOFF_END}
        )
        sequence = []
        for tick in ticks:
            value = (
                adjusted[tick][key] if tick in adjusted else sample(tracks, key, tick, rig.defaults[key])
            )
            if sequence and 3 <= key[1] < 6:
                value = near(value, sequence[-1][1])
            sequence.append((tick, value))
        first, release, last = (ticks.index(start + offset) for offset in (0, TAKEOFF_RELEASE, TAKEOFF_END))
        tolerance = 0.07 if 3 <= key[1] < 6 else 0.005
        motion[key] = (
            sequence[:first]
            + compact_takeoff_keys(sequence[first : release + 1], tolerance)[:-1]
            + compact_takeoff_keys(sequence[release : last + 1], tolerance)
            + sequence[last + 1 :]
        )
    return emit_animation(clip, motion)


def compact_takeoff_keys(sequence, tolerance):
    """Drop keys that interpolate within the tolerance between retained keys."""
    if len(sequence) <= 2:
        return sequence
    start, first = sequence[0]
    end, last = sequence[-1]
    slope = (last - first) / (end - start)
    error, index = max(
        (abs(value - (first + (frame - start) * slope)), i)
        for i, (frame, value) in enumerate(sequence[1:-1], 1)
    )
    if error <= tolerance:
        return [sequence[0], sequence[-1]]
    return compact_takeoff_keys(sequence[: index + 1], tolerance)[:-1] + compact_takeoff_keys(
        sequence[index:], tolerance
    )


def takeoff_clearance(rig, clip, motion, start):
    """Keep the tail and the wing downstroke clear of the floor as the hips rise."""
    _, tracks = channels(clip)
    tail = rig.nodes["Tail1"]
    wings = tuple(
        (
            f"{side}_wing_bone_base",
            rig.nodes[f"{side}_wing_bone_base"],
            sign,
            tuple(node for name, node in rig.nodes.items() if name.startswith(f"{side}_wing_bone")),
        )
        for side, sign in (("l", 1), ("r", -1))
    )
    keys = tuple(
        (node, axis) for node in (tail, *(root for _, root, _, _ in wings)) for axis in range(3, 6)
    )
    values = {key: {} for key in keys}
    for tick in range(start + 1, start + TAKEOFF_END):
        pose = rig.values(tracks, tick)
        before = {key: pose[key] for key in keys}
        matrices, points = rig.world(pose)
        clear_takeoff_tail(rig, pose, matrices, points, 0.25)
        for name, root, sign, nodes in wings:
            if min(points[node][1] for node in nodes) >= 0.20:
                continue
            x, y, _ = points[root]
            offsets = tuple((points[node][0] - x, points[node][1] - y) for node in nodes)
            lo, hi = 0, pi / 2
            for _ in range(12):
                angle = (lo + hi) / 2
                if min(y + sign * dx * sin(angle) + dy * cos(angle) for dx, dy in offsets) < 0.20:
                    lo = angle
                else:
                    hi = angle
            turn = rotation((0, 0, sign * degrees(hi)))
            rig.pin_rotation(
                pose,
                name,
                orientation(matrices[rig.bones[root]]),
                orientation(product(turn, matrices[root])),
            )
        for key in keys:
            if pose[key] != before[key]:
                values[key][tick] = pose[key]
    for key, changes in values.items():
        if changes:
            ticks = {tick + offset for tick in changes for offset in (-1, 0, 1)}
            ticks.update(tick for tick, _ in motion.get(key, ()))
            sequence = []
            for tick in sorted(ticks):
                value = changes.get(tick, sample(tracks, key, tick, rig.defaults[key]))
                sequence.append((tick, near(value, sequence[-1][1]) if sequence else value))
            motion[key] = sequence
    return emit_animation(clip, motion)


def plant_takeoff_leg(rig, pose, leg, stand, original, pitch, flight, rise, airborne):
    hip, knee, ankle, hock, ball, toe = (node for _, node in leg)
    matrices, current = rig.world(pose)
    pivot = stand[ball]
    x, _, z = stand[toe]
    x, _, z = unit((x - pivot[0], 0, z - pivot[2]))
    roll = swing((x, 0, z), (x * cos(pitch), -sin(pitch), z * cos(pitch)), 1)

    def mix(a, b):
        return tuple(x + (y - x) * flight for x, y in zip(a, b))

    targets = {hip: current[hip]}
    for node in (ankle, hock, ball, toe):
        offset = tuple(a - b for a, b in zip(stand[node], pivot))
        if node in (ankle, hock):
            offset = rotate(roll, offset)
        planted = tuple(a + b + c for a, b, c in zip(pivot, offset, (0, rise, -0.12 * airborne)))
        targets[node] = mix(planted, original[node])

    # Solve the knee in the original bend plane, keeping the two bones at
    # their standing lengths until the leg starts transitioning into flight.
    upper, lower = (
        dist(stand[a], stand[b]) * (1 - flight) + dist(original[a], original[b]) * flight
        for a, b in ((hip, knee), (knee, ankle))
    )
    origin = targets[hip]
    reach = tuple(a - b for a, b in zip(targets[ankle], origin))
    axis = unit(reach)
    requested = hypot(*reach)
    length = min(upper + lower - 0.035, max(abs(upper - lower) + 0.035, requested))
    along = (upper**2 - lower**2 + length**2) / (2 * length)
    bend = unit(
        cross(cross(axis, tuple(a - b for a, b in zip(mix(stand[knee], original[knee]), origin))), axis)
    )
    offset = tuple(a * (length - requested) for a in axis)
    for node in (ankle, hock, ball, toe):
        targets[node] = tuple(a + b for a, b in zip(targets[node], offset))
    height = sqrt(upper**2 - along**2)
    targets[knee] = tuple(p + a * along + b * height for p, a, b in zip(origin, axis, bend))

    for (name, node), (child_name, child) in zip(leg, leg[1:]):
        parent_matrix = rig.world(pose)[0][rig.bones[node]]
        turn = swing(
            direction(rig, current, name, child_name),
            tuple(b - a for a, b in zip(targets[node], targets[child])),
            1,
        )
        rig.pin_rotation(pose, name, orientation(parent_matrix), orientation(product(turn, matrices[node])))
        applied = rig.world(pose)[0][node]
        delta = tuple(y - x for x, y in zip(targets[node], targets[child]))
        for channel, value in enumerate(local_vector(applied, delta), 6):
            pose[child, channel] = value


def grounded_assets(disc, model="asnd", *, slender=False, dragonkin=False):
    """Generate an isolated preview from the user's local disc."""
    assert model in WYVERNS
    entries = {name: (offset, size) for name, offset, size in files(disc)}
    white = unpack(disc.read(*entries["zu/wht1/wht1_br.pak"]))
    red = unpack(disc.read(*entries["zu/red2/red2_br.pak"]))
    assert white["red1_poi_no.ga"] == red["red1_poi_no.ga"]
    mount = unpack(disc.read(*entries[f"zu/{model}/{model}_sw.pak"]))
    skeleton = mount[model + ".g"]
    staged = GroundedMotion(mount, white, model, dragonkin=dragonkin)
    assets = {
        "wht1.gs": clean_mesh(skeleton, mount[model + ".gs"]),
        "wht1.g": breath_socket(skeleton, white["wht1.g"], dragonkin=dragonkin),
    }
    for action in ("poi", "at1", "cr1", "dam", "dog", "ded"):
        name = f"red1_{action}_no.ga"
        event_source = white[name]
        if action == "poi":
            assets[name] = staged.encode(
                event_source,
                lambda end, f: (
                    staged.standing(staged.ready_end * f / end, staged.dragon_idle_end * f / end)
                    if 0 < f < end
                    else staged.stance
                ),
            )
        elif action == "cr1":
            assets[name] = staged.encode(
                critical_events(event_source),
                staged.critical,
                keyframes=(80, 104, *approach_keyframes(CRITICAL_APPROACH_START)),
            )
        elif action == "at1":
            assets[name] = staged.encode(
                normal_events(event_source), staged.attack, keyframes=approach_keyframes()
            )
        elif action == "dam":
            assets[name] = staged.encode(event_source, staged.hurt, keyframes=(3, 6, 9, 26))
        elif action == "dog":
            assets[name] = staged.encode(event_source, staged.dodge, keyframes=(18, 39, 42))
        else:
            assets[name] = staged.encode(event_source, staged.retreat, step=8)
        if slender:
            takeoff = {"at1": 0, "cr1": CRITICAL_APPROACH_START}.get(action)
            assets[name] = slender_mount_clip(
                skeleton, assets[name], dragonkin=dragonkin, takeoff_start=takeoff
            )
    return assets
