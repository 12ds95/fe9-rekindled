"""Execute the hit resolver and shared Strike / native weapon-use path on PPC."""
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/'tools'), str(ROOT/'tests')]
from test_phase1 import UC_HOOK_CODE, machine, p, reg, word
from build_playtest_bundle import groups
from fe9_text import encode_map_help
import laguz_strike as strike
import mastery_balance as m
import tactical_help as help_text


class AstraDurability(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        text = (ROOT/'patches/tactical/GFEJ01.ini').read_text()
        rows = groups(text)[0]['$FE09 - Tactical and Laguz infrastructure']
        data = {int(s[:10], 16): int(s.split(':')[2], 16) for s in rows}
        count = 0x817E3B78
        table = (data[count-8] & 65535) << 16 | (data[count-4] & 65535)
        cls.hooks = {data[a]: data[a+8] for a in range(table, table+12*(data[count] & 65535), 12)}
        cls.payload = {a: v for a, v in data.items() if a >= 0x81000000}

    def setUp(self):
        u = self.u = machine()
        for address, value in self.payload.items():
            word(u, address, value)
        for site in (m.COMBO_HIT_SITE, strike.ATTEMPT_SITE):
            word(u, site, self.hooks[site])
        word(u, m.FLAG, 1)
        self.rolls = []
        self.hit = True
        self.proc = True
        self.skill = m.ASTRA
        self.unit = strike.BATTLE
        # Stub only external queries. Run native durability decrement and break.
        callbacks = {
            m.SKILL: lambda: int(u.reg_read(reg(4)) == self.skill),
            m.SKL: lambda: 29,
            m.ROLL_ACCURACY: lambda: self.roll('accuracy', self.hit),
            m.radiant.RAND_CHANCE: lambda: self.roll(u.reg_read(reg(3)), self.proc),
            0x8001C310: lambda: 0x80505000,
        }
        def stub(cpu, pc, size, _):
            cpu.reg_write(reg(3), callbacks[pc]())
            cpu.reg_write(p.UC_PPC_REG_PC, cpu.reg_read(p.UC_PPC_REG_LR))
        for pc in callbacks:
            u.hook_add(UC_HOOK_CODE, stub, begin=pc, end=pc)

    def roll(self, kind, result):
        self.rolls.append(kind)
        return int(result)

    def start(self, uses):
        self.rolls.clear()
        u = self.u
        u.mem_write(m.BATTLE_SCRIPT, bytes(0x61))
        u.mem_write(self.unit + 0x2C7, bytes([0, uses]))
        u.mem_write(self.unit + 0x2A2, b'\x00\x58')
        u.mem_write(self.unit + 0x2A8, b'\x00\x15')
        for r, v in ((22, m.BATTLE_SCRIPT), (26, 1), (27, 0), (28, 1), (29, strike.BATTLE)):
            u.reg_write(reg(r), v)

    def swing(self, index):
        u = self.u
        slot = index + 3  # Astra can start on an odd global slot.
        u.mem_write(m.BATTLE_SCRIPT + 0x60, bytes([slot]))
        u.reg_write(reg(21), index)
        u.reg_write(reg(3), self.unit)
        u.reg_write(p.UC_PPC_REG_LR, m.STRIKE_RETURN)
        u.emu_start(0x801A67B8, m.STRIKE_RETURN, count=300)
        self.assertEqual(u.reg_read(p.UC_PPC_REG_PC), m.STRIKE_RETURN)
        result = u.reg_read(reg(3))
        u.mem_write(self.unit+0x295, bytes([result]))
        u.reg_write(reg(3), self.unit)
        site = strike.ATTEMPT_SITE
        u.emu_start(site, site+4, count=150)
        self.assertEqual(u.reg_read(p.UC_PPC_REG_PC), site+4)
        return (result, int.from_bytes(u.mem_read(m.BATTLE_SCRIPT + 0x20 + slot*2, 2), 'big'),
                *u.mem_read(self.unit + 0x2C7, 2))

    def test_each_hit_and_break_on_both_sides(self):
        for side in (0, 1):
            self.unit = strike.BATTLE + side * strike.BATTLE_UNIT_SIZE
            for uses, remaining in [(2, [1, 1, 0]), (3, [2, 2, 1, 1, 0]), (8, [7, 7, 6, 6, 5])]:
                with self.subTest(side=side, uses=uses):
                    self.start(uses)
                    for i, left in enumerate(remaining):
                        self.assertEqual(self.swing(i), (0x51, 1, int(not left), left))
                        self.assertEqual(self.rolls, ['accuracy', 14] + [21]*(i+1))
                        self.assertEqual(self.u.reg_read(reg(28)), 5)

    def test_last_use_no_proc_draw_or_half_damage_marker(self):
        self.start(1)
        self.assertEqual(self.swing(0), (0x51, 0, 1, 0))
        self.assertEqual(self.rolls, ['accuracy', 21])
        self.assertEqual(self.u.reg_read(reg(28)), 1)
        self.proc = False
        self.start(4)
        self.assertEqual(self.swing(0), (0x50, 0, 0, 3))
        self.assertEqual(self.rolls, ['accuracy', 14, 21])

    def test_aether_keeps_ordinary_cost_and_one_use_threshold(self):
        self.skill = m.AETHER
        for uses in (1, 2):
            self.start(uses)
            self.assertEqual(self.swing(0), (0x51, 0x4002, int(uses == 1), uses-1))
            self.assertEqual(self.rolls, ['accuracy', 29, 21])
            if uses == 2:
                self.assertEqual(self.swing(1), (0x51, 4, 1, 0))

    def test_discount_disabled_and_scripted_attacks(self):
        for enabled, pending in ((0, -3), (1, 3)):
            self.start(8)
            word(self.u, m.FLAG, enabled)
            self.u.reg_write(reg(27), pending & 0xffffffff)
            self.u.mem_write(m.BATTLE_SCRIPT + 0x26, b'\0\1')
            self.assertEqual(self.swing(0), (0x51, 1, 0, 7))

    def test_help_for_both_readers(self):
        text = help_text.ASTRA_HELP
        self.assertIn('需2点耐久', text)
        self.assertIn('1、3、5击各耗1点耐久', text)
        raw = encode_map_help(text) + b'\0'
        for entry in (help_text.SKILL_HELP_FIRST, help_text.SKILL_HELP_SECOND):
            self.u.mem_write(0x80500018, bytes([m.ASTRA]))
            self.u.reg_write(reg(3), 0x80500000)
            self.u.reg_write(p.UC_PPC_REG_LR, 0x80005500)
            self.u.emu_start(entry, 0x80005500, count=50)
            self.assertEqual(self.u.mem_read(self.u.reg_read(reg(3)), len(raw)), raw)
