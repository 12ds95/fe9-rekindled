"""Build an isolated, exact GX batching experiment for full red and white breath."""

from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path

from guest_addresses import TAG, addresses
from guest_particle_fifo import rom
from laguz_transform_lab import branch
from patch_ppc import PPC

ROOT = Path(__file__).resolve().parents[1]
STEM = "guest-breath-matrix-batch-lab0"
GROUP = "FE09 - Full dragon breath matrix batching (lab0)"
TACTICAL_FEATURE = "Full dragon breath matrix batching"
FLAG = 0x8000501C
POSITION_SITE, TEXTURE_SITE, VERTEX_SITE = 0x8014D378, 0x8014D5A0, 0x8014D5C4
GX_POSITION, GX_TEXTURE, GX_BEGIN = 0x8021F5D0, 0x8021F604, 0x8021B5A0
GX_VTX_DESC, GX_APPLY_VCD, GX_APPLY_VERTEX_LIMIT = 0x80219C98, 0x8021A18C, 0x8021A248
CONTINUE = 0x8014D6BC
POSITION, TEXTURE, VERTEX, FLUSH = 0x817CC400, 0x817CC700, 0x817CC800, 0x817CCA00
CONTROL, BUFFER = 0x817CCE00, 0x817CCF00
RECORD, MAX_QUADS = 128, 10
END = BUFFER + RECORD * MAX_QUADS
ACTIVE, CACHE_FRAME, CACHE_OWNER, CACHE_INSTANCE, QUADS, DRAWS, FALLBACKS = range(0, 28, 4)
EQ, NE, LT, GT = 0x41820000, 0x40820000, 0x41800000, 0x41810000
BLR = 0x4E800020


@dataclass(frozen=True)
class BatchMemory:
    position: int
    texture: int
    vertex: int
    flush: int
    control: int
    buffer: int


BREATH_MEMORY = BatchMemory(POSITION, TEXTURE, VERTEX, FLUSH, CONTROL, BUFFER)


def load_counted(code, offset, delta):
    code.lwz(0, 18, offset)
    code.add(0, 0, delta)
    code.stw(0, 18, offset)


def position_hook(flag=None):
    c = PPC(POSITION, TEXTURE)
    c.load_address(12, CONTROL)
    c.cmp(27, 0)
    c.j(NE, "decided")
    c.li(0, 0)
    c.stw(0, 12, ACTIVE)
    if flag is not None:
        c.load_address(11, flag)
        c.lwz(0, 11, 0)
        c.cmp(0, 1)
        c.j(NE, "native")
    c.cmp(28, 2)
    c.j(LT, "native")
    c.cmp(28, MAX_QUADS)
    c.j(GT, "native")
    c.cmp(29, 1)  # This full-breath path uploads one texture matrix per quad.
    c.j(NE, "native")
    c.lhz(0, 24, 0x1E)
    c.cmp(0, 741)
    c.j(NE, "native")
    c.lwz(0, 24, 4)
    c.cmp(0, 0x1004)
    c.j(NE, "native")
    c.lwz(11, 2, -0x4D88)
    for offset, value in (
        (0x170, 0xC108F2F0),
        (0x1D0, 0x4100042D),
        (0x1D4, 0x42000000),
        (0x1D8, 0x40000007),
        (0x1DC, 0x43000041),
    ):
        c.lwz(0, 11, offset)
        c.load_address(10, value)
        c.cmpw(0, 10)
        c.j(NE, "native")

    c.load_address(10, 0x80365FEC)
    c.lwz(10, 10, 0)
    c.lwz(0, 12, CACHE_FRAME)
    c.cmpw(0, 10)
    c.j(NE, "scan")
    c.lwz(0, 12, CACHE_OWNER)
    c.cmpw(0, 20)
    c.j(NE, "scan")
    c.lwz(0, 12, CACHE_INSTANCE)
    c.cmp(0, 1)
    c.j(EQ, "yes")
    c.jmp("native")

    c.label("scan")
    c.stw(10, 12, CACHE_FRAME)
    c.stw(20, 12, CACHE_OWNER)
    c.li(0, 0)
    c.stw(0, 12, CACHE_INSTANCE)
    c.load_address(7, 0x802A4898)
    c.load_address(8, 0x802A4898 + 0x70 * 256)
    c.load_address(9, 0x802804E8)
    c.load_address(10, 0x80292D1C)
    c.label("check_proc")
    c.lwz(0, 7, 0)
    c.cmpw(0, 9)
    c.j(EQ, "check_owner")
    c.cmpw(0, 10)
    c.j(NE, "next_proc")
    c.label("check_owner")
    c.lwz(11, 7, 0x30)
    c.cmp(11, 0)
    c.j(EQ, "next_proc")
    c.lwz(0, 11, 0x5C)
    c.cmpw(0, 20)
    c.j(NE, "next_proc")
    c.lwz(11, 11, 0x2C)
    c.cmp(11, 0)
    c.j(EQ, "next_proc")
    c.lwz(11, 11, 0)
    for index, part in enumerate((b"EID_", b"K_BR", b"EATH")):
        c.lwz(0, 11, index * 4)
        c.load_address(6, int.from_bytes(part, "big"))
        c.cmpw(0, 6)
        c.j(NE, "next_proc")
    c.lwz(0, 11, 12)
    c.load_address(6, int.from_bytes(b"RED\0", "big"))
    c.cmpw(0, 6)
    c.j(EQ, "found")
    c.load_address(6, int.from_bytes(b"WHIT", "big"))
    c.cmpw(0, 6)
    c.j(NE, "next_proc")
    c.lhz(0, 11, 16)
    c.cmp(0, ord("E") << 8)
    c.j(EQ, "found")
    c.label("next_proc")
    c.addi(7, 7, 0x70)
    c.cmpw(7, 8)
    c.j(LT, "check_proc")
    c.jmp("native")

    c.label("found")
    c.li(0, 1)
    c.stw(0, 12, CACHE_INSTANCE)
    c.label("yes")
    c.li(0, 1)
    c.stw(0, 12, ACTIVE)
    c.e(BLR)
    c.label("decided")
    c.lwz(0, 12, ACTIVE)
    c.cmp(0, 1)
    c.j(NE, "native")
    c.e(BLR)
    c.label("native")
    c.tail(GX_POSITION)
    return c.finish()


