"""Aim the private full-battle dragon breath from the muzzle at the defender."""

from math import degrees
import struct

from laguz_transform_lab import branch, rom
from patch_ppc import PPC

TARGET = 0x8011124C
ROTATION = 0x8014ECA4
PLUME_DRAW, DRAW_MODEL = 0x800534F0, 0x8006BD58
PLUME_FADE_START, PLUME_VISIBLE_FRAME = 9, 16
VECTOR_LENGTH = 0x801FDB84
ACOS = 0x80232E70


def build(entry, clip, effect_name, *, measurement=None):
    """Preserve the native attachment and orientation for all other effects."""
    code = PPC(entry, entry + 0x1E0)
    code.label("target")
    code.li(5, 0)
    code.lwz(11, 31, 0xE0)
    code.cmp(11, 0)
    code.j(0x41820000, "target_done")
    code.lwz(11, 11, 0x44)
    if isinstance(clip, tuple):
        code.cmp(11, 0)
        code.j(0x41820000, "target_done")
        for address in clip:
            code.load_address(12, address)
            code.lwz(12, 12, 0)
            code.cmpw(11, 12)
            code.j(0x41820000, "private_target")
        code.jmp("target_done")
        code.label("private_target")
    else:
        code.load_address(12, clip)
        code.cmpw(11, 12)
        code.j(0x40820000, "target_done")
    code.li(5, 1)
    code.label("target_done")
    code.tail(TARGET + 4)

    code.label("rotation")
    code.e(0xD01F0054)  # Retain the native pitch unless this is the private plume.
    code.lwz(11, 31, 0xB0)
    code.cmp(11, 0)
    code.j(0x41820000, "rotation_done")
    for offset in (0x30, 0x2C, 0):
        code.lwz(11, 11, offset)
    code.load_address(12, effect_name)
    code.cmpw(11, 12)
    code.j(0x40820000, "rotation_done")
    code.enter(size=0x30)

    def difference(dest, axis):
        code.d(48, 0, 31, 0x48 + 4 * axis)
        code.d(48, dest, 31, 0xB4 + 4 * axis)
        code.e(0xEC000028 | dest << 21 | dest << 16)  # fsubs dest,dest,f0

    def to_degrees():
        code.load_address(11, struct.unpack(">I", struct.pack(">f", degrees(1)))[0])
        code.stw(11, 1, 0x1C)
        code.d(48, 0, 1, 0x1C)
        code.e(0xEC210032)  # fmuls f1,f1,f0

    # Native yaw faces straight across the battlefield. Compute both angles
    # from the two actual positions so lateral muzzle offsets are accounted for.
    difference(1, 0)
    difference(2, 2)
    code.d(52, 1, 1, 0x10)
    code.li(11, 0)
    code.stw(11, 1, 0x14)
    code.d(52, 2, 1, 0x18)
    code.addi(3, 1, 0x10)
    code.call(VECTOR_LENGTH)
    code.d(48, 0, 1, 0x14)
    code.e(0xFC010000)  # fcmpu cr0,f1,f0
    code.j(0x41820000, "rotation_restore")
    code.d(48, 2, 1, 0x18)
    code.e(0xEC220824)  # fdivs f1,f2,f1
    code.call(ACOS)
    to_degrees()
    code.d(48, 0, 1, 0x14)
    code.d(48, 2, 1, 0x10)
    code.e(0xFC020000)  # fcmpu cr0,f2,f0
    code.j(0x40800000, "yaw_ready")
    code.e(0xFC200850)  # fneg f1,f1
    code.label("yaw_ready")
    code.d(52, 1, 31, 0x58)

    difference(1, 1)
    code.d(52, 1, 1, 0x14)
    code.addi(3, 1, 0x10)
    code.call(VECTOR_LENGTH)
    code.d(48, 2, 1, 0x14)
    code.e(0xEC220824)  # fdivs f1,f2,f1
    code.call(ACOS)
    to_degrees()
    code.load_address(11, 0x42B40000)  # 90 degrees
    code.stw(11, 1, 0x1C)
    code.d(48, 0, 1, 0x1C)
    code.e(0xEC210028)  # fsubs f1,f1,f0
    code.d(52, 1, 31, 0x54)
    code.label("rotation_restore")
    code.leave(size=0x30, returns=False)
    code.label("rotation_done")
    code.tail(ROTATION + 4)

    assert rom.u32(TARGET) == 0x38A00000
    assert rom.u32(ROTATION) == 0xD01F0054
    hooks = {
        site: (rom.u32(site), branch(site, code.labels[label]))
        for site, label in ((TARGET, "target"), (ROTATION, "rotation"))
    }
    if measurement is not None:
        site = 0x8011129C
        setup = 0x80196F00
        code.label("measure")
        code.load_address(11, measurement)
        for i, arg in enumerate((4, 5, 6)):
            for j in range(3):
                code.lwz(12, arg, j * 4)
                code.stw(12, 11, i * 12 + j * 4)
        code.tail(setup)
        hooks[site] = branch(site, setup, True), branch(site, code.labels["measure"], True)
    return code.finish(), hooks


def build_plume_opening(entry, effect_name):
    """Fade in the private plume as its narrow end reaches the muzzle."""
    code = PPC(entry, entry + 0x100)
    code.lwz(12, 30, 0x30)  # effect instance
    code.lwz(12, 12, 0x2C)
    code.lwz(12, 12, 0)
    code.load_address(11, effect_name)
    code.cmpw(12, 11)
    code.j(0x40820000, "native")
    # This clock starts at zero. Comparing the positive single-precision
    # encodings avoids touching the render path's floating-point state.
    code.lwz(12, 31, 0x58)
    code.load_address(11, struct.unpack(">I", struct.pack(">f", PLUME_FADE_START))[0])
    code.cmpw(12, 11, unsigned=True)
    code.j(0x41800000, "hidden")
    code.load_address(11, struct.unpack(">I", struct.pack(">f", PLUME_VISIBLE_FRAME))[0])
    code.cmpw(12, 11, unsigned=True)
    code.j(0x40800000, "native")

    code.d(37, 1, 1, -16)  # stwu r1,-16(r1)
    code.d(48, 0, 31, 0x58)
    code.e(0xFC00001E)  # fctiwz f0,f0
    code.d(54, 0, 1, 8)
    code.lwz(12, 1, 12)
    code.addi(1, 1, 16)
    code.addi(12, 12, 1 - PLUME_FADE_START)
    # Native effect update sets the model alpha before every submission.
    code.lbz(11, 31, 0x0B)
    code.x(235, 11, 11, 12)  # mullw
    code.srwi(11, 11, 3)
    code.stb(11, 31, 0x0B)
    code.lwz(11, 31, 0)
    code.d(24, 11, 11, 0x20)  # ori r11,r11,0x20
    code.stw(11, 31, 0)
    code.label("native")
    code.tail(DRAW_MODEL)
    code.label("hidden")
    code.e(0x4E800020)
    original = branch(PLUME_DRAW, DRAW_MODEL, True)
    assert rom.u32(PLUME_DRAW) == original
    return code.finish(), (original, branch(PLUME_DRAW, entry, True))
