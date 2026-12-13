import struct
import unittest

import enemy_ai_zero_damage as ai
from test_phase1 import machine, p, reg, word


class ZeroDamageScoreTests(unittest.TestCase):
    def test_only_ordinary_enemy_forecasts_with_damage_and_hit_gain_priority(self):
        uc = machine()
        code, hooks, _ = ai.build()
        for address, instruction in (code | hooks).items():
            word(uc, address, instruction)
        candidate = 0x80500000
        stack = uc.reg_read(reg(1))
        uc.reg_write(reg(25), candidate)
        uc.reg_write(reg(28), 9)
        for enabled, phase, action, predicate, attack, defense, hit, classification in (
            (0, 1, 15, ai.FOE, 12, 10, 70, ai.UNKNOWN),
            (1, 0, 15, ai.FOE, 12, 10, 70, ai.UNKNOWN),
            (1, 2, 15, ai.FOE, 12, 10, 70, ai.UNKNOWN),
            (1, 1, 12, ai.FOE, 12, 10, 70, ai.UNKNOWN),
            (1, 1, 15, 0x800F8FC8, 12, 10, 70, ai.UNKNOWN),
            (1, 1, 15, ai.FOE, 10, 10, 70, ai.ZERO),
            (1, 1, 15, ai.FOE, 8, 10, 70, ai.ZERO),
            (1, 1, 15, ai.FOE, 12, 10, 0, ai.UNKNOWN),
            (1, 1, 15, ai.FOE, 12, 10, 70, ai.POSITIVE),
        ):
            with self.subTest(enabled=enabled, phase=phase, action=action, attack=attack, hit=hit):
                word(uc, ai.FLAG, enabled)
                word(uc, stack + 0x34, ai.DISPATCH_ATTACK_RETURN)
                word(uc, stack + 0x0C, predicate)
                uc.mem_write(ai.GAME + 17, bytes([phase]))
                uc.mem_write(ai.CTX + 8, bytes([action]))
                uc.mem_write(ai.BATTLE + 0x298, struct.pack(">h", attack))
                uc.mem_write(ai.BATTLE + 0x57A, struct.pack(">h", defense))
                uc.mem_write(ai.BATTLE + 0x2A2, struct.pack(">h", hit))
                word(uc, candidate + 8, 150)
                before_r3 = uc.reg_read(reg(3))
                uc.emu_start(ai.SCORE, ai.SCORE + 12, count=100)
                self.assertEqual(uc.reg_read(p.UC_PPC_REG_PC), ai.SCORE + 12)
                gained = 0x100000 if classification == ai.POSITIVE else 0
                self.assertEqual(int.from_bytes(uc.mem_read(candidate + 8, 4), "big"), 159 + gained)
                self.assertEqual(int.from_bytes(uc.mem_read(ai.DATA + ai.LAST, 4), "big"), classification)
                self.assertEqual(uc.reg_read(reg(3)), before_r3)