def record_address(c, dest, buffer):
    c.load_address(dest, buffer)
    c.slwi(0, 27, 7)
    c.add(dest, dest, 0)


def texture_hook(memory=BREATH_MEMORY):
    c = PPC(memory.texture, memory.vertex)
    c.load_address(12, memory.control)
    c.lwz(0, 12, ACTIVE)
    c.cmp(0, 1)
    c.j(NE, "native")
    record_address(c, 12, memory.buffer)
    for offset in range(0, 32, 4):
        c.lwz(0, 3, offset)
        c.stw(0, 12, offset)
    c.e(BLR)
    c.label("native")
    c.tail(GX_TEXTURE)
    return c.finish()


def emit_vertex_snapshot(c, buffer):
    record_address(c, 12, buffer)
    offset = 32
    for address in range(VERTEX_SITE + 4, CONTINUE, 4):
        word = rom.u32(address)
        if address == 0x8014D5CC:
            assert word == 0x3CC0CC01  # Native FIFO base lis r6,0xcc01.
            c.mr(6, 12)
        elif word >> 26 in (38, 52):
            assert word & 0x1FFFFF == 0x68000
            c.e((word & 0xFFFF0000) | offset)
            offset += 1 if word >> 26 == 38 else 4
        else:
            assert word >> 26 not in (16, 18, 19)
            c.e(word)
    assert offset == RECORD


def vertex_hook(memory=BREATH_MEMORY):
    c = PPC(memory.vertex, memory.flush)
    c.load_address(12, memory.control)
    c.lwz(0, 12, ACTIVE)
    c.cmp(0, 1)
    c.j(NE, "native")
    emit_vertex_snapshot(c, memory.buffer)
    c.cmp(28, 0)
    c.j(NE, "continue")
    c.call(memory.flush)
    c.label("continue")
    c.tail(CONTINUE)
    c.label("native")
    c.tail(GX_BEGIN)
    return c.finish()


