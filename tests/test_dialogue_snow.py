"""Exercise the actual PPC spawn and wrap instructions, including restoration."""
import sys
import unittest

from test_phase1 import ROOT, machine, reg, rom, word

sys.path.insert(0, str(ROOT / "tools"))
import dialogue_snow as snow


class DialogueSnowTests(unittest.TestCase):
    def setUp(self):
        self.cpu = machine()
        self.changes = snow.words(rom)
        for addr, (_, new) in self.changes.items():
            word(self.cpu, addr, new)

    def test_initial_and_replenished_spawn(self):
        u = self.cpu
        span = 812 << 16
        for load, register, _, start, old in snow.SPAWN:
            u.emu_start(load, load + 4, count=1)
            self.assertEqual(u.reg_read(reg(register)), span)
            for n in [0, 1, span-1, span, span+1, 0x7fffffff, 0x80000000, 0xffffffff]:
                u.reg_write(reg(3), n)
                u.emu_start(start, start + 4*len(old), count=len(old))
                self.assertEqual(u.reg_read(reg(0)), (n % span - (102 << 16)) & 0xffffffff)
                self.assertEqual(u.reg_read(reg(3)), n)

    def test_three_wrap_paths_keep_native_speed_and_vertical_limit(self):
        u = self.cpu
        proc = 0x80700000
        u.reg_write(reg(30), proc)
        for lane, start in enumerate(snow.WRAP):
            slot = proc + 0x30 + 20*lane
            for x, expected in [(-111,710),(-110,-110),(-102,-102),(0,0),(608,608),
                                (710,710),(711,711),(712,-109)]:
                for y in (289,290):
                    word(u, slot, 0x00100560)
                    word(u, slot+4, ((x-1)<<16) & 0xffffffff)
                    word(u, slot+8, y<<16)
                    word(u, slot+12, 1<<16)
                    word(u, slot+16, 1<<16)
                    u.emu_start(start-4, start+100, count=30)
                    self.assertEqual(int.from_bytes(u.mem_read(slot+4,4),'big',signed=True),expected<<16)
                    self.assertEqual(int.from_bytes(u.mem_read(slot+8,4),'big'),(y+1)<<16)
                    self.assertEqual(int.from_bytes(u.mem_read(slot,2),'big'),16 if y==289 else 65535)

    def test_switch_reversible(self):
        definitions, enabled = {}, []
        snow.add(definitions, enabled, rom)
        self.assertEqual(enabled, [snow.GROUP + " ON"])
        self.assertEqual(len(self.changes),25)
        for mode in ("ON","OFF"):
            for row in definitions[snow.GROUP+" "+mode]:
                a,kind,value,guard = row.split(":")
                old,new = self.changes[int(a,16)]
                self.assertEqual(kind, "dword")
                self.assertEqual((int(guard,16),int(value,16)),(old,new) if mode=="ON" else (new,old))
