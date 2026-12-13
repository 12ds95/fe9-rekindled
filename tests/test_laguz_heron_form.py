"""Exercise the actual Tactical menu, transform commit and save-load gates."""

import unittest
from struct import pack, unpack

from build_playtest_bundle import groups
from laguz_half_lab import MARKER, build as half
from laguz_heron_form import (
    BEAST_JOBS,
    CHANT_ACTION,
    DEMI_DENIED,
    DEMI_BAND,
    DEMI_RESTRICTION,
    FLAG,
    FLAGS,
    HUMAN_JOBS,
    JOB,
    JOB_ID,
    LOAD_FLAGS,
    MANUAL_PREIMAGES,
    PERSON,
    PERSON_ID,
    REYSON,
)
from laguz_menu_preview import VT
from tactical_disarm_image import candidate
from test_phase1 import ROOT, UC_HOOK_CODE, machine, p, reg, word

UNIT, CLASS = 0x80600000, 0x80601000
PERSON_ROW = 0x80602000
ITEM = 0x80603000
CONTEXT, PENDING = 0x802ED5C8, 0x80005060
DONE = 0x80005500
OTHER_FLAGS = 0x00080001


class HeronFormTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        image = candidate(swords=True, knives=True)[0]["independent"]
        cls.words = image["dependencies"] | image["code"] | image["behavior_hooks"]
        cls.commit_state = half()[3]["commit_state"]

    def setUp(self):
        self.u = machine()
        for address, value in self.words.items():
            word(self.u, address, value)
        word(self.u, CONTEXT, UNIT)
        word(self.u, UNIT + JOB, CLASS)
        word(self.u, UNIT + PERSON, PERSON_ROW)

        def stub(uc, address, size, data):
            if address == 0x80103538:
                skill = uc.reg_read(reg(4))
                self.assertIn(skill, (8, 9))
                result = bool(self.integer(UNIT + 0x1BC) & (1 << skill))
            elif address == 0x80004E00:
                result = int(bool(self.integer(UNIT + 0x1BC) & 0x200))
            else:
                return
            uc.reg_write(reg(3), int(result))
            uc.reg_write(p.UC_PPC_REG_PC, uc.reg_read(p.UC_PPC_REG_LR))

        self.u.hook_add(UC_HOOK_CODE, stub)

    def integer(self, address):
        return unpack(">I", self.u.mem_read(address, 4))[0]

    def call(self, address, *, end=DONE, **registers):
        for name, value in registers.items():
            self.u.reg_write(reg(int(name[1:])), value)
        self.u.reg_write(p.UC_PPC_REG_LR, DONE)
        self.u.emu_start(address, end, count=300)
        self.assertEqual(self.u.reg_read(p.UC_PPC_REG_PC), end)
        return self.u.reg_read(reg(3))

    def set_form(self, job, beast, level, gauge):
        self.u.mem_write(CLASS + JOB_ID, pack(">H", job))
        word(self.u, UNIT + 0x1BC, 0x300 if beast else 0x100)
        self.u.mem_write(UNIT + 0x19A, bytes((level, 0, gauge)))
        word(self.u, PENDING, 0)

    def menu(self, slot):
        return self.call(self.integer(VT + slot * 4))

    def label(self):
        text = self.u.mem_read(self.menu(3), 8).split(b"\0")[0]
        return text.decode("shift_jis")

    def test_onframe_seeds_manual_code_only_before_activation(self):
        definitions, _ = groups((ROOT / "patches/tactical/GFEJ01.ini").read_text())
        manual = definitions["$FE09 - Laguz manual transformation"]
        for site, expected in MANUAL_PREIMAGES.items():
            prefix = f"0x{site:08X}:dword:"
            self.assertEqual(
                [line for line in manual if line.startswith(prefix)],
                [f"{prefix}0x{expected:08X}:0x00000000"],
            )
            self.assertNotEqual(self.words[site], expected)

    def test_heron_menu_never_offers_half_but_preserves_full_and_revert(self):
        for job in (*HUMAN_JOBS, *BEAST_JOBS):
            beast = job in BEAST_JOBS
            for level in (9, 10, 20):
                for gauge in (0, 9, 10, 19, 20):
                    with self.subTest(job=job, level=level, gauge=gauge):
                        self.set_form(job, beast, level, gauge)
                        available = beast or gauge == 20
                        self.assertEqual(self.label(), "解除" if beast else "化身")
                        self.assertEqual(self.menu(8), 0 if available else 2)
                        self.assertEqual(self.menu(11), 5 if available else 0)
                        self.assertEqual(self.integer(PENDING), UNIT if available else 0)

    def test_nearby_non_heron_job_ids_keep_the_original_half_threshold(self):
        for job in (79, 85, 89):
            for level, gauge, result in ((9, 10, 2), (10, 9, 2), (10, 10, 0), (20, 19, 0)):
                with self.subTest(job=job, level=level, gauge=gauge):
                    self.set_form(job, False, level, gauge)
                    self.assertEqual(self.label(), "半化身")
                    self.assertEqual(self.menu(8), result)

    def test_commit_cannot_mark_herons_and_keeps_the_gauge(self):
        for job in (98, *BEAST_JOBS, 102):
            for gauge in (9, 10, 19, 20):
                with self.subTest(job=job, gauge=gauge):
                    self.set_form(job, True, 20, 0)
                    word(self.u, UNIT + FLAGS, MARKER | OTHER_FLAGS)
                    self.call(self.commit_state, r3=UNIT, r0=gauge)
                    mark = MARKER if job not in BEAST_JOBS and 10 <= gauge < 20 else 0
                    self.assertEqual(self.integer(UNIT + FLAGS), mark | OTHER_FLAGS)
                    self.assertEqual(self.u.mem_read(UNIT + 0x19C, 1)[0], gauge)

    def test_older_heron_load_clears_only_the_half_marker(self):
        for job in (98, *BEAST_JOBS, 102):
            for flags in (OTHER_FLAGS, MARKER | OTHER_FLAGS):
                with self.subTest(job=job, flags=flags):
                    self.set_form(job, True, 20, 14)
                    word(self.u, UNIT + FLAGS, flags)
                    before = bytes(self.u.mem_read(UNIT, 0x280))
                    self.call(LOAD_FLAGS, end=LOAD_FLAGS + 4, r3=99, r30=UNIT, r31=79)
                    expected = bytearray(before)
                    expected[FLAGS : FLAGS + 4] = pack(
                        ">I", flags & ~MARKER if job in BEAST_JOBS else flags
                    )
                    self.assertEqual(bytes(self.u.mem_read(UNIT, 0x280)), expected)
                    self.assertEqual(self.u.reg_read(reg(3)), 99)
                    self.assertEqual(self.u.reg_read(reg(4)), 79)

    def test_reyson_switch_unlocks_standard_half_threshold_and_save_marker(self):
        self.u.mem_write(PERSON_ROW + PERSON_ID, pack(">H", REYSON))
        for enabled in (0, 1):
            word(self.u, FLAG, enabled)
            for level, gauge in ((9, 10), (10, 9), (10, 10), (20, 19), (9, 20)):
                with self.subTest(enabled=enabled, level=level, gauge=gauge):
                    self.set_form(HUMAN_JOBS[0], False, level, gauge)
                    self.assertEqual(self.label(), "半化身" if enabled and gauge < 20 else "化身")
                    allowed = gauge == 20 or enabled and level >= 10 and gauge >= 10
                    self.assertEqual(self.menu(8), 0 if allowed else 2)
                    self.assertEqual(self.menu(11), 5 if allowed else 0)
                    self.set_form(BEAST_JOBS[0], True, level, 0)
                    word(self.u, UNIT + FLAGS, OTHER_FLAGS)
                    self.call(self.commit_state, r3=UNIT, r0=gauge)
                    expected = OTHER_FLAGS | (MARKER if enabled and 10 <= gauge < 20 else 0)
                    self.assertEqual(self.integer(UNIT + FLAGS), expected)
                    self.call(LOAD_FLAGS, end=LOAD_FLAGS + 4, r30=UNIT)
                    self.assertEqual(self.integer(UNIT + FLAGS), expected)

    def test_half_chant_uses_native_single_target_and_four_neighbor_collector(self):
        for site in (0x80029050, 0x800290B8, 0x80029120, 0x8002918C):
            self.assertNotIn(site, self.words)
        for enabled, identity, beast, half_state, action in (
            (1, REYSON, True, True, 0x12),
            (0, REYSON, True, True, 0x2B),
            (1, REYSON + 1, True, True, 0x2B),
            (1, REYSON, False, False, 0x12),
            (1, REYSON, True, False, 0x2B),
        ):
            with self.subTest(enabled=enabled, identity=identity, beast=beast, half_state=half_state):
                word(self.u, FLAG, enabled)
                self.u.mem_write(PERSON_ROW + PERSON_ID, pack(">H", identity))
                self.set_form(BEAST_JOBS[0] if beast else HUMAN_JOBS[0], beast, 10, 15)
                word(self.u, UNIT + FLAGS, MARKER if half_state else 0)
                self.assertEqual(self.call(CHANT_ACTION), 5)
                self.assertEqual(self.u.mem_read(CONTEXT + 8, 1), bytes([action]))

    def test_only_equipped_demi_band_makes_heron_galdr_single_target(self):
        for job in BEAST_JOBS:
            self.set_form(job, True, 10, 20)
            for iid, equipped in ((DEMI_BAND, True), (DEMI_BAND, False), (186, True), (198, True)):
                with self.subTest(job=job, iid=iid, equipped=equipped):
                    self.u.mem_write(ITEM + 14, pack(">H", iid))
                    self.u.mem_write(UNIT + 0x1EC, pack(">IBBH", ITEM, 1, 0x80 if equipped else 0, 0))
                    self.assertEqual(self.call(CHANT_ACTION), 5)
                    action = 0x12 if iid == DEMI_BAND and equipped else 0x2B
                    self.assertEqual(self.u.mem_read(CONTEXT + 8, 1), bytes([action]))

    def test_demi_band_rejected_for_both_heron_forms_only(self):
        for job in (85, *HUMAN_JOBS, 89, 98, *BEAST_JOBS, 102):
            self.set_form(job, job in BEAST_JOBS, 10, 20)
            for iid in (DEMI_BAND, 186):
                with self.subTest(job=job, iid=iid):
                    self.u.mem_write(ITEM + 14, pack(">H", iid))
                    denied = iid == DEMI_BAND and job in (*HUMAN_JOBS, *BEAST_JOBS)
                    end = DEMI_DENIED + 4 if denied else DEMI_RESTRICTION + 4
                    r3 = self.call(DEMI_RESTRICTION, end=end, r30=UNIT, r31=ITEM)
                    self.assertEqual(r3, 0 if denied else UNIT + 0x1BC)
