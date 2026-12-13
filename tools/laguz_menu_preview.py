"""Menu layout constants and checks for overlapping writes."""

import json, pathlib, sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "rom"))
import rom as rom

CONTAINER = 0x80364E14
LIST = 0x8000451C
VT = 0x80004434
OBJ = 0x80004488
CODE = 0x8000461C
TEXT = 0x80005000


def occupied():
    found = set()

    def visit(v):
        if isinstance(v, dict):
            for k, x in v.items():
                if k.startswith("0x"):
                    found.add(int(k, 16))
                visit(x)
        elif isinstance(v, list):
            for x in v:
                visit(x)

    visit(json.loads((ROOT / "patches/manifest.json").read_text()))
    return found
