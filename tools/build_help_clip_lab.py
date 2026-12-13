"""GFEJ01 baked widescreen native help-window local scissor correction.
Build-only independent OnFrame candidate; no global GX modification.
"""

import hashlib
from build_portrait_clip_lab import build as portrait, rom, branch, ADAPTER, NATIVE

SITE = 0x80166350


def build():
    _, base = portrait()  # Verifies every instruction in the baked adapter.
    old = branch(SITE, NATIVE)
    new = branch(SITE, ADAPTER)
    assert rom.u32(SITE) == old
    ini = (
        "# GFEJ01 Chinese baked widescreen v1.0.0; isolated experiment.\n"
        "# Disable and cold boot for rollback.\n[OnFrame]\n"
        "$FE9 Lab help window scissor correction\n"
        f"0x{SITE:08X}:dword:0x{new:08X}:0x{old:08X}\n"
    )
    meta = {
        "version": "help-clip-lab0",
        "enabled_by_default": False,
        "site": hex(SITE),
        "preimage": hex(old),
        "value": hex(new),
        "adapter": hex(ADAPTER),
        "adapter_preimages": base["adapter_preimages"],
        "scope": "Native help-window local clip including opening animation; independent of portrait callback",
        "observed_opening_rectangles": [
            [59, 325, 35, 0],
            [49, 330, 80, 17],
            [41, 335, 118, 36],
            [35, 338, 149, 52],
            [30, 341, 173, 64],
            [26, 343, 190, 73],
            [24, 344, 200, 78],
            [24, 345, 204, 80],
        ],
        "validation": "Guarded live preview restores clipped last character of charm help; cold boot and broad help-menu regression pending",
        "ini_sha256": hashlib.sha256(ini.encode()).hexdigest(),
        "rollback": "Disable and cold boot; loaded savestate may retain code",
    }
    return ini, meta
