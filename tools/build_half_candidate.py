"""Emit the isolated combined half/Stone OnFrame candidate, never install it."""

import json, hashlib
from half_shift_menu import candidate
from laguz_half_lab import ROOT, rom

NAME = "FE9 Lab manual half and Stone Lv10 v2"
MUTABLE = {0x80005060}  # pending native action: MUST NOT be cleared each frame


def onframe_words(localized=False):
    words = candidate(stone=True, localized=localized)
    for a in MUTABLE:
        assert words.pop(a) == 0 and rom.u32(a) == 0
    return words


def emit(localized=False):
    words = onframe_words(localized=localized)
    name = "FE9 Lab manual half Chinese v3" if localized else NAME
    stem = "laguz-half-combined-lab2" if localized else "laguz-half-combined-lab1"
    out = ROOT / "patches/experimental"
    out.mkdir(exist_ok=True)
    from laguz_action_continuation import build as continuation

    _, handoff, _ = continuation(words)
    ini = (
        "\n".join(
            [
                "# ISOLATED TEST ONLY; requires dev7 global gauge base.",
                "# No runtime OFF restoration. No ordinary-save compatibility claim yet.",
                "[OnFrame]",
                "$" + name,
            ]
            + [
                f"0x{a:08X}:dword:0x{v:08X}" + (":0x00000000" if a in handoff else "")
                for a, v in sorted(words.items())
            ]
        )
        + "\n"
    )
    (out / (stem + ".ini")).write_text(ini)
    manifest = {
        "candidate": name,
        "localized": localized,
        "enabled_by_default": False,
        "requires": "1.4.0-dev7 global gauge",
        "pairing": (
            "Use with charm-loader-lab2; replace half-combined-lab1 and cold boot"
            if localized
            else "Original English laboratory menu"
        ),
        "half_min_level": __import__("laguz_transform_lab").HALF_MIN_LEVEL,
        "mutable_excluded": [f"0x{x:08X}" for x in sorted(MUTABLE)],
        "ini_sha256": hashlib.sha256(ini.encode()).hexdigest(),
        "preimages": {
            f"0x{a:08X}": f"0x{(0x80281CF8 if a == 0x80364E14 else rom.u32(a)):08X}" for a in sorted(words)
        },
        "patch": {f"0x{a:08X}": f"0x{v:08X}" for a, v in sorted(words.items())},
    }
    (out / (stem + ".json")).write_text(json.dumps(manifest, indent=2) + "\n")
    return ini
