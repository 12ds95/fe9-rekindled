"""Exercise GFEJ01's native argument reader and every chapter preview row."""
from pathlib import Path
import struct
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from test_phase1 import machine, p, reg, word
import chapter_bexp_preview as preview
import native_layout


class BootInfo(unittest.TestCase):
    def test_previous_table_reproduces_reported_read_address(self):
        # Stop before the bad load. This establishes the address calculation,
        # independently of how the guest reached startup during a battle.
        u = machine()
        word(u, 0x800000F4, 0x817E4440)
        word(u, 0x817E4448, 0x817E442B)
        u.emu_start(0x800031F8, 0x8000321C, count=32)
        self.assertEqual(u.reg_read(p.UC_PPC_REG_PC), 0x8000321C)
        self.assertEqual(u.reg_read(reg(6)), 0x02FC886B)
        self.assertEqual(u.mem_read(0x8000321C, 4), bytes.fromhex('81c60000'))

    def test_native_argument_reader_and_table(self):
        u = machine()
        payload, _, _ = preview.build()
        base = 0x817E4440
        word(u, 0x800000F4, base)
        for a in range(base, base + 64, 4):
            word(u, a, a ^ native_layout.TAG)
        for a, value in payload.items():
            word(u, a, value)
        self.assertEqual(u.mem_read(base, 64), bytes(64))
        u.emu_start(0x800031F8, 0x80003258, count=32)
        self.assertEqual(u.reg_read(p.UC_PPC_REG_PC), 0x80003258)
        self.assertEqual(u.reg_read(reg(5)), base)
        self.assertEqual(u.reg_read(reg(6)), 0)

        def string(addr):
            if not addr:
                return ''
            return bytes(u.mem_read(addr, 48)).split(b'\0', 1)[0].decode('ascii')

        for chapter in range(1, 32):
            for normal in (False, True):
                with self.subTest(chapter=chapter, normal=normal):
                    expected = preview.conditions(chapter, normal)
                    addr = payload[preview.DATA + chapter * 8 + int(normal) * 4]
                    self.assertEqual(bool(addr), bool(expected))
                    if not expected:
                        continue
                    for key, suffix in expected:
                        a, b = struct.unpack('>II', u.mem_read(addr, 8))
                        self.assertEqual((string(a), string(b)), ('Ms_ach_' + key, suffix))
                        addr += 8
                    self.assertEqual(u.mem_read(addr, 4), bytes(4))

    def test_reject_retained_loader_tag_and_old_pointer(self):
        for plus in (False, True):
            for addr in range(0x817E4440, 0x817E4480, 4):
                for replacement in (None, 0x817E442B):
                    image = dict.fromkeys(range(0x817E4440, 0x817E4480, 4), 0)
                    if replacement is None:
                        del image[addr]
                    else:
                        image[addr] = replacement
                    with self.assertRaisesRegex(ValueError, 'BI2'):
                        native_layout.activation(image, plus)
