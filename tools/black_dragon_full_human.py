"""Build the full-battle archive for Kurthnaga's hooded human form."""

import struct

from black_dragon_battle_lab import channels, emit_animation, sample
from black_dragon_breath_clip import tracks
from black_dragon_human_model import KURTHNAGA, assets as human_model
from black_dragon_human_motion import retarget
from laguz_assets import unpack


MODEL = "khood"
DONOR = "zu/nasr/nasr_no.pak"
PACK_PATH = f"zu/{MODEL}/{MODEL}_no.pak"
TEXTURE_PATH = f"zu/{MODEL}/{MODEL}.tpl"
DBX_BASE, DBX_TABLE, DBX_END = 0x81784B00, 0x81784F00, 0x81785000
ROOT_SCALE = 1.0
ROOT_LOCATOR = "_root_"
MODEL_SCALE = 0.56
MOTIONS = {
    "poi_no": None,
    "dam_no": "damage",
    "dam_no_dog": "damage",
    "ded_no": "dead",
    "dog_no": "escape",
    "dog_no_dog": "escape",
}


def dbx(disc, entries):
    native = unpack(disc.read(*entries["zdbx.cmp"]))
    model = native["zu/nasr.dbx"].split(b"{", 1)[1].replace(b"nasr", MODEL.encode())
    param = native["zu/nasr_prm.dbx"].split(b"{", 1)[1]
    param = param.replace(b"nasr", MODEL.encode()).replace(b"PID_NASIR\tnasir", b"PID_KURTHNAGA\tkhood")
    for variant in (b"1", b"2", b"3"):
        param = param.replace(MODEL.encode() + variant, MODEL.encode())
    assert f"\t{ROOT_SCALE}\r\n".encode() in param
    records = []
    address = DBX_BASE
    for suffix, data in (("", model), ("_prm", param)):
        path = f"zu/{MODEL}{suffix}.dbx".encode() + b"\0"
        raw = path + b"{" + data + b"\0"
        records.append((address, raw, address + len(path)))
        address += (len(raw) + 3) & -4
    assert address <= DBX_TABLE
    return tuple(records)


def archive(members):
    raw = bytearray(struct.pack(">4sHH", b"pack", len(members), 0) + bytes(16 * len(members)))
    names = []
    for name in members:
        names.append(len(raw))
        raw.extend(name.encode("ascii") + b"\0")
    for i, ((_, member), name) in enumerate(zip(members.items(), names, strict=True)):
        raw.extend(bytes(-len(raw) % 32))
        struct.pack_into(">4I", raw, 8 + 16 * i, 0, name, len(raw), len(member))
        raw.extend(member)
    return bytes(raw)


def battle_rig(skeleton):
    # The full-battle blend looks up the locomotion locator by this name.
    original = b"Body_locator\0"
    marker = ROOT_LOCATOR.encode("ascii") + b"\0"
    strings, _, nodes = struct.unpack_from(">3I", skeleton, 4)
    assert skeleton[strings:].count(original) == 1 and marker not in skeleton[strings:]
    assert struct.unpack_from(">i", skeleton, nodes) == (-1,)
    assert struct.unpack_from(">3f", skeleton, nodes + 0x40) == (1.0, 1.0, 1.0)
    rig = bytearray(skeleton[:strings])
    struct.pack_into(">3f", rig, nodes + 0x40, MODEL_SCALE, MODEL_SCALE, MODEL_SCALE)
    rig.extend(skeleton[strings:].replace(original, marker.ljust(len(original), b"\0")))
    return bytes(rig)


def assets(disc, entries):
    human = human_model(disc, entries)
    stock = unpack(disc.read(*entries[DONOR]))
    idle = human["wait_N.ga"]
    members = {
        f"{MODEL}.g": battle_rig(human["skeleton.g"]),
        f"{MODEL}.gs": human["body.gs"],
        f"{MODEL}.tpl": human["tex_0.tpl"],
    }
    for action, name in MOTIONS.items():
        source = stock[f"nasr_{action}.ga"]
        clip = (
            retarget(
                idle, disc.read(*entries[f"{KURTHNAGA}/{name}_N.ga"]), preserve_cloth=True, action=name
            )
            if name
            else idle
        )
        _, first, end, *_ = tracks(clip)
        duration = tracks(source)[2]
        _, curves = channels(clip)
        # Preserve the native full-battle animation clock and event bank.
        # The native garment channels keep the collar and hem on their own rig.
        motion = {}
        for key, (_, keys) in curves.items():
            frames = {
                0,
                duration,
                *(round((frame - first) * duration / (end - first)) for frame, _ in keys),
            }
            motion[key] = [
                (frame, sample(curves, key, first + frame * (end - first) / duration))
                for frame in sorted(frames)
            ]
        # Keep the uniform model scale through every native pose transition.
        for axis in range(3):
            motion[0, axis] = [(0, MODEL_SCALE), (duration, MODEL_SCALE)]
        members[f"{MODEL}_{action}.ga"] = emit_animation(source, motion)
    pack = archive(members)
    donor_length = entries[DONOR][1]
    assert len(pack) <= donor_length
    return dbx(disc, entries), pack, donor_length
