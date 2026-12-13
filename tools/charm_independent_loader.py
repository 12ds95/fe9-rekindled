"""Guarded two-stage OnFrame candidate. No inventory migration or save export.
Bootstrap authenticates the complete image before arming item initialization.
Native post-init callback publishes behavior only after successful registration.
"""

from charm_independent_image import build as image, RESULT, BASE, END
from laguz_status_labels_lab import Code
from laguz_arena_reservation_lab import ARENA_HI, POOL_HI

ENTRY, TABLE = 0x817E3B00, 0x817E3D00


def activation(
    shop=False,
    distribution=False,
    hunting=False,
    image_factory=None,
    reservation_base=BASE,
    table_base=TABLE,
):
    assert reservation_base <= BASE and reservation_base % 32 == 0
    factory = image if image_factory is None else image_factory
    b = factory(after_init=ENTRY, shop=shop, distribution=distribution, hunting=hunting)
    checks = {**b["dependencies"], ARENA_HI: reservation_base, POOL_HI: reservation_base}
    deps = sorted(checks.items())
    data = {}
    for i, (a, v) in enumerate(deps):
        data[table_base + i * 8] = a
        data[table_base + i * 8 + 4] = v
    item_table = table_base + len(deps) * 8
    behavior_table = item_table + len(b["item_hooks"]) * 12
    for base, key in ((item_table, "item"), (behavior_table, "behavior")):
        for i, (a, v) in enumerate(sorted(b[key + "_hooks"].items())):
            for j, x in enumerate((a, b[key + "_preimages"][a], v)):
                data[base + i * 12 + j * 4] = x
    c = Code(ENTRY, TABLE)
    e = c.e

    def const(r, v):
        e(0x3C000000 | r << 21 | v >> 16)
        e(0x60000000 | r << 21 | r << 16 | (v & 65535))

    const(4, table_base)
    e(0x38A00000 | len(deps))
    c.label("deps")
    e(0x81240000)
    e(0x81440004)
    e(0x81690000)
    e(0x7C0B5000)
    c.j(0x40820000, "fail")
    e(0x38840008)
    e(0x34A5FFFF)
    c.j(0x40820000, "deps")
    const(4, RESULT)
    e(0x80040000)
    e(0x2C000001)
    c.j(0x41820000, "behavior")
    e(0x2C000000)
    c.j(0x40820000, "fail")
    # Never arm allocation after the native item table was already initialized.
    e(0x800D8440)
    e(0x2C000000)
    c.j(0x40820000, "fail")
    const(6, item_table)
    e(0x38E00000 | len(b["item_hooks"]))
    c.j(0x48000000, "verify_start")
    c.label("behavior")
    e(0x800D8440)
    e(0x2C000000 | b["item_count"])
    c.j(0x40820000, "fail")
    const(6, behavior_table)
    e(0x38E00000 | len(b["behavior_hooks"]))
    c.label("verify_start")
    e(0x7CC43378)
    e(0x7CE53B78)
    c.label("verify")
    e(0x81240000)
    e(0x81440004)
    e(0x81690000)
    e(0x7C0B5000)
    c.j(0x41820000, "next")
    e(0x81440008)
    e(0x7C0B5000)
    c.j(0x40820000, "fail")
    c.label("next")
    e(0x3884000C)
    e(0x34A5FFFF)
    c.j(0x40820000, "verify")
    e(0x7CC43378)
    e(0x7CE53B78)
    c.label("install")
    e(0x81240000)
    e(0x81440008)
    e(0x91490000)
    e(0x7C00486C)
    e(0x7C0004AC)
    e(0x7C004FAC)
    e(0x3884000C)
    e(0x34A5FFFF)
    c.j(0x40820000, "install")
    e(0x7C0004AC)
    e(0x4C00012C)
    const(4, END - 4)
    e(0x38600001)
    e(0x90640000)
    e(0x4E800020)
    c.label("fail")
    e(0x38600000)
    e(0x4E800020)
    stage = c.finish()
    payload = {**b["code"], RESULT: 0}
    assert not set(stage) & set(data) and not (set(stage) | set(data)) & set(payload)
    assert max(data) < END - 4
    return {"stage": stage, "tables": data, "payload": payload, "independent": b}


def build(shop=False, distribution=False, hunting=False):
    from charm_loader_bootstrap import build as bootstrap

    return bootstrap(
        localized=True,
        activation_factory=lambda: activation(shop=shop, distribution=distribution, hunting=hunting),
        activation_entry=ENTRY,
    )


