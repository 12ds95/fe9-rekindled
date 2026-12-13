"""Read-only GFEJ01 half-bonus and serialized-flag research metadata.
Does not install hooks or allocate a half-form state bit.
"""

import sys, pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "rom")]
import rom

# Derived from this DOL's item-flags-bit2 branches, not cross-region addresses.
ROWS = [
    ("speed", 0x800381B4, 30, 31, 0x48),
    ("skill", 0x80038694, 30, 31, 0x47),
    ("strength", 0x80038AF4, 30, 31, 0x45),
    ("resistance", 0x80039C64, 29, 30, 0x4B),
    ("defense", 0x80039F2C, 29, 30, 0x4A),
    ("magic", 0x8003A48C, 29, 30, 0x46),
]


def inspect():
    out = []
    for name, a, unit, result, offset in ROWS:
        assert rom.u32(a) == 0x8060018C | (unit << 16)
        assert rom.u32(a + 32) == 0x88630000 | offset
        assert rom.u32(a + 36) == 0x88040000 | offset
        assert rom.u32(a - 4) == 0x4182004C
        assert rom.u32(a - 0x24) == 0x38000002
        assert rom.u32(a + 0x30) == 0x7C630050  # full class minus original class
        assert rom.u32(a + 0x3C) == 0x7C000E70  # signed divide2 after sign correction
        out.append(
            {
                "stat": name,
                "native_half_block": f"{a:08x}",
                "end": f"{a + 72:08x}",
                "unit_register": unit,
                "result_register": result,
                "class_stat_offset": offset,
                "item_flag_mask": 2,
                "preimages": {
                    f"{p:08x}": f"{rom.u32(p):08x}" for p in (a - 4, a, a + 32, a + 36, a + 48, a + 60)
                },
            }
        )
    assert rom.u32(0x8003BEAC) == 0x38BE01A0 and rom.u32(0x8003BEB0) == 0x38800004
    return {
        "game": "GFEJ01 baked Chinese v1.0.0 DOL",
        "paths": out,
        "arithmetic": "full_stat - trunc_toward_zero((beast_class_stat-human_class_stat)/2); positive transformation bonuses therefore retain ceil(bonus/2)",
        "separate_gauge_exclusion": "800902d8 checks equipment flag1; do not reuse permanent-form exclusion as manual half-state",
        "save_observation": "8003beac/8003beb0 pass unit+1a0 and length4 to native writer80177b84. Serialization alone does NOT prove any free bit or load compatibility.",
        "remaining": "No half-state bit selected. Audit native flag users/load/rebuild paths and ordinary-save rollback before release. Six stat blocks do not prove movement/body-size behavior.",
    }
