"""Constrain two reported PCs, without treating a successful replay as a fix."""
import unittest

from test_phase1 import UC_HOOK_CODE, machine, p, reg, word
import roar_presentation as effects


class BattleFaultPaths(unittest.TestCase):
    def test_full_effect_entry_saves_incoming_lr(self):
        u = machine()
        code, hooks, _ = effects.build(birds=True)
        for addr, value in (code | hooks).items():
            word(u, addr, value)
        start, header, sp = effects.FULL_EFFECT_SITE, effects.BIRD_EFFECTS, 0x813FE000
        key = 0x80507700
        word(u, header + effects.EFFECT_KEY, key)
        self.assertEqual(u.mem_read(0x817D7424, 8), bytes.fromhex('9421ffe04a87bac8'))
        visits = []

        def trace(cpu, pc, size, data):
            visits.append((pc, cpu.reg_read(p.UC_PPC_REG_LR), cpu.reg_read(reg(1))))

        u.hook_add(UC_HOOK_CODE, trace, begin=0x817D7424, end=0x817D7424)
        for count, cursor, mark, match in ((0, 0, 0, True), (1, 0, 0, False), (1, 1, 0, True),
                                           (1, 0, 0, True), (1, 0, 16, True),
                                           (1, 0, 32, True), (64, 63, 48, True)):
            for arg in (0, 4):
                # The data address is a negative control. Stop before any return.
                for link in (0x80098A10, 0x802ACF40):
                    u.mem_write(header, bytes([count, cursor]))
                    u.mem_write(header + effects.EFFECT_QUEUE + cursor, bytes([mark]))
                    word(u, sp + 4, 0xDEADBEEF)
                    u.reg_write(p.UC_PPC_REG_LR, link)
                    u.reg_write(reg(1), sp)
                    u.reg_write(reg(3), key if match else key + 4)
                    u.reg_write(reg(4), arg)
                    visits.clear()
                    u.emu_start(start, 0x80052F1C, count=60)
                    self.assertEqual(visits, [(0x817D7424, link, sp)])
                    self.assertEqual(u.reg_read(p.UC_PPC_REG_PC), 0x80052F1C)
                    self.assertEqual(u.reg_read(p.UC_PPC_REG_LR), link)
                    self.assertEqual(u.reg_read(reg(1)), sp - 32)
                    self.assertEqual(u.mem_read(sp - 32, 4), sp.to_bytes(4, 'big'))
                    self.assertEqual(u.mem_read(sp + 4, 4), link.to_bytes(4, 'big'))
                    self.assertEqual(u.reg_read(reg(4)), 4)
                    self.assertEqual(u.mem_read(header + 1, 1)[0], cursor + (match and cursor < count))

    def test_gx_attribute_9_derives_an_address_before_dispatch(self):
        u = machine()
        r2, gx = 0x8036E520, 0x803383E0
        u.reg_write(reg(2), r2)
        word(u, r2 - 0x4D88, gx)
        for fmt in range(8):
            u.reg_write(reg(3), fmt)
            u.reg_write(reg(4), 9)
            word(u, gx + 28 + 4*fmt, 1234 + fmt)
            u.emu_start(0x8021A3A4, 0x8021A3E0, count=32)
            self.assertEqual(u.reg_read(p.UC_PPC_REG_PC), 0x8021A3E0)
            self.assertEqual(u.reg_read(reg(4)), gx + 28 + 4*fmt)
            u.emu_start(0x8021A3E0, 0x8021A3E4, count=1)
            self.assertEqual(u.reg_read(reg(8)), 1234 + fmt)
