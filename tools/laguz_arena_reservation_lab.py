"""Isolated cold-boot arena reservation candidate; never resize a running heap.

Generated OnFrame reserves only; it installs no charm payload. A live gate must
prove this ran BEFORE native pool
initialization before any payload or charm hook may be written. Existing states
without the reservation cannot be used. Scratch addresses in tests are not caves.
"""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "rom"))
import rom

SITE = 0x800C3254
ARENA_HI = 0x80365E90  # r13 - 0x6910, native getter 801ff718
ARENA_LO = 0x80364930  # r13 - 0x7e70, native getter 801ff720
POOL_LO = 0x80365258  # r13 - 0x7548
POOL_HI = 0x8036525C  # r13 - 0x7544
MAX_RESERVATION = 0x151440  # Includes the optional private ending card and native mesh caches.


def build(base, expected_hi, size):
    """Replace only pool-init's GetArenaHi call with a guarded leaf.

    Exact expected high bound, positive aligned reservation, and room above low
    bound are mandatory. On mismatch return original high unchanged; caller
    initializes its ordinary pool. This is NOT permission to enable payload hooks.
    """
    assert base % 4 == 0
    assert 0 < size <= MAX_RESERVATION and size % 32 == 0
    assert 0x80000000 < expected_hi - size < expected_hi <= 0x81800000
    assert expected_hi % 32 == 0
    assert rom.u32(SITE) == 0x4813C4C5
    assert rom.u32(0x801FF718) == 0x806D96F0
    assert rom.u32(0x801FF720) == 0x806D8190
    assert rom.u32(0x800C3264) == 0x906D8ABC
    start = expected_hi - size
    seq = [
        0x806D96F0,  # native GetArenaHi
        0x3C800000 | (expected_hi >> 16),
        0x60840000 | (expected_hi & 0xFFFF),
        0x7C032040,  # cmplw r3,r4
        0x40820020,  # bne return
        0x3C800000 | (start >> 16),
        0x60840000 | (start & 0xFFFF),
        0x800D8190,  # lwz r0,ArenaLo
        0x7C002040,  # cmplw r0,r4
        0x4080000C,  # bge return (no usable pool left)
        0x908D96F0,  # reserve before native pool snapshots it
        0x7C832378,  # mr r3,r4
        0x4E800020,
    ]
    return {base + i * 4: w for i, w in enumerate(seq)}


NAME = "FE9 Lab cold boot arena reservation 16KB"
REGIONS = ((0x800039E0, 0x80003A00), (0x80003AE0, 0x80003B00))


def candidate(expected_hi=0x817E6440, size=0x4000, *, used=None):
    """Relocate the leaf into checked padding; still no charm payload/hook."""
    from laguz_transform_lab import occupied, branch
    from half_shift_menu import candidate as half_candidate
    from laguz_healing_lab import build as healing

    if used is None:
        used = occupied() | set(half_candidate(True)) | set(healing()[0])
    source = build(0x80610000, expected_hi, size)
    positions = list(range(REGIONS[0][0], REGIONS[0][1] - 4, 4))
    positions += list(range(REGIONS[1][0], REGIONS[1][1], 4))
    mapping = dict(zip(source, positions))
    words = {}
    for a, w in source.items():
        dest = mapping[a]
        if w >> 26 == 16:
            delta = w & 0xFFFC
            if delta & 0x8000:
                delta -= 0x10000
            target = mapping[a + delta]
            w = (w & 0xFFFF0003) | ((target - dest) & 0xFFFC)
        words[dest] = w
    bridge = REGIONS[0][1] - 4
    words[bridge] = branch(bridge, REGIONS[1][0])
    for lo, hi in REGIONS:
        assert rom.u32((lo & ~255) + 0xDC) == 0x4C000064
    for a in words:
        assert a not in used and rom.u32(a) == 0, hex(a)
    words[SITE] = branch(SITE, REGIONS[0][0], True)
    return words


def emit():
    import json, hashlib

    root = Path(__file__).resolve().parents[1]
    words = candidate()
    ini = "# Isolated cold boot only. Reserves memory; installs NO charm payload.\n"
    ini += "# Disable then cold boot to restore original pool size; never enlarge a live pool.\n"
    ini += "[OnFrame]\n$" + NAME + "\n"
    ini += "".join(f"0x{a:08X}:dword:0x{w:08X}\n" for a, w in sorted(words.items()))
    out = root / "patches/experimental"
    (out / "laguz-arena-lab0.ini").write_text(ini)
    data = {
        "version": "arena-reservation-lab0",
        "candidate": NAME,
        "enabled_by_default": False,
        "expected_high": "0x817e6440",
        "reservation_start": "0x817e2440",
        "size": 0x4000,
        "scope": "cold-boot reservation only; no permission to install payload into existing states",
        "patch": {hex(a): hex(w) for a, w in words.items()},
        "preimages": {hex(a): hex(rom.u32(a)) for a in words},
        "ini_sha256": hashlib.sha256(ini.encode()).hexdigest(),
        "rollback": "disable candidate and cold boot; never change live pool bound",
    }
    (out / "laguz-arena-lab0.json").write_text(json.dumps(data, indent=2) + "\n")
    return ini
