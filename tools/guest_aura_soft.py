"""Bracket Aura's third native emitter layer for isolated Metal qualification."""

import struct

from guest_battle_effect_guard import EQ, GE, LT, NE, TAG
from guest_forblaze_soft import ENTRY, EMITTER, MARKER, NATIVE_EMITTER, WIND_MARKER
from guest_addresses import addresses
from guest_particle_fifo import rom
from guest_spell_layers import FRAME, refresh, write_scissor
from laguz_transform_lab import branch
from patch_ppc import PPC

LAYER = "EID_K_LIGHT4_3"
REFRESH, WRAP, EMIT, FINISH = 0x817C6000, 0x817C6300, 0x817C6400, 0x817C6900
CONTROL, LOOKUP = 0x817CA000, 0x817CA020
FLAG, FRAME_SEEN, ACTIVE, BEGINS, ENDS, WRITTEN = 0, 4, 8, 12, 16, 20
RECORDS, RECORD_SIZE, CAPACITY = 0x817CA100, 16, 64
VISUAL_PACKET = 0x6A500000
SOFT_EMITTER = (0x5004, 76, 5)
LARGE_EMITTER = (0x15004, 200, 6)


def fifo_word(code, word):
    code.load_address(11, 0xCC008000)
    code.li(10, 0x61)
    code.stb(10, 11, 0)
    code.load_address(10, word)
    code.stw(10, 11, 0)


def _wrap():
    code = PPC(WRAP, EMIT)
    code.enter(first=31, size=32)
    code.jmp("native", link=True)
    code.call(FINISH)
    code.leave(first=31, size=32)
    code.label("native")
    code.e(rom.u32(ENTRY))
    code.tail(ENTRY + 4)
    return code.finish()


def _finish(marker, *, clip):
    code = PPC(FINISH, FINISH + 0x100)
    code.load_address(12, CONTROL)
    code.lwz(0, 12, ACTIVE)
    code.cmp(0, 0)
    code.j(EQ, "return")
    code.li(0, 0)
    code.stw(0, 12, ACTIVE)
    if clip:
        code.lwz(11, 2, -0x4D88)
        code.lwz(6, 11, 0xF8)
        code.lwz(7, 11, 0xFC)
        write_scissor(code, 6, 7)
    else:
        fifo_word(code, marker)
    code.lwz(11, 12, ENDS)
    code.addi(11, 11, 1)
    code.stw(11, 12, ENDS)
    code.label("return")
    code.e(0x4E800020)
    return code.finish()


def _material_signature(code):
    code.lwz(8, 30, 4)
    code.lhz(9, 30, 0x1E)
    code.li(7, -1)
    code.lwz(6, 1, 20)  # Saved material argument r6.
    code.load_address(12, 0x80000000)
    code.load_address(10, 0x817FFF80)
    code.cmpw(6, 12, unsigned=True)
    code.j(LT, "material_sample")
    code.cmpw(6, 10, unsigned=True)
    code.j(GE, "material_sample")
    code.lwz(6, 6, 0x14)
    code.cmpw(6, 12, unsigned=True)
    code.j(LT, "material_sample")
    code.cmpw(6, 10, unsigned=True)
    code.j(GE, "material_sample")
    code.lhz(7, 6, 4)
    code.label("material_sample")


def _record_emitter(code):
    # Audit the first occurrence of each emitter/texture signature without
    # consuming the native argument registers or running a debugger in-battle.
    code.lwz(6, 31, WRITTEN)
    code.load_address(12, RECORDS)
    code.li(5, 0)
    code.label("sample_next")
    code.cmpw(5, 6)
    code.j(EQ, "sample_write")
    for register, off in ((8, 0), (9, 4), (7, 8)):
        code.lwz(11, 12, off)
        code.cmpw(11, register)
        code.j(NE, "sample_miss")
    code.jmp("sample_done")
    code.label("sample_miss")
    code.addi(5, 5, 1)
    code.addi(12, 12, RECORD_SIZE)
    code.jmp("sample_next")
    code.label("sample_write")
    code.cmp(6, CAPACITY)
    code.j(EQ, "sample_done")
    for register, off in ((8, 0), (9, 4), (7, 8)):
        code.stw(register, 12, off)
    code.lwz(11, 29, 0x58)
    code.stw(11, 12, 12)
    code.addi(6, 6, 1)
    code.stw(6, 31, WRITTEN)
    code.label("sample_done")


