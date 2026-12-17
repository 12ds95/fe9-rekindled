"""Exercise both native eyelid render paths with and without mirroring."""

import sys
import unittest

from test_phase1 import ROOT, machine, p, reg, rom, word

sys.path.insert(0, str(ROOT / "tools"))
import marcia_blink as blink


class Blink(unittest.TestCase):
    def install(self, u, on):
        code, hooks, pre = blink.extension()
        for a, v in pre.items():
            self.assertEqual(rom.u32(a), v)
        for a, v in (code | hooks | {blink.FLAG: int(on)}).items():
            word(u, a, v)

    def test_geometry(self):
        hdr, pixels = 0x80700000, 0x80701000
        for on in (True, False):
            # Cold boots must not share translated blocks across ON and OFF.
            u = machine()
            word(u, hdr + 8, pixels)
            self.install(u, on)
            for site, load, rd in blink.SITES:
                for flip in (0x82, 0x83):
                    for width, height, sig in (
                        (16, 16, blink.SMALL),
                        (16, 16, blink.LARGE),
                        (16, 16, 0x91956E7F),
                        (16, 16, 0x9D959D95),
                        (24, 16, blink.LARGE),
                        (16, 8, blink.SMALL),
                        (16, 16, 0),
                    ):
                        with self.subTest(
                            on=on,
                            site=hex(site),
                            flip=flip,
                            sig=hex(sig),
                            width=width,
                            height=height,
                        ):
                            word(u, hdr, (height << 16) | width)
                            u.mem_write(pixels - 4, bytes([137]) * 264)
                            word(u, pixels + 128, sig)
                            original = bytearray(u.mem_read(pixels - 4, 264))
                            u.reg_write(reg(3), hdr)
                            u.reg_write(reg(0), flip)
                            u.emu_start(site, load + 4, count=80)
                            self.assertEqual(u.reg_read(p.UC_PPC_REG_PC), load + 4)
                            match = (
                                on
                                and width == height == 16
                                and sig in (blink.SMALL, blink.LARGE)
                            )
                            self.assertEqual(
                                u.reg_read(reg(rd)), 18 if match else height
                            )
                            self.assertEqual(u.reg_read(reg(0)), flip & 1)
                            self.assertEqual(
                                bool(u.reg_read(p.UC_PPC_REG_CR) & 0x20000000),
                                not flip & 1,
                            )
                            self.assertEqual(u.reg_read(reg(3)), hdr)
                            if match:
                                for off, value in zip(
                                    blink.OFFSETS, blink.LASH[sig], strict=True
                                ):
                                    original[off + 4 : off + 8] = value.to_bytes(
                                        4, "big"
                                    )
                            self.assertEqual(u.mem_read(pixels - 4, 264), original)
                            self.assertEqual(
                                int.from_bytes(u.mem_read(pixels + 128, 4), "big"), sig
                            )

    def test_depth_and_uv(self):
        for on in (True, False):
            u = machine()
            u.reg_write(p.UC_PPC_REG_MSR, 0x2000)
            u.reg_write(reg(2), 0x8036E520)
            word(u, 0x8036C7A0 - 0x7C60, 0x80702000)
            self.install(u, on)
            for rd, depth, calls in [
                (30, 0x80079490, (0x80079558, 0x8007960C)),
                (29, 0x8007A05C, (0x8007A140, 0x8007A210)),
            ]:
                for height in (16, 18, 24, 32):
                    u.reg_write(reg(rd), height)
                    word(u, 0x80702028, 0x40000000)
                    u.emu_start(depth, 0x8000A218, count=24)
                    self.assertEqual(u.reg_read(p.UC_PPC_REG_PC), 0x8000A218)
                    active = on and height == 18
                    self.assertEqual(
                        int.from_bytes(u.mem_read(0x80702028, 4), "big"),
                        0x3F800000 if active else 0x40000000,
                    )
                    for site in calls:
                        u.reg_write(p.UC_PPC_REG_FPR4, 0)
                        u.emu_start(site, 0x80007818, count=16)
                        self.assertEqual(u.reg_read(p.UC_PPC_REG_PC), 0x80007818)
                        self.assertEqual(
                            u.reg_read(p.UC_PPC_REG_FPR4),
                            0x4030000000000000 if active else 0,
                        )

    def test_shake_cleanup_and_old_states(self):
        camera, proc = 0x802C83C8, 0x80700000
        defs, enabled = {}, []
        blink.add(defs, enabled, rom)
        self.assertEqual(enabled, [blink.GROUP + " ON"])
        for name, rows in defs.items():
            u = machine()
            u.reg_write(p.UC_PPC_REG_MSR, 0x2000)
            word(u, proc + 0x44, camera)
            word(u, 0x800055E0, 1)  # Prewarm marker, SDK still needs a zero length.

            def patch():
                for line in rows:
                    a, _, v, old = line.split(":")
                    if int.from_bytes(u.mem_read(int(a, 16), 4), "big") == int(old, 16):
                        word(u, int(a, 16), int(v, 16))

            def shake_end():
                u.reg_write(reg(3), proc)
                u.emu_start(0x8018AB30, 0x80005500, count=32)
                return bytes(u.mem_read(camera + 0x58, 12))

            for addr, words in blink.LEGACY.items():
                for j, value in enumerate(words):
                    word(u, addr + 4 * j, value)
            bad = shake_end()
            self.assertEqual(bad.hex(), "f2c9b7c5bbbbc5c7b7c9fcfc")
            patch()
            self.assertEqual(u.mem_read(0x800055E4, 4), bytes(4))
            self.assertEqual(u.mem_read(camera + 0x58, 12), bytes(12))
            for addr, expected, _ in blink.recovery(rom):
                self.assertEqual(int.from_bytes(u.mem_read(addr, 4), "big"), expected)
            self.install(u, name.endswith(" ON"))
            moving = bytes.fromhex("3d051eb8000000003c851eb8")
            u.mem_write(camera + 0x58, moving)
            patch()
            self.assertEqual(u.mem_read(camera + 0x58, 12), moving)
            for addr, expected in blink.extension()[1].items():
                self.assertEqual(int.from_bytes(u.mem_read(addr, 4), "big"), expected)
            self.assertEqual(shake_end(), bytes(12))

    def test_reservation_and_caller(self):
        import support_replay
        import tactical_disarm_image

        body, hooks, pre = blink.extension()
        self.assertEqual(set(hooks), set(pre))
        self.assertGreaterEqual(min(body), support_replay.TABLE_END)
        self.assertLess(max(body), tactical_disarm_image.TACTICAL_TABLE)
        self.assertEqual(rom.u32(0x800033C0), 0x80BD0004)
        for site, _, _ in blink.SITES:
            self.assertEqual(rom.u32(site), blink.FLIP)
