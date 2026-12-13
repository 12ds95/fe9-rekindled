"""GFEJ01-only Vanilla+ parameters; no ROM/save-format mutations."""

import json
import pathlib
import struct
import laguz
import laguz_hud
import laguz_map_hud

ROOT = pathlib.Path(__file__).resolve().parents[1]
CONFIG = ROOT / "patches/phase1-config.json"
BASELINE = json.loads((ROOT / "docs/phase1-person-baseline.json").read_text())["characters"]
GROWTH_FLAG, INITIAL_FLAG = 0x80005080, 0x80005084
HELPER, TABLE = 0x80003F40, 0x800048E0
HOOKS = {
    0x80033444: (0x800040E0, 0x817D0188, 29, 11),
    0x80034604: (0x80004120, 0x809C0188, 28, 4),
    0x8003B4EC: (0x80004160, 0x807F0188, 31, 3),
}
TRIANGLE = [
    0x0001F6FF,
    0x00020A01,
    0x0102F6FF,
    0x01000A01,
    0x0200F6FF,
    0x02010A01,
    0x0405F6FF,
    0x04060A01,
    0x0506F6FF,
    0x05040A01,
    0x0604F6FF,
    0x06050A01,
]
STATIC = {0x8003B2C0: 0x38600004, 0x8003B2C8: 0x3860FFFD, 0x80174984: 0x88030051}


def branch(a, b, link=False):
    assert (b - a) % 4 == 0 and -0x2000000 <= b - a < 0x2000000
    return 0x48000000 | ((b - a) & 0x3FFFFFC) | int(link)


def load_config(path=CONFIG):
    c = json.loads(pathlib.Path(path).read_text())
    assert not c["convoy"]["enabled"], "Convoy 300 blocked: native array/save records are 200"
    assert c["weapon_triangle"]["attack_bonus"] == 1, "Damage changes out of scope"
    assert 0 <= c["weapon_triangle"]["hit_bonus"] <= 30
    l = c["laguz_gauge"]
    laguz.validate(l)
    assert type(l.get("initial_enabled", True)) is bool
    assert (l["max_value"], l["untransformed_combat_gain"], l["transformed_combat_drain"]) == (20, 2, 1)
    assert 1 <= l["untransformed_turn_gain"] <= 20 and 1 <= l["transformed_turn_drain"] <= 20
    return c


def entries(c):
    out = []
    fields = ["hp", "strength", "magic", "skill", "speed", "luck", "defense", "resistance"]
    for name, values in c["character_growths"].items():
        if name == "enabled":
            continue
        original = BASELINE[name]
        for field, value in values.items():
            assert field in fields and type(value) is int and 0 <= value <= 100
            old = original["growths"][field]
            out.append((original["id"], 0x25 + fields.index(field), old, value, GROWTH_FLAG & 0xFFFF))
    for name, value in c["laguz_gauge"]["initial"].items():
        assert type(value) is int and 0 <= value <= 20
        original = BASELINE[name]
        out.append((original["id"], 0x56, original["initial_gauge"], value, INITIAL_FLAG & 0xFFFF))
    return sorted(out)