def _emit(visual_ages, marker, *, audit, clip, signature):
    code = PPC(EMIT, FINISH)
    code.enter(first=29, size=64)
    for register in range(3, 8):
        code.stw(register, 1, 8 + 4 * (register - 3))
    code.mr(29, 3)
    code.mr(30, 4)
    code.load_address(31, CONTROL)
    code.lwz(0, 31, FLAG)
    code.cmp(0, 1)
    code.j(NE, "unmarked")
    code.load_address(11, FRAME)
    code.lwz(11, 11, 0)
    code.lwz(0, 31, FRAME_SEEN)
    code.cmpw(0, 11)
    code.j(EQ, "owner")
    code.stw(11, 31, FRAME_SEEN)
    code.call(REFRESH)
    code.label("owner")
    code.lwz(11, 31, LOOKUP - CONTROL)
    code.cmpw(11, 29)
    code.j(NE, "unmarked")
    _material_signature(code)
    if signature is not None:
        for register, expected in zip((8, 9, 7), signature, strict=True):
            code.load_address(11, expected)
            code.cmpw(register, 11)
            code.j(NE, "unmarked")
    if audit or clip:
        _record_emitter(code)
    code.lwz(0, 31, ACTIVE)
    code.cmp(0, 0)
    code.j(NE, "draw")
    code.li(0, 1)
    code.stw(0, 31, ACTIVE)
    if clip:
        corner = ((639 + 342) << 12) | (527 + 342)
        code.load_address(6, 0x20000000 | corner)
        code.load_address(7, 0x21000000 | corner)
        write_scissor(code, 6, 7)
    else:
        fifo_word(code, marker | 1)
    code.lwz(11, 31, BEGINS)
    code.addi(11, 11, 1)
    code.stw(11, 31, BEGINS)
    for age in visual_ages:
        next_age = f"skip_{age}"
        code.lwz(8, 29, 0x58)
        code.load_address(9, int.from_bytes(struct.pack(">f", age), "big"))
        code.cmpw(8, 9)
        code.j(NE, next_age)
        fifo_word(code, VISUAL_PACKET | age)
        code.jmp("draw")
        code.label(next_age)
    code.jmp("draw")
    code.label("unmarked")
    code.call(FINISH)
    code.label("draw")
    for register in range(3, 8):
        code.lwz(register, 1, 8 + 4 * (register - 3))
    code.call(NATIVE_EMITTER)
    if clip:
        code.call(FINISH)
    code.leave(first=29, size=64)
    return code.finish()


def generate(tactical, *, visual_ages=(), audit=False, clip=False, signature=None, reserved=()):
    if signature is None and not (audit or clip):
        signature = SOFT_EMITTER
    marker = WIND_MARKER if audit else MARKER
    words = (
        refresh(entry=REFRESH, limit=WRAP, guarded=True, layers=(LAYER,), lookup=LOOKUP)
        | _wrap()
        | _emit(visual_ages, marker, audit=audit, clip=clip, signature=signature)
        | _finish(marker, clip=clip)
    )
    words.update({CONTROL + offset: 0 for offset in (FLAG, FRAME_SEEN, ACTIVE, BEGINS, ENDS, WRITTEN)})
    words[LOOKUP] = 0
    hooks = {
        ENTRY: (branch(ENTRY, WRAP), 0x9421FE70),
        EMITTER: (branch(EMITTER, EMIT, True), branch(EMITTER, NATIVE_EMITTER, True)),
    }
    assert all(rom.u32(address) == expected for address, (_, expected) in hooks.items())
    scratch = set(range(REFRESH, FINISH + 0x100, 4))
    scratch.update(range(CONTROL, RECORDS + CAPACITY * RECORD_SIZE, 4))
    occupied = (addresses(tactical) | set(reserved)) & (scratch | hooks.keys())
    if occupied:
        raise ValueError(f"Aura's diagnostic range overlaps another patch at {min(occupied):#x}")
    return {address: (word, address ^ TAG) for address, word in words.items()} | hooks, scratch
