"""Build-only scoped text redirects for experimental ID120 charm.

Installed only by the guarded consumable loader. Keeps native message buffers,
forged-name handling and all unrelated message keys intact. Not a formal item
allocation: the underlying Soldier Band key is still experimental.
"""

from laguz_status_labels_lab import Code
from laguz_transform_lab import branch, rom
from laguz_charm_text_preview import TEXT, encode_chinese

BASE = 0x817E2FE8
LIMIT = 0x817E3100
NAME = BASE
HELP = BASE + 20
COMMON = BASE + 40
DATA = BASE + 104
NATIVE = 0x8000D8EC
SITES = {0x8001C8BC: NAME, 0x8001E13C: HELP}


def build():
    raw = bytearray()
    pointers = []
    for key, text in TEXT.items():
        keyptr = DATA + len(raw)
        raw.extend(key.encode("ascii") + b"\0")
        textptr = DATA + len(raw)
        raw.extend(encode_chinese(text) + b"\0")
        pointers.append((keyptr, textptr))
    raw.extend(b"\0" * (-len(raw) % 4))
    c = Code(BASE, DATA)
    for keyptr, textptr in pointers:
        for reg, value in ((4, keyptr), (5, textptr)):
            c.e(0x3C000000 | reg << 21 | value >> 16)
            c.e(0x60000000 | reg << 21 | reg << 16 | (value & 0xFFFF))
        c.e(branch(c.pc, COMMON))
    assert c.pc == COMMON
    c.e(0x38C00000)  # li r6,0
    c.label("compare")
    c.e(0x7CE330AE)  # lbzx r7,r3,r6; byte-wise, unaligned keys supported
    c.e(0x7D0430AE)  # lbzx r8,r4,r6
    c.e(0x7C074000)  # cmpw r7,r8
    c.j(0x40820000, "native")
    c.e(0x2C080000)
    c.j(0x41820000, "match")
    c.e(0x38C60001)
    c.e(branch(c.pc, c.labels["compare"]))
    c.label("match")
    c.e(0x7CA32B78)  # mr r3,r5
    c.e(0x4E800020)
    c.label("native")
    c.e(branch(c.pc, NATIVE))  # tail call with original key and caller LR
    words = c.finish()
    words.update({DATA + i: int.from_bytes(raw[i : i + 4], "big") for i in range(0, len(raw), 4)})
    assert max(words) + 4 <= LIMIT
    pre = {site: branch(site, NATIVE, True) for site in SITES}
    for site, value in pre.items():
        assert rom.u32(site) == value, hex(site)
    return words, {site: branch(site, entry, True) for site, entry in SITES.items()}, pre
