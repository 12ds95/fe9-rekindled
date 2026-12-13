import struct
import unittest

import dragon_breath_range as breath
from ranged_swords import FLAG as SWORD_FLAG
from test_phase1 import machine, p, reg, word


class DragonBreathRangeTests(unittest.TestCase):
    def test_map_plume_scales_only_the_forward_axis_of_two_tile_breath(self):
        u = machine()
        payload, hooks, _ = breath.map_plume()
        for address, value in (payload | hooks).items():
            word(u, address, value)
        proc, effect, descriptor, key = (0x80600000, 0x80600100, 0x80600200, 0x80600300)
        source, target, matrix = 0x80600400, 0x80600800, 0x80600C00
        u.reg_write(p.UC_PPC_REG_MSR, 0x2000)
        u.reg_write(reg(1), 0x813FE000)
        u.reg_write(reg(30), proc)
        word(u, proc + 0x30, effect)
        word(u, effect + 0x2C, descriptor)
        word(u, descriptor, key)
        word(u, effect + 0x34, source)
        word(u, effect + 0x30, target)
        u.mem_write(source + 0x19E, bytes((12, 14)))
        original = list(range(1, 13))
        for name, end, enabled, flags, factor in (
            (b"EID_BREATHWHITE", (12, 13), 1, 0x200, 1),
            (b"EID_BREATHWHITE", (10, 14), 1, 0x200, 2),
            (b"EID_BREATHRED", (12, 16), 1, 0x200, 2),
            (b"EID_BREATHRED", (11, 15), 1, 0x200, 2**0.5),
            (b"EID_BREATHWHITE", (12, 16), 0, 0x200, 1),
            (b"EID_BREATHWHITE", (12, 16), 1, 0, 1),
            (b"EID_BREATHRED_HIT", (12, 16), 1, 0x200, 1),
            (b"EID_ELFIRE", (12, 16), 1, 0x200, 1),
        ):
            with self.subTest(name=name, end=end, enabled=enabled, flags=flags):
                word(u, breath.FLAG, enabled)
                word(u, effect + 8, flags)
                u.mem_write(key, name.ljust(20, b"\0"))
                u.mem_write(target + 0x19E, bytes(end))
                u.mem_write(matrix, struct.pack(">12f", *original))
                for register, value in ((3, matrix + 0x80), (4, matrix), (5, matrix + 0x80)):
                    u.reg_write(reg(register), value)
                u.emu_start(breath.MAP_SCALE_SITE, breath.NATIVE_CONCAT, count=90)
                self.assertEqual(u.reg_read(p.UC_PPC_REG_PC), breath.NATIVE_CONCAT)
                actual = struct.unpack(">12f", u.mem_read(matrix, 48))
                for i, value in enumerate(actual):
                    self.assertAlmostEqual(value, original[i] * (factor if i % 4 == 2 else 1), places=5)

    def test_native_item_parser_updates_only_enabled_melee_breath_records(self):
        u = machine()
        code, hooks, _ = breath.build()
        for address, value in (code | hooks).items():
            word(u, address, value)
        item = 0x80600000
        u.reg_write(reg(30), item)
        for enabled in (0, 1):
            word(u, breath.FLAG, enabled)
            for item_id, maximum in ((68, 1), (69, 1), (70, 1), (71, 1), (70, 3), (85, 2)):
                with self.subTest(enabled=enabled, item=item_id, maximum=maximum):
                    original = bytearray(0x48)
                    original[0x0E:0x10] = item_id.to_bytes(2, "big")
                    original[0x1D] = 1
                    u.mem_write(item, bytes(original))
                    u.reg_write(reg(0), maximum)
                    u.emu_start(breath.SITE, breath.SITE + 4, count=32)
                    original[0x1E] = 2 if enabled and item_id in (69, 70) and maximum == 1 else maximum
                    self.assertEqual(bytes(u.mem_read(item, len(original))), original)

    def test_sword_switch_does_not_control_dragon_breath(self):
        u = machine()
        code, hooks, _ = breath.build()
        for address, value in (code | hooks).items():
            word(u, address, value)
        item = 0x80600000
        u.reg_write(reg(30), item)
        for swords, dragons in ((0, 1), (1, 0)):
            with self.subTest(swords=swords, dragons=dragons):
                word(u, SWORD_FLAG, swords)
                word(u, breath.FLAG, dragons)
                self.assertEqual(bytes(u.mem_read(SWORD_FLAG, 4)), swords.to_bytes(4, "big"))
                u.mem_write(item + 0x0E, breath.RED_BREATH.to_bytes(2, "big"))
                u.reg_write(reg(0), 1)
                u.emu_start(breath.SITE, breath.SITE + 4, count=32)
                self.assertEqual(bytes(u.mem_read(item + 0x1E, 1)), bytes((1 + dragons,)))
