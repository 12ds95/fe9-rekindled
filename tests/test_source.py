"""Run without a disc via python -B tests/test_source.py."""

import ast
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "rom"))
import widescreen


class SourceTests(unittest.TestCase):
    def test_reject_wrong_input(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "GFEJ01.gcz"
            path.write_bytes(b"GFEJ01")
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                widescreen.verify_source(path)
            self.assertEqual(path.read_bytes(), b"GFEJ01")

    def test_overlay_and_onframe_agree(self):
        table = widescreen.TABLE
        positions = {
            int(p["address"], 16): p["disc_offset"] - table["dol_offset"] for p in table["patches"]
        }
        self.assertEqual(len(positions), 87)
        original = bytearray(max(positions.values()) + 4)
        for addr, p in widescreen.words().items():
            off = positions[addr]
            original[off : off + 4] = p["old_word"].to_bytes(4, "big")
        before = bytes(original)
        expected = widescreen.overlay(original, table["dol_offset"], positions.__getitem__)
        self.assertEqual(before, original)
        for line in widescreen.onframe():
            addr, kind, value, guard = line.split(":")
            self.assertEqual(kind, "dword")
            off = positions[int(addr, 16)]
            self.assertEqual(int(guard, 16), int.from_bytes(original[off : off + 4], "big"))
            original[off : off + 4] = int(value, 16).to_bytes(4, "big")
        self.assertEqual(bytes(original), expected)
        with self.assertRaisesRegex(ValueError, "original word"):
            widescreen.overlay(expected, table["dol_offset"], positions.__getitem__)

    def test_full_onframe(self):
        source = "[OnFrame]\n$A\n0x80001000:byte:1\n$B\n0x80001000:byte:0\n[OnFrame_Enabled]\n$A\n"
        result = widescreen.compose(source)
        added = widescreen.GROUP + "\n"
        base = added + "\n".join(widescreen.onframe()) + "\n"
        expected = source.replace("$A", base + "$A", 1)
        section = "[OnFrame_Enabled]\n"
        expected = expected.replace(section, section + added)
        self.assertEqual(result, "[Video_Settings]\nSuggestedAspectRatio = 1\n" + expected)
        with self.assertRaises(ValueError):
            widescreen.compose(result)

    def test_dependencies(self):
        paths = [p for folder in ("tools", "rom", "patches", "tests") for p in (ROOT / folder).glob("*.py")]
        names = {p.stem for p in paths}
        self.assertEqual(len(paths), len(names))
        self.assertTrue({"build_tactical_bundle", "black_dragon_profile", "kurth_card_cv"} <= names)
        # Nested runtime packages are staged by verify.py. Their optional
        # source compilers are not imported during ordinary profile generation.
        for init in (ROOT / "tools").glob("*/__init__.py"):
            self.assertNotIn(init.parent.name, names)
            names.add(init.parent.name)
            paths.append(init)
        self.assertIn("trial_record", names)
        available = names | sys.stdlib_module_names | {"numpy", "PIL", "unicorn"}
        for path in paths:
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    imports = [i.name for i in node.names]
                elif isinstance(node, ast.ImportFrom):
                    imports = [node.module]
                else:
                    continue
                for name in imports:
                    self.assertIn(name.split(".")[0], available, str(path))

    def test_inputs(self):
        for path in (
            "patches/phase1-config.json",
            "patches/hunting-ring-config.json",
            "docs/laguz-class-map.json",
            "docs/laguz-menu-layout.json",
            "docs/phase1-person-baseline.json",
            "rom/clipping_patch.json",
        ):
            self.assertTrue(json.loads((ROOT / path).read_text(encoding="utf-8")))


if __name__ == "__main__":
    unittest.main(verbosity=2)
