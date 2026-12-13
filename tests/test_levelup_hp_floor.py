"""Exercise the inserted code with the native HP-cap getter."""

import unittest

from test_phase1 import machine, p, reg, word
from levelup_hp_floor import FLAG, GROWTH_SITES, build


class LevelUpHPFloorTests(unittest.TestCase):
    def run_site(self, site, deltas, hp, cap, flag):
        uc = machine()
        code, hooks, _ = build()
        for address, value in (code | hooks | {FLAG: flag}).items():
            word(uc, address, value)
        unit, person, job = (0x80500000, 0x80501000, 0x80502000)
        unit_reg = GROWTH_SITES[site][1]
        uc.reg_write(reg(unit_reg), unit)
        word(uc, unit + 0x188, person)
        word(uc, unit + 0x18C, job)
        uc.mem_write(person + 0x1D, bytes([hp]))
        uc.mem_write(job + 0x4C, bytes([cap]))
        uc.mem_write(unit + 0x2D7, deltas + b"\xab")  # following byte is not a delta
        uc.emu_start(site, site + 4, count=100)
        self.assertEqual(uc.reg_read(p.UC_PPC_REG_PC), site + 4)
        result = bytes(uc.mem_read(unit + 0x2D7, 9))
        self.assertEqual(result[-1], 0xAB)
        self.assertEqual(uc.reg_read(reg(5)), result[0])  # native HP event argument
        return result[:-1]

    def test_empty_growth_cap_and_off(self):
        for site in GROWTH_SITES:
            for hp, cap, flag, expected in ((20, 60, 1, 1), (59, 60, 1, 1), (60, 60, 1, 0), (20, 60, 0, 0)):
                with self.subTest(site=site, hp=hp, flag=flag):
                    self.assertEqual(
                        self.run_site(site, bytes(8), hp, cap, flag), bytes([expected]) + bytes(7)
                    )

    def test_each_native_stat_gain_suppresses_floor(self):
        for site in GROWTH_SITES:
            for stat in range(8):
                with self.subTest(site=site, stat=stat):
                    deltas = bytes(int(i == stat) for i in range(8))
                    self.assertEqual(self.run_site(site, deltas, 20, 60, 1), deltas)
