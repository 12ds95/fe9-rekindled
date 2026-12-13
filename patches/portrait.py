"""Shared portrait scissor switch, guarded like existing widescreen markers.
Two verified padding tails; no modification to the baked adapter or global GX.
Default ON after cold-boot trade/item-header acceptance; remaining screens use playtesting.
"""

import json
from pathlib import Path

SITE, NATIVE, ADAPTER = 0x8008A098, 0x8021F80C, 0x80003F00
ENTRY, TAIL, FLAG = 0x80003BE0, 0x80003CE0, 0x80003CEC


def branch(a, b, link=False):
    assert (b - a) % 4 == 0 and -0x2000000 <= b - a < 0x2000000
    return 0x48000000 | ((b - a) & 0x3FFFFFC) | int(link)


def build():
    return {
        ENTRY: 0x3D808000,  # lis r12,8000
        ENTRY + 4: 0x800C3C20,  # baked304.0 center sentinel
        ENTRY + 8: 0x3D604398,
        ENTRY + 12: 0x7C005800,
        ENTRY + 16: 0x40820000 | ((TAIL + 8 - (ENTRY + 16)) & 0xFFFC),
        ENTRY + 20: 0x800C3CEC,  # switch flag
        ENTRY + 24: 0x2C000001,  # only exactlyON enables correction
        ENTRY + 28: branch(ENTRY + 28, TAIL),
        TAIL: 0x40820008,
        TAIL + 4: branch(TAIL + 4, ADAPTER),
        TAIL + 8: branch(TAIL + 8, NATIVE),
        SITE: branch(SITE, ENTRY, True),
    }


def verify_rom(rom):
    assert rom.u32(SITE) == branch(SITE, NATIVE, True)
    for a in set(build()) - {SITE} | {FLAG}:
        assert rom.u32(a) == 0, f"Portrait padding occupied:{a:08x}"
    source = Path(__file__).resolve().parents[1] / "rom/clipping_patch.json"
    adapter = {
        int(p["address"], 16): p["word"]
        for p in json.loads(source.read_text())["patches"]
        if ADAPTER <= int(p["address"], 16) < ADAPTER + 0x34
    }
    assert len(adapter) == 13
    for a, v in adapter.items():
        assert rom.u32(a) == v, f"Unexpected scissor adapter:{a:08x}"
    assert rom.u32(0x80003C20) == 0x43980000
    return {**{a: 0 for a in set(build()) - {SITE} | {FLAG}}, SITE: branch(SITE, NATIVE, True), **adapter}
