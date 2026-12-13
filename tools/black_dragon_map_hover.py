"""Adjust the tucked hind leg in Kurthnaga's map hover."""

import struct

from black_dragon_breath_clip import KEY, TRACK, tracks
from laguz_assets import unpack
from laguz_item_reference_audit import files
from laguz_transform_lab import rom
from patch_ppc import PPC, branch
from tactical_pull_targets import UNITS


# The map wyvern starts with the left thigh brought forward and the knee
# folded higher. Ease the hip and knee together to keep the foot's pitch.
LEFT_HIND_LEG = {71: {3: 24, 5: 5}, 72: {3: -22}, 73: {3: -2}}
POSE_CLIP = 0x8005F924
POSE_CALLS = (0x80060D0C, 0x80060F44)
WAIT_FIELDS = {0x00: 0, 0x0C: 17, 0x10: 1, 0x14: 1, 0x18: 60, 0x1C: 63}
WAIT_OFFSETS = {0x20: 0x30, 0x24: 0x420, 0x2C: 0xAD4}


def adjust(raw):
    events, _, _, table, keys, bones, channels = tracks(raw)
    assert events == 0
    assert all(
        struct.unpack_from(">I", raw, field)[0] == value
        for field, value in (WAIT_FIELDS | WAIT_OFFSETS).items()
    )
    result = bytearray(raw)
    for bone, axes in LEFT_HIND_LEG.items():
        for axis, degrees in axes.items():
            index = bones[bone][axis]
            _, precision, _, _, samples = channels[index]
            track = table + index * TRACK.size
            (start,) = struct.unpack_from(">I", raw, track + 8)
            shift = round(degrees * (1 << precision))
            values = [value + shift for _, value in samples]
            divisor = 1
            while any(not -32768 <= round(value / divisor) <= 32767 for value in values):
                precision -= 1
                divisor *= 2
            result[track + 2] = precision
            for i, (frame, value) in enumerate(samples, start):
                KEY.pack_into(result, keys + i * KEY.size, frame, round((value + shift) / divisor))
    return bytes(result)


def load(disc):
    path = "ymu/dragon_2as/pack.cmp"
    _, offset, length = next(row for row in files(disc) if row[0] == path)
    return adjust(unpack(disc.read(offset, length))["wait_N.ga"])


def build(entry, clip, recruit_pid):
    """Return the private clip to the pose decoder without taking ownership."""
    from black_dragon_map_appearance import MODEL_OFFSET, UNIT_CAPACITY, UNIT_STRIDE

    hooks = {site: (branch(site, POSE_CLIP, True), branch(site, entry, True)) for site in POSE_CALLS}
    assert all(rom.u32(site) == original for site, (original, _) in hooks.items())
    code = PPC(entry, clip)
    code.load_address(12, UNITS + MODEL_OFFSET)
    code.sub(11, 3, 12)
    code.load_address(10, UNIT_STRIDE * UNIT_CAPACITY)
    code.cmpw(11, 10, unsigned=True)
    code.j(0x40800000, "native")
    code.li(10, UNIT_STRIDE)
    code.x(459, 9, 11, 10)  # divwu
    code.d(7, 9, 9, UNIT_STRIDE)
    code.cmpw(9, 11)
    code.j(0x40820000, "native")
    for register, offset in ((11, 0x188 - MODEL_OFFSET), (10, 0x48), (8, 0x44)):
        code.lwz(register, 3, offset)
        code.cmp(register, 0)
        code.j(0x41820000, "native")
    code.lwz(11, 11, 0)
    code.load_address(12, recruit_pid)
    code.cmpw(11, 12)
    code.j(0x40820000, "native")
    code.lwz(10, 10, 8)
    code.load_address(12, 0x46BBE8F6)
    code.cmpw(10, 12)
    code.j(0x40820000, "native")
    for offset, expected in WAIT_FIELDS.items():
        code.lwz(11, 8, offset)
        code.cmp(11, expected)
        code.j(0x40820000, "native")
    for offset, relative in WAIT_OFFSETS.items():
        code.lwz(11, 8, offset)
        code.addi(10, 8, relative)
        code.cmpw(11, 10)
        code.j(0x40820000, "native")
    code.load_address(3, clip)
    code.e(0x4E800020)  # blr
    code.label("native")
    code.tail(POSE_CLIP)
    return code.finish(), hooks
