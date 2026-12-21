"""Audit the unrelocated TPL edits without launching Dolphin."""

import hashlib
import json
from pathlib import Path
import struct
import sys
import unittest

TOOLS = Path(__file__).resolve().parents[1] / "tools"
sys.path.insert(0, str(TOOLS))
import native_ui as ui
import native_layout as layout
from fe09_settings import Profile, HD_KEYS


class NativeUI(unittest.TestCase):
    def test_packed_edits(self):
        spec = json.loads((TOOLS / "native_ui.json").read_text(encoding="utf8"))
        code = bytes.fromhex(spec["code"])
        data = bytes.fromhex("".join(spec["program"]))
        self.assertEqual(hashlib.sha256(code + data).hexdigest(), ui.PROGRAM_SHA256)
        self.assertLessEqual(96 + len(data) + len(code), layout.UI_SIZE)
        self.assertEqual(len(spec["labels"]), 132)
        self.assertTrue(all(item["labels"] for item in spec["labels"].values()))
        self.assertEqual(
            spec["labels"]["window/chapter2/chap2.cms#0"]["labels"], ["第1章", "初战"]
        )
        self.assertIn("步骤", spec["labels"]["s/rtz#0"]["labels"])
        self.assertFalse(any(k.startswith("window/logo") for k in spec["labels"]))
        records = list(struct.iter_unpack(">4I", data[: 132 * 16]))
        self.assertEqual(records, sorted(records))
        self.assertEqual(len({r[:2] for r in records}), len(records))
        self.assertEqual(data[132 * 16 : 133 * 16], bytes(16))
        start = 133 * 16
        for shape, fingerprint, size, off in sorted(records, key=lambda r: r[3]):
            self.assertEqual(start, off)
            fmt, h, w = shape >> 24, shape >> 12 & 4095, shape & 4095
            self.assertEqual(size, w * h * {2: 2, 5: 4, 6: 8, 14: 1}[fmt] // 2)
            stride = {2: 32, 5: 32, 6: 64, 14: 8}[fmt]
            cursor = 0
            if fmt in (5, 6):
                off += 64
            while True:
                tile, op = struct.unpack_from(">HH", data, off)
                off += 4
                if not (tile or op):
                    break
                count = op & 32767
                self.assertGreater(count, 0)
                self.assertGreaterEqual(tile, cursor)
                cursor = tile + count
                self.assertLessEqual(cursor * stride, size)
                off += (1 if op & 32768 else count) * (32 if fmt == 2 else 8)
            self.assertGreater(cursor, 0)
            start = off
        self.assertEqual(start, len(data))

    def test_ui_loader_guards(self):
        self.assertEqual(set(ui.SITES), layout.UI_SITES)
        for plus, first in [(True, 0x495E5F5D), (False, 0x495B6F5D)]:
            for addr in ui.SITES:
                hook = first - (addr - ui.SITES[0])
                layout.ui_write(addr, hook, ui.ORIGINAL, plus)
                layout.ui_write(addr, ui.ORIGINAL, hook, plus, restore=True)
                for bad in (None, 0, hook + 4, ui.ORIGINAL):
                    with self.assertRaises(ValueError):
                        layout.ui_write(addr, ui.ORIGINAL, bad, plus, restore=True)
                with self.assertRaises(ValueError):
                    layout.ui_write(addr, hook, 0, plus)
                with self.assertRaises(ValueError):
                    layout.ui_write(addr, hook, ui.ORIGINAL, not plus)

    def test_menu_synchronizes_keys(self):
        self.assertEqual(layout.HD, HD_KEYS)
        data = (
            "[Core]\n[Video_Settings]\nHiresTextures = False\n"
            "[OnFrame]\n$other\n" + HD_KEYS + "\n[OnFrame_Enabled]\n$other\n"
        ).encode()
        hd = Profile(Profile(data).preset("5"))
        self.assertEqual(hd.names("OnFrame_Enabled"), ["$other", HD_KEYS])
        self.assertEqual(hd.preset("6"), data)
        disabled = Profile(Profile(data).disable())
        updated = Profile(disabled.preset("5"))
        self.assertFalse(updated.names("OnFrame_Enabled"))
        self.assertEqual(
            Profile(updated.restore(Profile(data))).names("OnFrame_Enabled"),
            ["$other", HD_KEYS],
        )
