"""Read the V1.2 image. Only the in-memory executable view includes widescreen."""

import os
import struct
from pathlib import Path

from rom_patch import Gcz
from widescreen import overlay, verify_source

WIDE = Path(os.environ["FE9_ROM"]).expanduser().resolve()
verify_source(WIDE)


def read_range(path, offset, size):
    disc = Gcz(path)
    try:
        return disc.read(offset, size)
    finally:
        disc.f.close()


DOL_OFFSET = struct.unpack(">I", read_range(WIDE, 0x420, 4))[0]
HEADER = read_range(WIDE, DOL_OFFSET, 0x100)
OFFSETS, ADDRESSES, SIZES = (struct.unpack_from(">18I", HEADER, i) for i in (0, 0x48, 0x90))
SECTIONS = [(a, a + s, o) for o, a, s in zip(OFFSETS, ADDRESSES, SIZES) if s]


def fo(address):
    return next(o + address - a for a, end, o in SECTIONS if a <= address < end)


D = overlay(read_range(WIDE, DOL_OFFSET, max(o + s for o, s in zip(OFFSETS, SIZES))), DOL_OFFSET, fo)


def u32(address):
    return struct.unpack_from(">I", D, fo(address))[0]
