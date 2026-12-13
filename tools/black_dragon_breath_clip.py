"""Retarget FE09's dragon breath motion and markers onto the map wyvern."""

from bisect import bisect_right
import struct

from laguz_item_reference_audit import files

FRAMES, RELEASE, SOUND = 60, 33, 34
CRITICAL_FRAMES, CRITICAL_RELEASE = 78, 48
BONE = struct.Struct(">4I")
TRACK = struct.Struct(">HBBHHI")
KEY = struct.Struct(">Hh")


def tracks(data):
    events, _, _, _, _, first_frame, duration, bones, bone_table, table, extra, keys = struct.unpack_from(
        ">12I", data
    )
    assert bone_table == 0x30 and bone_table + bones * BONE.size == table
    assert extra == 0 and (keys - table) % TRACK.size == 0
    by_bone = {}
    for node, mask, first, count in BONE.iter_unpack(data[bone_table:table]):
        by_bone[node] = {
            TRACK.unpack_from(data, table + k * TRACK.size)[0]: k for k in range(first, first + count)
        }
    result = []
    for channel, precision, flags, last, count, start in TRACK.iter_unpack(data[table:keys]):
        samples = [KEY.unpack_from(data, keys + KEY.size * i) for i in range(start, start + count)]
        assert all(a[0] <= b[0] for a, b in zip(samples, samples[1:]))
        result.append((channel, precision, flags, last, samples))
    return events, first_frame, duration, table, keys, by_bone, result


def interpolate(samples, frame):
    at = bisect_right(samples, (frame, 32768))
    if at == 0:
        return samples[0][1]
    if at == len(samples):
        return samples[-1][1]
    before, a = samples[at - 1]
    after, b = samples[at]
    return a + (b - a) * (frame - before) / (after - before)


def retarget(ready, breath, *, critical_motion=None):
    """Keep the wyvern skeleton and idle motion, retarget its pitch and neck."""
    _, first, duration, table, keys, bones, channels = tracks(ready)
    event, _, breath_frames, _, _, source_bones, source = tracks(breath)
    assert (first, duration, breath_frames) == (1, FRAMES, 163)
    events = bytearray(breath[event:])
    assert len(events) == 64 and struct.unpack_from(">6H", events, 52) == (87, 1, 2, 88, 1, 0x655)
    length, release, source_end, source_release = FRAMES, RELEASE, breath_frames, 87
    if critical_motion is not None:
        offset, _, source_frames, _, _, source_bones, source = tracks(critical_motion)
        assert source_frames == 264
        assert struct.unpack_from(">HHH", critical_motion, offset + 56) == (90, 1, 2)
        # The original clip has two casts. A critical battle round consumes
        # only one release. Reuse the first anticipation and follow-through.
        length, release, source_end, source_release = CRITICAL_FRAMES, CRITICAL_RELEASE, 134, 90

        def remap(frame):
            if frame <= release:
                return 1 + (frame - 1) * (source_release - 1) / (release - 1)
            return source_release + (frame - release) * (source_end - source_release) / (length - release)

    else:

        def remap(frame):
            return 1 + (frame - 1) * (source_end - 1) / (length - 1)

    # Preserve the ready pose at both ends. The red/white dragon's neck and
    # head rotations supply the anticipation and release around marker 2.
    replaced = set()
    for target_node, source_node, axis, strength in ((2, 6, 3, 0.38), (13, 14, 5, 0.32), (16, 17, 3, 0.55)):
        index = bones[target_node][axis]
        replaced.add(index)
        channel, precision, flags, last, base = channels[index]
        _, source_precision, _, _, motion = source[source_bones[source_node][axis]]
        source_neutral = interpolate(motion, 1)
        if critical_motion is None:
            frames = sorted(
                {
                    1,
                    length,
                    release,
                    *(f for f, _ in base),
                    *(round(1 + (f - 1) * (length - 1) / (source_end - 1)) for f, _ in motion),
                }
            )
        else:
            frames = range(1, length + 1)
        new_precision = 8
        adjusted = []
        for frame in frames:
            source_frame = remap(frame)
            base_frame = 1 + (frame - 1) * (FRAMES - 1) / (length - 1)
            neutral = interpolate(base, base_frame) / (1 << precision)
            delta = (interpolate(motion, source_frame) - source_neutral) / (1 << source_precision)
            settle = min(1, (length - frame) / 8)
            adjusted.append((frame, round((neutral + strength * delta * settle) * (1 << new_precision))))
        channels[index] = channel, new_precision, flags, length if critical_motion else last, adjusted

    out = bytearray(ready[:keys])
    struct.pack_into(">I", out, 0x10, 0)  # finish once and return to the native ready pose
    struct.pack_into(">I", out, 0x18, length)

    def stretch(frame):
        return round(1 + (frame - 1) * (length - 1) / (FRAMES - 1))

    offset = 0
    for index, (axis, scale, flags, last, samples) in enumerate(channels):
        if critical_motion is not None and index not in replaced:
            samples = [(stretch(frame), value) for frame, value in samples]
            last = stretch(last)
        TRACK.pack_into(out, table + index * TRACK.size, axis, scale, flags, last, len(samples), offset)
        out.extend(b"".join(KEY.pack(*key) for key in samples))
        offset += len(samples)
    struct.pack_into(">I", out, 0, len(out))
    struct.pack_into(">I", events, 0, len(out) + 40)
    struct.pack_into(">H", events, 52, release)
    struct.pack_into(">H", events, 58, release + 1)
    out.extend(events)
    return bytes(out)


def load(disc, *, critical=False):
    entries = {name: (offset, size) for name, offset, size in files(disc)}
    ready = disc.read(*entries["ymu/dragon_2as/ready_N.ga"])
    breath = disc.read(*entries["ymu/dragon_wh/magic1_N.ga"])
    critical_motion = disc.read(*entries["ymu/dragon_wh/magic2_N.ga"]) if critical else None
    return retarget(ready, breath, critical_motion=critical_motion)


def relocate(raw, address):
    """Apply the native GA initializer's pointer fixups to a reserved clip."""
    clip = bytearray(raw)

    def pointer(offset):
        (relative,) = struct.unpack_from(">I", raw, offset)
        if relative:
            assert relative < len(raw)
            struct.pack_into(">I", clip, offset, address + relative)
        return relative

    assert not struct.unpack_from(">I", raw, 0xC)[0] & 8
    for offset in (4, 0x20, 0x24, 0x28, 0x2C):
        pointer(offset)
    if events := pointer(0):
        for offset in range(0, 0x20, 4):
            if bank := pointer(events + offset):
                struct.pack_into(">I", clip, bank + 4, address + bank + 8)
        pointer(events + 0x20)
    return bytes(clip)
