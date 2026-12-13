"""Give the recruited traveller combat motions on the hooded map rig."""

import struct

from black_dragon_breath_clip import KEY, TRACK, interpolate, relocate, tracks
from laguz_assets import unpack
from laguz_item_reference_audit import files
from laguz_transform_lab import rom
from patch_ppc import PPC, branch
from rom_patch import Gcz

BASE, ACTIONS, CLIPS, END = 0x81792000, 0x81792300, 0x81792340, 0x8179A000
POSE_NAME, POSE_CALLS = 0x8004A290, ((0x8004F4E8, 31), (0x8004FB68, 27))
CLIP_LOADERS = (0x80062C14, 0x80062C74)
MOTIONS = {6: "tackle", 7: "escape", 8: "ready", 9: "damage", 10: "trans", 11: "dead"}
BEQ, BNE, BLT, BGE, BGT = 0x41820000, 0x40820000, 0x41800000, 0x40800000, 0x41810000

# Keep the hood rig's rest angles and skin weights. Transfer only the change
# in each joint from the first frame, reducing turns authored for bare arms.
JOINTS = {
    1: (8, 0.55),
    3: (10, 0.50),
    8: (24, 0.55),
    9: (25, 0.55),
    11: (22, 0.55),
    12: (23, 0.55),
    14: (19, 0.55),
    15: (20, 0.55),
    17: (26, 0.65),
    18: (27, 0.65),
    19: (28, 0.65),
    21: (30, 0.65),
    22: (31, 0.65),
    23: (32, 0.65),
}

# These are the low side and back joints of the long cloak. The hood and
# collar keep their original motion, including when the actor kneels.
HEM_TRACKS = {
    (8, 5): (1.8, 3.2, 0.00),
    (11, 5): (1.8, 3.2, 0.04),
    (14, 5): (2.0, 5.4, 0.02),
    (15, 5): (1.7, 3.8, 0.08),
    (9, 3): (1.5, 2.2, 0.06),
    (12, 3): (1.5, 2.2, 0.10),
}
# Start, peak, settle and relative strength as fractions of the clip.
HEM_REACTION = {
    "tackle": (0.16, 0.47, 0.86, 1.0),
    "escape": (0.10, 0.39, 0.84, 0.8),
    "damage": (0.05, 0.31, 0.78, 0.9),
    "dead": (0.09, 0.35, 0.65, 1.1),
}


def encode_curve(values, precision):
    while any(abs(value) * (1 << precision) > 32767 for _, value in values):
        assert precision > 0
        precision -= 1
    return precision, [(frame, round(value * (1 << precision))) for frame, value in values]


def idle_sway(clip):
    event, _, _, table, keys, bones, parts = tracks(clip)
    assert not event
    output = bytearray(clip)
    for (bone, axis), (gain, _, _) in HEM_TRACKS.items():
        index = bones[bone][axis]
        channel, precision, flags, end, samples = parts[index]
        _, _, _, _, count, start = TRACK.unpack_from(clip, table + index * TRACK.size)
        initial = samples[0][1]
        values = [
            (frame, (initial + (value - initial) * gain) / (1 << precision)) for frame, value in samples
        ]
        precision, changed = encode_curve(values, precision)
        TRACK.pack_into(output, table + index * TRACK.size, channel, precision, flags, end, count, start)
        for offset, pair in enumerate(changed, start):
            KEY.pack_into(output, keys + offset * KEY.size, *pair)
    return bytes(output)


def hem_reaction(samples, precision, first, end, action, amplitude, delay):
    start, peak, settle, strength = HEM_REACTION[action]
    start, peak, settle = (first + (point + delay) * (end - first) for point in (start, peak, settle))
    frames = sorted(
        {
            *(frame for frame, _ in samples),
            *(round(start + (settle - start) * number / 8) for number in range(9)),
            round(peak),
        }
    )
    values = []
    for frame in frames:
        if frame <= peak:
            weight = max(0.0, (frame - start) / (peak - start))
        else:
            weight = max(0.0, (settle - frame) / (settle - peak))
        weight *= weight * (3 - 2 * weight)
        base = interpolate(samples, frame) / (1 << precision)
        values.append((frame, base + strength * amplitude * weight))
    return encode_curve(values, precision)


