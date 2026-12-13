import struct
import unittest

import laguz_half_gauge as half_gauge
import laguz_weak_counter as counter
from laguz_charm_bundle_lab import bundle
from laguz_charm_core_lab import build_beast_eligibility
from laguz_half_lab import MARKER
from test_phase1 import UC_HOOK_CODE, machine, p, reg, word


CONTEXT, JOB, STOP = 0x80600000, 0x80601000, 0x80005500
DEFENDER = CONTEXT + counter.DEFENDER


class LaguzCombatTests(unittest.TestCase):
    def setUp(self):
        self.u = machine()
        for patch in (counter, half_gauge):
            for mapping in patch.build()[:2]:
                for address, value in mapping.items():
                    word(self.u, address, value)
            word(self.u, patch.FLAG, 1)
        for address, value in build_beast_eligibility(counter.BEAST_IDENTITY).items():
            word(self.u, address, value)
        self.u.mem_write(JOB + 0x38, struct.pack(">H", 92))
        word(self.u, DEFENDER + 0x18C, JOB)
        word(self.u, DEFENDER + counter.SKILLS, 0x300)
        self.permanent = False
        self.stub(counter.PERMANENT_FORM, lambda: int(self.permanent))

    def stub(self, address, result):
        def run(uc, _address, _size, _data):
            uc.reg_write(reg(3), result())
            uc.reg_write(p.UC_PPC_REG_PC, uc.reg_read(p.UC_PPC_REG_LR))

        self.u.hook_add(UC_HOOK_CODE, run, begin=address, end=address)

    def execute(self, start, stop=STOP, **registers):
        for name, value in registers.items():
            self.u.reg_write(reg(int(name[1:])), value)
        self.u.reg_write(p.UC_PPC_REG_LR, STOP)
        self.u.emu_start(start, stop, count=2000)
        self.assertEqual(self.u.reg_read(p.UC_PPC_REG_PC), stop)
        return self.u.reg_read(reg(3))

    def test_prepare_zeros_only_defender_battle_procs(self):
        retained = (3, 8, 9, 14, 28, 37, 81, 96, 99)
        known = tuple(set(counter.COMBAT_SKILLS) | set(retained) | {67, 70, 98})

        def bitmap(skills):
            return struct.pack(
                ">IIII", *(sum(1 << (sid % 32) for sid in skills if sid // 32 == i) for i in range(4))
            )

        self.u.mem_write(CONTEXT + counter.SKILLS, bitmap(known))
        for gauge, flags, permanent, enabled, expected in (
            (0, 0, False, 1, retained),
            (0, MARKER, False, 1, retained),
            (1, MARKER, False, 1, known),
            (0, 0, True, 1, known),
            (0, 0, False, 0, known),
        ):
            with self.subTest(gauge=gauge, flags=flags, permanent=permanent, enabled=enabled):
                self.permanent = permanent
                word(self.u, counter.FLAG, enabled)
                word(self.u, DEFENDER + 0x1A0, flags)
                self.u.mem_write(DEFENDER + counter.GAUGE, bytes([gauge]))
                self.u.mem_write(DEFENDER + counter.SKILLS, bitmap(known))
                self.execute(counter.PREPARE_SKILLS, counter.PREPARE_SKILLS + 4, r30=CONTEXT)
                self.assertEqual(self.u.mem_read(DEFENDER + counter.SKILLS, 16), bitmap(expected))
                self.assertEqual(self.u.mem_read(CONTEXT + counter.SKILLS, 16), bitmap(known))

    def test_crit_forecast_and_strike_follow_the_same_rule(self):
        rolls = []

        def roll_hit():
            rolls.append(self.u.reg_read(reg(3)))
            return rolls[-1] != 0

        self.stub(counter.ROLL_HIT, roll_hit)
        self.stub(counter.ROLL_STRIKE, lambda: 0x51)
        self.u.mem_write(DEFENDER + counter.HIT, struct.pack(">h", 75))
        self.u.mem_write(DEFENDER + counter.CRITICAL, struct.pack(">h", 95))
        self.u.mem_write(DEFENDER + counter.GUARANTEED_CRITICAL, b"\x01")
        self.execute(
            counter.CLAMP_DEFENDER_RATES, counter.CLAMP_DEFENDER_RATES + 4, r3=DEFENDER, r30=DEFENDER
        )
        self.assertEqual(self.u.mem_read(DEFENDER + counter.HIT, 2), b"\x00\x4b")
        self.assertEqual(self.u.mem_read(DEFENDER + counter.CRITICAL, 2), b"\x00\x00")
        self.assertEqual(self.u.mem_read(DEFENDER + counter.GUARANTEED_CRITICAL, 1), b"\x00")

        self.u.mem_write(counter.BATTLE_SCRIPT + 0x60, b"\x01")
        for script, hit, expected in ((0, 75, 0x50), (0, 0, 0x52), (2, 0, 0x50), (4, 75, 0x52)):
            self.u.mem_write(counter.BATTLE_SCRIPT + 1, bytes([script]))
            self.u.mem_write(DEFENDER + counter.HIT, struct.pack(">h", hit))
            self.assertEqual(
                self.execute(
                    counter.STRIKE_RESULT, counter.STRIKE_RESULT + 4, r3=DEFENDER, r29=CONTEXT, r30=DEFENDER
                ),
                expected,
            )
        self.assertEqual(rolls, [75, 0])
        self.assertEqual(
            self.execute(
                counter.STRIKE_RESULT, counter.STRIKE_RESULT + 4, r3=CONTEXT, r29=CONTEXT, r30=CONTEXT
            ),
            0x51,
        )
        self.u.mem_write(DEFENDER + counter.GAUGE, b"\x01")
        self.assertEqual(
            self.execute(
                counter.STRIKE_RESULT, counter.STRIKE_RESULT + 4, r3=DEFENDER, r29=CONTEXT, r30=DEFENDER
            ),
            0x51,
        )

    def test_ai_counter_damage_matches_preview_and_actual_hit(self):
        words, hooks, _, entries = bundle(190)
        ai_words, ai_hooks, _ = counter.build_ai_damage(entries["damage"])
        for patch in (words, ai_words, ai_hooks):
            for address, value in patch.items():
                word(self.u, address, value)
        for site in (0x8002F370, 0x801A3CC8):
            word(self.u, site, hooks[site])
        for gauge, normal_damage, expected in ((0, 9, 4), (0, 1, 0), (0, 0, 0), (1, 9, 9)):
            with self.subTest(gauge=gauge, damage=normal_damage):
                self.u.mem_write(DEFENDER + counter.GAUGE, bytes([gauge]))
                self.execute(0x8002F370, 0x8002F374, r31=CONTEXT, r3=normal_damage, r0=0)
                self.assertEqual(self.u.reg_read(reg(7)), expected)
                self.u.mem_write(DEFENDER + 0x2AA, struct.pack(">h", normal_damage))
                self.execute(0x801A3CC8, 0x801A3CCC, r29=CONTEXT, r31=DEFENDER, r30=CONTEXT)
                self.assertEqual(self.u.mem_read(DEFENDER + 0x2AA, 2), struct.pack(">h", expected))
                for site, damage_register in ((0x800F462C, 31), (0x800F4C28, 27)):
                    self.execute(
                        site,
                        site + 4,
                        r29=CONTEXT,
                        r30=DEFENDER,
                        r4=1,
                        **{f"r{damage_register}": normal_damage},
                    )
                    self.assertEqual(self.u.reg_read(reg(damage_register)), expected)
                    self.assertEqual(self.u.reg_read(reg(4)), 1)

    def test_half_only_drains_in_battle_and_full_still_drains_two_per_turn(self):
        for skills, flags, permanent, enabled, start, after_turn, after_battle in (
            (0x300, MARKER, False, 1, 7, 7, 6),
            (0x300, 0, False, 1, 7, 5, 4),
            (0x300, MARKER, False, 0, 7, 5, 4),
            (0x100, MARKER, False, 1, 7, 12, 14),
            (0x300, 0, True, 1, 7, 7, 7),
            (0x700, 0, False, 1, 7, 7, 7),
            (0x300, MARKER, False, 1, 2, 2, 1),
            (0x300, MARKER, False, 1, 1, 1, 0),
        ):
            with self.subTest(skills=skills, flags=flags, enabled=enabled, start=start):
                self.permanent = permanent
                word(self.u, half_gauge.FLAG, enabled)
                word(self.u, DEFENDER + counter.SKILLS, skills)
                word(self.u, DEFENDER + 0x1A0, flags)
                gauge = DEFENDER + counter.GAUGE
                self.u.mem_write(gauge, bytes([start]))
                self.assertEqual(self.execute(0x8003B24C, r3=DEFENDER), int(after_turn == 0))
                self.assertEqual(self.u.mem_read(gauge, 1), bytes([after_turn]))
                self.assertEqual(self.execute(0x8003B328, r3=DEFENDER), int(after_battle == 0))
                self.assertEqual(self.u.mem_read(gauge, 1), bytes([after_battle]))
