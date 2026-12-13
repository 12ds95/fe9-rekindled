"""Build-only prototype tests; do not certify bit30 lifecycle/save semantics."""

import sys, unittest
from test_phase1 import ROOT, machine, word, reg, p, UC_HOOK_CODE

sys.path.insert(0, str(ROOT / "tools"))
import laguz_half_lab as lab


class HalfLabTests(unittest.TestCase):
    def test_guards_and_native_correction_preserve_registers(self):
        words, hooks, preimages, labels = lab.build()
        count = 0
        for name, a, ur, rr, off in lab.ROWS:
            u = machine()
            unit = 0x80600000
            beast = 0x80601000
            human = 0x80602000
            key = 0x80603000
            for addr, w in {**words, **hooks}.items():
                word(u, addr, w)
            word(u, unit + 0x18C, beast)
            word(u, beast + 12, key)

            def resolver(uc, pc, size, data):
                if pc == 0x8000D330:
                    self.assertEqual(uc.reg_read(reg(3)), key)
                    uc.reg_write(reg(3), human)
                    for r in range(4, 13):
                        uc.reg_write(reg(r), 0x55550000 + r)
                    uc.reg_write(p.UC_PPC_REG_CR, 0x12345678)
                    uc.reg_write(p.UC_PPC_REG_PC, uc.reg_read(p.UC_PPC_REG_LR))

            u.hook_add(UC_HOOK_CODE, resolver)
            for marker, formed, band in [
                (False, True, False),
                (True, True, False),
                (True, False, False),
                (True, True, True),
                (False, True, True),
            ]:
                for delta in range(-20, 21):
                    for r in range(32):
                        u.reg_write(reg(r), 0x12340000 + r)
                    u.reg_write(reg(1), 0x81700000)
                    u.reg_write(reg(ur), unit)
                    u.reg_write(reg(rr), 40 + delta)
                    u.reg_write(p.UC_PPC_REG_LR, 0x80005500)
                    u.reg_write(p.UC_PPC_REG_CR, 0xA5A5A5A5)
                    word(u, unit + 0x1A0, (lab.MARKER if marker else 0) | (0x00800000 if band else 0))
                    word(u, unit + 0x1BC, 0x200 if formed else 0)
                    u.mem_write(unit + 0x1A6, b"\x07")
                    u.mem_write(human + off, b"\x1e")
                    u.mem_write(beast + off, bytes([30 + delta]))
                    before = [u.reg_read(reg(r)) for r in range(32)]
                    record = bytes(u.mem_read(unit, 0x280))
                    site = a + 72
                    u.emu_start(site, site + 4, count=1000)
                    expected = before.copy()
                    expected[rr] -= int(delta / 2) if marker and formed and not band else 0
                    old = preimages[site]
                    if old == 0x3C608033:
                        expected[3] = 0x80330000
                    elif old == 0x80010014:
                        expected[0] = int.from_bytes(u.mem_read(0x81700014, 4), "big")
                    elif old == 0x881D01A6:
                        expected[0] = 7
                    self.assertEqual(
                        [u.reg_read(reg(r)) for r in range(32)],
                        expected,
                        (name, marker, formed, band, delta),
                    )
                    self.assertEqual(u.reg_read(p.UC_PPC_REG_CR), 0xA5A5A5A5)
                    self.assertEqual(u.reg_read(p.UC_PPC_REG_LR), 0x80005500)
                    self.assertEqual(bytes(u.mem_read(unit, 0x280)), record)
                    count += 1
        self.assertEqual(count, 1230)

    def test_native_state_changes_clear_only_half_marker(self):
        words, hooks, _, _ = lab.build()
        for site in (0x8003B004, 0x8003B20C):
            u = machine()
            unit = 0x80600000
            for a, w in {**words, **hooks}.items():
                word(u, a, w)
            for flags in [0, 0xFFFFFFFF] + [1 << i for i in range(32)]:
                u.reg_write(reg(31), unit)
                u.reg_write(reg(0), flags)
                u.reg_write(p.UC_PPC_REG_CR, 0xA5A5A5A5)
                u.emu_start(site, site + 4, count=40)
                self.assertEqual(int.from_bytes(u.mem_read(unit + 0x1A0, 4), "big"), flags & ~lab.MARKER)
                self.assertEqual(u.reg_read(p.UC_PPC_REG_CR), 0xA5A5A5A5)

    def test_half_menu_threshold_and_post_toggle_commit(self):
        import json

        words, hooks, _, labels = lab.build()
        blocks, L = lab.active_build(
            json.loads((ROOT / "docs/laguz-menu-layout.json").read_text()),
            half_commit=labels["commit_state"],
        )
        for level in (1, 9, 10, 15, 20):
            for state in (0, 1, 2):
                for gauge in range(21):
                    u = machine()
                    unit = 0x80600000
                    proc = 0x80601000
                    for a, data in blocks.items():
                        u.mem_write(a, data)
                    for a, w in {**words, **hooks}.items():
                        word(u, a, w)
                    word(u, 0x802ED5C8, unit)
                    word(u, unit + 0x1A0, 0x40080001)
                    u.mem_write(unit + 0x19A, bytes([level]))
                    u.mem_write(unit + 0x19C, bytes([gauge]))
                    u.reg_write(reg(3), proc)
                    calls = []

                    def stub(uc, pc, size, data):
                        if pc == 0x80103538:
                            uc.reg_write(reg(3), 1)
                        elif pc == 0x80004E00:
                            uc.reg_write(reg(3), state)
                        elif pc == 0x80072A48:
                            calls.append("animation")
                        elif pc == 0x80072A08:
                            calls.append("toggle")
                            word(uc, unit + 0x1BC, 0x200 if state == 0 else 0)
                            uc.mem_write(unit + 0x19C, bytes([20 if state == 0 else 0]))
                        else:
                            return
                        uc.reg_write(p.UC_PPC_REG_PC, uc.reg_read(p.UC_PPC_REG_LR))

                    u.hook_add(UC_HOOK_CODE, stub)
                    u.emu_start(L["available"], 0x80005500, count=400)
                    expected = (
                        3
                        if state == 2
                        else 0
                        if state == 1 or gauge == 20 or (level >= 10 and gauge >= 10)
                        else 2
                    )
                    self.assertEqual(u.reg_read(reg(3)), expected, (state, gauge, level))
                    if expected:
                        continue
                    u.reg_write(reg(3), proc)
                    u.reg_write(p.UC_PPC_REG_LR, 0x80005500)
                    u.emu_start(L["start"], 0x80005500, count=400)
                    u.reg_write(reg(3), proc)
                    u.reg_write(p.UC_PPC_REG_LR, 0x80005500)
                    u.emu_start(L["commit"], 0x80005500, count=400)
                    self.assertEqual(calls, ["animation", "toggle"])
                    self.assertEqual(u.mem_read(unit + 0x19C, 1)[0], gauge)
                    flags = int.from_bytes(u.mem_read(unit + 0x1A0, 4), "big")
                    self.assertEqual(flags, 0x80001 | (lab.MARKER if state == 0 and gauge < 20 else 0))
