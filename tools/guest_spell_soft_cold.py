"""Share the cold-boot spell emitter hooks between the Metal particle scopes."""

from guest_aura_soft import LARGE_EMITTER, LAYER as AURA_LAYER
from guest_forblaze_soft import (
    ACTIVE,
    BEGINS,
    COLD_FLAG,
    EMIT,
    EMITTER,
    ENDS,
    ENTRY,
    EQ,
    GE,
    LT,
    NE,
    NATIVE_EMITTER,
    REDRAW_CODE,
    WRAP,
    count,
    packet,
    rom,
)
from guest_spell_layers import CODE, CONTROL, FRAME, LAYERS, LOOKUP, MAP_FRAME, refresh
from laguz_transform_lab import branch
from patch_ppc import PPC

WIND_FLAG = 0x800051FC
WIND_GROUP = "FE09 - Tornado alpha particles half resolution (lab1)"
AURA_FLAG = 0x80004ED4  # Padding after the refund guard's final branch.
AURA_GROUP = "FE09 - Aura additive particles half resolution (lab0)"
AURA_SLOT = len(LAYERS)
FIMBULVETR_FLAG = 0x80005060
FIMBULVETR_GROUP = "FE09 - Fimbulvetr additive particles half resolution (lab0)"
FIMBULVETR_LAYER = "EID_K_WIND4_2"
FIMBULVETR_EMITTER = (0x45004, 161, 8)
WRAP_ENTRY = REDRAW_CODE + WRAP - CODE
FIMBULVETR_WRAP_ENTRY = WRAP_ENTRY + 0x40
EMIT_ENTRY = REDRAW_CODE + EMIT - CODE
END_ENTRY = REDRAW_CODE + 0xB00
REFRESH_ENTRY = REDRAW_CODE + 0x2E0


def test_switch(code, address, enabled):
    code.load_address(12, address)
    code.lwz(12, 12, 0)
    code.cmp(12, 1)
    code.j(EQ, enabled)


def select_emitter(code, *, label, flag, owner_slot, signatures, records, texture, kind, fallback):
    code.label(label)
    test_switch(code, flag, f"{label}_enabled")
    code.jmp(fallback)
    code.label(f"{label}_enabled")
    code.lwz(11, 31, LOOKUP - CONTROL + owner_slot * 4)
    code.cmpw(11, 29)
    code.j(NE, fallback)
    code.lwz(0, 30, 4)
    for signature in signatures:
        code.load_address(11, signature)
        code.cmpw(0, 11)
        code.j(EQ, f"{label}_material")
    code.jmp("unmarked")
    code.label(f"{label}_material")
    code.lhz(0, 30, 0x1E)
    code.cmp(0, records)
    code.j(NE, "unmarked")
    code.li(28, kind)
    code.li(10, texture)
    code.jmp("material")