def retarget(hood, motion, *, preserve_cloth=False, action=None):
    _, first, last, table, keys, target_bones, target_tracks = tracks(hood)
    event, source_first, end, _, _, source_bones, source_tracks = tracks(motion)
    assert first == source_first == 1 and end > first
    replaced = {}
    for joint, (source_joint, gain) in JOINTS.items():
        if preserve_cloth and 3 <= joint <= 16:
            continue
        for channel, index in target_bones[joint].items():
            source_index = source_bones.get(source_joint, {}).get(channel)
            if source_index is None:
                continue
            _, precision, flags, _, original = target_tracks[index]
            _, source_precision, _, _, samples = source_tracks[source_index]
            neutral = original[0][1] / (1 << precision)
            strength = gain / (1 << source_precision)
            initial = interpolate(samples, first)
            frames = sorted({first, end, *(frame for frame, _ in samples if first <= frame <= end)})
            values = [
                (frame, neutral + strength * (interpolate(samples, frame) - initial)) for frame in frames
            ]
            precision, retargeted = encode_curve(values, min(precision, 8))
            replaced[index] = (channel, precision, flags, end, retargeted)

    out = bytearray(hood[:keys])
    struct.pack_into(">I", out, 0x10, struct.unpack_from(">I", motion, 0x10)[0])
    struct.pack_into(">I", out, 0x18, end)
    index = 0
    hems = (
        {
            target_bones[bone][axis]: (amplitude, delay)
            for (bone, axis), (_, amplitude, delay) in HEM_TRACKS.items()
        }
        if action in HEM_REACTION
        else {}
    )
    for track, (channel, precision, flags, finish, samples) in enumerate(target_tracks):
        if track in replaced:
            channel, precision, flags, finish, samples = replaced[track]
        elif finish > first:
            samples = [(first + round((f - first) * (end - first) / (last - first)), v) for f, v in samples]
            finish = end
        if track in hems:
            precision, samples = hem_reaction(samples, precision, first, end, action, *hems[track])
            finish = end
        TRACK.pack_into(
            out, table + track * TRACK.size, channel, precision, flags, finish, len(samples), index
        )
        out.extend(b"".join(KEY.pack(*sample) for sample in samples))
        index += len(samples)

    # The native tackle contact and transform event remain at their authored
    # frames. Rebase the event-bank offsets before relocating the clip.
    if event:
        event_bank = bytearray(motion[event:])
        for offset in range(0, 0x24, 4):
            (pointer,) = struct.unpack_from(">I", event_bank, offset)
            if pointer:
                assert event <= pointer < len(motion)
                struct.pack_into(">I", event_bank, offset, pointer + len(out) - event)
        struct.pack_into(">I", out, 0, len(out))
        out.extend(event_bank)
    return bytes(out)


def build(recruit_pid, state, human_job):
    payload = {}
    address = CLIPS
    disc = Gcz(rom.WIDE)
    try:
        paths = {name: (offset, size) for name, offset, size in files(disc)}
        hood = idle_sway(unpack(disc.read(*paths["ymu/cathood/pack.cmp"]))["wait_N.ga"])
        for action, name in MOTIONS.items():
            motion = disc.read(*paths[f"ymu/bl_kl/{name}_N.ga"])
            clip = relocate(retarget(hood, motion, preserve_cloth=True, action=name), address)
            clip += bytes(-len(clip) % 4)
            assert address + len(clip) <= END
            payload[ACTIONS + action * 4] = address
            payload.update(
                {address + 4 * n: word for n, (word,) in enumerate(struct.iter_unpack(">I", clip))}
            )
            address += len(clip)
    finally:
        disc.f.close()

    c = PPC(BASE, ACTIONS)
    hooks, preimages = {}, {}
    for site, unit in POSE_CALLS:
        c.label(f"pose_{unit}")
        c.mr(5, unit)
        c.jmp("pose")
        preimages[site] = branch(site, POSE_NAME, True)
        hooks[site] = branch(site, c.labels[f"pose_{unit}"], True)
    c.label("pose")
    c.cmp(4, min(MOTIONS))
    c.j(BLT, "native_pose")
    c.cmp(4, max(MOTIONS) + 1)
    c.j(BGE, "native_pose")
    c.load_address(12, state + 4)
    c.lwz(0, 12, 0)
    c.cmp(0, 2)
    c.j(BLT, "native_pose")
    c.cmp(0, 3)
    c.j(BGT, "native_pose")
    c.lwz(12, 5, 0x188)
    c.cmp(12, 0)
    c.j(BEQ, "native_pose")
    c.lwz(11, 12, 0)
    c.load_address(12, recruit_pid)
    c.cmpw(11, 12)
    c.j(BNE, "native_pose")
    # Transform can select the human mesh before it updates the actor's job.
    c.cmp(4, 10)
    c.j(BEQ, "model_path")
    c.lwz(12, 5, 0x18C)
    c.cmp(12, 0)
    c.j(BEQ, "native_pose")
    c.lhz(0, 12, 0x38)
    c.cmp(0, human_job)
    c.j(BNE, "native_pose")
    c.label("model_path")
    c.lwz(11, 3, 4)
    c.cmp(11, 0)
    c.j(BEQ, "native_pose")
    c.lwz(0, 11, 0)
    c.load_address(12, 0x626C5F6B)  # bl_k
    c.cmpw(0, 12)
    c.j(BNE, "native_pose")
    c.lhz(0, 11, 4)
    c.cmp(0, 0x6C2F)  # l/
    c.j(BNE, "native_pose")
    c.load_address(3, ACTIONS)
    c.slwi(4, 4, 2)
    c.add(3, 3, 4)
    c.e(0x4E800020)
    c.label("native_pose")
    c.tail(POSE_NAME)

    for loader in CLIP_LOADERS:
        preimages[loader] = 0x9421FFF0
        hooks[loader] = branch(loader, c.pc)
        c.load_address(12, ACTIONS + 4 * min(MOTIONS))
        c.sub(11, 3, 12)
        c.li(12, 4 * len(MOTIONS))
        c.cmpw(11, 12, unsigned=True)
        c.j(BGE, f"native_{loader}")
        c.andi(0, 11, 3)
        c.j(BNE, f"native_{loader}")
        c.lwz(3, 3, 0)
        c.e(0x4E800020)
        c.label(f"native_{loader}")
        c.e(preimages[loader])
        c.tail(loader + 4)
    assert all(rom.u32(site) == expected for site, expected in preimages.items())
    return payload | c.finish(), hooks, preimages
