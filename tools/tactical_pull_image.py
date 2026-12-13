"""Unreleased combined Pull/Pass image with 24KB cold-boot reservation.

The extra8KB is reserved before pool initialization, not taken from a running
heap. Old states with the16KB reservation fail both loader bounds gates.
"""

from tactical_pass_image import build as base_image
from tactical_pull_predicate import build as predicate
from tactical_pull_targets import build as targets
from tactical_pull_commit import build as commit
from tactical_pull_menu import build as menu, build_header
from tactical_pull_animation import build as animation, DISPATCH, STAGED_CAVES
from fe9_text import encode_chinese, encode_map_help
from laguz_transform_lab import rom

BASE, END = 0x817E0440, 0x817E6440
PRED, COLLECT, COMMIT, MENU = 0x817E0440, 0x817E0940, 0x817E0F40, 0x817E1100
MARK, LIST, VT, OBJ, TEXT = 0x817E12F8, 0x817E1300, 0x817E1380, 0x817E13D4, 0x817E13D8
FLAG = 0x80003ED8
CONTAINER = 0x80364E14


def build(*, parity=False, hawk_mastery=False, **kwargs):
    b = base_image(**kwargs)
    mark = MARK - 4 if hawk_mastery else MARK
    extra = {mark: 0}
    w, labels, hooks, pre = menu(MENU, mark, TEXT, COLLECT, COMMIT, FLAG, animation_dispatch=DISPATCH)
    hw, hh, hp = build_header(0x817E0600, mark, TEXT, FLAG)
    hooks.update(hh)
    pre.update(hp)
    for part in (
        predicate(PRED),
        targets(COLLECT, PRED),
        commit(COMMIT, PRED, restore_visuals=True),
        w,
        hw,
        animation(PRED, staged=hawk_mastery),
    ):
        assert not extra.keys() & part.keys()
        extra.update(part)
    # Retain every current command, including active-form command, inserting before Wait.
    ptr = b["dependencies"][CONTAINER]
    objects = []
    while True:
        v = b["dependencies"][ptr]
        ptr += 4
        if not v:
            break
        objects.append(v)
    assert len(objects) == 30 and objects[-1] == 0x80364D98
    if parity:
        from parity_command import ATTACK_ENTRY, OBJECT

        objects.insert(objects.index(ATTACK_ENTRY) + 1, OBJECT)
    if hawk_mastery:
        from laguz_masteries import HAWK_OBJECT

        objects.insert(-1, HAWK_OBJECT)
    objects.insert(-1, OBJ)
    objects.append(0)
    # With both extra rows, reuse the spare interval before the menu object.
    list_address = LIST - 4 * (int(parity) + int(hawk_mastery))
    assert len(objects) * 4 <= VT - list_address
    data = {list_address + 4 * i: v for i, v in enumerate(objects)}
    vt = [rom.u32(0x80283538 + i) for i in range(0, 84, 4)]
    for i, name in ((3, "name"), (4, "help"), (8, "available"), (11, "action")):
        vt[i] = labels[name]
    data.update({VT + 4 * i: v for i, v in enumerate(vt)})
    data[OBJ] = VT
    raw = encode_chinese("拉").ljust(8, b"\0") + encode_map_help("拉友军回一格") + b"\0"
    raw += bytes((-len(raw)) % 4)
    data.update({TEXT + i: int.from_bytes(raw[i : i + 4], "big") for i in range(0, len(raw), 4)})
    assert not extra.keys() & data.keys()
    extra.update(data)
    bounds = ((BASE, 0x817E2440), *STAGED_CAVES) if hawk_mastery else ((BASE, 0x817E2440),)
    assert all(any(start <= a < end for start, end in bounds) for a in extra)
    assert not b["code"].keys() & extra.keys()
    b["code"].update(extra)
    pre[CONTAINER] = b["dependencies"].pop(CONTAINER)
    hooks[CONTAINER] = list_address
    assert not b["behavior_hooks"].keys() & hooks.keys()
    b["behavior_hooks"].update(hooks)
    b["behavior_preimages"].update(pre)
    assert rom.u32(FLAG) == 0 and FLAG not in b["dependencies"]
    b["pull_labels"] = labels
    return b


