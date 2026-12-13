"""GFEJ01 species gauge selection after native royal/band exclusions."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MAP = ROOT / "docs/laguz-class-map.json"
TABLE = 0x80005100
SITES = {0x8003B2CC: 0x80004200, 0x8003B3A8: 0x80004300}
VANILLA = (4, -3, 2, -1)
FIELDS = (
    "untransformed_turn_gain",
    "transformed_turn_drain",
    "untransformed_combat_gain",
    "transformed_combat_drain",
)


def mapping():
    return json.loads(MAP.read_text())["classes"]


def branch(a, b):
    return 0x48000000 | ((b - a) & 0x3FFFFFC)


def validate(l):
    assert l.get("profile", "global") in ("vanilla", "global", "species")
    for species, values in l.get("species", {}).items():
        assert species in ("cat", "tiger", "hawk", "raven", "dragon", "heron")
        assert set(values) == set(FIELDS)
        assert all(type(v) is int and 0 <= v <= 20 for v in values.values())


def build(l):
    validate(l)
    if l.get("profile", "global") != "species":
        return {}
    result = {}
    rows = bytearray(39 * 4)
    for c in mapping():
        species = c["species"]
        if species not in l["species"]:
            continue
        values = l["species"][species]
        rows[(c["id"] - 76) * 4 : (c["id"] - 76) * 4 + 4] = bytes(
            (values[FIELDS[0]], (-values[FIELDS[1]]) & 255, values[FIELDS[2]], (-values[FIELDS[3]]) & 255)
        )
    result.update({TABLE + i: int.from_bytes(rows[i : i + 4], "big") for i in range(0, len(rows), 4)})
    for site, cave in SITES.items():
        # r3 already contains native delta; r31 is the native unit. Preserve
        # CR, LR, stack and all other GPRs. Native clamps and return are unchanged.
        event = 0 if site == 0x8003B2CC else 2
        words = []
        labels = {}
        fix = []

        def emit(w):
            words.append(w)

        def label(n):
            labels[n] = len(words)

        def cond(op, n):
            fix.append((len(words), op, n))
            emit(0)

        emit(0x9421FFE0)
        emit(0x90010008)
        emit(0x7C000026)
        emit(0x9001000C)
        emit(0x90810010)
        emit(0x90A10014)
        emit(0x809F018C)
        emit(0x28040000)
        cond(0x41820000, "done")
        emit(0xA0840038)
        emit(0x3884FFB4)
        emit(0x28040027)
        cond(0x40800000, "done")
        emit(0x5484103A)  # slwi r4,r4,2
        emit(0x3CA08000)
        emit(0x60A55100)
        emit(0x7CA52214)  # table + row
        emit(0x80850000)
        emit(0x28040000)
        cond(0x41820000, "done")
        emit(0x2C030000)
        cond(0x40800000, "human")
        emit(0x38600000 | (event + 1))
        cond(0x48000000, "read")
        label("human")
        emit(0x38600000 | event)
        label("read")
        emit(0x7C6518AE)
        emit(0x7C630774)  # lbzx r3,r5,r3; extsb r3,r3
        label("done")
        emit(0x80810010)
        emit(0x80A10014)
        emit(0x8001000C)
        emit(0x7C0FF120)
        emit(0x80010008)
        emit(0x38210020)
        emit(0x881F019C)
        emit(branch(cave + len(words) * 4, site + 4))
        for i, op, n in fix:
            words[i] = op | ((labels[n] - i) * 4)
        assert len(words) * 4 <= 0xAC
        result.update({cave + i * 4: w for i, w in enumerate(words)})
    return result


def hooks(enabled=True):
    return {site: branch(site, cave) if enabled else 0x881F019C for site, cave in SITES.items()}
