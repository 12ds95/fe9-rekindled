"""Bracket scoped spell emitters in FIFO order for isolated Metal experiments."""

from hashlib import sha256
import json
from pathlib import Path

from guest_addresses import TAG, addresses
from guest_particle_fifo import rom
from guest_spell_layers import CODE, CONTROL, FRAME, LOOKUP, MAP_FRAME, refresh
from laguz_transform_lab import branch
from patch_ppc import PPC

ROOT = Path(__file__).resolve().parents[1]
NAME = "FE09 - Forblaze outer-cloud half resolution (lab0)"
STEM = "guest-forblaze-soft-lab0"
REDRAW_CODE = 0x817C6000
REDRAW_NAME = "FE09 - Forblaze outer-cloud half resolution with battle redraw (lab1)"
REDRAW_STEM = "guest-forblaze-soft-with-redraw-lab1"
COLD_FLAG = 0x800051E8
COLD_GROUP = "FE09 - Forblaze outer-cloud half resolution (lab2)"
MARKER = 0x6A465800
WIND_MARKER = 0x6A465804
WIND_STEM = "guest-tornado-soft-lab0"
WIND_GROUP = "FE09 - Tornado alpha particles half resolution (lab0)"
WIND_EMIT_EXTENSION = 0x180
ENTRY, EMITTER, NATIVE_EMITTER = 0x8014BC8C, 0x8014C378, 0x8014C3E0
WRAP, EMIT, END = CODE + 0x640, CODE + 0x740, CODE + 0x980
ACTIVE, BEGINS, ENDS = 0, 4, 12
EQ, NE, LT, GE = 0x41820000, 0x40820000, 0x41800000, 0x40800000


def packet(code, opened, *, tornado=False):
    code.load_address(11, 0xCC008000)
    code.li(10, 0x61)
    code.stb(10, 11, 0)
    code.load_address(10, (WIND_MARKER if tornado else MARKER) | opened)
    code.stw(10, 11, 0)


def count(code, slot):
    code.lwz(11, 12, slot)
    code.addi(11, 11, 1)
    code.stw(11, 12, slot)


def payload(emit_gate=None, *, code_base=CODE, cold=False, tornado=False):
    wrap_entry = code_base + (WRAP - CODE)
    emit_entry = code_base + (EMIT - CODE)
    end_entry = code_base + (END - CODE) + (WIND_EMIT_EXTENSION if tornado else 0)
    wrap = PPC(wrap_entry, emit_entry)
    if cold:
        wrap.load_address(12, COLD_FLAG)
        wrap.lwz(12, 12, 0)
        wrap.cmp(12, 1)
        wrap.j(NE, "native")
    wrap.enter(first=31, size=32)
    wrap.jmp("native", link=True)
    wrap.call(end_entry)
    wrap.leave(first=31, size=32)
    wrap.label("native")
    wrap.e(rom.u32(ENTRY))
    wrap.tail(ENTRY + 4)

    emit = PPC(emit_entry, end_entry)
    if cold:
        emit.load_address(12, COLD_FLAG)
        emit.lwz(12, 12, 0)
        emit.cmp(12, 1)
        emit.j(EQ, "enabled")
        emit.tail(NATIVE_EMITTER)
        emit.label("enabled")
    emit.enter(first=29, size=64)
    for reg in range(3, 8):
        emit.stw(reg, 1, 8 + 4 * (reg - 3))
    emit.mr(29, 3)
    emit.mr(30, 4)
    emit.load_address(31, CONTROL)
    emit.load_address(11, FRAME)
    emit.lwz(11, 11, 0)
    emit.lwz(0, 31, MAP_FRAME)
    emit.cmpw(0, 11)
    emit.j(EQ, "owner")
    emit.stw(11, 31, MAP_FRAME)
    emit.call(code_base + 0x2E0)
    emit.label("owner")
    owner_slot = 0 if tornado else 4
    emit.lwz(11, 31, LOOKUP - CONTROL + owner_slot * 4)
    emit.cmpw(11, 29)
    emit.j(NE, "unmarked")
    emit.lwz(0, 30, 4)
    signatures = (0x4004,) if tornado else (0x25004, 0x35004, 0x45004)
    for signature in signatures:
        emit.load_address(11, signature)
        emit.cmpw(0, 11)
        emit.j(EQ, "material")
    emit.jmp("unmarked")
    emit.label("material")
    emit.lhz(0, 30, 0x1E)
    emit.cmp(0, 400 if tornado else 130)
    emit.j(NE, "unmarked")
    emit.lwz(11, 1, 20)  # r6, runtime material owner
    if tornado:
        emit.load_address(12, 0x80000000)
        emit.load_address(10, 0x817FFF80)
        emit.cmpw(11, 12, unsigned=True)
        emit.j(LT, "unmarked")
        emit.cmpw(11, 10, unsigned=True)
        emit.j(GE, "unmarked")
        emit.lwz(11, 11, 0x14)
        emit.cmpw(11, 12, unsigned=True)
        emit.j(LT, "unmarked")
        emit.cmpw(11, 10, unsigned=True)
        emit.j(GE, "unmarked")
    else:
        emit.lwz(11, 11, 0x14)
        emit.cmp(11, 0)
        emit.j(EQ, "unmarked")
    emit.lhz(0, 11, 4)
    # Tornado texture 7 is the measured wind layer. Forblaze texture 0 is outer cloud.
    emit.cmp(0, 7 if tornado else 0)
    emit.j(NE, "unmarked")
    emit.lwz(0, 31, ACTIVE)
    emit.cmp(0, 0)
    emit.j(NE, "marked" if emit_gate else "draw")
    emit.li(0, 1)
    emit.stw(0, 31, ACTIVE)
    packet(emit, 1, tornado=tornado)
    emit.mr(12, 31)
    count(emit, BEGINS)
    if emit_gate:
        emit.label("marked")
        emit_gate(emit)
    else:
        emit.jmp("draw")
    emit.label("unmarked")
    emit.call(end_entry)
    emit.label("draw")
    for reg in range(3, 8):
        emit.lwz(reg, 1, 8 + 4 * (reg - 3))
    emit.call(NATIVE_EMITTER)
    emit.label("return")
    emit.leave(first=29, size=64)

    end = PPC(end_entry, end_entry + 0x80)
    end.load_address(12, CONTROL)
    end.lwz(0, 12, ACTIVE)
    end.cmp(0, 0)
    end.j(EQ, "return")
    end.li(0, 0)
    end.stw(0, 12, ACTIVE)
    packet(end, 0, tornado=tornado)
    count(end, ENDS)
    end.label("return")
    end.e(0x4E800020)
    return (
        wrap.finish()
        | emit.finish()
        | end.finish()
        | refresh(entry=code_base + 0x2E0, limit=code_base + 0x620, guarded=tornado)
        | {CONTROL + offset: 0 for offset in (ACTIVE, BEGINS, MAP_FRAME, ENDS)}
    )