def flush_batch(memory=BREATH_MEMORY, *, texture_optional=False):
    c = PPC(memory.flush, memory.control)
    c.enter(first=18, size=80)
    c.load_address(18, memory.control)
    c.load_address(19, memory.buffer)
    c.load_address(20, 0xCC008000)
    c.slwi(21, 27, 7)
    c.add(21, 19, 21)
    if texture_optional:
        c.cmp(29, 0)
        c.j(EQ, "merge")
    c.addi(22, 19, RECORD)
    c.label("compare_matrix")
    for offset in range(0, 32, 4):
        c.lwz(0, 19, offset)
        c.lwz(11, 22, offset)
        c.cmpw(0, 11)
        c.j(NE, "separate")
    c.addi(22, 22, RECORD)
    c.cmpw(22, 21)
    c.j(LT, "compare_matrix")

    c.label("merge")
    c.li(3, 0)  # GX_VA_PNMTXIDX, GX_DIRECT
    c.li(4, 1)
    c.call(GX_VTX_DESC)
    if texture_optional:
        c.cmp(29, 0)
        c.j(EQ, "begin")
    c.mr(3, 19)
    c.li(4, 30)
    c.li(5, 1)
    c.call(GX_TEXTURE)
    c.label("begin")
    c.li(3, 0x80)
    c.li(4, 0)
    c.slwi(5, 27, 2)
    c.call(GX_BEGIN)
    c.li(23, 0)
    c.mr(22, 19)
    c.label("merged_quad")
    for vertex in range(4):
        c.stb(23, 20, 0)
        for offset in range(32 + 24 * vertex, 56 + 24 * vertex, 4):
            c.lwz(0, 22, offset)
            c.stw(0, 20, 0)
    c.addi(23, 23, 3)
    c.addi(22, 22, RECORD)
    c.cmpw(22, 21)
    c.j(LT, "merged_quad")
    c.addi(3, 23, -3)
    c.call(GX_POSITION)  # Match the original final position matrix selection.
    c.li(3, 0)
    c.li(4, 0)
    c.call(GX_VTX_DESC)
    c.call(GX_APPLY_VCD)
    c.call(GX_APPLY_VERTEX_LIMIT)
    c.li(23, 1)
    c.jmp("finish")

    c.label("separate")
    c.li(23, 0)
    c.mr(22, 19)
    c.label("native_quad")
    c.mr(3, 23)
    c.call(GX_POSITION)
    c.mr(3, 22)
    c.li(4, 30)
    c.li(5, 1)
    c.call(GX_TEXTURE)
    c.li(3, 0x80)
    c.li(4, 0)
    c.li(5, 4)
    c.call(GX_BEGIN)
    for offset in range(32, RECORD, 4):
        c.lwz(0, 22, offset)
        c.stw(0, 20, 0)
    c.addi(23, 23, 3)
    c.addi(22, 22, RECORD)
    c.cmpw(22, 21)
    c.j(LT, "native_quad")
    c.li(23, 1)
    load_counted(c, FALLBACKS, 23)
    c.mr(23, 27)
    c.label("finish")
    load_counted(c, QUADS, 27)
    load_counted(c, DRAWS, 23)
    c.li(0, 0)
    c.stw(0, 18, ACTIVE)
    c.leave(first=18, size=80)
    return c.finish()


def native_hooks():
    return {
        POSITION_SITE: (GX_POSITION, POSITION),
        TEXTURE_SITE: (GX_TEXTURE, TEXTURE),
        VERTEX_SITE: (GX_BEGIN, VERTEX),
    }


def tactical_extension():
    native = native_hooks()
    before = {site: branch(site, source, True) for site, (source, _) in native.items()}
    assert all(rom.u32(site) == word for site, word in before.items())
    hooks = {site: branch(site, target, True) for site, (_, target) in native.items()}
    words = position_hook(FLAG) | texture_hook() | vertex_hook() | flush_batch()
    words.update({CONTROL + offset: 0 for offset in range(0, FALLBACKS + 4, 4)})
    return words, hooks, before


def tactical_switch(enabled):
    rows = [f"0x{FLAG:08X}:dword:0x{int(enabled):08X}"]
    if enabled:
        # Tactical publishes the hooks after authenticating the cold image.
        return rows
    for address, (source, target) in native_hooks().items():
        native = branch(address, source, True)
        assert rom.u32(address) == native
        rows.append(f"0x{address:08X}:dword:0x{native:08X}:0x{branch(address, target, True):08X}")
    return rows


def build(tactical, output):
    hooks = native_hooks()
    assert not addresses(tactical) & (set(range(POSITION, END, 4)) | hooks.keys())
    words = position_hook() | texture_hook() | vertex_hook() | flush_batch()
    words.update({CONTROL + off: 0 for off in range(0, FALLBACKS + 4, 4)})
    preimages = {address: address ^ TAG for address in words}
    for address, (before, after) in hooks.items():
        preimages[address] = branch(address, before, True)
        assert rom.u32(address) == preimages[address]
        words[address] = branch(address, after, True)
    ini = "# Isolated archived Tactical fixture only. Default off.\n[OnFrame]\n"
    ini += f"${GROUP}\n"
    ini += "".join(f"0x{a:08X}:dword:0x{w:08X}:0x{preimages[a]:08X}\n" for a, w in sorted(words.items()))
    ini += f"\n[OnFrame_Disabled]\n${GROUP}\n"
    manifest = {
        "version": "lab0",
        "game_id": "GFEJ01",
        "group": GROUP,
        "ini_sha256": sha256(ini.encode()).hexdigest(),
        "tactical_ini_sha256": sha256(tactical.read_bytes()).hexdigest(),
        "baked_dol_sha256": sha256(rom.D).hexdigest(),
        "default_enabled": False,
        "cold_boot_supported": False,
        "scratch": [hex(POSITION), hex(END)],
        "validation": "docs/guest-breath-matrix-batch.md",
    }
    (output / f"{STEM}.ini").write_text(ini)
    (output / f"{STEM}.json").write_text(json.dumps(manifest, indent=2) + "\n")
    return words, preimages
