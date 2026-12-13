import struct
import unittest

import laguz_human_counter as counter
from laguz_weak_counter import BEAST_IDENTITY
from laguz_charm_core_lab import build_beast_eligibility
from test_phase1 import UC_HOOK_CODE, machine, p, reg, word


ACTOR, JOB, TABLE, WEAPON = 0x80600000, 0x80601000, 0x80604000, 0x80608000
DEFENDER = counter.BATTLE + counter.DEFENDER
CLAW = TABLE + (counter.CAT_CLAW_ID - 1) * counter.ITEM_SIZE


class LaguzHumanCounterTests(unittest.TestCase):
    def setUp(self):
        self.u = machine()
        self.u.reg_write(p.UC_PPC_REG_MSR, 0x2000)
        for mapping in counter.build()[:2]:
            for address, value in mapping.items():
                word(self.u, address, value)
        for address, value in (
            (counter.FLAG, 1),
            (0x80364BE4, TABLE),
            (DEFENDER + counter.UNIT, ACTOR),
            (ACTOR + counter.JOB, JOB),
            (ACTOR + counter.SKILLS, 0x100),
            (counter.BATTLE + counter.WEAPON, WEAPON),
            (counter.BATTLE + counter.UNIT, ACTOR + 0x280),
            (counter.BATTLE + counter.DISTANCE, 1),
        ):
            word(self.u, address, value)
        self.u.mem_write(JOB + 0x38, struct.pack(">H", 79))
        self.u.mem_write(CLAW + 14, struct.pack(">H", counter.CAT_CLAW_ID))
        self.u.mem_write(CLAW + 0x18, bytes((46, 8, 90, 0, 0, 1, 1)))
        word(self.u, CLAW + 0x38, 0x300)
        self.stub(counter.VALIDATE_WEAPONS)
        self.stub(counter.NATIVE_ACTION)
        self.stub(counter.SHOVE_MOTION)
        self.contact_key = False
        self.stub(counter.ANIM_KEY, lambda: int(self.contact_key))
        self.round_result = 0x50
        self.stub(0x8009562C, lambda: self.round_result)

    def stub(self, target, result=None):
        def native(uc, _address, _size, _data):
            if result is not None:
                uc.reg_write(reg(3), result())
            uc.reg_write(p.UC_PPC_REG_PC, uc.reg_read(p.UC_PPC_REG_LR))

        self.u.hook_add(UC_HOOK_CODE, native, begin=target, end=target)

    def execute(self, site, **registers):
        for index, value in registers.items():
            self.u.reg_write(reg(int(index[1:])), value)
        self.u.emu_start(site, site + 4, count=500)
        self.assertEqual(self.u.reg_read(p.UC_PPC_REG_PC), site + 4)

    def value(self, at):
        return int.from_bytes(self.u.mem_read(at, 4), "big")

    def prepare(self, site=counter.PREPARE_DEFENDER[0]):
        self.execute(site, r3=DEFENDER, r4=counter.BATTLE)

    def test_only_adjacent_combat_capable_human_defenders_get_a_virtual_strike(self):
        for job, form, distance, enabled, no_counter, expected in (
            (79, 0x100, 1, 1, 0, True),
            (77, 0x100, 1, 1, 0, True),
            (85, 0x100, 1, 1, 0, True),
            (82, 0x100, 1, 1, 0, True),
            (86, 0x100, 1, 1, 0, False),
            (79, 0x300, 1, 1, 0, False),
            (79, 0x100, 2, 1, 0, False),
            (79, 0x100, 1, 0, 0, False),
            (79, 0x100, 1, 1, 0x400, False),
        ):
            with self.subTest(job=job, form=form, distance=distance, enabled=enabled, blocked=no_counter):
                self.u.mem_write(JOB + 0x38, struct.pack(">H", job))
                word(self.u, ACTOR + counter.SKILLS, form | 0x2000)
                word(self.u, counter.BATTLE + counter.DISTANCE, distance)
                word(self.u, counter.FLAG, enabled)
                word(self.u, WEAPON + 0x3C, no_counter)
                word(self.u, DEFENDER + counter.WEAPON, 0)
                word(self.u, DEFENDER + counter.SNAPSHOT, 0)
                for site in counter.PREPARE_DEFENDER:
                    word(self.u, DEFENDER + counter.WEAPON, 0)
                    self.prepare(site)
                    self.assertEqual(self.value(DEFENDER + counter.WEAPON), counter.ITEM if expected else 0)
                self.assertEqual(self.value(ACTOR + counter.SKILLS), form | 0x2000)
        self.assertEqual(self.u.mem_read(CLAW + 0x19, 1), b"\x08")
        self.assertEqual(self.u.mem_read(counter.ITEM + 0x19, 3), bytes((0, 90, 0)))
        self.assertEqual(self.u.mem_read(DEFENDER + counter.SLOT, 1), b"\xff")
        self.assertEqual(self.u.mem_read(DEFENDER + counter.USES, 1), b"\x2e")
        self.assertEqual(self.value(ACTOR + 0x1CC), 0)

    def test_snarl_excludes_virtual_counter_until_expiry_even_with_vortex(self):
        attacker, plan = ACTOR + 0x280, ACTOR + 0x600
        word(self.u, attacker + 0x1CC, WEAPON)
        for status, expected in ((0, True), (1, False), (9, False), (8, True)):
            self.u.mem_write(ACTOR + 0x1A5, bytes([status]))
            for site in counter.PREPARE_DEFENDER:
                word(self.u, DEFENDER + counter.WEAPON, 0)
                word(self.u, DEFENDER + counter.SNAPSHOT, 0)
                self.prepare(site)
                self.assertEqual(self.value(DEFENDER + counter.WEAPON), counter.ITEM if expected else 0)
            for index, value in ((3, ACTOR), (6, plan), (23, attacker), (26, 1), (27, ACTOR)):
                self.u.reg_write(reg(index), value)
            self.u.emu_start(counter.AI_COUNTER_CHECK, 0x800F54CC, count=250)
            self.assertEqual(self.u.reg_read(p.UC_PPC_REG_PC), 0x800F54CC)
            self.assertEqual(self.u.reg_read(reg(31)), 0 if expected else 8)

    def test_heron_jobs_defer_to_native_in_both_forms(self):
        for address, value in build_beast_eligibility(BEAST_IDENTITY).items():
            word(self.u, address, value)
        done = 0x80005500
        for jobs, form in (((86, 87, 88), 0x100), ((99, 100, 101), 0x300)):
            for job in jobs:
                with self.subTest(job=job, form=form):
                    self.u.mem_write(JOB + 0x38, struct.pack(">H", job))
                    word(self.u, ACTOR + counter.SKILLS, form)
                    word(self.u, DEFENDER + counter.WEAPON, 0)
                    word(self.u, DEFENDER + counter.SNAPSHOT, 0)
                    self.prepare()
                    self.assertEqual(self.value(DEFENDER + counter.WEAPON), 0)
                    self.assertEqual(self.value(DEFENDER + counter.SNAPSHOT), 0)

                    self.u.reg_write(reg(3), ACTOR)
                    self.u.reg_write(p.UC_PPC_REG_LR, done)
                    self.u.emu_start(BEAST_IDENTITY, done, count=100)
                    self.assertEqual(self.u.reg_read(p.UC_PPC_REG_PC), done)
                    self.assertEqual(self.u.reg_read(reg(3)), 0xFFFFFFFF)

    def test_black_dragon_defender_requires_the_recruited_identity_and_melee(self):
        from black_dragon_recruitment import BEAST_JOB, HUMAN_JOB, buffers

        recruit_pid = buffers()[1]["PID_KURTHNAGA"]
        for mapping in counter.build(recruit_pid=recruit_pid)[:2]:
            for address, value in mapping.items():
                word(self.u, address, value)
        person, attacker, plan = ACTOR + 0x800, ACTOR + 0x280, ACTOR + 0x600
        word(self.u, attacker + 0x1CC, WEAPON)
        word(self.u, ACTOR + 0x188, person)
        self.u.mem_write(plan + 2, b"\x00\x00")
        dragons = (
            (recruit_pid, HUMAN_JOB),
            (recruit_pid + 4, 81),
            (recruit_pid + 4, 82),
            (recruit_pid + 4, 83),
        )
        dragon_cases = [
            (pid, job, 0x100, distance, status, distance == 1 and not (status & 7))
            for pid, job in dragons
            for distance in (1, 2)
            for status in (0, 1, 8, 9)
        ]
        for pid, job, form, distance, status, expected in (
            *dragon_cases,
            (recruit_pid + 4, HUMAN_JOB, 0x100, 1, 0, False),
            (recruit_pid, BEAST_JOB, 0x300, 1, 0, False),
        ):
            with self.subTest(pid=pid, job=job, distance=distance, status=status):
                self.u.mem_write(ACTOR + 0x1A5, bytes([status]))
                word(self.u, person, pid)
                self.u.mem_write(JOB + 0x38, struct.pack(">H", job))
                word(self.u, ACTOR + counter.SKILLS, form)
                word(self.u, counter.BATTLE + counter.DISTANCE, distance)
                for site in counter.PREPARE_DEFENDER:
                    word(self.u, DEFENDER + counter.WEAPON, 0)
                    word(self.u, DEFENDER + counter.SNAPSHOT, 0)
                    word(self.u, counter.ATTEMPT, DEFENDER)  # Prior battle's counter must not carry over.
                    self.prepare(site)
                    self.assertEqual(self.value(DEFENDER + counter.WEAPON), counter.ITEM if expected else 0)
                    self.assertEqual(
                        self.value(DEFENDER + counter.SNAPSHOT), counter.ITEM if expected else 0
                    )
                    self.assertEqual(self.value(counter.ATTEMPT), 0)
                self.u.reg_write(reg(3), ACTOR)
                self.u.reg_write(reg(6), plan)
                self.u.reg_write(reg(23), attacker)
                self.u.reg_write(reg(26), distance)
                self.u.reg_write(reg(27), ACTOR)
                self.u.emu_start(counter.AI_COUNTER_CHECK, 0x800F54CC, count=250)
                self.assertEqual(self.u.reg_read(p.UC_PPC_REG_PC), 0x800F54CC)
                self.assertEqual(self.u.reg_read(reg(31)), 0 if expected else 8)
                self.assertEqual(self.value(ACTOR + 0x1CC), 0)

                # Run the native dispatcher up to its scene entry. The round
                # result is supplied here; animation playback is tested in Dolphin.
                for outcome in (None, 0x50, 0x51, 0x52):
                    word(self.u, counter.ATTEMPT, 0)
                    if outcome is not None:
                        self.execute(
                            counter.STRIKE_RESULT,
                            r3=outcome,
                            r29=counter.BATTLE,
                            r30=DEFENDER if expected else counter.BATTLE,
                        )
                    for mode in (0x10, 0x80000010):
                        word(self.u, counter.BATTLE + counter.MODE, mode)
                        map_battle = bool(mode & 0x80000000) or (expected and outcome is not None)
                        entry = 0x80097000 if map_battle else 0x800D31D0
                        stack = self.u.reg_read(reg(1))
                        self.u.emu_start(0x800279B4, entry, count=200)
                        self.assertEqual(self.u.reg_read(p.UC_PPC_REG_PC), entry, (outcome, mode))
                        self.u.reg_write(reg(1), stack)

    def test_ai_position_and_battle_preparation_agree_on_human_counter(self):
        attacker = ACTOR + 0x280
        plan = ACTOR + 0x600
        # The equipped weapon differs from the one the AI is considering.
        word(self.u, attacker + 0x1CC, WEAPON + 0x100)
        word(self.u, attacker + 0x1D4, WEAPON)
        self.u.mem_write(plan + 2, b"\x00\x01")
        for job, form, distance, enabled, blocks_counter in (
            (79, 0x100, 1, 1, False),
            (79, 0x100, 2, 1, False),
            (79, 0x100, 1, 0, False),
            (79, 0x100, 1, 1, True),
            (79, 0x300, 1, 1, False),
            (86, 0x100, 1, 1, False),
        ):
            with self.subTest(
                job=job, form=form, distance=distance, enabled=enabled, blocks_counter=blocks_counter
            ):
                self.u.mem_write(JOB + 0x38, job.to_bytes(2, "big"))
                word(self.u, ACTOR + counter.SKILLS, form)
                word(self.u, counter.FLAG, enabled)
                word(self.u, counter.BATTLE + counter.DISTANCE, distance)
                word(self.u, WEAPON + 0x3C, 0x400 if blocks_counter else 0)
                word(self.u, DEFENDER + counter.WEAPON, 0)
                self.prepare()
                battle_can_counter = self.value(DEFENDER + counter.WEAPON) == counter.ITEM

                self.u.reg_write(reg(3), ACTOR)
                self.u.reg_write(reg(6), plan)
                self.u.reg_write(reg(23), attacker)
                self.u.reg_write(reg(26), distance)
                self.u.reg_write(reg(27), ACTOR)
                self.u.emu_start(counter.AI_COUNTER_CHECK, 0x800F54CC, count=200)
                self.assertEqual(self.u.reg_read(p.UC_PPC_REG_PC), 0x800F54CC)
                self.assertEqual(self.u.reg_read(reg(31)), 0 if battle_can_counter else 8)

    def test_attempt_controls_experience_and_only_its_battle_presentation(self):
        self.prepare()
        self.execute(counter.DEFENSE_EXPERIENCE, r3=7, r31=counter.BATTLE)
        self.assertEqual(self.u.reg_read(reg(29)), 7)
        self.execute(counter.BATTLE_MODE, r4=0x10, r5=counter.BATTLE)
        self.assertEqual(self.u.reg_read(reg(4)), 0x10)
        for result in (0x50, 0x51, 0x52):
            self.execute(counter.STRIKE_RESULT, r3=result, r29=counter.BATTLE, r30=DEFENDER)
            self.assertEqual(self.u.mem_read(DEFENDER + 0x295, 1), bytes((result,)))
            self.execute(counter.DEFENSE_EXPERIENCE, r3=7, r31=counter.BATTLE)
            self.assertEqual(self.u.reg_read(reg(29)), 14)
        self.execute(counter.DEFENSE_EXPERIENCE, r3=80, r31=counter.BATTLE)
        self.assertEqual(self.u.reg_read(reg(29)), 100)
        self.execute(counter.BATTLE_MODE, r4=0x10, r5=counter.BATTLE)
        self.assertEqual(self.value(counter.BATTLE + counter.MODE), 0x80000010)
        for actor, action, sound in ((ACTOR, 6, counter.SHOVE_IMPACT), (ACTOR + 0x280, 2, WEAPON)):
            self.u.mem_write(JOB + 0x44, struct.pack(">H", 2))
            self.execute(counter.MAP_START, r3=actor, r4=2, r30=JOB)
            self.assertEqual(self.u.reg_read(reg(4)), action)
            stack = self.u.reg_read(reg(1))
            for return_site in (0x80097A4C, 0x80097C34):
                self.u.reg_write(p.UC_PPC_REG_LR, return_site)
                self.execute(counter.PLAY_POSITIONAL_SOUND, r29=actor, r3=WEAPON)
                self.assertEqual(self.u.reg_read(reg(3)), sound)
                self.u.reg_write(reg(1), stack)
        word(self.u, JOB + 0x38, JOB + 0x80)
        word(self.u, JOB + 0x80, DEFENDER)
        for result, sound in ((0x50, counter.SHOVE_IMPACT), (0x51, counter.SHOVE_IMPACT), (0x52, WEAPON)):
            self.u.reg_write(p.UC_PPC_REG_LR, 0x80098880)
            self.execute(counter.PLAY_POSITIONAL_SOUND, r29=JOB, r31=result, r3=WEAPON)
            self.assertEqual(self.u.reg_read(reg(3)), sound)
            self.u.reg_write(reg(1), stack)
        self.prepare()
        self.assertEqual(self.value(counter.ATTEMPT), 0)

    def test_shove_uses_the_native_contact_key_and_holds_only_on_hit(self):
        self.prepare()
        animator_rate = ACTOR + counter.ANIMATOR + counter.ANIM_RATE
        for result, marked, contact in (
            (0x50, True, 29),
            (0x51, True, 25),
            (0x52, True, 27),
            (0x50, False, counter.CONTACT_TIMEOUT),
        ):
            with self.subTest(result=result, marked=marked, contact=contact):
                self.round_result = result
                self.u.mem_write(JOB + 0x41, b"\x01")
                self.execute(counter.MAP_START, r3=ACTOR, r30=JOB)
                word(self.u, animator_rate, 0x3F800000)
                pause = counter.IMPACT_PAUSE if result != 0x52 else 0
                recovery = contact + pause + counter.RECOVERY_TICKS
                for frame in range(1, recovery + 1):
                    self.contact_key = marked and contact <= frame <= contact + pause
                    self.execute(counter.MAP_CONTACT, r29=ACTOR, r31=JOB)
                    self.assertEqual(self.u.reg_read(reg(30)), counter.SHOVE_EVENTS)
                    events = {contact: 0, recovery: 1} if result != 0x52 else {1: 0, contact: 1}
                    key = events.get(frame, 0xFFFF)
                    self.assertEqual(self.value(counter.SHOVE_EVENTS + 0x7C), key << 16 | 0xFFFF)
                    self.assertEqual(
                        self.value(animator_rate), 0 if contact <= frame < contact + pause else 0x3F800000
                    )
                    if frame == recovery:
                        self.u.mem_write(JOB + 0x41, b"\xff")
                    self.execute(counter.MAP_END, r3=ACTOR, r31=JOB)
                    self.assertEqual(self.u.reg_read(reg(3)), int(frame == recovery))

        self.execute(counter.MAP_CONTACT, r29=ACTOR + 0x280, r31=JOB)
        self.assertEqual(self.u.reg_read(reg(30)), ACTOR + 0x29C)

    def test_queued_strike_restarts_the_tackle_and_clears_timing(self):
        self.prepare()
        self.u.mem_write(JOB + 0x41, b"\x01")
        word(self.u, counter.SHOVE_FRAME, 38)
        word(self.u, counter.CONTACT_AGE, 22)
        word(self.u, counter.RECOVERY_AGE, 38)
        self.execute(counter.MAP_END, r3=ACTOR, r31=JOB)
        self.assertEqual(self.u.reg_read(reg(3)), 0)
        for address in (counter.SHOVE_FRAME, counter.CONTACT_AGE, counter.RECOVERY_AGE):
            self.assertEqual(self.value(address), 0)
