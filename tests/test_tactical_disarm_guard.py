"""Execute guard and real native skill lookup; no emulated combat claims."""

import unittest
from test_phase1 import machine, reg, p, word
from tactical_disarm_guard import build

ENTRY, UNIT, ITEM, DEF = 0x806B0000, 0x806B1000, 0x806B2000, 0x806B2100


class GuardTests(unittest.TestCase):
    def run_case(self, high=0, low=1, sid=None, equipped=True):
        u = machine()
        for a, w in build(ENTRY).items():
            word(u, a, w)
        word(u, ITEM, DEF)
        u.mem_write(ITEM + 5, bytes([0xC0 if equipped else 0x40]))
        word(u, DEF + 56, high)
        word(u, DEF + 60, low)
        if sid is not None:
            word(u, UNIT + 0x1BC + (sid // 32) * 4, 1 << (sid % 32))
        before = bytes(u.mem_read(UNIT, 0x1200))
        regs = [u.reg_read(reg(i)) for i in range(32)]
        u.reg_write(reg(3), UNIT)
        u.reg_write(reg(4), ITEM)
        u.emu_start(ENTRY, 0x80005500, count=3000)
        self.assertEqual(u.reg_read(p.UC_PPC_REG_PC), 0x80005500)
        self.assertEqual(bytes(u.mem_read(UNIT, 0x1200)), before)
        for i in (1, *range(14, 32)):
            self.assertEqual(u.reg_read(reg(i)), regs[i])
        return u.reg_read(reg(3))

    def test_ordinary_weapons_and_magic(self):
        for high, low in ((0, 1), (0, 3), (0, 0x403), (0x10, 0x41), (0x10, 3)):
            self.assertEqual(self.run_case(high, low), 1)

    def test_protected_weapon_flags(self):
        for high, low in (
            (0x340, 0x104001),
            (0x360, 0x204001),
            (0x300, 0x201),
            (0, 0x1401),
            (0x100, 0x2001),
            (0x200, 1),
            (0, 4),
            (0, 0x10),
        ):
            self.assertEqual(self.run_case(high, low), 0)

    def test_native_boss_final_immortal_and_equipped(self):
        for sid in (6, 7, 92):
            self.assertEqual(self.run_case(sid=sid), 0)
        self.assertEqual(self.run_case(sid=5), 1)
        self.assertEqual(self.run_case(equipped=False), 0)
