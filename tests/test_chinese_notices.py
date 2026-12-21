"""Native item and gold formatter tests on the user's V1.2 executable view."""

import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))

import chinese_notices as c
import native_layout
from build_playtest_bundle import groups
from test_phase1 import machine, p, reg, rom, word


class Notices(unittest.TestCase):
    def test_adjacent_literals_and_guards(self):
        before = rom.D
        patched = bytearray(before)
        expected = bytearray(before)
        changes = c.words(rom)
        self.assertEqual({a for a, _, _ in changes}, set(native_layout.ALLOWED[c.NAME]))
        for a, old, new in changes:
            start = rom.fo(a)
            self.assertEqual(patched[start:start+4], old.to_bytes(4, 'big'))
            patched[start:start+4] = new.to_bytes(4, 'big')
        for a, (jp, zh) in c.TEXT.items():
            size = len(jp.encode('cp932')) + 1
            start = rom.fo(a)
            expected[start:start+size] = c.encode(zh).ljust(size, b'\0')
        self.assertEqual(patched, expected)
        with patch.object(rom, 'D', patched), self.assertRaises(ValueError):
            c.words(rom)

    def test_reject_format_loss_and_overflow(self):
        for bad in ('获得%s', '获得#P%03X%s' + '得'*10):
            with patch.dict(c.TEXT, {0x80266D82: (c.TEXT[0x80266D82][0], bad)}):
                with self.assertRaises(ValueError):
                    c.words(rom)

    def test_optional_profile(self):
        text = (ROOT / 'patches/tactical/GFEJ01.ini').read_text()
        defs, selected = groups(text)
        for on in (False, True):
            merged = c.attach(text, rom, on)
            actual, enabled = groups(merged)
            self.assertEqual(list(actual), [*defs, c.NAME])
            self.assertEqual(actual.pop(c.NAME), c.rows(rom))
            self.assertEqual(actual, defs)
            self.assertEqual(enabled, ([c.NAME] if on else []) + selected)
            self.assertEqual(c.attach(merged, rom, on), merged)

    def test_native_popup_formatters(self):
        for on in (False, True):
            u = machine()
            if on:
                for a, old, new in c.words(rom):
                    word(u, a, new)
            u.reg_write(reg(2), 0x8036E520)

            def run(a, b):
                u.emu_start(a, b, count=60000)
                self.assertEqual(u.reg_read(p.UC_PPC_REG_PC), b)

            # Supply only the database lookup result. Let the game read the
            # icon index, select its actual format and call native sprintf.
            u.reg_write(reg(3), 0x80500000)
            u.mem_write(0x80500015, b'\x0e')
            u.mem_write(0x80510000, b'\x95\x90\x8a\xed\0')
            run(0x8008FD48, 0x8008FD64)
            u.reg_write(reg(3), 0x80510000)
            run(0x8008FD68, 0x8008FDA0)
            item = b'#P06E\x95\x90\x8a\xed'
            result = (b'\x8a\x6c\x93\xbe' + item if on else item + 'を手に入れた'.encode('cp932'))
            self.assertEqual(u.mem_read(u.reg_read(reg(3)), len(result)+1), result+b'\0')
            u.reg_write(reg(1), 0x81700000)
            u.reg_write(reg(3), 10000)
            run(0x8008FB8C, 0x8008FBBC)
            gold = b'\x8a\x6c\x93\xbe10000G' if on else '10000Gを手に入れた'.encode('cp932')
            self.assertEqual(u.mem_read(u.reg_read(reg(1))+8, len(gold)+1), gold+b'\0')
