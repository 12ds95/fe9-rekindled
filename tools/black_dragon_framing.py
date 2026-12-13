"""Full-battle framing for the recruited black dragon."""

import struct

from laguz_transform_lab import branch, rom
from patch_ppc import PPC

PROJECT_SITE, GX_PROJECTION = 0x800668E8, 0x8021F400
PROJECTION_SITES = (PROJECT_SITE, 0x80066DE8, 0x80066EC0, 0x80066FCC, 0x80067164, 0x80067258)
FRAME_SITE, FRAME_STORE = 0x8005F3A8, 0xD3FE0058
CRITICAL_CLIP = 0x14
BASE_SCALE, FRAME_MODEL, CRITICAL_FRAME = 0x20, 0x24, 0x28
SCALE = 0.82
CLIMB_SCALE, CLIMB_VERTICAL = 0.74, 0.22
CLIMB_START, CLIMB_FULL, CLIMB_RETURN, CLIMB_END = 168, 218, 237, 268


def climb_projection(frame):
    weight = min(
        1,
        max(
            0,
            min(
                (frame - CLIMB_START) / (CLIMB_FULL - CLIMB_START),
                (CLIMB_END - frame) / (CLIMB_END - CLIMB_RETURN),
            ),
        ),
    )
    eased = weight * weight * (3 - 2 * weight)
    return SCALE + (CLIMB_SCALE - SCALE) * eased, CLIMB_VERTICAL * eased


def framing_table():
    return b"".join(struct.pack(">2f", *climb_projection(frame)) for frame in range(CLIMB_START, CLIMB_END))


def build(entry, state, table):
    """Keep the native camera path and ease only the critical climb perspective."""
    code = PPC(entry, entry + 0x180)
    code.cmp(4, 0)
    code.j(0x40820000, "native")
    code.load_address(12, state)
    code.lwz(11, 12, 0)
    code.cmp(11, 1)
    code.j(0x40820000, "native")

    code.enter(size=0x70)
    code.mr(10, 3)
    code.addi(3, 1, 0x10)
    code.li(9, 0)
    code.label("copy")
    code.x(23, 11, 10, 9)  # lwzx
    code.x(151, 11, 3, 9)  # stwx
    code.addi(9, 9, 4)
    code.cmp(9, 64)
    code.j(0x40820000, "copy")
    code.d(48, 0, 12, BASE_SCALE)
    code.lwz(11, 12, CRITICAL_FRAME)
    # Positive IEEE 754 encodings sort as unsigned integers. The bounds also reject invalid frames.
    for frame, condition in ((CLIMB_START, 0x41800000), (CLIMB_END, 0x40800000)):
        (bits,) = struct.unpack(">I", struct.pack(">f", frame))
        code.load_address(0, bits)
        code.cmpw(11, 0, unsigned=True)
        code.j(condition, "apply")
    code.d(48, 1, 12, CRITICAL_FRAME)
    code.e(0xFC20081E)  # fctiwz f1,f1
    code.d(54, 1, 1, 0x50)
    code.lwz(11, 1, 0x54)
    code.addi(11, 11, -CLIMB_START)
    code.slwi(11, 11, 3)
    code.load_address(12, table)
    code.add(12, 12, 11)
    code.d(48, 0, 12, 0)
    code.d(48, 2, 12, 4)
    code.d(48, 1, 10, 24)
    code.e(0xEC210032)  # fmuls f1,f1,f0
    code.e(0xEC21102A)  # fadds f1,f1,f2
    code.d(52, 1, 3, 24)
    code.jmp("scale")
    code.label("apply")
    code.d(48, 1, 10, 24)
    code.e(0xEC210032)  # fmuls f1,f1,f0
    code.d(52, 1, 3, 24)
    code.label("scale")
    for offset in (0, 8, 20):
        code.d(48, 1, 10, offset)
        code.e(0xEC210032)  # fmuls f1,f1,f0
        code.d(52, 1, 3, offset)
    code.call(GX_PROJECTION)
    code.leave(size=0x70)
    code.label("native")
    code.tail(GX_PROJECTION)

    code.label("track")
    code.e(FRAME_STORE)
    code.load_address(12, state)
    code.lwz(11, 12, 0)
    code.cmp(11, 1)
    code.j(0x40820000, "advance")
    code.lwz(11, 12, CRITICAL_CLIP)
    code.cmp(11, 0)
    code.j(0x41820000, "advance")
    code.cmpw(11, 31)
    code.j(0x41820000, "remember")
    # The other actor can advance its animation between the dragon and the camera.
    code.lwz(11, 12, FRAME_MODEL)
    code.cmpw(11, 30)
    code.j(0x40820000, "advance")
    code.li(11, 0)
    code.stw(11, 12, FRAME_MODEL)
    code.stw(11, 12, CRITICAL_FRAME)
    code.jmp("advance")
    code.label("remember")
    code.stw(30, 12, FRAME_MODEL)
    code.d(52, 31, 12, CRITICAL_FRAME)
    code.label("advance")
    code.tail(FRAME_SITE + 4)

    # Camera restores after an overlay must submit the same perspective as the
    # initial draw. The shared hook passes orthographic projections through.
    hooks = {}
    for site in PROJECTION_SITES:
        original = branch(site, GX_PROJECTION, True)
        assert rom.u32(site) == original
        hooks[site] = original, branch(site, entry, True)
    assert rom.u32(FRAME_SITE) == FRAME_STORE
    hooks[FRAME_SITE] = FRAME_STORE, branch(FRAME_SITE, code.labels["track"])
    return code.finish(), hooks
