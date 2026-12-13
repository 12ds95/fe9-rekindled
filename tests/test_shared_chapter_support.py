import unittest

from test_phase1 import UC_HOOK_CODE, machine, p, reg, word
import shared_chapter_support as support

IKE, OSCAR, BOYD, MIST, ROLF = (0x802AF5E4 + i * 0x280 for i in range(5))
PERSONS, PAIRS = 0x80501000, 0x80502000
END = 0x80504000
CARD, CURSOR = 0x80600000, 0x80509000


class SharedSupportTests(unittest.TestCase):
    def setUp(self):
        self.uc = machine()
        words, hooks, _ = support.build()
        self.base_enter = hooks.pop(support.BASE_ENTER)
        for a, v in (words | hooks | {support.FLAG: 1}).items():
            word(self.uc, a, v)
        word(self.uc, 0x80364BD4, PERSONS)
        self.uc.hook_add(UC_HOOK_CODE, self.stub_native)
        units = (IKE, OSCAR, BOYD, MIST, ROLF)
        pairs = ((1, 2, 3, 4), (0,), (0,), (0,), (0,))
        cursor = PAIRS
        self.rows = []
        for index, (unit, partners) in enumerate(zip(units, pairs)):
            person = PERSONS + index * 100
            word(self.uc, unit + 0x188, person)
            self.uc.mem_write(unit + 0x1A8, b"\x1c")
            word(self.uc, person + 0x50, cursor)
            word(self.uc, cursor, person)
            word(self.uc, cursor + 4, len(partners))
            self.rows.append(support.STATE + 8 + (cursor - PAIRS) // 8)
            cursor += 8
            for partner in partners:
                word(self.uc, cursor, PERSONS + partner * 100)
                self.uc.mem_write(cursor + 4, bytes((3, 6, 9, 0)))
                cursor += 8
        for army in range(8):
            self.uc.mem_write(support.ARMY + army * 12 + 8, bytes((army,)))
        self.roster(0, (IKE,))
        self.roster(5, (OSCAR, BOYD, MIST, ROLF))

    def stub_native(self, uc, pc, size, data):
        if pc in (
            support.PHASE + 4,
            support.FACTION_TRANSFER + 4,
            support.BASE_INIT,
            0x8010D4FC,
            0x8010D4D0,
            0x800251C4,
            0x80025054,
        ):
            if pc in (support.PHASE + 4, support.FACTION_TRANSFER + 4):
                uc.reg_write(reg(1), uc.reg_read(reg(1)) + 0x10)
            uc.reg_write(p.UC_PPC_REG_PC, uc.reg_read(p.UC_PPC_REG_LR))

    def roster(self, army, units):
        base = support.ARMY + army * 12
        word(self.uc, base, units[0] if units else 0)
        for i, unit in enumerate(units):
            word(self.uc, unit + 0x190, base)
            word(self.uc, unit + 0x184, units[i + 1] if i + 1 < len(units) else 0)

    def call(self, site, *args):
        for i, v in enumerate(args, 3):
            self.uc.reg_write(reg(i), v)
        self.uc.reg_write(p.UC_PPC_REG_LR, END)
        # Sites containing a native call are invoked as they would be by the
        # caller, with the following instruction as the return address.
        end = (
            site + 4
            if site
            in (
                support.MAP_SUPPORT,
                support.GRANT,
                0x8017D7EC,
                0x801DD808,
                0x801E024C,
                0x801E03D0,
                0x801E010C,
            )
            else END
        )
        self.uc.emu_start(site, end, count=100000)
        self.assertEqual(self.uc.reg_read(p.UC_PPC_REG_PC), end)
        return self.uc.reg_read(reg(3))

    def enter_chapter(self, chapter):
        self.uc.mem_write(support.GAME + 0x10, bytes((chapter, 0, 0, 1)))

    def get(self, address):
        return self.uc.mem_read(address, 1)[0]

    def put(self, address, value):
        self.uc.mem_write(address, bytes((value,)))

    def view(self, a=IKE, b=OSCAR, pair=0, reverse=0):
        for register, value in ((29, a), (28, b), (30, pair), (31, reverse)):
            self.uc.reg_write(reg(register), value)
        self.call(support.GRANT, a, pair)

    def test_old_rank_and_ready_state_survive_with_legacy_points(self):
        self.put(IKE + 0x214, 6)
        self.put(OSCAR + 0x214, 6)
        self.assertEqual(self.call(0x8003624C, IKE, 0), 1)
        self.assertEqual(self.call(support.READY, IKE, 0), 1)
        self.assertEqual(self.call(0x8017D7EC, IKE, 0), 2)
        self.view()
        self.assertEqual(self.get(IKE + 0x214), 7)
        self.assertEqual(self.get(OSCAR + 0x214), 7)
        self.assertEqual(self.call(0x8003624C, IKE, 0), 2)
        self.assertEqual(self.call(support.READY, IKE, 0), 0)

    def test_cap_limits_effects_and_all_three_extra_scenes_are_consumed(self):
        self.put(IKE + 0x215, 10)  # Boyd A
        self.put(IKE + 0x216, 7)  # Mist B
        self.assertEqual(self.call(0x80035D14, IKE), 5)
        self.put(self.rows[0] + 1, 12)
        self.put(self.rows[1] + 1, 12)
        for rank in (1, 2, 3):
            self.assertEqual(self.call(support.READY, IKE, 0), 1)
            self.assertEqual(self.call(0x8017D7EC, IKE, 0), rank)
            self.view()
        self.assertEqual(self.call(support.READY, IKE, 0), 0)
        self.assertEqual(self.call(support.READY, OSCAR, 0), 0)
        self.assertEqual(self.get(IKE + 0x214), 0)
        self.assertEqual(self.get(OSCAR + 0x214), 0)
        self.assertEqual(self.call(0x80035D14, IKE), 5)

    def test_chapter_start_end_on_both_rosters_without_duplicate_credit(self):
        self.roster(4, (ROLF,))  # joins after the first action
        self.roster(5, (OSCAR, BOYD, MIST))
        self.enter_chapter(13)
        self.call(support.PHASE, 0x80508000)
        self.assertEqual(self.get(support.STATE + 4), 13)
        self.roster(4, (BOYD,))  # leaves before the clear
        self.roster(5, (OSCAR, MIST, ROLF))
        self.put(MIST + 0x1A8, 0)
        self.call(support.PHASE, 0x80508000)  # a repeat callback cannot update the snapshot
        self.call(support.MAP_SUPPORT, support.ARMY)
        self.assertEqual(self.get(self.rows[0] + 1), 0)
        self.enter_chapter(14)
        self.call(self.base_enter, 0x80508000)
        self.assertEqual([self.get(self.rows[0] + i) for i in range(1, 5)], [2, 0, 0, 0])
        self.assertEqual(self.get(self.rows[1] + 1), 2)
        self.assertEqual(self.get(IKE + 0x214), 0)
        self.call(self.base_enter, 0x80508000)
        self.call(support.MAP_SUPPORT, support.ARMY)
        self.call(support.PHASE, 0x80508000)
        self.call(support.MAP_SUPPORT, support.ARMY)
        self.assertEqual(self.get(self.rows[0] + 1), 2)
        self.assertEqual(self.get(support.STATE + 4), 14)

    def test_old_card_load_resets_extra_data_and_both_formats_roundtrip(self):
        for write, read, base, size in (
            (0x801DD808, 0x801E024C, CARD + 0xB8, 0x4000),
            (0x801E03D0, 0x801E010C, CARD, 0xA000),
        ):
            with self.subTest(write=hex(write)):
                word(self.uc, CARD + 0x4C, size)
                word(self.uc, CURSOR, base)
                word(self.uc, CURSOR + 4, base + 0x1039)
                self.uc.reg_write(reg(31), CARD)
                self.put(self.rows[0] + 1, 0xCA)
                self.call(write, 0, CURSOR)
                self.assertEqual(bytes(self.uc.mem_read(base + 0x1039, 4)), b"SUP1")
                self.put(self.rows[0] + 1, 0)
                self.call(read, 0, CURSOR)
                self.assertEqual(self.get(self.rows[0] + 1), 0xCA)
                self.uc.mem_write(base + 0x1039, bytes(4))
                self.call(read, 0, CURSOR)
                self.assertEqual(self.get(self.rows[0] + 1), 0)

    def test_midchapter_departure_still_excludes_a_returning_unit(self):
        self.enter_chapter(13)
        self.call(support.PHASE, 0x80508000)
        self.call(support.FACTION_TRANSFER, OSCAR, 4)
        self.call(support.FACTION_TRANSFER, OSCAR, 5)
        self.enter_chapter(14)
        self.call(support.MAP_SUPPORT, support.ARMY)
        self.assertEqual(self.get(self.rows[0] + 1), 0)
        self.assertEqual(self.get(self.rows[1] + 1), 0)

    def test_shared_credit_covers_each_deployed_and_reserve_combination(self):
        for chapter, (deployed, reserve) in enumerate(
            (((IKE, OSCAR), ()), ((IKE,), (OSCAR,)), ((), (IKE, OSCAR))), 13
        ):
            with self.subTest(chapter=chapter, deployed=deployed, reserve=reserve):
                self.roster(0, deployed)
                self.roster(5, reserve)
                self.enter_chapter(chapter)
                self.call(support.PHASE, 0x80508000)
                self.enter_chapter(chapter + 1)
                self.call(support.MAP_SUPPORT, support.ARMY)
                self.assertEqual(self.get(self.rows[0] + 1), chapter - 11)
                self.assertEqual(self.get(self.rows[1] + 1), chapter - 11)

    def test_multimap_chapters_credit_once(self):
        for start, continuation, following in ((18, 18, 19), (28, 29, 30), (29, 29, 30)):
            with self.subTest(start=start, continuation=continuation):
                self.put(support.STATE + 4, 0)
                self.put(self.rows[0] + 1, 0)
                self.enter_chapter(start)
                self.call(support.PHASE, 0x80508000)
                self.enter_chapter(continuation)
                self.call(self.base_enter, 0x80508000)
                self.call(support.MAP_SUPPORT, support.ARMY)
                self.call(support.PHASE, 0x80508000)
                self.assertEqual(self.get(support.STATE + 4), start)
                self.assertEqual(self.get(self.rows[0] + 1), 0)
                self.enter_chapter(following)
                self.call(self.base_enter, 0x80508000)
                self.call(support.MAP_SUPPORT, support.ARMY)
                self.assertEqual(self.get(self.rows[0] + 1), 2)

    def test_stale_chapter_is_not_awarded(self):
        self.enter_chapter(13)
        self.call(support.PHASE, 0x80508000)
        self.enter_chapter(25)
        self.call(self.base_enter, 0x80508000)
        self.call(support.MAP_SUPPORT, support.ARMY)
        self.assertEqual(self.get(self.rows[0] + 1), 0)

    def test_pending_old_save_unlocks_in_base_at_full_effective_cap(self):
        self.put(IKE + 0x215, 10)
        self.put(IKE + 0x216, 7)
        self.put(self.rows[0] + 1, 3)  # two completed chapters
        self.put(self.rows[1] + 1, 3)
        self.enter_chapter(13)
        self.call(support.PHASE, 0x80508000)
        self.assertEqual(self.call(support.READY, IKE, 0), 0)
        self.enter_chapter(14)
        self.call(self.base_enter, 0x80508000)
        self.assertEqual(self.call(support.READY, IKE, 0), 1)
        self.view()
        self.assertEqual(self.get(self.rows[0] + 1), 0x44)
        self.assertEqual(self.get(self.rows[1] + 1), 0x44)
        self.assertEqual(self.call(support.READY, IKE, 0), 0)
        self.assertEqual(self.call(0x80035D14, IKE), 5)


if __name__ == "__main__":
    unittest.main()
