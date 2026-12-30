"""Execute the shipped Trial Map PPC code against a two-sector CARD stub."""
import json
from pathlib import Path
import re
import struct
import sys
import unittest
import zlib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from test_phase1 import Uc, UC_ARCH_PPC, UC_MODE_32, UC_MODE_BIG_ENDIAN, UC_HOOK_CODE, p, reg, rom, word
import trial_record as record

GAME, CMD, ARMY, STOCK = 0x8032E788, 0x802ED5D0, 0x802C8364, 0x8031E16C
ROW, SALLY, MENU, BLOCK = 0x80365428, 0x80530000, 0x80531000, 0x80534000
IKE, RESERVE, ITEMS = 0x80500000, 0x80501000, 0x80600000
SYMS = json.loads((record.ROOT / 'image.json').read_text())['symbols']
NATIVE = {int(addr, 16): key for key, addr in re.findall(
    r'^(\w+) = (0x\w+);', (record.ROOT / 'record.ld').read_text(), re.M)}
END = 0x80011000


class TrialRecord(unittest.TestCase):
    def setUp(self):
        self.card = None
        self.writes = []
        self.fail = None
        self.boot()

    def boot(self, plus=False):
        u = self.u = Uc(UC_ARCH_PPC, UC_MODE_32 | UC_MODE_BIG_ENDIAN)
        u.mem_map(0x80000000, 0x01800000)
        self.changes = []
        self.filename = b'FE9TRIAL-V5' if plus else b'FE9TRIAL-R5'
        code, hooks, prev = record.build(plus)
        for a in hooks:
            self.assertEqual(rom.u32(a), prev[a])
        for a, v in {**code, **hooks}.items():
            word(u, a, v)
        for a in NATIVE:
            word(u, a, 0x4E800020)
            u.hook_add(UC_HOOK_CODE, self.native, begin=a, end=a)
        word(u, ROW, 0x8028A680)
        for a in range(0x8028A680, 0x8028A6D4, 4):
            word(u, a, rom.u32(a))
        word(u, 0x8000569C, 1)
        word(u, 0x80004F00, 1)
        u.mem_write(0x80004F20, bytes([157]))
        word(u, SALLY, 0x8028A384)
        word(u, MENU + 24, SALLY)
        word(u, ARMY, IKE)
        word(u, ARMY + 4, RESERVE)
        word(u, IKE + 0x184, RESERVE)
        word(u, RESERVE + 0x180, IKE)
        for i, unit in enumerate((IKE, RESERVE)):
            word(u, unit + 0x190, ARMY)
            word(u, unit + 0x188, unit + 0x300)
            word(u, unit + 0x318, (i + 1) << 16)
        word(u, IKE + 0x19C, 0x0102)
        word(u, RESERVE + 0x1A0, 0x010000DC)
        word(u, 0x80364BE4, ITEMS)
        word(u, IKE + 0x1CC, ITEMS)
        word(u, IKE + 0x1D0, 0x14800000)
        word(u, IKE + 0x1BC, 1 << 16)
        word(u, GAME + 0x9C, 0x58041B08)
        self.source()

    def source(self, serial=317):
        u = self.u
        u.mem_write(BLOCK + 64, struct.pack('>5I', 0x4645384A, 0x20050201,
                    serial, 0x4000, zlib.crc32(bytes(0x3F90))))
        u.mem_write(BLOCK + 0x62, b'\4\0\x5e\x0a')
        self.call(SYMS['source'], 0, BLOCK + 0xB8)

    def get(self, a):
        return int.from_bytes(self.u.mem_read(a, 4), 'big')

    def native(self, u, pc, size, _):
        name = NATIVE[pc]
        a, b, c, d = [u.reg_read(reg(i)) for i in range(3, 7)]
        out = 0
        if name == self.fail:
            out = -5
        elif name == 'memset':
            u.mem_write(a, bytes([b]) * c)
        elif name == 'memcpy':
            u.mem_write(a, bytes(u.mem_read(b, c)))
        elif name == 'alloc':
            out = 0x80541001
        elif name in ('question', 'start_menu'):
            out = MENU
        elif name == 'change_form':
            self.changes.append((a, (self.get(a + 0x1EC) - ITEMS) // 72 + 1))
            word(u, a + 0x1BC, self.get(a + 0x1BC) ^ 0x200)
        elif name == 'refresh_band':
            pass
        elif name == 'place_unit':
            u.mem_write(a + 0x19E, bytes([b, c]))
        elif name == 'sync_model':
            x, y = u.mem_read(a + 0x19E, 2)
            u.mem_write(a + 4, struct.pack('>ff', x + .5, y + .5))
        elif name == 'probe':
            word(u, c, 8192)
        elif name in ('open_file', 'create_file'):
            self.assertEqual(a, 0)
            self.assertEqual(u.mem_read(b, 12), self.filename + b'\0')
            if name == 'create_file':
                self.assertEqual(c, 16384)
                self.assertIsNone(self.card)
                self.card = bytearray([255]) * c
            if self.card is None:
                out = -4
            else:
                u.mem_write(d if name == 'create_file' else c, struct.pack('>II', 0, 9))
        elif name == 'status':
            self.assertEqual(b, 9)
            word(u, c + 32, len(self.card))
        elif name in ('read_file', 'write_file'):
            self.assertEqual(self.get(a + 4), 9)
            self.assertEqual(b % 32, 0)
            self.assertLessEqual(c + d, 16384)
            if name == 'read_file':
                u.mem_write(b, bytes(self.card[d:d+c]))
            else:
                self.assertEqual(c, 8192)
                self.card[d:d+c] = u.mem_read(b, c)
                self.writes.append(d)
        u.reg_write(reg(3), out & 0xFFFFFFFF)

    def call(self, addr, *args):
        u = self.u
        u.reg_write(reg(1), 0x81500000)
        u.reg_write(p.UC_PPC_REG_LR, END)
        for i, arg in enumerate(args, 3):
            u.reg_write(reg(i), arg)
        u.emu_start(addr, END, count=5000000)
        self.assertEqual(u.reg_read(p.UC_PPC_REG_PC), END)
        return u.reg_read(reg(3))

    def enter(self, chapter=0x5E):
        self.u.mem_write(GAME + 16, bytes([chapter]))
        self.call(SYMS['begin'], SALLY)
        self.call(SYMS['menu'], MENU, SALLY, 0)
        return self.get(SYMS['notice'])

    def test_short_menu_label(self):
        self.enter()
        name = self.call(self.get(self.get(ROW) + 12), ROW)
        self.assertEqual(bytes(self.u.mem_read(name, 9)), bytes.fromhex('94c596ca8b4c91ed00'))

    def reply(self, action, yes=True):
        self.u.mem_write(CMD, bytes([0x81 if yes else 0x80]))
        self.call(self.get(SYMS[action + '_script'] + (12 if action == 'save' else 4)), SALLY)
        return self.get(SYMS['notice'])

    def save(self, yes=True):
        self.assertEqual(self.call(self.get(self.get(ROW) + 44), ROW, MENU, 0), 5)
        self.assertEqual(self.get(SALLY + 4), SYMS['save_script'])
        self.call(self.get(SYMS['save_script'] + 4), SALLY)
        if self.get(SYMS["ctx"] + 16):
            self.assertEqual(self.u.mem_read(MENU + 0x62, 2), b'\1\1')
        return self.reply('save', yes)

    def edit(self):
        word(self.u, IKE + 0x1BC, 0)
        word(self.u, STOCK, ITEMS + 156 * 72)
        word(self.u, STOCK + 4, 1 << 24)
        word(self.u, IKE + 0x1D0, 0x14000000)
        word(self.u, IKE + 0x1A0, 0x810000DC)
        word(self.u, RESERVE + 0x1A0, 0)
        word(self.u, RESERVE + 0x19C, 0x0102)
        word(self.u, GAME + 0x9C, 0x18041B3A)

    def test_exchange_with_reserve_band_and_knight_ring(self):
        for plus in (False, True):
            for band in (185, 186):
                with self.subTest(plus=plus, band=band):
                    self.card = None
                    def setup():
                        self.boot(plus)
                        for actor in (IKE, RESERVE):
                            word(self.u, actor + 0x18C, actor + 0x380)
                            word(self.u, actor + 0x38C, 1)
                            word(self.u, actor + 0x1BC, 0x100)
                        word(self.u, RESERVE + 0x1BC, 0x300)
                        gear(IKE, 71)
                        gear(RESERVE, band)

                    def gear(actor, iid):
                        word(self.u, actor + 0x1EC, ITEMS + (iid - 1) * 72)
                        word(self.u, actor + 0x1F0, 0x01800000)

                    setup()
                    self.assertEqual(self.enter(91), 0)
                    gear(IKE, band)
                    gear(RESERVE, 71)
                    self.assertEqual(self.save(), 5)  # missing form change
                    self.assertIsNone(self.card)
                    word(self.u, IKE + 0x1BC, 0x300)
                    word(self.u, RESERVE + 0x1BC, 0x100)
                    self.assertEqual(self.save(), 1)
                    setup()
                    self.assertEqual(self.enter(91), 2)
                    self.assertEqual(self.reply('load'), 2)
                    self.assertEqual(self.changes, [(IKE, band), (RESERVE, 71)])
                    self.assertEqual(self.get(IKE + 0x1BC), 0x300)
                    self.assertEqual(self.get(RESERVE + 0x1BC), 0x100)
                    self.assertEqual(self.save(), 1)
                    word(self.u, RESERVE + 0x1BC, 0x300)
                    self.assertEqual(self.save(), 5)  # Knight Ring cannot cause a shift
                    word(self.u, RESERVE + 0x1BC, 0x104)
                    self.assertEqual(self.save(), 5)  # another fixed skill

    def test_closed_loop_and_cross_map(self):
        self.assertEqual(self.enter(), 0)
        self.assertEqual(self.get(self.get(ROW) + 80), rom.u32(0x8028A6D0))
        self.assertEqual(self.save(False), 0)
        self.assertIsNone(self.card)
        self.edit()
        self.assertEqual(self.save(), 1)
        self.call(SYMS['finish'], SALLY)
        self.assertEqual(self.get(ROW), 0x8028A680)
        for i, chapter in enumerate([0x5E, 0x5B, 0x5E]):
            self.boot()
            word(self.u, GAME + 0x9C, 0x58041B09)
            self.assertEqual(self.enter(chapter), 2)
            self.assertEqual(self.reply('load'), 2)
            self.assertEqual(self.get(ARMY), RESERVE if chapter == 0x5E else IKE)
            if chapter == 0x5E:
                self.assertEqual(self.u.mem_read(RESERVE + 4, 8), struct.pack('>ff', 1.5, 2.5))
            self.assertEqual(self.get(STOCK), ITEMS + 156 * 72)
            self.assertFalse(self.get(STOCK + 8))
            self.assertFalse(self.get(IKE + 0x1BC))
            self.assertEqual(self.get(IKE + 0x1D0), 0x14000000)
            self.assertTrue(self.get(IKE + 0x1A0) >> 31)
            self.assertEqual(self.get(GAME + 0x9C), 0x18041B3A)
            if i == 1:
                self.assertEqual(self.save(), 1)
        self.assertEqual(self.writes, [0, 8192])

    def test_native_phase_mode_round_trip(self):
        for plus in (False, True):
            for player, enemy in ((3, 0), (0, 3), (0, 0), (1, 2)):
                self.card = None
                self.boot(plus)
                self.assertEqual(self.enter(), 0)
                self.edit()
                self.u.mem_write(GAME + 0xA7, bytes([player]))
                self.u.mem_write(GAME + 0x9F, bytes([0x38 | enemy]))
                self.assertEqual(self.save(), 1)
                self.boot(plus)
                word(self.u, GAME + 0x9C, 0x58041BC9)
                self.u.mem_write(GAME + 0xA7, bytes([0xC8]))
                self.assertEqual(self.enter(0x5E), 2)
                self.assertEqual(self.reply('load'), 2)
                self.assertEqual(self.get(GAME + 0x9C), 0x18041BF8 | enemy)
                self.assertEqual(self.u.mem_read(GAME + 0xA7, 1)[0], 0xC8 | player)

    def test_independent_phase_options(self):
        self.enter()
        self.edit()
        self.u.mem_write(GAME + 0xA7, bytes([1]))
        self.assertEqual(self.save(), 1)
        for legacy in (False, True):
            if legacy:
                offset = self.card.index(bytes.fromhex('18041bf6'), 64, 8188) + 3
                self.card[offset] = 0xB2
                struct.pack_into('>I', self.card, 8188, zlib.crc32(self.card[64:8188]))
            self.boot()
            word(self.u, GAME + 0x9C, 0x58041BC9)
            self.u.mem_write(GAME + 0xA7, bytes([0xCA]))
            self.assertEqual(self.enter(0x5E), 2)
            self.assertEqual(self.reply('load'), 2)
            self.assertEqual(self.get(GAME + 0x9C), 0x18041BFA)
            self.assertEqual(self.u.mem_read(GAME + 0xA7, 1)[0], 0xCA if legacy else 0xC9)

    def test_pre_speed_record_preserves_source_speed(self):
        self.assertEqual(self.enter(), 0)
        self.edit()
        self.assertEqual(self.save(), 1)
        # Reconstruct the old options byte and update the sector CRC.
        offset = self.card.index(bytes.fromhex("18041bf2"), 64, 8188) + 3
        self.card[offset] = 0x30
        struct.pack_into(">I", self.card, 8188, zlib.crc32(self.card[64:8188]))
        self.boot()
        word(self.u, GAME + 0x9C, 0x58041B09)
        self.assertEqual(self.enter(), 2)
        self.assertEqual(self.reply("load"), 2)
        self.assertEqual(self.get(GAME + 0x9C), 0x18041B39)

    def test_six_independent_layouts_across_two_rotations(self):
        for plus in (False, True):
            self.card = None
            self.writes.clear()
            for rotation in range(2):
                for i in range(6):
                    with self.subTest(plus=plus, rotation=rotation, map=i):
                        self.boot(plus)
                        word(self.u, RESERVE + 0x19C, 0x0304)
                        word(self.u, RESERVE + 0x1A0, 0)
                        self.assertEqual(self.enter(91 + i), 2 if self.card else 0)
                        if self.card:
                            self.assertEqual(self.reply('load'), 2)
                        else:
                            self.edit()
                        for j, unit in enumerate((IKE, RESERVE)):
                            enabled = j == (i + rotation) % 2
                            flags = self.get(unit + 0x1A0) & 0x80000000
                            word(self.u, unit + 0x1A0, flags | (0 if enabled else 0x010000DC))
                            if enabled:
                                word(self.u, unit + 0x19C, (0x0102, 0x0304)[(rotation + i // 2) % 2])
                        self.assertEqual(self.save(), 1)
                for i in reversed(range(6)):
                    self.boot(plus)
                    word(self.u, RESERVE + 0x19C, 0x0304)
                    word(self.u, RESERVE + 0x1A0, 0)
                    self.assertEqual(self.enter(91 + i), 2)
                    self.assertEqual(self.reply('load'), 2)
                    first, other = (IKE, RESERVE) if (i + rotation) % 2 == 0 else (RESERVE, IKE)
                    self.assertEqual(self.get(ARMY), first)
                    self.assertEqual(self.get(first + 0x184), other)
                    self.assertFalse(self.get(first + 0x1A0) & 0x01000000)
                    self.assertTrue(self.get(other + 0x1A0) & 0x01000000)
                    x = 1 + 2 * ((rotation + i // 2) % 2)
                    self.assertEqual(self.u.mem_read(first + 4, 8), struct.pack('>ff', x+.5, x+1.5))
                    self.assertEqual(self.get(STOCK), ITEMS + 156 * 72)
                    self.assertFalse(self.get(STOCK + 8))
                    self.assertFalse(self.get(IKE + 0x1BC))
            self.assertEqual(self.writes, [0, 8192] * 6)

    def test_foreign_edition_and_interrupted_overwrite(self):
        for plus in (False, True):
            self.card = None
            self.writes.clear()
            self.boot(plus)
            self.assertEqual(self.enter(), 0)
            self.assertEqual(self.save(), 1)
            original = bytes(self.card)
            self.edit()
            self.assertEqual(self.save(), 1)
            complete = bytes(self.card)
            self.boot(not plus)
            self.assertEqual(self.enter(), 3)
            self.assertEqual(self.save(False), 0)
            self.assertEqual(self.card, complete)
            for n in (1, 64, 80, 4096, 8188, 8191):
                with self.subTest(plus=plus, written=n):
                    self.card = bytearray(complete[:8192+n] + original[8192+n:])
                    self.boot(plus)
                    self.assertEqual(self.enter(), 2)
                    self.assertEqual(self.reply('load'), 2)
                    self.assertEqual(self.get(ARMY), IKE)
                    self.assertEqual(self.get(IKE + 0x1BC), 1 << 16)
                    self.assertFalse(self.get(STOCK))
            self.assertEqual(self.writes, [0, 8192])

    def test_torn_write_foreign_skip_and_faults(self):
        self.enter()
        self.assertEqual(self.save(), 1)
        self.edit()
        self.assertEqual(self.save(), 1)
        self.card[9000] ^= 1
        self.boot()
        self.assertEqual(self.enter(), 2)
        self.assertEqual(self.reply('load'), 2)
        self.assertEqual(self.get(IKE + 0x1BC), 1 << 16)
        self.fail = 'write_file'
        self.assertEqual(self.save(), 4)
        self.boot()
        self.assertEqual(self.enter(), 2)
        self.assertEqual(self.reply('load', False), 0)
        self.boot()
        self.source(318)
        self.assertEqual(self.enter(), 3)
        self.assertEqual(self.save(False), 0)
        self.card[700] ^= 1
        self.boot()
        self.assertEqual(self.enter(), 5)
        self.assertEqual(self.save(), 5)
        self.assertEqual(self.writes, [0, 8192])

    def test_gates_edition_and_duplicate_book(self):
        self.enter(26)
        self.assertEqual(self.get(ROW), 0x8028A680)
        self.boot()
        word(self.u, 0x8000569C, 0)
        self.enter()
        self.assertEqual(self.get(ROW), 0x8028A680)
        self.boot(True)
        word(self.u, STOCK, ITEMS + 201 * 72)
        self.assertEqual(self.enter(), 5)
        self.assertEqual(self.save(), 5)
        self.assertIsNone(self.card)
        self.boot(True)
        self.enter()
        self.assertEqual(self.save(), 1)
        self.edit()
        word(self.u, STOCK + 8, self.get(STOCK))
        word(self.u, STOCK + 12, 1 << 24)
        self.assertEqual(self.save(), 5)
        self.assertEqual(self.writes, [0])


if __name__ == '__main__':
    unittest.main()
