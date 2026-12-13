"""Independent effect switch; item registration/bindings remain for save safety.
The zero DOL padding word is outside the authenticated cold-boot image, so
changing this flag cannot invalidate that image's checksum or remove items.
"""

import json
from pathlib import Path
from laguz_transform_lab import rom

FLAG = 0x80003ED0
CONFIG = Path(__file__).resolve().parents[1] / "patches/hunting-ring-config.json"


def groups():
    assert rom.u32(FLAG) == 0
    enabled = json.loads(CONFIG.read_text())["enabled"]
    assert type(enabled) is bool
    definitions = {
        f"$FE09 - Hunting Ring {name}": [f"0x{FLAG:08X}:dword:0x{value:08X}:0x{1 - value:08X}"]
        for name, value in (("ON", 1), ("OFF", 0))
    }
    return definitions, ["$FE09 - Hunting Ring " + ("ON" if enabled else "OFF")]
