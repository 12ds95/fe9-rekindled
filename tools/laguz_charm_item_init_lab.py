"""Experimental GFEJ01 native ItemData post-construction hook; cold boot only.
No approved release item allocation. Patches data via current native table pointer.
"""

import json
from pathlib import Path
from laguz_arena_reservation_lab import rom
from laguz_transform_lab import branch, occupied
from half_shift_menu import candidate as half
from laguz_healing_lab import build as healing
from laguz_arena_reservation_lab import candidate as arena

ROOT = Path(__file__).resolve().parents[1]
VERSION = "charm-item-init-lab0"
SITE = 0x80019D78
REGIONS = [(0x800038F4, 0x80003900), (0x80003AF8, 0x80003B00)] + [
    (p + 0xE0, p + 0x100)
    for p in (
        0x80003B00,
        0x80003C00,
        0x80004100,
        0x80004200,
        0x80004700,
        0x80004A00,
        0x80004B00,
        0x80005000,
        0x80005100,
        0x80005200,
    )
]


def build(price=500, uses=5):
    assert 0 < price <= 32767 and 1 <= uses <= 127
    words = {}
    fix = []
    labels = {}
    idx = 0
    pc = REGIONS[0][0]

    def room():
        nonlocal idx, pc
        if pc == REGIONS[idx][1] - 4:
            assert idx + 1 < len(REGIONS), "item initializer padding exhausted"
            words[pc] = branch(pc, REGIONS[idx + 1][0])
            idx += 1
            pc = REGIONS[idx][0]

    def e(w):
        nonlocal pc
        room()
        a = pc
        words[a] = w
        pc += 4
        return a

    def j(op):
        fix.append((e(0), op))

    def guard(load, expected):
        e(load)
        e(0x28040000 | expected)
        j(0x40820000)

    # Native frame+8/+c are unused at the epilogue; preserve r3/r4 too.
    # Only native r0 restoration and volatile CR0 change; no calls/frame changes.
    e(0x90610008)
    e(0x9081000C)
    guard(0x808D8440, 189)  # ItemData count, r13-0x7bc0
    e(0x806D8444)  # ItemData pointer
    e(0x3C808000)
    e(0x7C032040)
    j(0x41800000)  # reject below MEM1
    e(0x3C80817F)
    e(0x6084CA00)
    e(0x7C032040)
    j(0x41810000)
    e(0x38632178)  # (120-1)*72
    guard(0xA083000E, 120)
    guard(0xA0830010, 4000)
    guard(0x88830018, 1)
    guard(0xA083002A, 0x0500)
    guard(0x8083002C, 0)
    guard(0xA0830030, 0x0500)
    # Hash registration already completed; validate the actual stable name bytes.
    e(0x80830000)  # key pointer, guarded before dereference
    e(0x3C008000)
    e(0x7C040040)
    j(0x41800000)
    e(0x3C00817F)
    e(0x6000FFF0)
    e(0x7C040040)
    j(0x41810000)
    for off, value in ((0, 0x4949445F), (4, 0x534F4C44), (8, 0x49455252)):
        e(0x80040000 | off)
        e(0x6C000000 | (value >> 16))
        e(0x28000000 | (value & 65535))
        j(0x40820000)
    e(0xA004000C)
    e(0x2800494E)
    j(0x40820000)
    e(0x8804000E)
    e(0x28000047)
    j(0x40820000)
    e(0x8804000F)
    e(0x28000000)
    j(0x40820000)
    for w in (
        0x38800000 | price,
        0xB0830010,
        0x38800000 | uses,
        0x98830018,
        0x38800000,
        0xB083002A,
        0x9083002C,
        0xB0830030,
    ):
        e(w)
    room()
    labels["done"] = pc
    e(0x80610008)
    e(0x8081000C)
    e(0x80010024)
    a = e(0)
    words[a] = branch(a, SITE + 4)
    for a, op in fix:
        words[a] = op | ((labels["done"] - a) & 0xFFFC)
    used = occupied() | set(half(True)) | set(healing()[0]) | set(healing()[1]) | set(arena())
    for a in words:
        assert a not in used and rom.u32(a) == 0, hex(a)
        assert rom.u32((a & ~255) + 0xDC) == 0x4C000064
    assert rom.u32(SITE) == 0x80010024
    return words, {SITE: branch(SITE, REGIONS[0][0])}


def emit():
    words, hooks = build()
    allwords = {**words, **hooks}
    name = "FE9 Lab native charm item initialization"
    ini = (
        "[OnFrame]\n$"
        + name
        + "\n"
        + "".join(f"0x{a:08X}:dword:0x{w:08X}\n" for a, w in sorted(allwords.items()))
    )
    out = ROOT / "patches/experimental"
    (out / "laguz-charm-item-init-lab0.ini").write_text(ini)
    (out / "laguz-charm-item-init-lab0.json").write_text(
        json.dumps(
            {
                "version": VERSION,
                "scope": "experimental ID120, cold boot only; not release allocation",
                "enabled_by_default": False,
                "price": 500,
                "uses": 5,
                "code": {hex(a): hex(w) for a, w in words.items()},
                "hooks": {hex(a): hex(w) for a, w in hooks.items()},
                "preimages": {hex(a): hex(rom.u32(a)) for a in allwords},
            },
            indent=2,
        )
        + "\n"
    )
