"""Exercise both native eyelid render paths with and without mirroring."""

import sys
import unittest

from test_phase1 import ROOT, machine, p, reg, rom, word

sys.path.insert(0, str(ROOT / "tools"))
import marcia_blink as blink


class Blink(unittest.TestCase):
    def test_geometry(self):
        hdr, pixels = 0x80700000, 0x80701000
        for on in (True, False):
            # Cold boots must not share translated blocks across ON and OFF.
            u = machine()
            word(u, hdr + 8, pixels)
            for addr, pair in blink.words(rom).items():
                word(u, addr, pair[int(on)])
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
                            u.emu_start(site, load + 4, count=64)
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
            for addr, pair in blink.words(rom).items():
                word(u, addr, pair[int(on)])
            for rd, depth, calls in [
                (30, 0x80079490, (0x80079558, 0x8007960C)),
                (29, 0x8007A05C, (0x8007A140, 0x8007A210)),
            ]:
                for height in (16, 18, 24, 32):
                    u.reg_write(reg(rd), height)
                    word(u, 0x80702028, 0x40000000)
                    u.emu_start(depth, 0x8000A218, count=16)
                    self.assertEqual(u.reg_read(p.UC_PPC_REG_PC), 0x8000A218)
                    active = on and height == 18
                    self.assertEqual(
                        int.from_bytes(u.mem_read(0x80702028, 4), "big"),
                        0x3F800000 if active else 0x40000000,
                    )
                    for site in calls:
                        u.reg_write(p.UC_PPC_REG_FPR4, 0)
                        u.emu_start(site, 0x80007818, count=8)
                        self.assertEqual(u.reg_read(p.UC_PPC_REG_PC), 0x80007818)
                        self.assertEqual(
                            u.reg_read(p.UC_PPC_REG_FPR4),
                            0x4030000000000000 if active else 0,
                        )
