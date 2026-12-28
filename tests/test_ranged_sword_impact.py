"""Execute the full physical projectile receiver hook with both battle sides."""
import struct
import unittest

from unicorn import UC_ARCH_PPC, UC_MODE_32, UC_MODE_BIG_ENDIAN, Uc
from test_phase1 import p, reg, word
import ranged_swords as swords

UNIT, JOB, TABLE, DESCRIPTOR = 0x806A0000, 0x806A0800, 0x806B0000, 0x806A1400


class RangedImpact(unittest.TestCase):
    def test_full_projectile_critical_is_scoped_to_the_current_striker(self):
        u = Uc(UC_ARCH_PPC, UC_MODE_32 | UC_MODE_BIG_ENDIAN)
        u.mem_map(0x80000000, 0x1800000)
        code = swords.ranged_battle()[0]
        for address, value in code.items():
            word(u, address, value)
        site = swords.FULL_PROJECTILE_HIT
        word(u, site, swords.branch(site, swords.FULL_IMPACT_ENTRY, True))
        battle = 0x8032EEFC
        for side in (0, 1):
            for index in range(len(swords.SWORDS)):
                iid = swords.item_id(index)
                item = TABLE + iid * swords.STRIDE
                u.mem_write(item + 14, struct.pack('>H', iid))
                for critical, borrowed, kill, expected in (
                    (1, 0, 0, 1), (1, 0, 1, 1), (0, 0, 0, 0),
                    (0, 0, 1, 0), (1, 1, 0, 0), (8, 0, 0, 0)
                ):
                    word(u, UNIT + 0x210, critical)
                    word(u, UNIT + 0x21C, 3 if kill else critical)
                    u.mem_write(UNIT + 0x179, bytes([borrowed]))
                    for distance, stream, owner, wanted in (
                        (2, battle + 0x8A0, side, expected),
                        (1, battle + 0x8A0, side, 0),
                        (2, battle + 0x8A0, 1 - side, 0),
                        (2, battle + 0x8A0, 2, 0),
                        (2, DESCRIPTOR, side, 0),
                    ):
                        word(u, UNIT + 0x174, owner)
                        word(u, UNIT + 0x1FC, stream)
                        word(u, battle + 0xCA8, distance)
                        word(u, battle + 0x2E0 * side + 0x28C, item)
                        word(u, battle + 0x2E0 * (1 - side) + 0x28C, TABLE)
                        for i, value in ((31, UNIT), (3, JOB), (4, 0), (5, 0), (6, kill)):
                            u.reg_write(reg(i), value)
                        u.emu_start(site, swords.NATIVE_IMPACT, count=45)
                        self.assertEqual(u.reg_read(p.UC_PPC_REG_PC), swords.NATIVE_IMPACT)
                        self.assertEqual(u.reg_read(p.UC_PPC_REG_LR), site + 4)
                        self.assertEqual([u.reg_read(reg(i)) for i in range(3, 7)],
                                         [JOB, wanted, 0, kill])
