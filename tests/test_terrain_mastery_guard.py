import struct
import unittest

import terrain_mastery_guard as terrain
from test_phase1 import UC_HOOK_CODE, machine, p, reg, word


class TerrainMasteryGuardTests(unittest.TestCase):
    def test_only_terrain_attackers_offensive_masteries_are_removed(self):
        uc = machine()
        code, hooks, _ = terrain.build()
        for address, instruction in (code | hooks).items():
            word(uc, address, instruction)

        battle, unit = 0x80500000, 0x80501000
        uc.mem_write(battle, bytes([0xC9]) * 0x600)
        uc.mem_write(battle + terrain.SKILLS, bytes([0xFF]) * 16)
        word(uc, battle + 0x280, unit)
        uc.mem_write(unit, bytes([0x8A]) * 0x280)
        uc.mem_write(unit + terrain.SKILLS, bytes([0xFF]) * 16)
        original_battle = bytes(uc.mem_read(battle, 0x600))
        original_unit = bytes(uc.mem_read(unit, 0x280))
        suppressed = (45, 47, 48, 49, 51, 53, 56, 57, 67, 70, 76, 90)
        native_calls = []

        def record_native_call(emulator, address, size, data):
            if address == terrain.NATIVE:
                self.assertEqual(emulator.reg_read(reg(3)), battle)
                self.assertEqual(emulator.reg_read(p.UC_PPC_REG_LR), terrain.SITE + 4)
                native_calls.append(bytes(emulator.mem_read(battle, 0x600)))
                emulator.reg_write(p.UC_PPC_REG_PC, terrain.SITE + 4)

        uc.hook_add(UC_HOOK_CODE, record_native_call)
        for enabled in (0, 1, 0):
            with self.subTest(enabled=enabled):
                uc.mem_write(battle, original_battle)
                word(uc, terrain.FLAG, enabled)
                uc.reg_write(reg(3), battle)
                uc.emu_start(terrain.SITE, terrain.SITE + 4, count=50)
                expected = bytearray(original_battle)
                if enabled:
                    for sid in suppressed:
                        offset = terrain.SKILLS + 4 * (sid // 32)
                        (skill_word,) = struct.unpack_from(">I", expected, offset)
                        struct.pack_into(">I", expected, offset, skill_word & ~(1 << (sid % 32)))
                self.assertEqual(native_calls.pop(0), expected)
                self.assertFalse(native_calls)
                self.assertEqual(bytes(uc.mem_read(unit, 0x280)), original_unit)