def tactical_extension():
    """Install the scope behind Tactical's validated startup image."""
    native = {ENTRY: 0x9421FE70, EMITTER: branch(EMITTER, NATIVE_EMITTER, True)}
    assert all(rom.u32(address) == word for address, word in native.items())
    assert rom.u32(COLD_FLAG) == 0
    hooks = {
        ENTRY: branch(ENTRY, REDRAW_CODE + WRAP - CODE),
        EMITTER: branch(EMITTER, REDRAW_CODE + EMIT - CODE, True),
    }
    return payload(code_base=REDRAW_CODE, cold=True), hooks, native


def generate(tactical, *, emit_gate=None, code_base=CODE, tornado=False):
    words = payload(emit_gate, code_base=code_base, tornado=tornado)
    occupied = addresses(tactical)
    end_entry = code_base + END - CODE + (WIND_EMIT_EXTENSION if tornado else 0)
    scratch = set(range(code_base, end_entry + 0x80, 4))
    scratch.update(range(CONTROL, LOOKUP + 24, 4))
    collisions = occupied & (scratch | {ENTRY, EMITTER})
    if collisions:
        raise ValueError(f"Tactical occupies the experiment range at {min(collisions):#x}")
    assert rom.u32(ENTRY) == 0x9421FE70
    assert rom.u32(EMITTER) == branch(EMITTER, NATIVE_EMITTER, True)
    rows = {a: (w, a ^ TAG) for a, w in words.items()}
    rows[ENTRY] = branch(ENTRY, code_base + WRAP - CODE), rom.u32(ENTRY)
    rows[EMITTER] = branch(EMITTER, code_base + EMIT - CODE, True), rom.u32(EMITTER)
    return rows, scratch


def ini(rows, *, enabled=False, group=NAME):
    text = "# Requires the isolated Metal experiment and a checked Tactical fixture.\n"
    text += f"[OnFrame]\n${group}\n"
    text += "".join(f"0x{a:08X}:dword:0x{v:08X}:0x{p:08X}\n" for a, (v, p) in sorted(rows.items()))
    return text + f"[OnFrame_{'Enabled' if enabled else 'Disabled'}]\n${group}\n"


def build(tactical, output, *, with_redraw=False, tornado=False):
    code, name, stem, version = (
        (REDRAW_CODE, REDRAW_NAME, REDRAW_STEM, "lab1") if with_redraw else (CODE, NAME, STEM, "lab0")
    )
    if tornado:
        code, name, stem, version = REDRAW_CODE, WIND_GROUP, WIND_STEM, "lab0"
    rows, _ = generate(tactical, code_base=code, tornado=tornado)
    text = ini(rows, group=name)
    manifest = {
        "version": version,
        "game_id": "GFEJ01",
        "default_enabled": False,
        "cold_boot_supported": False,
        "group": name,
        "marker": hex(MARKER),
        "scope": "three trailing texture-0 emitters of EID_K_FIRE4_3",
        "requires_renderer_switch": "DOLPHIN_FE09_SOFT_HALF",
        "validation": "docs/guest-forblaze-soft-half.md",
        "ini_sha256": sha256(text.encode()).hexdigest(),
        "tactical_ini_sha256": sha256(tactical.read_bytes()).hexdigest(),
    }
    if with_redraw:
        manifest.update(code_base=hex(code), compatible_dolphin="506695f")
    if tornado:
        manifest.update(
            code_base=hex(code),
            marker=hex(WIND_MARKER),
            scope="EID_K_WIND3 emitter 0x4004, 400 records, texture 7",
            requires_renderer_switch="DOLPHIN_FE09_TORNADO_HALF",
            compatible_dolphin="568676e",
            validation="docs/guest-tornado-soft-half.md",
        )
    (output / f"{stem}.ini").write_text(text)
    (output / f"{stem}.json").write_text(json.dumps(manifest, indent=2) + "\n")
