"""Guarded one-callsite repair for GFEJ01 baked-v1 widescreen portraits.
Reuses the baked local-scissor adapter; no new code cave or global GX hook.
Experimental until fresh boot and shared-header screens pass regression.
"""

import hashlib, json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "rom"))
import rom

SITE = 0x8008A098
NATIVE = 0x8021F80C
ADAPTER = 0x80003F00


def branch(a, b):
    return 0x48000001 | ((b - a) & 0x3FFFFFC)


def build():
    original = branch(SITE, NATIVE)
    assert rom.u32(SITE) == original, "Unexpected portrait clip call"
    # Depend on every instruction of the existing baked adapter, not merely entry.
    baked = json.loads((ROOT / "rom/clipping_patch.json").read_text())["patches"]
    adapter = {
        int(p["address"], 16): p["word"] for p in baked if ADAPTER <= int(p["address"], 16) < ADAPTER + 0x34
    }
    assert len(adapter) == 13
    for a, w in adapter.items():
        assert rom.u32(a) == w, hex(a)
    callers = []
    for lo, hi, _ in rom.SECTIONS:
        if lo >= 0x80240000:
            continue
        for a in range(lo, min(hi, 0x80240000), 4):
            w = rom.u32(a)
            if w >> 26 == 18 and w & 1:
                d = w & 0x3FFFFFC
                d -= 0x4000000 if d & 0x2000000 else 0
                if a + d == 0x80089948:
                    callers.append(hex(a))
    value = branch(SITE, ADAPTER)
    ini = (
        "# GFEJ01 baked v1.0.0 widescreen only; ISOLATED EXPERIMENT.\n"
        "# Disable and cold boot for rollback; not original 4:3 ROM compatible.\n"
        "[OnFrame]\n$FE9 Lab shared portrait scissor correction\n"
        f"0x{SITE:08X}:dword:0x{value:08X}:0x{original:08X}\n"
    )
    meta = {
        "version": "portrait-clip-lab0",
        "enabled_by_default": False,
        "game": "GFEJ01 Chinese baked widescreen v1.0.0",
        "hook": hex(SITE),
        "preimage": hex(original),
        "value": hex(value),
        "adapter": hex(ADAPTER),
        "adapter_preimages": {hex(a): hex(w) for a, w in adapter.items()},
        "shared_header": hex(0x80089948),
        "direct_callers": callers,
        "callback_registration": "80089a70..80089a7c builds8008a07c and registers through80009b90",
        "scope": "shared header portrait scissor; eight direct header callers, not trade-only",
        "observed_trade_clip_rectangles": [[160, 0, 135, 480], [440, 0, 135, 480]],
        "transformed_x_width": [[196, 102], [406, 102]],
        "validation": "Live map OFF/ON restores Oscar; fresh cold boot + ordinary chapter8 preparation save verifies Ike/Boyd trade and item header; remaining shared callers pending; see docs/portrait-clip-coldboot-evidence.json",
        "ini_sha256": hashlib.sha256(ini.encode()).hexdigest(),
        "rollback": "Disable patch and cold boot; does not restore a loaded savestate code image",
    }
    return ini, meta
