"""Execute both gallery settings on the native menu code, without save writes."""

import sys
import unittest

from test_phase1 import ROOT, machine, p, reg, rom, word

sys.path.insert(0, str(ROOT / "tools"))
import extras_gallery as gallery


class ExtrasGalleryTests(unittest.TestCase):
    def setUp(self):
        self.cpu = machine()
        self.changes = gallery.words(rom)
        for a, (_, new) in self.changes.items():
            word(self.cpu, a, new)

    def test_unchanged_catalog(self):
        seen = set()
        base = gallery.TABLE
        for series, count in zip(("cube", "gba1", "gba2", "gba3"), (46, 64, 53, 11)):
            for j in range(count):
                self.assertNotEqual(rom.u32(base + j * 8), 0)
                ptr = rom.fo(rom.u32(base + j * 8 + 4))
                name = rom.D[ptr : ptr + 64].split(b"\0", 1)[0].decode()
                self.assertTrue(name.startswith(series + "/") and name.endswith(".tpl"))
                seen.add(name.lower())
            base += count * 8
            self.assertEqual(rom.u32(base), 0)
            base += 8
        self.assertEqual(len(seen), 174)

    def test_series_and_native_restoration(self):
        for enabled in (True, False):
            u = machine()
            if enabled:
                for a, (_, new) in self.changes.items():
                    word(u, a, new)
            for bits in range(8):
                addr = 0x80700100
                state = (bits << 3).to_bytes(2, "big") + bytes(range(2, 64))
                u.mem_write(0x80330000, state)
                u.mem_write(addr, b"\1" + bytes(7))
                u.reg_write(reg(30), addr)
                u.emu_start(gallery.INIT, gallery.CONTINUE, count=40)
                rows = [1] + [i + 2 for i in range(3) if enabled or (bits & (1 << i))]
                self.assertEqual(
                    u.mem_read(addr, 8), bytes([1, len(rows), *rows]).ljust(8, b"\0")
                )
                self.assertEqual(u.mem_read(0x80330000, 64), state)

    def test_title_and_only_gallery_before_clear(self):
        u = self.cpu
        base = 0x80700000
        u.reg_write(reg(31), base)
        u.emu_start(gallery.TITLE, gallery.TITLE + 4, count=1)
        self.assertEqual(u.reg_read(reg(3)), 1)
        u.reg_write(reg(3), 0)
        u.emu_start(gallery.ROW_GATE, gallery.BUILD_ROW, count=20)
        self.assertEqual([u.reg_read(reg(i)) for i in (3, 4, 5)], [base + 0x7C, 0, 9])
        u.emu_start(u.reg_read(p.UC_PPC_REG_LR), gallery.APPEND, count=5)
        self.assertEqual(u.mem_read(base + 0x15, 1), b"\x01")
        for global_flag, slot in ((1, 0), (0, 1), (1, 1)):
            u.mem_write(base + 0x15, bytes([slot]))
            u.reg_write(reg(3), global_flag)
            u.emu_start(gallery.ROW_GATE, gallery.ROW_GATE + 8, count=15)
            self.assertEqual(u.reg_read(p.UC_PPC_REG_PC), gallery.ROW_GATE + 8)
            self.assertEqual(u.mem_read(base + 0x15, 1), bytes([slot]))

    def test_drawing_confirm_and_both_directions(self):
        for a in gallery.CHECKS:
            self.cpu.reg_write(reg(3), 0)
            self.cpu.emu_start(a, a + 4, count=1)
            self.assertEqual(self.cpu.reg_read(reg(3)), 1)
        self.assertNotIn(0x801DFF2C, self.changes)

    def test_guards_and_switch(self):
        groups, active = {}, []
        gallery.add(groups, active, rom)
        self.assertEqual(active, [gallery.GROUP + " ON"])
        on, off = groups.values()
        self.assertEqual(len(on), len(self.changes))
        for a, b in zip(on, off, strict=True):
            addr, kind, new, old = a.split(":")
            self.assertEqual(kind, "dword")
            self.assertEqual(int(old, 16), rom.u32(int(addr, 16)))
            self.assertEqual(b, ":".join((addr, kind, old, new)))
