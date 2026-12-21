"""Check dev180 output and run the PPC tests in verify.py's temporary directory."""

import hashlib
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / part) for part in ("tools", "patches", "rom", "tests")]

from build_playtest_bundle import groups
from widescreen import GROUP, compose, onframe

TACTICAL = "429564c45cad6ca4edb3a7b46206ec9fb0983b8b8fadfbad90ff454e7dbff159"
CARD = "88dc4083e853e1a5db51d886d5f2fd3aab583207704fa1b9232c65f76e1f88b4"
PROFILE = "593f65bce0e890f93787ff2654043e80e4ef2ce40d78a4a2052d056fd72dd885"
FULL = "95fd2ceb62c90fc11dced951fbf2ccaa843a573365ed53d9db4e1d2bec1a6f10"
WIDE = "b154165a26b424c00565f6b65152c817ad317eb7e7d90f083f2ee987f53064a3"


def check_digest(text, expected, stage):
    actual = hashlib.sha256(text.encode("utf-8")).hexdigest()
    if actual != expected:
        raise ValueError(f"{stage} SHA-256 changed: expected {expected}, got {actual}")
    print(stage, actual, flush=True)


def reference():
    import build_tactical_bundle

    build_tactical_bundle.build()
    source = ROOT / "patches/tactical/GFEJ01.ini"
    tactical = source.read_text(encoding="utf-8")
    check_digest(tactical, TACTICAL, "Tactical")
    from black_dragon_profile import generate

    text, manifest = generate(tactical, switch=True)
    assert manifest["rank_card"]["source"] == "fe09"
    assert manifest["rank_card"]["texture_sha256"] == CARD

    from rendering_profile import preserve_tactical_rendering
    from build_battle_redraw_cold import (
        SWITCH,
        AURA_SWITCH,
        FIMBULVETR_SWITCH,
        SOFT_SWITCH,
        WIND_SWITCH,
        RECRUIT_OFF,
        ENTRY,
    )
    from guest_battle_pipeline_marker import COLD_GROUP
    import guest_full_battle_30
    import guest_particle_fifo

    guest_particle_fifo.build()
    guest_full_battle_30.build(source)
    # In this build the redraw entry only exists in the recruitment OFF variant.
    enabled = [SWITCH, "$" + COLD_GROUP, "$" + guest_particle_fifo.GROUP]
    options = {
        name: []
        for name in [
            *enabled,
            AURA_SWITCH,
            FIMBULVETR_SWITCH,
            SOFT_SWITCH,
            WIND_SWITCH,
            "$" + guest_full_battle_30.GROUP,
        ]
    }
    options[RECRUIT_OFF] = [f"0x{ENTRY:08X}:"]
    text = preserve_tactical_rendering(text, options, enabled, "on")
    header = ["$FE09 - Finale illustration widescreen ON", "$FE09 - Fimbulvetr widescreen fog ON"]
    before, after = text.split("[OnFrame_Enabled]\n")
    for name in header:
        assert after.count(name + "\n") == 1
        after = after.replace(name + "\n", "")
    return before + "[OnFrame_Enabled]\n" + "\n".join(header) + "\n" + after


def validate(text):
    definitions, enabled = groups(text)
    assert len(definitions) == 150 and len(set(enabled)) == len(enabled) == 77
    assert all(definitions.values()) and "$FE09 - Black dragon recruitment ON" in enabled
    assert sum(len(definitions[name]) for name in enabled) == 291883
    from check_chinese_profile import check_full_profile
    check_full_profile(text)
    base = onframe()
    check_digest("\n".join(base) + "\n", WIDE, "Widescreen")
    reserved = {int(line.split(":")[0], 16) + i for line in base for i in range(4)}
    for name, rows in definitions.items():
        for line in rows:
            addr, kind, *_ = line.split(":")
            start = int(addr, 16)
            size = {"byte": 1, "word": 2, "dword": 4}[kind]
            if not reserved.isdisjoint(range(start, start + size)):
                raise ValueError(f"Widescreen overlap with {name}: {line}")
    check_digest(text, PROFILE, "Reference with FE09 card")


if __name__ == "__main__":
    text = reference()
    validate(text)
    profile = compose(text)
    from native_layout import check_text
    check_text(profile)
    definitions, enabled = groups(profile)
    old, active = groups(text)
    assert list(definitions) == [GROUP, *old] and enabled == [GROUP, *active]
    assert definitions.pop(GROUP) == onframe() and definitions == old
    assert sum(len(definitions[n]) for n in active) + len(onframe()) == 291970
    check_digest(profile, FULL, "Full OnFrame")
    suite = unittest.defaultTestLoader.discover(str(ROOT / "tests"))
    if not suite.countTestCases():
        raise SystemExit("No tests were collected")
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    if result.skipped or not result.wasSuccessful():
        raise SystemExit("Incomplete or failed test suite")
    (ROOT / "GFEJ01.ini").write_bytes(profile.encode("utf-8"))
