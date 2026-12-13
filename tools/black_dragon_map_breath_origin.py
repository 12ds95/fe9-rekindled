"""Attach the near end of the black dragon's adjacent map plume to its jaw."""

import struct

from black_dragon_map_lab import BLACK_DRAGON
from laguz_transform_lab import branch, rom
from patch_ppc import PPC

SITE, CONCAT = 0x80052844, 0x801FC97C
BREATH_CALLBACK = 0x80096BD4
FACE_MATRIX = 16 * 0x30  # Neck_locator|Face in both map wyvern meshes
JAW_Y, JAW_Z = 9.2, 14.5  # centerline of the rendered muzzle in bind space
EMITTER_Y, EMITTER_Z = 8.9, 5.1  # first particle emitter in the stock map effect
FAR_Z = 12.4  # preserve the far spray beyond the adjacent target's center
EQ, NE = 0x41820000, 0x40820000


def build(entry, limit, flag):
    constants = limit - 0x18
    c = PPC(entry, constants)

    def lfs(fd, ra, offset):
        c.d(48, fd, ra, offset)

    def stfs(fs, ra, offset):
        c.d(52, fs, ra, offset)

    def combine(fd, a, b, addend):
        c.e(59 << 26 | fd << 21 | a << 16 | addend << 11 | b << 6 | 29 << 1)

    def subtract(fd, a, b):
        c.e(59 << 26 | fd << 21 | a << 16 | b << 11 | 20 << 1)

    def multiply(fd, a, b):
        c.e(59 << 26 | fd << 21 | a << 16 | b << 6 | 25 << 1)

    c.load_address(12, flag)
    c.lwz(12, 12, 0)
    c.cmp(12, 1)
    c.j(NE, "native")
    c.lwz(8, 30, 0x30)
    c.lwz(9, 8, 0x40)
    c.load_address(10, BREATH_CALLBACK)
    c.cmpw(9, 10)
    c.j(NE, "native")
    for reg, offset in ((6, 0x34), (7, 0x30)):
        c.lwz(reg, 8, offset)
        c.cmp(reg, 0)
        c.j(EQ, "native")
    c.lwz(10, 6, 0x18C)
    c.cmp(10, 0)
    c.j(EQ, "native")
    c.lhz(10, 10, 0x38)
    c.cmp(10, BLACK_DRAGON)
    c.j(NE, "native")
    for axis, offset in ((11, 0x19E), (12, 0x19F)):
        c.lbz(9, 6, offset)
        c.lbz(10, 7, offset)
        c.sub(axis, 9, 10)
        c.x(235, axis, axis, axis)  # mullw
    c.add(11, 11, 12)
    c.cmp(11, 1)
    c.j(NE, "native")

    c.lwz(6, 6, 0x280)  # battle copy points back to the live map unit
    c.cmp(6, 0)
    c.j(EQ, "native")
    c.addi(7, 6, 0x1C)  # embedded map model
    c.lwz(8, 7, 0x0C)
    c.cmp(8, 7)  # model supplies a world matrix
    c.j(NE, "native")
    c.lwz(8, 7, 0x48)
    c.cmp(8, 0)
    c.j(EQ, "native")
    c.lwz(8, 8, 8)
    c.load_address(9, 0x46BBE8F6)  # signature shared by the two map wyverns
    c.cmpw(8, 9)
    c.j(NE, "native")
    c.lwz(8, 7, 0x60)
    c.cmp(8, 0)
    c.j(EQ, "native")
    c.addi(8, 8, FACE_MATRIX)
    c.load_address(12, constants)
    lfs(1, 12, 0)
    lfs(2, 12, 4)
    for fd, row in enumerate((0, 16, 32), 6):
        lfs(fd, 8, row + 12)
        lfs(0, 8, row + 4)
        lfs(3, 8, row + 8)
        combine(fd, 0, 1, fd)
        combine(fd, 3, 2, fd)

    lfs(9, 12, 8)
    lfs(10, 12, 12)
    lfs(11, 12, 16)
    # These two operands live on the native effect's stack. Adjust only the
    # translation and forward column, keeping the far plane and cross-section.
    c.addi(7, 7, 0x10)
    c.mr(8, 3)
    c.mr(9, 4)
    c.li(10, 3)
    c.e(0x7D4903A6)  # mtctr r10
    c.label("row")
    lfs(0, 7, 12)
    for axis, local in enumerate((6, 7, 8)):
        lfs(1, 7, 4 * axis)
        combine(0, 1, local, 0)
    lfs(1, 8, 12)
    lfs(2, 9, 4)
    lfs(3, 9, 8)
    combine(4, 2, 9, 1)
    combine(4, 3, 10, 4)
    subtract(0, 0, 4)
    multiply(4, 0, 11)
    subtract(3, 3, 4)
    combine(0, 4, 10, 0)
    c.e(0xEC21002A)  # fadds f1,f1,f0
    stfs(1, 8, 12)
    stfs(3, 9, 8)
    for cursor in (7, 8, 9):
        c.addi(cursor, cursor, 16)
    c.j(0x42000000, "row")  # bdnz
    c.label("native")
    c.tail(CONCAT)

    data = struct.pack(">5f", JAW_Y, JAW_Z, EMITTER_Y, EMITTER_Z, 1 / (FAR_Z - EMITTER_Z))
    payload = {constants + 4 * i: value for i, (value,) in enumerate(struct.iter_unpack(">I", data))}
    original = branch(SITE, CONCAT, True)
    assert rom.u32(SITE) == original
    return c.finish() | payload, {SITE: branch(SITE, entry, True)}, {SITE: original}
