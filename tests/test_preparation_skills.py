"""Run Sally's new table setup, callbacks and both blocking-child paths on PPC."""
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tools'), str(ROOT / 'tests')]
from test_phase1 import Uc, UC_ARCH_PPC, UC_MODE_32, UC_MODE_BIG_ENDIAN, p, reg, rom, word
from build_playtest_bundle import groups
import preparation_skills as s


class PreparationSkills(unittest.TestCase):
    def setUp(self):
        u = self.u = Uc(UC_ARCH_PPC, UC_MODE_32 | UC_MODE_BIG_ENDIAN)
        u.mem_map(0x80000000, 0x01800000)
        self.sda = 0x8036C7A0
        u.reg_write(reg(13), self.sda)
        self.words, hooks, pre = s.build()
        for site, op in pre.items():
            self.assertEqual(rom.u32(site), op)
        for a, op in {**self.words, **hooks}.items():
            word(u, a, op)
        for a in range(0x801196E4, 0x80119710, 4):
            word(u, a, rom.u32(a))

    def execute(self, start, end):
        self.u.emu_start(start, end, count=48)
        self.assertEqual(self.u.reg_read(p.UC_PPC_REG_PC), end)

    def test_table_and_cursor(self):
        u = self.u
        for enabled, table in ((1, s.TABLE), (0, s.NATIVE_TABLE)):
            word(u, s.FLAG, enabled)
            u.reg_write(reg(5), 0x80290000)
            u.reg_write(reg(3), 0x802A5000)
            self.execute(s.SET_TABLE, s.SET_TABLE + 4)
            self.assertEqual(u.reg_read(reg(5)), table)
            self.assertEqual(u.reg_read(reg(3)), 0x802A5000)
            word(u, self.sda + s.ROWS, table)
            old = [rom.u32(s.NATIVE_TABLE + 4*i) for i in range(10)]
            if enabled:
                new = [self.words[s.TABLE + 4*i] for i in range(11)]
                self.assertEqual(new, old[:4] + [s.OBJECT] + old[4:])
                self.assertEqual(self.words[s.OBJECT], s.VTABLE)
            ids = list(range(0x80, 0x89))
            if enabled:
                ids.insert(4, 0x89)
            for index, remembered in enumerate(ids):
                u.reg_write(reg(3), index)
                self.execute(s.REMEMBER, s.REMEMBER + 4)
                self.assertEqual(u.reg_read(reg(0)), remembered)
                u.mem_write(self.sda + s.SELECTED, bytes([remembered]))
                for callback, target in [(self.words[s.VTABLE + 32], 0x89), (0x801196E4, 0x83)]:
                    u.reg_write(p.UC_PPC_REG_LR, s.END)
                    self.execute(callback, s.END)
                    self.assertEqual(u.reg_read(reg(3)), int(remembered == target))

    def test_skill_only_and_normal_items(self):
        u = self.u
        for offset in range(0, 0x54, 4):
            if offset not in (12, 16, 32, 44):
                self.assertEqual(self.words[s.VTABLE + offset], rom.u32(s.ITEM_VTABLE + offset))
        self.assertEqual(self.words[s.VTABLE + 12], 0x80167CE4)
        self.assertEqual(self.words[s.VTABLE + 16], 0x80167D10)
        for selected, target, action in [(0x89, 0x801BC054, 0x81), (0x83, 0x8016C058, 0x83)]:
            u.mem_write(self.sda + s.SELECTED, bytes([selected]))
            u.reg_write(p.UC_PPC_REG_LR, s.END)
            self.execute(self.words[s.VTABLE + 44] if selected == 0x89 else 0x801196F8, s.END)
            self.assertEqual(u.reg_read(reg(3)), 5)
            self.assertEqual(u.mem_read(s.ACTION, 1), b'\x83')
            u.reg_write(reg(3), 0x802A5220)
            self.execute(s.OPEN, target)
            self.assertEqual(u.reg_read(reg(3)), 0x802A5220)
            self.assertEqual(u.reg_read(p.UC_PPC_REG_LR), s.OPEN + 4)
            self.assertEqual(u.mem_read(s.ACTION, 1), bytes([action]))

    def test_tactical_payload_and_switch(self):
        defs, active = groups((ROOT/'patches/tactical/GFEJ01.ini').read_text())
        name = '$FE09 - Preparation skills '
        self.assertIn(name+'ON', active)
        self.assertNotIn(name+'OFF', active)
        for state, n in [('ON', 1), ('OFF', 0)]:
            self.assertEqual(defs[name+state], [f'0x8000569C:dword:0x{n:08X}:0x{1-n:08X}'])
        image = {int(row[:10], 16): int(row.split(':')[2], 16)
                 for row in defs['$FE09 - Tactical and Laguz infrastructure']}
        self.assertEqual({a: image[a] for a in self.words}, self.words)
        self.assertTrue(all(s.START <= a < s.END for a in self.words))
        self.assertEqual(rom.u32(s.FLAG), 0)
        stone = defs["$FE09 - Laguz manual transformation"]
        self.assertIn("0x80005698:dword:0x48035AA8", stone)
        self.assertFalse(any(row.startswith("0x8000569C:") for row in stone))
