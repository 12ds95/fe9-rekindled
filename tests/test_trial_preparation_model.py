"""Synthetic inputs only. The trial preparation model never opens a save."""
from dataclasses import replace
from pathlib import Path
import sys
import unittest
import zlib

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import trial_preparation_model as model


class TrialPreparationModel(unittest.TestCase):
    def setUp(self):
        self.origin = model.Origin(5, 2, 7, 111, 222)
        # Same weapon ID, distinct forge references. One equipped accessory.
        carried = bytes.fromhex('0013148100131202') + bytes(8) + bytes.fromhex('00740180') + bytes(12)
        self.base = model.Team({'PID_A': carried + bytes.fromhex('00010000') + bytes(12),
                                'PID_B': bytes(48)}, bytes(800))
        after = carried[:19] + bytes(29)
        convoy = bytes(16) + bytes.fromhex('009d0100') + bytes(780)
        team = model.Team(dict(self.base.members, PID_A=after), convoy)
        self.saved = model.Record(1, team, {0x5B: {'PID_A': (2, 1)},
                                            0x5E: {'PID_B': (22, 9), 'PID_A': (23, 8)}})
        self.page = model.encode(self.origin, self.base, self.saved)

    def load(self, *pages):
        return model.recover(self.origin, self.base, pages)

    def test_repeat_read_after_refund_and_unequip(self):
        for _ in range(3):
            got = self.load(self.page, b'')
            self.assertEqual(got, self.saved)
            self.assertEqual(got.team.convoy.count(bytes.fromhex('009d0100')), 1)
            self.assertEqual(got.team.members['PID_A'][19], 0)
            self.assertNotIn(0x5C, got.formations)
        self.assertEqual(self.base.convoy, bytes(800))
        self.assertEqual(self.base.members['PID_A'][19], 128)

    def test_restore_original_changes_and_keep_other_maps(self):
        newer = replace(self.saved, sequence=2, team=self.base)
        second = model.encode(self.origin, self.base, newer)
        self.assertEqual(self.load(second, self.page), newer)
        self.assertEqual(self.load(self.page, second), newer)

    def test_torn_write_and_conflicting_pages(self):
        newer = replace(self.saved, sequence=2, team=self.base)
        page = model.encode(self.origin, self.base, newer)
        for end in (0, 64, 100, 4096, len(page)-1):
            self.assertEqual(self.load(self.page, page[:end]), self.saved)
        damaged = bytearray(page)
        damaged[120] ^= 1
        self.assertEqual(self.load(damaged, self.page), self.saved)
        with self.assertRaises(ValueError):
            self.load(b'', damaged)
        collision = replace(self.saved, team=self.base)
        with self.assertRaises(ValueError):
            self.load(model.encode(self.origin, self.base, collision), self.page)

    def test_incompatible_newest_never_resurrects_old_setup(self):
        for change in (dict(slot=4), dict(edition=1), dict(clear_generation=8),
                       dict(clear_crc=112), dict(rules_crc=223)):
            page = model.encode(replace(self.origin, **change), self.base,
                                replace(self.saved, sequence=2))
            with self.assertRaises(ValueError):
                self.load(self.page, page)
        for base in (replace(self.base, members={'PID_C': bytes(48), 'PID_A': bytes(48)}),
                     replace(self.base, convoy=bytes(799) + b'1')):
            with self.assertRaises(ValueError):
                model.recover(self.origin, base, (self.page, b''))

    def test_trial_specific_preferences(self):
        record = replace(self.saved, preferences={0: 1, 32: 0, 33: 1})
        self.assertEqual(self.load(model.encode(self.origin, self.base, record), b''), record)
        with self.assertRaises(ValueError):
            model.encode(self.origin, self.base, replace(record, preferences={34: 0}))

    def test_invalid_layout_and_index(self):
        for layout in ({0x1F: {'PID_A': (1, 1)}}, {0x5B: {'PID_X': (1, 1)}},
                       {0x5E: {'PID_A': (1, 1), 'PID_B': (1, 1)}}, {0x5B: {}}):
            with self.assertRaises(ValueError):
                model.encode(self.origin, self.base, replace(self.saved, formations=layout))
        page = bytearray(self.page)
        page[model.START + model.HEADER.size] = 255
        page[model.END:] = model.CHECK.pack(zlib.crc32(page[model.START:model.END]))
        with self.assertRaises(ValueError):
            self.load(page, b'')

    def test_maximum_layout(self):
        members = {f'PID_{i}': bytes(48) for i in range(64)}
        base = model.Team(members, bytes(800))
        team = model.Team({name: bytes([1])*48 for name in members}, bytes([2])*800)
        layouts = {m: {name: (i, m-0x5B) for i, name in enumerate(members)} for m in model.MAPS}
        record = model.Record(5, team, layouts, dict.fromkeys(range(96), 1))
        page = model.encode(self.origin, base, record)
        self.assertEqual(len(page), 8192)
        self.assertEqual(model.recover(self.origin, base, (page, b'')), record)


if __name__ == '__main__':
    unittest.main()
