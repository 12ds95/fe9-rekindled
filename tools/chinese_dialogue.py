"""Correct displayed text when native message registration finishes. No new allocations."""

from pathlib import Path
import struct
import chinese_prompts as prompts
from patch_ppc import PPC, branch
from laguz_transform_lab import rom
from laguz_item_reference_audit import files
from rom_patch import Gcz
from functools import lru_cache

# Between hood-map code (ends at 0x8179A240) and map atlases (0x8179C000).
START, TABLE, END = 0x8179B000, 0x8179B100, 0x8179C000
SITES = (0x8000D4C8, 0x8000D570)
BEQ, BNE, BLT = 0x41820000, 0x40820000, 0x41800000


def keyhash(key):
    h = 0
    for b in key.encode("cp932"):
        h = (31 * h + (b if b < 128 else b - 256)) & 0xFFFFFFFF
    return h


@lru_cache(None)
def raw_bank(name):
    d = Gcz(rom.WIDE)
    try:
        p, l = next((p, l) for k, p, l in files(d) if k == name)
        a = d.read(p, l)
    finally:
        d.f.close()
    return a


@lru_cache(None)
def bank(name):
    a = raw_bank(name)
    _, size, r, count = struct.unpack_from(">4I", a)
    base = 32 + size + r * 4
    names = base + count * 8
    return {
        a[names + j : a.index(0, names + j)].decode("cp932"): a[
            32 + o : a.index(0, 32 + o)
        ]
        for o, j in struct.iter_unpack(">II", a[base:names])
    }


def changes():
    found = {}
    for line in Path(__file__).with_name("chinese_dialogue.tsv").read_text(encoding="utf-8").splitlines():
        name, key, pos, jp, zh, hexdata = line.split("\t")
        h = keyhash(key)
        raw = bank(name)[key]
        pos = int(pos)
        old = jp.encode("cp932")
        new = bytes.fromhex(hexdata.replace("-", ""))
        assert raw[pos : pos + len(old)] == old and 0 <= len(new) <= len(old) <= 12
        assert not any(b in old for b in [b"$", b"|", b"\0", b"\n"])
        if h not in found:
            found[h] = (key, raw, [])
        assert found[h][:2] == (key, raw)
        found[h][2].append((pos, old, new))
    for h, (key, raw, edits) in found.items():
        before = raw
        for pos, old, new in sorted(edits, reverse=True):
            assert before[pos : pos + len(old)] == old
            yield h, key, before, pos, old, new
            before = before[:pos] + new + before[pos + len(old) :]


def extension(base=prompts.BASE):
    data = bytearray()
    for h, key, raw, pos, old, new in changes():
        data.extend(
            struct.pack(
                ">IHHBB12s12s2x", h, len(raw), pos, len(old), len(new), old, new
            )
        )
    data.extend(bytes(4))
    assert TABLE + len(data) <= END
    c = PPC(START, TABLE)
    # Native leaf return: r3 result unchanged, r4 registered text, r7 signed-byte hash.
    # The separate guarded Chinese prompts group owns the cold-boot switch.
    c.load_address(8, base + prompts.CONFIRM)
    c.lwz(8, 8, 0)
    c.load_address(9, 0x408E6797)
    c.cmpw(8, 9)
    c.j(BNE, "done")
    c.load_address(5, TABLE)
    c.label("scan")
    c.lwz(6, 5, 0)
    c.cmp(6, 0)
    c.j(BEQ, "done")
    c.cmpw(6, 7)
    c.j(BNE, "next")
    # Reject a different length before dereferencing the offset. Never read past NUL.
    c.lhz(6, 5, 4)
    c.li(8, 0)
    c.label("length")
    c.x(87, 9, 4, 8)
    c.cmp(9, 0)
    c.j(BEQ, "check")
    c.addi(8, 8, 1)
    c.cmpw(8, 6)
    c.j(0x41810000, "next")
    c.jmp("length")
    c.label("check")
    c.cmpw(8, 6)
    c.j(BNE, "next")
    c.lhz(6, 5, 6)
    c.add(6, 6, 4)
    c.addi(8, 5, 10)
    c.lbz(9, 5, 8)
    c.li(10, 0)
    c.label("compare")
    c.x(87, 11, 8, 10)
    c.x(87, 12, 6, 10)
    c.cmpw(11, 12)
    c.j(BNE, "next")
    c.addi(10, 10, 1)
    c.cmpw(10, 9)
    c.j(BLT, "compare")
    c.add(9, 6, 9)
    c.addi(8, 5, 22)
    c.lbz(10, 5, 9)
    c.cmp(10, 0)
    c.j(BEQ, "tail")
    c.label("write")
    c.lbz(11, 8, 0)
    c.stb(11, 6, 0)
    c.addi(6, 6, 1)
    c.addi(8, 8, 1)
    c.addi(10, 10, -1)
    c.cmp(10, 0)
    c.j(BNE, "write")
    c.label("tail")
    c.cmpw(6, 9)
    c.j(BEQ, "next")
    c.label("move")
    c.lbz(11, 9, 0)
    c.stb(11, 6, 0)
    c.addi(6, 6, 1)
    c.addi(9, 9, 1)
    c.cmp(11, 0)
    c.j(BNE, "move")
    c.label("next")
    c.addi(5, 5, 36)
    c.jmp("scan")
    c.label("done")
    c.e(0x4E800020)
    words = c.finish()
    words.update(
        {
            TABLE + i: int.from_bytes(data[i : i + 4], "big")
            for i in range(0, len(data), 4)
        }
    )
    assert all(rom.u32(p) == 0x4E800020 for p in SITES)
    return words, {p: branch(p, START) for p in SITES}, {p: rom.u32(p) for p in SITES}