def payload(*, aura=False, fimbulvetr=False):
    flags = (COLD_FLAG, WIND_FLAG)
    layers = LAYERS
    if aura:
        flags += (AURA_FLAG,)
        layers += (AURA_LAYER,)
    fimbulvetr_slot = len(layers)
    if fimbulvetr:
        flags += (FIMBULVETR_FLAG,)
        layers += (FIMBULVETR_LAYER,)
    after_wind = "aura" if aura else "fimbulvetr" if fimbulvetr else "unmarked"
    after_aura = "fimbulvetr" if fimbulvetr else "unmarked"
    wrap_entry = FIMBULVETR_WRAP_ENTRY if fimbulvetr else WRAP_ENTRY
    wrap = PPC(wrap_entry, EMIT_ENTRY)
    for flag in flags:
        test_switch(wrap, flag, "enabled")
    wrap.jmp("native")
    wrap.label("enabled")
    wrap.enter(first=31, size=32)
    wrap.jmp("native", link=True)
    wrap.call(END_ENTRY)
    wrap.leave(first=31, size=32)
    wrap.label("native")
    wrap.e(rom.u32(ENTRY))
    wrap.tail(ENTRY + 4)

    emit = PPC(EMIT_ENTRY, END_ENTRY)
    for flag in flags:
        test_switch(emit, flag, "enabled")
    emit.tail(NATIVE_EMITTER)
    emit.label("enabled")
    emit.enter(first=28, size=64)
    for reg in range(3, 8):
        emit.stw(reg, 1, 8 + 4 * (reg - 3))
    emit.mr(29, 3)
    emit.mr(30, 4)
    emit.load_address(31, CONTROL)
    emit.load_address(11, FRAME)
    emit.lwz(11, 11, 0)
    emit.lwz(0, 31, MAP_FRAME)
    emit.cmpw(0, 11)
    emit.j(EQ, "cloud")
    emit.stw(11, 31, MAP_FRAME)
    emit.call(REFRESH_ENTRY)
    select_emitter(
        emit,
        label="cloud",
        flag=COLD_FLAG,
        owner_slot=4,
        signatures=(0x25004, 0x35004, 0x45004),
        records=130,
        texture=0,
        kind=1,
        fallback="wind",
    )
    select_emitter(
        emit,
        label="wind",
        flag=WIND_FLAG,
        owner_slot=0,
        signatures=(0x4004,),
        records=400,
        texture=7,
        kind=2,
        fallback=after_wind,
    )
    if aura:
        signature, records, texture = LARGE_EMITTER
        select_emitter(
            emit,
            label="aura",
            flag=AURA_FLAG,
            owner_slot=AURA_SLOT,
            signatures=(signature,),
            records=records,
            texture=texture,
            kind=3,
            fallback=after_aura,
        )
    if fimbulvetr:
        signature, records, texture = FIMBULVETR_EMITTER
        select_emitter(
            emit,
            label="fimbulvetr",
            flag=FIMBULVETR_FLAG,
            owner_slot=fimbulvetr_slot,
            signatures=(signature,),
            records=records,
            texture=texture,
            kind=4,
            fallback="unmarked",
        )

    emit.label("material")
    emit.lwz(11, 1, 20)
    emit.load_address(12, 0x80000000)
    emit.load_address(9, 0x817FFF80)
    for offset in (0x14, None):
        emit.cmpw(11, 12, unsigned=True)
        emit.j(LT, "unmarked")
        emit.cmpw(11, 9, unsigned=True)
        emit.j(GE, "unmarked")
        if offset is not None:
            emit.lwz(11, 11, offset)
    emit.lhz(0, 11, 4)
    emit.cmpw(0, 10)
    emit.j(NE, "unmarked")
    emit.lwz(0, 31, ACTIVE)
    emit.cmpw(0, 28)
    emit.j(EQ, "draw")
    emit.call(END_ENTRY)
    emit.stw(28, 31, ACTIVE)
    emit.cmp(28, 2)
    emit.j(EQ, "wind_marker")
    if fimbulvetr:
        emit.cmp(28, 4)
        emit.j(EQ, "fimbulvetr_marker")
    packet(emit, 1)
    emit.jmp("opened")
    emit.label("wind_marker")
    packet(emit, 1, tornado=True)
    if fimbulvetr:
        emit.jmp("opened")
        emit.label("fimbulvetr_marker")
        packet(emit, 9)
    emit.label("opened")
    emit.mr(12, 31)
    count(emit, BEGINS)
    emit.jmp("draw")
    emit.label("unmarked")
    emit.call(END_ENTRY)
    emit.label("draw")
    for reg in range(3, 8):
        emit.lwz(reg, 1, 8 + 4 * (reg - 3))
    emit.call(NATIVE_EMITTER)
    emit.leave(first=28, size=64)

    end = PPC(END_ENTRY, END_ENTRY + (0xA0 if fimbulvetr else 0x80))
    end.load_address(12, CONTROL)
    end.lwz(9, 12, ACTIVE)
    end.cmp(9, 0)
    end.j(EQ, "return")
    end.li(0, 0)
    end.stw(0, 12, ACTIVE)
    end.cmp(9, 2)
    end.j(EQ, "wind_marker")
    if fimbulvetr:
        end.cmp(9, 4)
        end.j(EQ, "fimbulvetr_marker")
    packet(end, 0)
    end.jmp("closed")
    end.label("wind_marker")
    packet(end, 0, tornado=True)
    if fimbulvetr:
        end.jmp("closed")
        end.label("fimbulvetr_marker")
        packet(end, 8)
    end.label("closed")
    count(end, ENDS)
    end.label("return")
    end.e(0x4E800020)

    return (
        wrap.finish()
        | emit.finish()
        | end.finish()
        | refresh(entry=REFRESH_ENTRY, limit=wrap_entry, guarded=True, layers=layers)
        | {CONTROL + offset: 0 for offset in (ACTIVE, BEGINS, MAP_FRAME, ENDS)}
    )


def tactical_extension(*, aura=False, fimbulvetr=False):
    native = {ENTRY: 0x9421FE70, EMITTER: branch(EMITTER, NATIVE_EMITTER, True)}
    assert all(rom.u32(address) == word for address, word in native.items())
    assert rom.u32(COLD_FLAG) == rom.u32(WIND_FLAG) == 0
    if aura:
        assert rom.u32(AURA_FLAG) == 0
    if fimbulvetr:
        assert rom.u32(FIMBULVETR_FLAG) == 0
    wrap_entry = FIMBULVETR_WRAP_ENTRY if fimbulvetr else WRAP_ENTRY
    hooks = {ENTRY: branch(ENTRY, wrap_entry), EMITTER: branch(EMITTER, EMIT_ENTRY, True)}
    return payload(aura=aura, fimbulvetr=fimbulvetr), hooks, native
