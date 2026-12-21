"""Reject unsafe sites independently of the generator and active menu selections."""
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))

import marcia_blink
import native_layout as layout
from build_playtest_bundle import groups


class NativeLayout(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = (ROOT / 'patches/tactical/GFEJ01.ini').read_text()
        cls.definitions, cls.enabled = groups(cls.text)
        cls.image = {int(row[:10], 16): int(row.split(':')[2], 16)
                     for row in cls.definitions[layout.COMMON]}

    def test_shake_references_without_a_deny_list(self):
        from test_phase1 import rom
        targets = set(range(0x80272E38, 0x80272E50, 4))
        self.assertEqual(layout.referenced_words(rom, targets),
                         {(0x8018AA3C, 0x80272E44), (0x8018AB38, 0x80272E38)})
        self.assertGreater(layout.check_zero_references(rom), 0)

    def test_current_and_all_legacy_destinations(self):
        self.assertGreater(layout.check_text(self.text)['Tactical'], 300)
        rejected = 0
        for start, values in marcia_blink.LEGACY.items():
            for i, old in enumerate(values):
                address = start + i*4
                new, expected = layout.RESTORE[address]
                self.assertEqual(old, expected)
                layout.native(layout.BLINK[0], address, new, old)
                with self.assertRaisesRegex(ValueError, hex(address)):
                    layout.native(layout.BLINK[0], address, old, new)
                rejected += 1
        self.assertEqual(rejected, 79)

    def test_zero_is_not_free_even_in_disabled_group(self):
        owner = layout.BLINK[1]
        self.assertNotIn(owner, self.enabled)
        for address in (0x80272E38, 0x80272E44, 0x800055E4, 0x80272E50, 0x800055E0):
            bad = f'0x{address:08X}:dword:0xF2C9B7C5:0x00000000'
            definitions = {**self.definitions, owner: self.definitions[owner] + [bad]}
            with self.assertRaisesRegex(ValueError, hex(address)):
                layout.check_layout(definitions, self.enabled)

    def test_recovery_cannot_clear_live_camera_or_change_owner(self):
        for a in (0x80272E38, 0x802C8420):
            for owner, guard in ((layout.BLINK[0], None), (layout.BLINK[1], 1),
                                 (layout.COMMON, 0xF2C9B7C5)):
                with self.assertRaisesRegex(ValueError, hex(a)):
                    layout.native(owner, a, 0, guard)

    def test_indirect_hook_writes(self):
        for pc in (0x817E3B54, 0x817E3B70):
            start, end = layout.table(self.image, pc)
            for row in (start, end-12):
                with self.assertRaisesRegex(ValueError, '0x80272e38'):
                    layout.activation({**self.image, row: 0x80272E38}, False)

    def test_not_only_selected_recruitment_image(self):
        common = self.definitions[layout.COMMON]
        target = layout.table(self.image, 0x817E3B70)[0]
        line, = [s for s in common if int(s[:10], 16) == target]
        off, on = layout.MODES
        definitions = {layout.COMMON: [s for s in common if s != line], on: [line],
                       off: [f'0x{target:08X}:dword:0x800055E4:0x{target ^ layout.TAG:08X}']}
        with self.assertRaisesRegex(ValueError, '0x800055e4'):
            layout.check_layout(definitions, [layout.COMMON, on])

    def test_writable_ranges_and_activation_bounds(self):
        for address in (layout.CACHE[0], 0x816BCE20, layout.CACHE[1]-4, layout.END-4):
            with self.assertRaisesRegex(ValueError, hex(address)):
                layout.activation({**self.image, address: 1}, False)
        with self.assertRaisesRegex(ValueError, 'overflow'):
            layout.activation({**self.image, 0x817E3B78: 0x38E07FFF}, False)

    def test_incomplete_or_ambiguous_rows(self):
        for bad in ('0x800055E3:word:0x0001', '0x800055E3:dword:0x00000001',
                    ' 0x80272E38:dword:0x00000001', '0X80272E38:dword:0x00000001'):
            with self.assertRaises(ValueError):
                layout.check_text('[OnFrame]\n' + layout.BLINK[0] + '\n' + bad)


if __name__ == '__main__':
    unittest.main()
