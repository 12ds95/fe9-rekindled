"""Widen only the two screen-fill planes in GFEJ01's Fimbulvetr fog."""

from functools import lru_cache
import struct

from black_dragon_breath_clip import tracks
from dragon_breath_flash_wide import WIDE_CENTER, WIDE_HALF_WIDTH
from fe09_effect_pack_audit import pack_members
from fe9_boss_audit import Gcz, files
from laguz_assets import decompress
from laguz_transform_lab import rom
from patch_ppc import PPC, branch


FLAG = 0x80005614
SITE, NATIVE = 0x8005CD78, 0x801D0008  # lwz r0,8(r29) in pack member registration
ENTRY, END = 0x817D1000, 0x817D1200
RESOURCES = ("EID_K_WIND4_2D", "EID_WIND4_2D")
SCALE_OFFSETS = (0x50, 0x144)
BIND_OFFSETS = (0xCC, 0x1C0)
NATIVE_SCALES = (8.0, 7.0)
WIDE_SCALE = 2 * WIDE_HALF_WIDTH / 100
NE = 0x40820000


def float_word(value):
    return int.from_bytes(struct.pack(">f", value), "big")


@lru_cache(maxsize=1)
def check_source():
    disc = Gcz(rom.WIDE)
    try:
        index = {name: (offset, size) for name, offset, size in files(disc)}
        for name in RESOURCES:
            members = dict(pack_members(decompress(disc.read(*index[f"yme/{name}.cmp"]))))
            assert next(iter(members)) == f"{name}.g"
            model = members[f"{name}.g"]
            names, count, start = struct.unpack_from(">3I", model, 4)
            assert (names, count, start) == (0x1044, 17, 0x10)
            for node, (offset, bind, scale) in enumerate(
                zip(SCALE_OFFSETS, BIND_OFFSETS, NATIVE_SCALES, strict=True)
            ):
                record = start + node * 0xF4
                path = names + struct.unpack_from(">I", model, record + 0xF0)[0]
                assert model[path : model.index(0, path)] == f"pPlane{node + 1}".encode()
                assert record + 0x40 == offset
                assert record + 0xBC == bind
                assert struct.unpack_from(">3f", model, offset) == (scale, scale * 0.75, 1.0)
                assert struct.unpack_from(">f", model, bind) == (scale,)
            # The unanimated planes use their packed bind matrices when drawn.
            # Their decomposed scales must agree with those matrices.
            assert not (tracks(members[f"{name}.ga"])[5].keys() & {0, 1})
    finally:
        disc.f.close()


def build():
    check_source()
    assert rom.u32(SITE) == NATIVE and rom.u32(FLAG) == 0
    code = PPC(ENTRY, END)

    def equal(register, offset, value, miss, op=32):
        code.d(op, 0, register, offset)
        code.load_address(9, value)
        code.cmpw(0, 9)
        code.j(NE, miss)

    for address, value in ((FLAG, 1), (WIDE_CENTER, float_word(304.0))):
        code.load_address(11, address)
        equal(11, 0, value, "native")
    code.addi(10, 30, 8)
    code.cmpw(29, 10)
    code.j(NE, "native")  # The .g is the pack's first member.
    code.lwz(11, 29, 4)  # The native registry has relocated the filename.
    for index, effect in enumerate(RESOURCES):
        miss = "map_resource" if index == 0 else "native"
        key = (effect + ".g").encode()
        for offset in range(0, len(key) - len(key) % 4, 4):
            equal(11, offset, int.from_bytes(key[offset : offset + 4], "big"), miss)
        offset = len(key) & ~3
        if offset != len(key):
            equal(11, offset, int.from_bytes(key[offset:], "big"), miss, op=40)
        equal(11, len(key), 0, miss, op=34)
        if index == 0:
            code.jmp("fit")
            code.label(miss)
    code.label("fit")
    code.lwz(12, 29, 8)
    equal(12, 4, 0x1044, "native")
    for offsets in (SCALE_OFFSETS, BIND_OFFSETS):
        for offset, scale in zip(offsets, NATIVE_SCALES, strict=True):
            equal(12, offset, float_word(scale), "native")
    code.load_address(0, float_word(WIDE_SCALE))
    for offset in (*SCALE_OFFSETS, *BIND_OFFSETS):
        code.stw(0, 12, offset)
    code.label("native")
    code.e(NATIVE)
    code.tail(SITE + 4)
    return code.finish(), {SITE: branch(SITE, ENTRY)}, {SITE: NATIVE}