def emit(shop=False, distribution=False, hunting=False):
    import json, hashlib
    from pathlib import Path
    from charm_loader_seed import tag
    from laguz_arena_reservation_lab import candidate, rom

    b, contents, low, hooks, digest = build(shop=shop, distribution=distribution, hunting=hunting)
    low = {**candidate(), **low, **hooks}
    stem = "independent-charm-shop-loader-lab0" if shop else "independent-charm-loader-lab0"
    name = (
        "FE9 Lab independent charm190 shop loader v0"
        if shop
        else "FE9 Lab independent charm190 automatic loader v0"
    )
    if distribution:
        stem = "independent-charm-distribution" + ("-shop" if shop else "") + "-loader-lab0"
        name = "FE9 Lab independent charm190 distribution" + (" shop" if shop else "") + " loader v0"
    if hunting:
        assert shop and distribution, "Hunting profile includes its complete supply path"
        stem = "hunting-ring-loader-lab0"
        name = "FE9 Lab Hunting Ring and charm192 loader v0"
    text = "# Experimental cold boot only; replaces ALL earlier charm/arena loaders.\n"
    text += (
        "# Requires Chinese half Lv10. Saves containing190 require this extension; no vanilla export yet.\n"
    )
    text += "[OnFrame]\n$" + name + "\n"
    text += "".join(f"0x{a:08X}:dword:0x{v:08X}:0x{rom.u32(a):08X}\n" for a, v in sorted(low.items()))
    staged = {a: v for a, v in contents.items() if v != tag(a)}
    text += "".join(f"0x{a:08X}:dword:0x{v:08X}:0x{tag(a):08X}\n" for a, v in sorted(staged.items()))
    if hunting:
        from hunting_ring_switch import groups, FLAG

        assert FLAG not in low and FLAG not in contents and FLAG not in b["independent"]["dependencies"]
        definitions, enabled = groups()
        text += "".join(n + "\n" + "\n".join(lines) + "\n" for n, lines in definitions.items())
        text += "[OnFrame_Enabled]\n$" + name + "\n" + "\n".join(enabled) + "\n"
    out = Path(__file__).resolve().parents[1] / "patches/experimental"
    ini = out / (stem + ".ini")
    ini.write_text(text)
    n = b["independent"]
    meta = {
        "version": stem,
        "name": name,
        "enabled_by_default": False,
        "scope": "Guarded automatic cold-boot candidate; initialization/hooks verified in isolated Dolphin, gameplay/save regression pending",
        "item_id": 190,
        "bootstrap": {hex(a): hex(v) for a, v in low.items()},
        "checksum": hex(digest),
        "checksum_note": "Integrity check, not a security boundary",
        "conditional_staged_words": len(staged),
        "item_hooks": {hex(a): hex(v) for a, v in n["item_hooks"].items()},
        "behavior_hooks": {hex(a): hex(v) for a, v in n["behavior_hooks"].items()},
        "initialization_result": hex(RESULT),
        "armed_latch": hex(END - 4),
        "reservation": [hex(BASE), hex(END)],
        "dependencies": ["Chinese half Lv10 candidate", "existing global gauge/HUD patches"],
        "incompatible": [
            "all previous charm loaders",
            "native ID120 initializer",
            "standalone arena reservation",
        ],
        "rollback": "Do not disable and load a save containing190 in vanilla. Use pre-extension backup until export is implemented.",
        "ini_sha256": hashlib.sha256(text.encode()).hexdigest(),
    }
    if shop:
        meta.update(
            shop_first_chapter=12,
            shop_first_internal_index=13,
            shop_scope="Append to nonempty native item shops C13..C31; ChapterData mapping verified; basic purchase evidence in docs/laguz-charm-shop-evidence.json",
            scope="Isolated shop workflow verified with C12 selector before boundary correction; C13 boundary instruction-tested, natural chapter progression pending",
        )
    if distribution:
        meta.update(
            distribution_candidate="charm-distribution-lab0.json",
            scope="Cold-boot loader and controlled native grant/defeat/drop verified; natural chapter15/28 encounter pending",
        )
    if hunting:
        meta.update(
            item_count=192,
            hunting_item_ids=[191, 192],
            friendly_initial_charms=["chapter9 Lethe", "chapter9 Mordecai"],
            hunting_icon={"source": "IID_KNIGHTRING", "index": 70, "appearance_only": True},
            scope="Unreleased Hunting Ring candidate; live workflow verification pending",
            rollback="Do not disable and load saves containing items190–192 in vanilla. Use a pre-extension backup until export is implemented.",
        )
    (out / (stem + ".json")).write_text(json.dumps(meta, indent=2) + "\n")
    return meta
