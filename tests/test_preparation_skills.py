"""Run Sally's new table setup, callbacks and both blocking-child paths on PPC."""
from pathlib import Path
import struct
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tools'), str(ROOT / 'tests')]
from test_phase1 import Uc, UC_ARCH_PPC, UC_MODE_32, UC_MODE_BIG_ENDIAN, p, reg, rom, word
from build_playtest_bundle import groups
import preparation_skills as s
import preparation_skills_acceptance as acceptance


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
            word(u, 0x802A5224, s.SALLY_RESTORE)
            self.execute(s.OPEN, target)
            self.assertEqual(u.mem_read(0x802A5224, 4), struct.pack(
                '>I', s.RETURN_SCRIPT if selected == s.SKILL_ID else s.SALLY_RESTORE))
            self.assertEqual(u.reg_read(reg(3)), 0x802A5220)
            self.assertEqual(u.reg_read(p.UC_PPC_REG_LR), s.OPEN + 4)
            self.assertEqual(u.mem_read(s.ACTION, 1), bytes([action]))

    def test_native_exit_fades_are_paired_with_the_actual_parent(self):
        # Follow the exit scripts, including the jump to the editor end label.
        # The last transition of Items restores its snapshot. The editor
        # hands a black screen to its caller instead.
        def script(start, stop):
            return [rom.u32(a) for a in range(start, stop, 4)]

        self.assertEqual(script(0x8028F5F8, 0x8028F610),
                         [0x72103, 200, 0x1023, 0x100A, 0x341001, 0])
        self.assertEqual(script(0x80292948, 0x80292960),
                         [0x32102, 200, 0x1104, 0x200F, 0x801B6E0C, 0x1F100C])
        self.assertEqual(script(0x8029298C, 0x80292994), [0x1F1001, 0])
        restore = script(s.SALLY_RESTORE, s.SALLY_RESTORE + 12)
        fade_in = script(s.SALLY_FADE, s.SALLY_FADE + 8)
        self.assertEqual(fade_in, [0x22103, 200])
        parent = 0x802A5220
        for selected, child, expected in [(0x83, s.OUTFIT, restore),
                                          (s.SKILL_ID, s.EDUCATE, fade_in + restore)]:
            with self.subTest(selected=selected):
                word(self.u, parent + 4, s.SALLY_RESTORE)
                self.u.mem_write(self.sda + s.SELECTED, bytes([selected]))
                self.u.reg_write(reg(3), parent)
                self.execute(s.OPEN, child)
                resume = int.from_bytes(self.u.mem_read(parent + 4, 4), 'big')
                actual = [self.words[a] if a in self.words else rom.u32(a)
                          for a in range(resume, resume + len(expected)*4, 4)]
                self.assertEqual(actual, expected)

    def test_return_fades_in_before_sally_restore(self):
        u, parent = self.u, 0x802A5220
        for start, end in [(0x80013DAC, 0x80013DF8), (0x8000AF84, 0x8000AFA4),
                           (0x8000B3E8, 0x8000B444), (0x8028A384, 0x8028A3E8)]:
            for address in range(start, end, 4):
                word(u, address, rom.u32(address))
        word(u, parent, 0x8028A384)
        word(u, parent + 4, s.RETURN_SCRIPT)
        u.reg_write(reg(1), 0x80300000)
        u.reg_write(reg(3), parent)
        u.reg_write(p.UC_PPC_REG_LR, s.END)
        # Run the original script handlers up to the engine fade call, then
        # check the map restoration callback and GOTO in the original script.
        self.execute(0x80013DAC, 0x80088774)
        self.assertEqual((u.reg_read(reg(3)), u.reg_read(reg(4))), (2, 200))
        self.execute(0x80013DD4, s.END)
        u.reg_write(reg(3), parent)
        self.execute(0x8000AF84, s.END)
        self.assertEqual(u.mem_read(parent + 16, 4), struct.pack('>I', 0x80115CE0))
        u.reg_write(reg(3), parent)
        u.emu_start(0x8000B3E8, s.END, count=400)
        self.assertEqual(u.reg_read(p.UC_PPC_REG_PC), s.END)
        self.assertEqual(u.mem_read(parent + 4, 4), struct.pack('>I', 0x8028A3E4))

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


class PreparationRedraw(unittest.TestCase):
    CLEAR = '02000002000c000c3f8000000000000000000000'
    BLACK = '03000006000c000c000000003f800000000000ff'

    def trace(self, trial=False):
        hits, samples = [], []
        rows = [0x803653F0 + 8*i for i in range(9)]
        if trial:
            rows.remove(0x80365410)
        rows.insert(4, s.OBJECT)
        for i, obj in enumerate(rows + rows[:1]):
            for pc in (acceptance.DRAW, acceptance.MEASURED):
                hits.append([pc, 0, i, 144, 72])
                font = (struct.pack('>16xf', 36.).hex() if pc == acceptance.DRAW
                        else '93c18b5a919589b500')
                samples.append([dict(data=font), dict(data=f'00000014{obj:08x}'),
                                dict(data=self.CLEAR)])
        return dict(ok=True, hits=hits, memory_samples=samples)

    def test_draws_behind_black_fade_are_not_a_pass(self):
        raw = self.trace()
        self.assertEqual(len(acceptance.validate(raw, 10)), 10)
        self.assertEqual(len(acceptance.validate(self.trace(trial=True), 9)), 9)
        for fade in (self.BLACK, self.CLEAR[:-2] + 'ff', self.CLEAR.replace('000c', '0001', 1), ''):
            raw['memory_samples'][13][2]['data'] = fade
            with self.assertRaises(ValueError):
                acceptance.validate(raw, 10)

    def test_require_complete_draws_and_text(self):
        for count in (0, 13, 20):
            raw = self.trace()
            with self.assertRaises(ValueError):
                acceptance.validate(dict(ok=True, hits=raw['hits'][:count],
                                         memory_samples=raw['memory_samples'][:count]), 10)
        for i in (9, 11):
            raw = self.trace()
            raw['memory_samples'][i][0]['data'] = '00'
            with self.assertRaises(ValueError):
                acceptance.validate(raw, 10)

    def test_reject_wrong_order_label_or_failed_rpc(self):
        raw = self.trace()
        raw['ok'] = False
        with self.assertRaises(ValueError):
            acceptance.validate(raw, 10)
        raw = self.trace()
        raw['memory_samples'][9][0]['data'] = '95a8956990ae979d00'  # Items
        with self.assertRaises(ValueError):
            acceptance.validate(raw, 10)
        raw = self.trace()
        samples = raw['memory_samples']
        samples[2:6] = samples[4:6] + samples[2:4]
        with self.assertRaises(ValueError):
            acceptance.validate(raw, 10)