def candidate():
    from charm_independent_loader import activation, ENTRY
    from charm_loader_bootstrap import build as bootstrap

    return bootstrap(
        localized=True,
        reservation_base=BASE,
        activation_entry=ENTRY,
        activation_factory=lambda: activation(
            shop=True,
            distribution=True,
            hunting=True,
            image_factory=build,
            reservation_base=BASE,
            table_base=0x817E1400,
        ),
    )


def emit():
    import hashlib, json
    from pathlib import Path
    from build_playtest_bundle import groups
    from laguz_arena_reservation_lab import candidate as reserve

    root = Path(__file__).resolve().parents[1]
    definitions, enabled = groups((root / "patches/experimental/tactical-pass/GFEJ01.ini").read_text())
    old = "$FE09 - Tactical Pass and Laguz loader candidate"
    assert old in definitions and old in enabled
    del definitions[old]
    enabled.remove(old)
    # Existing manual menu pointer must not overwrite the published extended list.
    for key, lines in definitions.items():
        definitions[key] = [
            line + ":0x80281CF8" if line == "0x80364E14:dword:0x8000451C" else line for line in lines
        ]
    b, img, low, hooks, digest = candidate()
    low = {**reserve(size=END - BASE), **low, **hooks}
    name = "$FE09 - Tactical Pull Pass and Laguz loader candidate"
    definitions[name] = [f"0x{a:08X}:dword:0x{v:08X}:0x{rom.u32(a):08X}" for a, v in sorted(low.items())]
    definitions[name] += [
        f"0x{a:08X}:dword:0x{v:08X}:0x{a ^ 0x4C475A31:08X}"
        for a, v in sorted(img.items())
        if v != (a ^ 0x4C475A31)
    ]
    enabled.append(name)
    for val, label in ((1, "ON"), (0, "OFF")):
        definitions[f"$FE09 - Pull {label}"] = [f"0x{FLAG:08X}:dword:0x{val:08X}"]
    enabled.append("$FE09 - Pull ON")
    writes = {}
    for name in enabled:
        for line in definitions[name]:
            a = int(line.split(":")[0], 16)
            assert a not in writes or writes[a] == line, hex(a)
            writes[a] = line
    text = "# Unreleased isolated candidate. Cold boot only; old16KB states are unsupported.\n[OnFrame]\n"
    text += "".join(name + "\n" + "\n".join(lines) + "\n" for name, lines in definitions.items())
    text += "[OnFrame_Enabled]\n" + "\n".join(enabled) + "\n"
    out = root / "patches/experimental/tactical-pull"
    out.mkdir(exist_ok=True)
    (out / "GFEJ01.ini").write_text(text)
    meta = {
        "version": "tactical-pull-candidate-3",
        "release": False,
        "base_version": (root / "VERSION").read_text().strip(),
        "sha256": hashlib.sha256(text.encode()).hexdigest(),
        "image_checksum": hex(digest),
        "reservation": [hex(BASE), hex(END)],
        "extra_reserved_bytes": 8192,
        "pull_flag": hex(FLAG),
        "item_count": 193,
        "enabled": enabled,
        "validation": "PPC menu routing, native Canto exclusion, target and coordinate protocols, native cold pool reservation and integrity gating tested; Candidate3 success path cold-tested;16-frame native interpolation traced. Later failure model rollback PPC-tested; final combined cold regression pending.",
        "limitations": [
            "Final combined candidate3 cold boot still pending",
            "16-frame animation cold-tested; later failure visual rollback only PPC-tested",
            "additional Shove/Smite and event-flow regressions pending",
            "not installed in user configuration",
        ],
        "rollback": "Cold boot prior candidate with ordinary save; do not load a24KB candidate savestate into old16KB loader. Items190-193 still require the193 item loader.",
    }
    (out / "manifest.json").write_text(json.dumps(meta, indent=2) + "\n")
    return meta