def build(c=None):
    c = c or load_config()
    records = entries(c)
    # Called only after native code obtains a valid Person pointer. Preserve all
    # registers, CR and LR; edit only recognized id/old-or-new field combinations.
    w = []
    labels = {}
    fix = []

    def emit(x):
        w.append(x)

    def label(s):
        labels[s] = len(w)

    def jump(op, target):
        fix.append((len(w), op, target))
        emit(0)

    emit(0x9421FFC0)  # stwu r1,-64(r1)
    emit(0x90010008)  # stw r0,8(r1)
    emit(0x7C000026)
    emit(0x9001000C)  # save CR
    for r in range(4, 13):
        emit(0x90010000 | (r << 21) | (16 + (r - 4) * 4))
    emit(0x28030000)
    jump(0x41820000, "done")
    emit(0x81830000)  # PID pointer
    emit(0x280C0000)
    jump(0x41820000, "done")
    emit(0x816C0000)
    emit(0x3D405049)
    emit(0x614A445F)  # PID_
    emit(0x7C0B5000)
    jump(0x40820000, "done")
    emit(0xA0830018)  # runtime person id
    emit(0x3CA08000)
    emit(0x60A548E0)
    emit(0x38C00000 | len(records))
    label("loop")
    emit(0xA0E50000)
    emit(0x7C043800)
    jump(0x40820000, "next")
    emit(0x88E50002)
    emit(0x89050003)
    emit(0x89250004)  # offset,old,new
    emit(0x7D4338AE)  # lbzx r10,r3,r7
    emit(0x7C0A4000)
    jump(0x41820000, "recognized")
    emit(0x7C0A4800)
    jump(0x40820000, "next")
    label("recognized")
    emit(0xA1650006)
    emit(0x3D808000)
    emit(0x7D8C582E)  # flag
    emit(0x2C0C0000)
    jump(0x41820000, "store")
    emit(0x7D284B78)  # mr r8,r9
    label("store")
    emit(0x7D0339AE)  # stbx r8,r3,r7
    label("next")
    emit(0x38A50008)
    emit(0x34C6FFFF)
    jump(0x40820000, "loop")
    label("done")
    for r in range(4, 13):
        emit(0x80010000 | (r << 21) | (16 + (r - 4) * 4))
    emit(0x8001000C)
    emit(0x7C0FF120)  # mtcrf 255,r0
    emit(0x80010008)
    emit(0x38210040)
    emit(0x4E800020)
    for i, op, target in fix:
        w[i] = op | (((labels[target] - i) * 4) & 0xFFFC)
    assert HELPER + len(w) * 4 <= 0x800040AC
    result = {HELPER + i * 4: v for i, v in enumerate(w)}
    for site, (cave, original, unit, dest) in HOOKS.items():
        # Each wrapper fits before the exception vector at xxAC.
        v = [
            0x9421FFE0,
            0x90010008,
            0x7C0802A6,
            0x90010024,
            0x9061000C,
            0x80600188 | (unit << 16),
            branch(cave + 24, HELPER, True),
            0x8061000C,
            original,
            0x80010024,
            0x7C0803A6,
            0x80010008,
            0x38210020,
            0x4E800020,
        ]
        result.update({cave + i * 4: x for i, x in enumerate(v)})
        result[site] = branch(site, cave, True)
    raw = b"".join(struct.pack(">HBBBBH", i, o, old, new, 0, flag) for i, o, old, new, flag in records)
    assert TABLE + len(raw) <= 0x80004AAC
    result.update({TABLE + i: struct.unpack_from(">I", raw, i)[0] for i in range(0, len(raw), 4)})
    extra = laguz.build(c["laguz_gauge"])
    assert not set(result) & set(extra)
    result.update(extra)
    hud = laguz_hud.build()
    assert not set(result) & set(hud)
    result.update(hud)
    map_hud = laguz_map_hud.build()
    assert not set(result) & set(map_hud)
    result.update(map_hud)
    return result


def groups(c=None):
    c = c or load_config()
    hit = c["weapon_triangle"]["hit_bonus"]
    l = c["laguz_gauge"]
    old = {0x80291D68 + 4 * i: w for i, w in enumerate(TRIANGLE)}
    new = {a: (w & 0xFFFF00FF) | ((hit if w & 0xFF == 1 else -hit) & 255) << 8 for a, w in old.items()}
    global_mode = l.get("profile", "global") == "global"
    species_mode = l.get("profile", "global") == "species"
    return {
        "Weapon triangle": (new, old, c["weapon_triangle"]["enabled"]),
        "Laguz battle HUD": (
            {**laguz_hud.hooks(True), **laguz_map_hud.hooks(True)},
            {**laguz_hud.hooks(False), **laguz_map_hud.hooks(False)},
            c.get("laguz_battle_hud", {}).get("enabled", False),
        ),
        "Laguz gauge": (
            {
                0x8003B2C0: 0x38600000 | (l["untransformed_turn_gain"] if global_mode else 4),
                0x8003B2C8: 0x38600000 | ((-(l["transformed_turn_drain"] if global_mode else 3)) & 65535),
                INITIAL_FLAG: int(l.get("initial_enabled", True)),
                **laguz.hooks(species_mode),
            },
            {
                0x8003B2C0: STATIC[0x8003B2C0],
                0x8003B2C8: STATIC[0x8003B2C8],
                INITIAL_FLAG: 0,
                **laguz.hooks(False),
            },
            l["enabled"],
        ),
        "Character growths": ({GROWTH_FLAG: 1}, {GROWTH_FLAG: 0}, c["character_growths"]["enabled"]),
        "Unlimited forge": (
            {0x80174984: 0x38000000},
            {0x80174984: STATIC[0x80174984]},
            c["forge"]["enabled"] and c["forge"]["unlimited_per_chapter"],
        ),
    }


def preimages(c=None):
    values = {a: 0 for a in build(c)}
    values.update({a: v[1] for a, v in HOOKS.items()})
    values.update(STATIC)
    values.update(laguz.hooks(False))
    values.update(laguz_hud.preimages())
    values.update(laguz_map_hud.preimages())
    values.update({0x80291D68 + i * 4: w for i, w in enumerate(TRIANGLE)})
    values.update({GROWTH_FLAG: 0, INITIAL_FLAG: 0})
    return values


def verify_rom(c=None):
    import sys

    sys.path.insert(0, str(ROOT / "rom"))
    from rom import u32, read_range, WIDE

    assert read_range(WIDE, 0, 6) == b"GFEJ01"
    for address, expected in preimages(c).items():
        actual = u32(address)
        if actual != expected:
            raise ValueError(f"Preimage mismatch {address:08x}: {actual:08x} != {expected:08x}")
