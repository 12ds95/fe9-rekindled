"""Exercise the emitted PPC and native per-strike paths without a game save."""
import json
import struct
import unittest

from unicorn import UC_HOOK_CODE
from test_phase1 import ROOT, machine, p, reg, word

import boss_tuning as boss
import exhausted_canto as exhausted
import hunting_pursuit as hunt
import hunting_ring_eligibility as holders
import mastery_balance as mastery
import laguz_masteries as dual
import laguz_active_rewards as active
from laguz_status_labels_lab import STATE_HELPER
import roar_presentation as presentation
import bird_wrath_assets as bird_effect
import deadeye_range
import dragon_breath_range as breath
import dragon_mastery
from black_dragon_breath_item import ITEM_ID as BLACK_BREATH
from fe9_text import encode_chinese, encode_map_help
from laguz_strike import FIRST_ITEM_SLOT, UNIT_POOL
from combat_skill_hud import FLAG as HUD_FLAG
from laguz_charm_distribution import CHAPTER
from laguz_charm_bundle_lab import bundle
from laguz_exhausted_commands_lab import build as legacy
from tactical_disarm_image import candidate
import tactical_help
import beorcguard_movement
import general_skill_books
import parity_command

A, D, TAG = 0x80500000, 0x80501000, 0x80502000
PERSON, JOB, ARMY, ITEM = TAG, TAG + 0x100, TAG + 0x200, TAG + 0x300
SLOT, STRIKE_FLAGS = TAG + 0x400, 0x802EDED8
RETURN = 0x80005500
NATIVE_RESTRICTED_COMMANDS = (
    hunt.GAMBLE_ENTRY, hunt.VORTEX_ENTRY,
    0x80364E08,  # Roar
    0x80364DB0, 0x80364E10,  # Break and Rock
    0x80364DB8, 0x80364DBC, 0x80364DC0, 0x80364DE8, 0x80364DEC, 0x80364DFC,
)


def install(u, *maps):
    for mapping in maps:
        for a, v in mapping.items():
            word(u, a, v)


def half(u, address, value):
    u.mem_write(address, value.to_bytes(2, 'big', signed=True))


def u16(u, address):
    return int.from_bytes(u.mem_read(address, 2), 'big')


def byte(u, address, value):
    u.mem_write(address, bytes([value]))


class ExhaustedCantoTests(unittest.TestCase):
    def setUp(self):
        self.u = machine()
        c, h, _ = exhausted.build()
        old, _, self.old = legacy(190, exhausted_unit=exhausted.EXHAUSTED_UNIT)
        hunt_code, hunt_hooks, _ = hunt.build(canto_check=exhausted.CANTO_CHECK)
        install(self.u, bundle(190)[0], old, c, h, hunt_code, hunt_hooks)
        install(self.u, holders.build())
        word(self.u, exhausted.FLAG, 1)
        word(self.u, hunt.RING_FLAG, 1)
        word(self.u, hunt.FLAG, 1)
        word(self.u, hunt.CONTEXT, A)
        word(self.u, A + 0x18C, JOB)
        word(self.u, A + 0x188, PERSON)
        word(self.u, A + 0x190, ARMY)
        half(self.u, JOB + 0x38, 91)
        half(self.u, PERSON + 0x18, 61)
        word(self.u, A + 0x1BC, 0x300)
        byte(self.u, A + 0x1A8, 12)
        byte(self.u, ARMY + 8, 0)
        byte(self.u, hunt.PHASE, 0)
        self.permanent = False
        self.skills = set()
        self.native = 3
        self.calls = []
        self.availability_inputs = []
        self.callbacks = {0x800902D8: lambda: int(self.permanent),
                          STATE_HELPER: lambda: 2 if self.permanent else
                          int(bool(int.from_bytes(self.u.mem_read(A + 0x1BC, 4), 'big') & 0x200)),
                          0x8003B404: lambda: self.u.mem_read(A + 0x19C, 1)[0],
                          0x80103538: lambda: int(self.u.reg_read(reg(4)) in self.skills),
                          0x80055500: self.native_availability,
                          0x80055504: lambda: 0x80506000}
        for target in self.callbacks:
            self.u.hook_add(UC_HOOK_CODE, self.stub, begin=target, end=target)

    def native_availability(self):
        self.availability_inputs.append((self.u.reg_read(reg(3)),
                                         self.u.mem_read(hunt.CONTEXT + 0x12, 1)[0]))
        return self.native

    def stub(self, uc, address, size, _):
        self.calls.append((address, uc.reg_read(reg(3))))
        uc.reg_write(reg(3), self.callbacks[address]())
        uc.reg_write(p.UC_PPC_REG_PC, uc.reg_read(p.UC_PPC_REG_LR))

    def invoke(self, address, arg, stop=RETURN, callback=0x80055500):
        self.u.reg_write(p.UC_PPC_REG_LR, RETURN)
        self.u.reg_write(reg(3), arg)
        self.u.reg_write(reg(12), callback)
        self.u.reg_write(p.UC_PPC_REG_CTR, callback)
        self.u.emu_start(address, stop, count=1500)
        self.assertEqual(self.u.reg_read(p.UC_PPC_REG_PC), stop)
        return self.u.reg_read(reg(3))

    def test_ring_canto_after_exhaustion_uses_original_move_limit(self):
        word(self.u, A + 0x1EC, ITEM)
        half(self.u, ITEM + 14, hunt.PERSONAL)
        # Same unit qualifies only for movement, even with the pursuit switch off.
        expected = hunt.PERSONAL
        self.assertEqual(self.invoke(exhausted.CANTO_CHECK, A), expected)
        self.assertEqual(self.invoke(hunt.ELIGIBLE, A), 0)
        word(self.u, hunt.FLAG, 0)
        self.assertEqual(self.invoke(exhausted.CANTO_CHECK, A), expected)
        byte(self.u, hunt.CONTEXT + 8, hunt.ATTACK_ACTION)
        byte(self.u, hunt.CONTEXT + 0x11, 3)
        self.assertEqual(self.invoke(hunt.NATIVE_CANTO, hunt.CONTEXT), 1)
        self.assertEqual(self.u.mem_read(hunt.CONTEXT + 0x11, 1)[0], 3)
        byte(self.u, hunt.CONTEXT + 0x11, 0)
        self.assertEqual(self.invoke(hunt.NATIVE_CANTO, hunt.CONTEXT), 0)
        half(self.u, ITEM + 14, hunt.FLYING)
        self.assertEqual(self.invoke(exhausted.CANTO_CHECK, A), 0)
        half(self.u, ITEM + 14, hunt.PERSONAL)
        word(self.u, hunt.RING_FLAG, 0)
        self.assertEqual(self.invoke(exhausted.CANTO_CHECK, A), 0)
        self.skills.add(3)
        byte(self.u, hunt.CONTEXT + 0x11, 3)
        self.assertEqual(self.invoke(hunt.NATIVE_CANTO, hunt.CONTEXT), 1)

    def test_transformed_heron_canto_after_galdr_never_unlocks_pursuit(self):
        half(self.u, PERSON + 0x18, 69)
        word(self.u, A + 0x1EC, ITEM)
        half(self.u, ITEM + 14, hunt.FLYING)
        byte(self.u, A + 0x19C, 20)
        for job in (86, 87, 88, 99, 100, 101):
            half(self.u, JOB + 0x38, job)
            self.assertEqual(self.invoke(hunt.ELIGIBLE, A), 0)
            self.assertEqual(self.invoke(exhausted.CANTO_CHECK, A), hunt.FLYING if job >= 99 else 0)
            for action in (0x12, 0x2B):
                byte(self.u, hunt.CONTEXT + 8, action)
                for moves in (0, 3):
                    byte(self.u, hunt.CONTEXT + 0x11, moves)
                    with self.subTest(job=job, action=action, moves=moves):
                        self.assertEqual(self.invoke(hunt.NATIVE_CANTO, hunt.CONTEXT),
                                         int(job >= 99 and moves > 0))
                        self.assertEqual(self.u.mem_read(hunt.CONTEXT + 0x11, 1)[0], moves)
        for iid in (holders.GROUND, hunt.PERSONAL, 185, hunt.FLYING):
            with self.subTest(nonqualifying_iid=iid):
                half(self.u, ITEM + 14, iid)
                word(self.u, hunt.FLAG, 0 if iid == hunt.FLYING else 1)
                byte(self.u, hunt.CONTEXT + 0x11, 3)
                self.assertEqual(self.invoke(hunt.NATIVE_CANTO, hunt.CONTEXT), 0)

    def test_visibility_uses_original_result_and_canto_context(self):
        cases = (*NATIVE_RESTRICTED_COMMANDS, *exhausted.EXTRA_COMMANDS, hunt.WAIT_ENTRY)
        for mode in (0, 1):
            byte(self.u, hunt.CONTEXT + 0x12, mode)
            for obj in cases:
                for native in (0, 1, 2, 3):
                    self.native = native
                    self.availability_inputs.clear()
                    expected = native if obj == hunt.WAIT_ENTRY else max(2, native)
                    with self.subTest(mode=mode, obj=hex(obj), native=native):
                        self.assertEqual(self.invoke(exhausted.AVAIL_SITE, obj,
                                                     exhausted.AVAIL_SITE + 4), expected)
                        self.assertEqual(self.availability_inputs, [(obj, mode)])
                        self.assertEqual(self.u.mem_read(hunt.CONTEXT + 0x12, 1)[0], mode)

    def test_restricted_actions_are_rejected_and_have_exhaustion_help(self):
        self.native = 0
        self.assertEqual(self.invoke(exhausted.AVAIL_SITE, exhausted.ATTACK, exhausted.AVAIL_SITE + 4), 3)
        for obj in (exhausted.ATTACK, *NATIVE_RESTRICTED_COMMANDS, *exhausted.EXTRA_COMMANDS):
            self.availability_inputs.clear()
            self.assertEqual(self.invoke(exhausted.ACTION_SITE, obj, exhausted.ACTION_SITE + 4), 0)
            self.assertFalse(self.availability_inputs)
            text = encode_chinese(exhausted.HELP_TEXT) + b'\0'
            for site in (exhausted.HELP_SITE, exhausted.HELP_REFRESH_SITE):
                message = self.invoke(site, obj, site + 4, 0x80055504)
                self.assertEqual(bytes(self.u.mem_read(message, len(text))), text)
        for site in (exhausted.HELP_SITE, exhausted.HELP_REFRESH_SITE):
            self.assertEqual(self.invoke(site, hunt.WAIT_ENTRY, site + 4, 0x80055504), 0x80506000)

    def test_normal_and_permanent_forms_follow_native_visibility(self):
        self.native = 0
        for permanent, gauge in ((False, 1), (True, 0)):
            self.permanent = permanent
            byte(self.u, A + 0x19C, gauge)
            for obj in (exhausted.ATTACK, *NATIVE_RESTRICTED_COMMANDS, *exhausted.EXTRA_COMMANDS):
                self.assertEqual(self.invoke(exhausted.AVAIL_SITE, obj, exhausted.AVAIL_SITE + 4), 0)

    def test_ordinary_transformed_laguz_share_the_full_map_exhaustion_policy(self):
        menu = json.loads((ROOT / 'docs/laguz-menu-layout.json').read_text())
        native = [int(entry['object'], 16) for entry in menu['entries']]
        allowed = {0x80364D98, 0x80364DA8, 0x80364DF8, 0x80364DC8,
                   0x80364E00, 0x80364E04, 0x80004488}
        self.native = 0
        for job, gauge, form, permanent, canto, restricted in (
            (99, 0, 0x300, False, 1, True), (100, 0, 0x300, False, 0, True),
            (101, 0, 0x300, False, 1, True), (91, 0, 0x300, False, 1, True),
            (99, 1, 0x300, False, 1, False), (86, 0, 0x100, False, 1, False),
            (99, 0, 0x300, True, 1, False),
        ):
            with self.subTest(job=job, gauge=gauge, form=form, permanent=permanent, canto=canto):
                self.permanent = permanent
                half(self.u, JOB + 0x38, job)
                word(self.u, A + 0x1BC, form)
                byte(self.u, A + 0x19C, gauge)
                word(self.u, exhausted.FLAG, canto)
                for obj in (*native, *exhausted.EXTRA_COMMANDS, 0x80004488):
                    blocked = restricted and obj not in allowed
                    visibility = 3 if blocked and obj == exhausted.ATTACK else 2 if blocked else 0
                    self.assertEqual(self.invoke(exhausted.AVAIL_SITE, obj,
                                                 exhausted.AVAIL_SITE + 4), visibility, hex(obj))
                    self.availability_inputs.clear()
                    self.invoke(exhausted.ACTION_SITE, obj, exhausted.ACTION_SITE + 4)
                    self.assertEqual(self.availability_inputs, [] if blocked else [(obj, 0)])
                    for site in (exhausted.HELP_SITE, exhausted.HELP_REFRESH_SITE):
                        message = self.invoke(site, obj, site + 4, 0x80055504)
                        if blocked:
                            text = encode_chinese(exhausted.HELP_TEXT) + b'\0'
                            self.assertEqual(bytes(self.u.mem_read(message, len(text))), text)
                        else:
                            self.assertEqual(message, 0x80506000)

class NativeMasteryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.image, *_ = candidate(swords=True, knives=True)

    def setUp(self):
        self.u = machine()
        install(self.u, self.image['payload'], self.image['independent']['behavior_hooks'])
        word(self.u, mastery.FLAG, 1)
        word(self.u, A + 0x188, PERSON)
        word(self.u, A + 0x18C, JOB)
        word(self.u, A + 0x190, ARMY)
        word(self.u, A + 0x28C, ITEM)
        word(self.u, SLOT, ITEM)
        byte(self.u, ARMY + 8, 1)
        byte(self.u, A + 0x295, 0x50)
        byte(self.u, D + 0x1A8, 40)
        half(self.u, A + 0x298, 34)
        half(self.u, D + 0x29A, 24)
        self.available = set()
        self.events, self.chances = [], []
        self.rn, self.magic, self.immune = 0, True, False
        self.accuracy_lands, self.accuracy_rolls = True, []
        self.strength, self.rhythm, self.speed = 19, 0, 28
        self.max_hp = 40
        self.callbacks = {
            mastery.SKILL: self.has_skill,
            mastery.SKL: lambda: 27,
            boss.MAX_HP: lambda: self.max_hp,
            dual.SPEED: lambda: self.speed,
            mastery.STATUS_IMMUNE: lambda: int(self.immune),
            mastery.REPORT: self.report,
            mastery.radiant.RAND_CHANCE: self.roll,
            mastery.ROLL_ACCURACY: self.roll_accuracy,
            mastery.radiant.STRENGTH: lambda: self.strength,
            mastery.radiant.BIORHYTHM: lambda: self.rhythm,
            0x801A5D84: lambda: SLOT,
            0x8001C310: lambda: TAG + 0x500,
            0x80036F10: lambda: 0,
            0x8001D334: lambda: int(self.magic),
            0x80039FE8: lambda: 99,
        }
        self.stub_hooks = {
            target: self.u.hook_add(UC_HOOK_CODE, self.stub, begin=target, end=target)
            for target in self.callbacks
        }

    def stub(self, uc, address, size, _):
        uc.reg_write(reg(3), self.callbacks[address]())
        uc.reg_write(p.UC_PPC_REG_PC, uc.reg_read(p.UC_PPC_REG_LR))

    def has_skill(self):
        return int((self.u.reg_read(reg(3)) - 0x1BC, self.u.reg_read(reg(4))) in self.available)

    def roll(self):
        rate = self.u.reg_read(reg(3))
        self.chances.append(rate)
        return int(self.rn < rate)

    def roll_accuracy(self):
        self.accuracy_rolls.append(self.u.reg_read(reg(3)))
        return int(self.accuracy_lands)

    def report(self):
        self.events.append(self.u.reg_read(reg(4)))
        return 0

    def strike(self, sid=None, kind=0, *, defender_skill=None, hp=40, damage=10):
        self.available = {(A, sid)} if sid is not None else set()
        if defender_skill is not None:
            self.available.add((D, defender_skill))
        byte(self.u, D + 0x1A8, hp)
        half(self.u, STRIKE_FLAGS, kind)
        half(self.u, A + mastery.DAMAGE, damage)
        half(self.u, A + mastery.HEAL, 0)
        half(self.u, A + 0x2CE, 0)
        for r, value in ((3, hunt.BATTLE), (4, A), (5, D), (6, 1)):
            self.u.reg_write(reg(r), value)
        self.u.reg_write(p.UC_PPC_REG_LR, RETURN)
        self.events.clear()
        self.chances.clear()
        self.u.emu_start(0x801A3388, RETURN, count=5000)
        self.assertEqual(self.u.reg_read(p.UC_PPC_REG_PC), RETURN)
        return u16(self.u, A + mastery.DAMAGE), u16(self.u, A + mastery.HEAL), self.chances[:]

    def test_changes_damage_recovery_and_proc_chances(self):
        for sid, new, old, event in (
            (47, (15, 15, [23]), (10, 10, [27]), 0x38),
            (48, (33, 0, [20]), (22, 0, [27]), 0x3F),
            (53, (12, 0, [16]), (10, 0, [13]), 0x3D),
            (57, (15, 0, [16]), (10, 0, [13]), 0x48),
            (90, (28, 28, [20]), (22, 0, [27]), 0x40),
        ):
            with self.subTest(sid=sid):
                word(self.u, mastery.FLAG, 1)
                self.assertEqual(self.strike(sid), new)
                self.assertIn(event, self.events)
                word(self.u, mastery.FLAG, 0)
                self.assertEqual(self.strike(sid), old)
                self.assertIn(event, self.events)

    def test_scripted_aether_preserves_critical_and_only_adds_penetration(self):
        for enabled, landed, damage, second in (
            (0, 0x50, 10, 22), (0, 0x51, 30, 22),
            (1, 0x50, 10, 28), (1, 0x51, 30, 48),
        ):
            with self.subTest(enabled=enabled, landed=landed):
                word(self.u, mastery.FLAG, enabled)
                byte(self.u, A + 0x295, landed)
                self.assertEqual(self.strike(kind=2, hp=100, damage=damage), (damage, damage, []))
                self.assertEqual(self.strike(kind=4, hp=100, damage=damage), (second, 0, []))
                self.assertIn(0x3F, self.events)

        half(self.u, A + 0x298, 18)
        half(self.u, D + 0x29A, 25)
        self.assertEqual(self.strike(kind=4, damage=0), (12, 0, []))

    def test_native_combo_markers_keep_critical_rolls_after_low_accuracy(self):
        script = mastery.BATTLE_SCRIPT
        index = 3
        half(self.u, A + 0x2A2, 22)
        half(self.u, A + 0x2A8, 18)

        def roll_strike(index, *, hit, critical):
            byte(self.u, script + 0x60, index)
            self.accuracy_lands, self.rn = hit, 0 if critical else 99
            self.accuracy_rolls.clear()
            self.chances.clear()
            self.u.reg_write(reg(3), A)
            self.u.reg_write(p.UC_PPC_REG_LR, RETURN)
            self.u.emu_start(0x801A67B8, RETURN, count=200)
            self.assertEqual(self.u.reg_read(p.UC_PPC_REG_PC), RETURN)
            return self.u.reg_read(reg(3)), self.accuracy_rolls[:], self.chances[:]

        for marker, flags in ((0x800326CC, (0x4002, 4)), (0x8003262C, (1,) * 5)):
            for i in range(8):
                half(self.u, STRIKE_FLAGS + 2 * i, 0)
            byte(self.u, script + 0x60, index)
            self.u.reg_write(reg(3), script)
            self.u.reg_write(reg(4), 0)
            self.u.reg_write(p.UC_PPC_REG_LR, RETURN)
            self.u.emu_start(marker, RETURN, count=100)
            for i, flag in enumerate(flags):
                self.assertEqual(u16(self.u, STRIKE_FLAGS + 2 * (index + i)), flag)
            for enabled in (0, 1):
                word(self.u, mastery.FLAG, enabled)
                for i in range(len(flags)):
                    for hit, critical in ((True, False), (False, False), (False, True)):
                        with self.subTest(marker=hex(marker), enabled=enabled, strike=i,
                                          hit=hit, critical=critical):
                            accuracy_rolls = [] if enabled else [22]
                            expected = ((0x50 + critical, accuracy_rolls, [18]) if hit or enabled
                                        else (0x52, accuracy_rolls, []))
                            self.assertEqual(roll_strike(index + i, hit=hit, critical=critical), expected)
        for ordinary_flag in (0, 8, 0x4000):
            half(self.u, STRIKE_FLAGS + 2 * index, ordinary_flag)
            self.assertEqual(roll_strike(index, hit=False, critical=True), (0x52, [22], []))
        half(self.u, STRIKE_FLAGS + 2 * index, 4)
        for forced, result in ((1, 0x50), (2, 0x51), (4, 0x52)):
            byte(self.u, script + index, forced)
            self.assertEqual(roll_strike(index, hit=False, critical=True), (result, [], []))

    def test_native_combo_preparation_defers_mastery_rolls(self):
        for site in mastery.PREPARE_COMBO_SITES:
            for enabled in (0, 1):
                word(self.u, mastery.FLAG, enabled)
                with self.subTest(site=hex(site), enabled=enabled):
                    self.chances.clear()
                    self.u.reg_write(reg(3), 17)
                    self.u.emu_start(site, site + 4, count=25)
                    self.assertEqual(self.u.reg_read(p.UC_PPC_REG_PC), site + 4)
                    self.assertEqual(self.u.reg_read(reg(3)), int(not enabled))
                    self.assertEqual(self.chances, [] if enabled else [17])

    def test_natural_combo_rolls_hit_once_then_mastery_and_each_critical(self):
        script = mastery.BATTLE_SCRIPT
        index = 3
        byte(self.u, A + 0x2C8, 5)
        half(self.u, A + 0x2A2, 22)
        half(self.u, A + 0x2A8, 18)
        trace = []
        self.callbacks[mastery.ROLL_ACCURACY] = lambda: (trace.append('hit'), int(self.accuracy_lands))[1]
        def roll_chance():
            trace.append(self.u.reg_read(reg(3)))
            return int(next(rolls) < trace[-1])
        self.callbacks[mastery.radiant.RAND_CHANCE] = roll_chance

        def strike(slot, relative_strike):
            byte(self.u, script + 0x60, slot)
            self.u.reg_write(reg(21), relative_strike)
            self.u.reg_write(reg(3), A)
            self.u.reg_write(p.UC_PPC_REG_LR, mastery.STRIKE_RETURN)
            self.u.emu_start(0x801A67B8, mastery.STRIKE_RETURN, count=300)
            self.assertEqual(self.u.reg_read(p.UC_PPC_REG_PC), mastery.STRIKE_RETURN)
            return self.u.reg_read(reg(3)), u16(self.u, STRIKE_FLAGS + 2 * slot)

        for skill, rate, first, later, count in (
            (mastery.ASTRA, 13, 1, 1, 5), (mastery.AETHER, 27, 0x4002, 4, 2),
        ):
            for hit, proc, continuation, base in ((False, False, False, 1), (True, False, False, 1),
                                                  (True, True, False, 1), (True, True, True, 1),
                                                  (True, True, True, 2)):
                with self.subTest(skill=skill, hit=hit, proc=proc, continuation=continuation, base=base):
                    for i in range(8):
                        flags = 8 if continuation and index <= i < index + 2 * base else 0
                        half(self.u, STRIKE_FLAGS + 2 * i, flags)
                    for r, value in ((22, script), (26, 1), (27, 0), (28, base * (2 if continuation else 1)),
                                     (29, hunt.BATTLE)):
                        self.u.reg_write(reg(r), value)
                    self.available = {(A, skill)}
                    self.accuracy_lands = hit
                    trace.clear()
                    rolls = iter([0 if proc else 99] + [0, 99, 0, 99, 0])
                    want_result = 0x51 if hit else 0x52
                    self.assertEqual(strike(index, 0), (want_result, first if proc else 0))
                    self.assertEqual(trace, ['hit', rate, 18] if hit else ['hit'])
                    self.assertEqual(self.u.reg_read(reg(28)), base + (count - 1 if proc else 0))
                    if proc:
                        # If the first hit kills, the real strike loop can stop
                        # here and the next actor inherits no follow-up flag.
                        self.assertEqual(u16(self.u, STRIKE_FLAGS + 2 * (index + 1)), 0)
                        self.accuracy_lands = False
                        for i in range(1, count):
                            self.assertEqual(strike(index + i, i), (0x51 - i % 2, later))
                        self.assertEqual(trace, ['hit', rate] + [18] * count)
                        self.assertEqual(self.u.reg_read(reg(27)), 0)
                        if base > 1:
                            self.assertEqual(strike(index + count, count), (0x52, 0))
                            self.assertEqual(trace, ['hit', rate] + [18] * count + ['hit'])

    def test_offensive_masteries_do_not_proc_after_a_miss(self):
        word(self.u, mastery.radiant.FLAG, 1)
        word(self.u, dual.FLAG, 1)
        word(self.u, A + 0x1BC, 0x200)
        half(self.u, ITEM + 14, 72)
        byte(self.u, A + 0x295, 0x52)
        for sid in (47, 48, 51, 53, 56, 57, 70, 90, dual.HAWK, dual.RAVEN):
            with self.subTest(sid=sid):
                self.assertEqual(self.strike(sid, damage=0), (0, 0, []))
                self.assertEqual(self.events, [])

    def test_native_lethality_still_procs_on_a_critical(self):
        self.assertEqual(self.strike(51, hp=120, damage=10), (10, 0, [0]))
        self.assertNotIn(0x41, self.events)
        byte(self.u, A + 0x295, 0x51)
        self.assertEqual(self.strike(51, hp=120, damage=30), (127, 0, [50]))
        self.assertIn(0x41, self.events)

    def test_disabled_proc_modes(self):
        self.magic = False
        self.assertEqual(self.strike(90), (10, 0, [20]))
        self.immune = True
        half(self.u, D + 0x1A4, 0)
        self.assertEqual(self.strike(53), (10, 0, [16]))
        self.assertEqual(u16(self.u, D + 0x1A4), 0)
        self.assertNotIn(0x3D, self.events)
        self.assertEqual(self.strike(57), (10, 0, [16]))
        word(self.u, hunt.BATTLE + 0xCAC, 0x4000)
        for sid in mastery.HELP_TEXT:
            self.assertEqual(self.strike(sid), (10, 0, []))

    def test_bonus_preserves_survival_and_heal_settlement(self):
        self.assertEqual(self.strike(47, defender_skill=46, hp=12), (6, 6, [23, 99]))
        self.assertIn(0x46, self.events)
        self.assertEqual(self.strike(53, defender_skill=46, hp=12), (6, 0, [16, 99]))
        self.assertIn(0x3D, self.events)
        self.assertEqual(self.strike(90, defender_skill=45), (0, 0, [20, 27]))
        half(self.u, A + 0x298, 24)
        self.assertEqual(self.strike(47, damage=0), (0, 0, [23]))

    def test_flare_emits_one_absorption_cue_without_stacking_recovery(self):
        for weapon_drains in (False, True):
            word(self.u, TAG + 0x500, 0x10 if weapon_drains else 0)
            for hp in (6, 39, 40):
                byte(self.u, A + 0x1A8, hp)
                for defender_skill, expected in ((None, 28), (45, 0)):
                    with self.subTest(weapon_drains=weapon_drains, hp=hp, defender_skill=defender_skill):
                        self.assertEqual(self.strike(mastery.FLARE, defender_skill=defender_skill)[:2],
                                         (expected, expected))
                        self.assertIn(mastery.FLARE_EVENT, self.events)
                        flare_recovers = expected > 0 and hp < self.max_hp
                        self.assertEqual(self.events.count(mastery.DRAIN_EVENT),
                                         int(weapon_drains or flare_recovers))

    def test_map_spell_impact_plays_the_capped_flare_recovery_once(self):
        scene, hud = D, TAG + 0x600
        self.u.reg_write(p.UC_PPC_REG_MSR, 0x2000)
        self.u.reg_write(p.UC_PPC_REG_LR, RETURN)
        self.u.reg_write(reg(30), scene)
        self.u.reg_write(reg(31), 15)
        word(self.u, scene + 0x38, hud)
        word(self.u, hud, A)
        recovery_calls = []

        def record_recovery(uc, address, size, _):
            recovery_calls.append((address, *[uc.reg_read(reg(n)) for n in (3, 4, 5)]))
            uc.reg_write(p.UC_PPC_REG_PC, uc.reg_read(p.UC_PPC_REG_LR))

        bar, number = mastery.MAP_HP_BAR, mastery.MAP_HP_NUMBER
        for address in (bar, number):
            self.u.hook_add(UC_HOOK_CODE, record_recovery, begin=address, end=address)
        flare = 0x00800000
        for enabled, flags, traits, delta, style, expected in (
            (1, flare | 4, 0, 23, 0, (bar, number)),
            (1, flare | 4, 0, 1, 2, (bar,)),
            (1, flare | 4, 0, 0, 0, ()),
            (1, flare | 4, 0, -8, 0, ()),
            (1, flare | 4, mastery.ABSORB_HP, 23, 0, ()),
            (1, 4, 0, 23, 0, ()),
            (0, flare | 4, 0, 23, 0, ()),
        ):
            with self.subTest(enabled=enabled, flags=flags, traits=traits, delta=delta, style=style):
                recovery_calls.clear()
                self.u.reg_write(reg(28), flags)
                word(self.u, mastery.FLAG, enabled)
                word(self.u, ITEM + 0x38, traits)
                byte(self.u, scene + 0x34, style)
                raw_delta = struct.pack('>f', delta)
                self.u.mem_write(hud + 0x0C, raw_delta)
                for _ in range(2):
                    self.u.emu_start(mastery.MAP_SPELL_IMPACT, mastery.MAP_SPELL_IMPACT + 4, count=120)
                self.assertEqual(recovery_calls, [(address, hud, delta, scene) for address in expected])
                self.assertEqual(self.u.mem_read(hud + 0x0C, 4), bytes(4) if expected else raw_delta)
                self.assertEqual(self.u.reg_read(reg(3)), flags)
                self.assertEqual(self.u.reg_read(reg(31)), 15)
                self.assertEqual(self.u.reg_read(p.UC_PPC_REG_LR), RETURN)

    def test_recovery_commit_uses_same_delta_as_the_timeline(self):
        for start, gain in ((6, 20), (6, 0), (32, 1), (33, 0)):
            with self.subTest(start=start, gain=gain):
                byte(self.u, A + 0x1A8, start)
                self.u.reg_write(reg(4), gain)
                self.u.reg_write(reg(24), 33)  # native tentative HP before capping actual damage
                self.u.reg_write(reg(30), A)
                self.u.emu_start(0x801A4728, 0x801A472C, count=20)
                self.assertEqual(self.u.reg_read(reg(24)), start + gain)
                self.assertEqual(self.u.reg_read(reg(0)), gain)
                self.assertEqual(self.u.reg_read(reg(4)), gain)

    def test_full_spell_impact_consumes_flare_recovery_once(self):
        scene, hud = A, D
        self.u.reg_write(reg(13), TAG + 0x7600)
        self.u.reg_write(reg(31), scene)
        self.u.reg_write(p.UC_PPC_REG_LR, RETURN)
        word(self.u, scene + 0xB0, hud)
        word(self.u, scene + 0x244, 0x1B)
        for scripted, delta, effects, expected in (
            (0, 20, (11,), 20), (0, 20, (7, 3, 9, 11), 20), (0, 20, (3,), 0),
            (1, 20, (11,), 0), (0, 0, (11,), 0), (0, -5, (11,), 0),
        ):
            with self.subTest(scripted=scripted, delta=delta, effects=effects):
                byte(self.u, TAG + 0xD0, scripted)
                word(self.u, scene + 0x220, delta & 0xFFFFFFFF)
                effects = (*effects, *([-1] * (4 - len(effects))))
                for i, effect in enumerate(effects):
                    word(self.u, scene + 0x234 + 4 * i, effect & 0xFFFFFFFF)
                for offset in (0x78, 0x7C):
                    word(self.u, hud + offset, 6)
                for _ in range(2):
                    self.u.emu_start(mastery.SPELL_IMPACT, mastery.SPELL_IMPACT + 4, count=100)
                self.assertEqual(self.u.reg_read(reg(0)), 0x1B)
                self.assertEqual(self.u.reg_read(p.UC_PPC_REG_LR), RETURN)
                self.assertEqual(int.from_bytes(self.u.mem_read(hud + 0x7C, 4), 'big'), 6 + expected)
                self.assertEqual(int.from_bytes(self.u.mem_read(scene + 0x220, 4), 'big', signed=True),
                                 0 if expected else delta)

    def test_native_full_hit_consumes_only_its_attackers_recovery(self):
        scene, attacker, defender = A, D, TAG
        self.u.reg_write(reg(13), TAG + 0x7600)
        self.u.reg_write(reg(31), scene)
        word(self.u, scene + 0xB0, attacker)
        for scripted, hud, address, claimed in (
            (0, attacker, 0x800CF360, True), (0, defender, 0x800CF314, False),
            (1, attacker, 0x800CF360, False), (0, attacker, RETURN, False),
        ):
            with self.subTest(scripted=scripted, hud=hud, address=address):
                byte(self.u, TAG + 0xD0, scripted)
                word(self.u, scene + 0x220, 26)
                word(self.u, hud + 0x78, 6)
                word(self.u, hud + 0x7C, 6)
                self.u.reg_write(reg(3), hud)
                self.u.reg_write(reg(4), 26)
                self.u.reg_write(p.UC_PPC_REG_LR, address)
                self.u.emu_start(mastery.ADD_DISPLAY_HP, address, count=100)
                self.assertEqual(int.from_bytes(self.u.mem_read(hud + 0x7C, 4), 'big'), 32)
                self.assertEqual(int.from_bytes(self.u.mem_read(scene + 0x220, 4), 'big'),
                                 0 if claimed else 26)

    def test_deadeye_adds_sleep_and_the_same_bonus_on_criticals(self):
        for landed, multiplier in ((0x50, 1), (0x51, 3)):
            byte(self.u, A + 0x295, landed)
            for base, extra in ((-2, 2), (0, 2), (4, 2), (7, 2), (8, 2),
                                (11, 2), (12, 3), (15, 3), (16, 4), (19, 4),
                                (20, 5), (32, 5)):
                with self.subTest(landed=landed, base=base):
                    half(self.u, D + 0x1A4, 0x40)
                    half(self.u, A + 0x298, 24 + base)
                    damage = max(base, 0) * multiplier
                    self.assertEqual(self.strike(mastery.DEADEYE, hp=120, damage=damage),
                                     (damage + extra, 0, [16]))
                    self.assertEqual(self.events.count(0x3D), 1)
                    self.assertEqual(u16(self.u, D + 0x1A4), 0x2C0)

    def test_mastery_riders_preserve_critical_and_add_the_normal_increase_once(self):
        word(self.u, mastery.radiant.FLAG, 1)
        word(self.u, A + 0x1BC, 0x200)
        cases = ((47, 5, [23]), (48, 23, [20]), (57, 5, [16]),
                 (90, 18, [20]), (56, 9, [13]), (70, 4, [9]))
        for sid, extra, chances in cases:
            for landed, ordinary in ((0x50, 10), (0x51, 30)):
                with self.subTest(sid=sid, landed=landed):
                    byte(self.u, A + 0x295, landed)
                    half(self.u, D + 0x1A4, 0)
                    expected = ordinary + extra
                    self.assertEqual(self.strike(sid, hp=120, damage=ordinary),
                                     (expected, expected if sid in (47, 90) else 0, chances))
                    self.assertEqual(self.u.mem_read(A + 0x295, 1)[0], landed)

        half(self.u, A + 0x298, 24)
        half(self.u, D + 0x29A, 32)
        for sid, expected in ((47, 0), (48, 16), (57, 3), (90, 16), (56, 1), (70, 0)):
            with self.subTest(sid=sid, base=0):
                half(self.u, D + 0x1A4, 0)
                self.assertEqual(self.strike(sid, damage=0)[0], expected)

    def test_luna_bonus_rounds_down_and_caps_pre_penetration_damage(self):
        for attack, base, extra in ((35, 11, 5), (49, 25, 10)):
            for landed, multiplier in ((0x50, 1), (0x51, 3)):
                with self.subTest(attack=attack, landed=landed):
                    half(self.u, A + 0x298, attack)
                    byte(self.u, A + 0x295, landed)
                    damage = base * multiplier
                    self.assertEqual(self.strike(mastery.LUNA, hp=120, damage=damage),
                                     (damage + 18 + extra, 0, [20]))

    def test_deadeye_and_gamble_stack_in_native_hit_calculation(self):
        stack = self.u.reg_read(reg(1))
        for enabled, skills, base, hit, critical in (
            (1, (), 104, 104, 12), (1, (53,), 104, 156, 12),
            (1, (63,), 104, 52, 24), (1, (53, 63), 100, 75, 24),
            (1, (53, 63), 81, 60, 24), (1, (53, 63), 120, 90, 24),
            (1, (53, 63), 133, 99, 24), (1, (53, 63), 134, 100, 24),
            (0, (53, 63), 104, 104, 24),
        ):
            word(self.u, mastery.FLAG, enabled)
            self.available = {(A, sid) for sid in skills}
            half(self.u, A + 0x2A2, base)
            half(self.u, A + 0x2A8, 12)
            self.u.reg_write(reg(1), stack)
            self.u.reg_write(reg(3), A)
            self.u.reg_write(reg(4), D)
            self.u.emu_start(0x801A68D8, 0x801A6948, count=200)
            self.assertEqual(self.u.reg_read(p.UC_PPC_REG_PC), 0x801A6948)
            self.assertEqual(u16(self.u, A + 0x2A2), hit)
            self.assertEqual(u16(self.u, A + 0x2A8), critical)
        self.u.reg_write(reg(1), stack)

    def test_deadeye_range_follows_current_equipped_skill(self):
        actor = UNIT_POOL
        slot = actor + FIRST_ITEM_SLOT
        skill_word = actor + deadeye_range.SKILLS + 4
        mask = 1 << (mastery.DEADEYE % 32)
        word(self.u, SLOT + 0xC8, slot)

        def range_at(site, stop, holder):
            self.u.reg_write(reg(3), ITEM)
            self.u.reg_write(reg(4), holder)
            if site in deadeye_range.UNIT_SITES:
                self.u.reg_write(reg(deadeye_range.UNIT_SITES[site]), holder)
            self.u.reg_write(reg(31), SLOT if site in deadeye_range.HELP_SITES else holder)
            self.u.reg_write(p.UC_PPC_REG_LR, RETURN)
            self.u.emu_start(site, stop, count=100)
            self.assertEqual(self.u.reg_read(p.UC_PPC_REG_PC), stop)
            return self.u.reg_read(reg(3))

        byte(self.u, ITEM + 0x12, deadeye_range.BOW)
        byte(self.u, ITEM + 0x1D, 2)
        byte(self.u, ITEM + 0x1E, 2)
        for equipped in (False, True, False, True):
            word(self.u, skill_word, mask if equipped else 0)
            expected = 3 if equipped else 2
            self.assertEqual(range_at(deadeye_range.UNIT_MAX, RETURN, actor), expected)
            self.assertEqual(range_at(deadeye_range.UNIT_MAX, RETURN, D), 2)
            for site in (*deadeye_range.UNIT_SITES, *deadeye_range.HELP_SITES):
                self.assertEqual(range_at(site, site + 4, actor), expected)
            self.assertEqual(bytes(self.u.mem_read(ITEM + 0x1D, 2)), b'\x02\x02')

        word(self.u, SLOT + 0xC8, SLOT)
        self.assertEqual(range_at(0x80165884, 0x80165888, actor), 2)
        for item_type, base, expected in ((3, 1, 2), (3, 3, 3), (3, 4, 4), (3, 10, 10), (0, 2, 2)):
            byte(self.u, ITEM + 0x12, item_type)
            byte(self.u, ITEM + 0x1E, base)
            self.assertEqual(range_at(deadeye_range.UNIT_MAX, RETURN, actor), expected)
        byte(self.u, ITEM + 0x12, deadeye_range.BOW)
        word(self.u, mastery.FLAG, 0)
        self.assertEqual(range_at(deadeye_range.UNIT_MAX, RETURN, actor), 2)

    def test_ai_range_reads_deadeye_from_the_bow_holder(self):
        fixes, originals = deadeye_range.ai_range_owner_words()
        byte(self.u, ITEM + 0x12, deadeye_range.BOW)
        mask = 1 << (mastery.DEADEYE % 32)
        for site, (other, owner, offset) in deadeye_range.AI_RANGE_OWNERS.items():
            for owner_skill, other_skill, expected in (
                (False, True, 2), (True, False, 3), (True, True, 3), (False, False, 2),
            ):
                with self.subTest(site=hex(site), owner_skill=owner_skill, other_skill=other_skill):
                    for enabled, patch in ((1, fixes), (0, originals)):
                        word(self.u, mastery.FLAG, enabled)
                        word(self.u, site, patch[site])
                        self.u.ctl_remove_cache(site, site + 4)
                        word(self.u, A + 0x1C0, mask if owner_skill else 0)
                        word(self.u, D + 0x1C0, mask if other_skill else 0)
                        for kind, base, result in ((3, 2, expected if enabled else 2),
                                                   (0, 2, 2), (3, 3, 3), (3, 10, 10)):
                            byte(self.u, ITEM + 0x12, kind)
                            byte(self.u, ITEM + 0x1E, base)
                            self.u.reg_write(reg(3), ITEM)
                            self.u.reg_write(reg(owner), A - offset)
                            self.u.reg_write(reg(other), D)
                            self.u.emu_start(site, site + 8, count=100)
                            self.assertEqual(self.u.reg_read(p.UC_PPC_REG_PC), site + 8)
                            self.assertEqual(self.u.reg_read(reg(3)), result)

    def test_ai_counter_predictions_use_the_defender_at_distance_three(self):
        fixes, originals = deadeye_range.ai_range_owner_words()
        attacker = 0x8032EEFC
        defender = attacker + 0x2E0
        slot = defender + 0x284
        self.callbacks[0x801A5D84] = lambda: slot
        word(self.u, slot, ITEM)
        byte(self.u, ITEM + 0x12, deadeye_range.BOW)
        byte(self.u, ITEM + 0x1D, 2)
        byte(self.u, ITEM + 0x1E, 2)
        byte(self.u, defender + 0x19E, 3)
        mask = 1 << (mastery.DEADEYE % 32)
        for patched, patch, expected in ((False, originals, (1, 0)), (True, fixes, (0, 1))):
            for site in (0x800F456C, 0x800F4E2C):
                word(self.u, site, patch[site])
            self.u.ctl_remove_cache(0x800F44CC, 0x800F4E70)
            for attacker_skill, can_counter in zip((True, False), expected):
                word(self.u, attacker + 0x1C0, mask if attacker_skill else 0)
                word(self.u, defender + 0x1C0, 0 if attacker_skill else mask)
                stack = self.u.reg_read(reg(1))
                self.u.emu_start(0x800F44CC, 0x800F45A0, count=200)
                self.assertEqual(self.u.reg_read(p.UC_PPC_REG_PC), 0x800F45A0)
                self.assertEqual(self.u.reg_read(reg(0)), can_counter, (patched, attacker_skill))
                self.u.reg_write(reg(1), stack)
                self.u.reg_write(reg(3), attacker)
                self.u.reg_write(reg(4), defender)
                self.u.reg_write(reg(5), slot)
                self.u.reg_write(p.UC_PPC_REG_LR, RETURN)
                self.u.emu_start(0x800F4DA8, RETURN, count=200)
                self.assertEqual(self.u.reg_read(p.UC_PPC_REG_PC), RETURN)
                self.assertEqual(self.u.reg_read(reg(3)), can_counter, (patched, attacker_skill))

    def test_ai_alternate_position_search_centers_the_bow_range_on_the_target(self):
        fixes, originals = deadeye_range.ai_range_owner_words()
        word(self.u, SLOT, ITEM)
        byte(self.u, ITEM + 0x12, deadeye_range.BOW)
        byte(self.u, ITEM + 0x1D, 2)
        byte(self.u, ITEM + 0x1E, 2)
        byte(self.u, D + 0x19E, 20)
        byte(self.u, D + 0x19F, 17)
        mask = 1 << (mastery.DEADEYE % 32)
        for patch, expected_ranges in ((originals, (3, 2)), (fixes, (2, 3))):
            word(self.u, 0x80108B5C, patch[0x80108B5C])
            self.u.ctl_remove_cache(0x80108B50, 0x80108BA8)
            for attacker_has_skill, reach in zip((False, True), expected_ranges):
                word(self.u, A + 0x1C0, mask if attacker_has_skill else 0)
                word(self.u, D + 0x1C0, 0 if attacker_has_skill else mask)
                self.u.reg_write(reg(21), SLOT)
                self.u.reg_write(reg(27), D)
                self.u.reg_write(reg(29), A)
                self.u.emu_start(0x80108B50, 0x80108BA4, count=100)
                self.assertEqual(self.u.reg_read(p.UC_PPC_REG_PC), 0x80108BA4)
                self.assertEqual([self.u.reg_read(reg(i)) for i in range(3, 8)],
                                 [20, 17, 2, reach, 6])

    def test_roar_floors_eligible_roll_after_biorhythm(self):
        word(self.u, mastery.radiant.FLAG, 1)
        word(self.u, A + 0x1BC, 0x200)
        self.rhythm = -5
        self.rn = 7
        self.assertEqual(self.strike(70), (14, 0, [8]))
        self.assertEqual(self.u.mem_read(D + 0x1A5, 1)[0] & 7, 1)
        self.rn = 8
        self.assertEqual(self.strike(70), (10, 0, [8]))
        self.rhythm = 0
        self.assertEqual(self.strike(70), (14, 0, [9]))
        self.strength, self.rhythm = 40, 5
        self.assertEqual(self.strike(70), (20, 0, [25]))
        self.assertEqual(self.strike(70, defender_skill=95), (10, 0, []))
        word(self.u, A + 0x1BC, 0)
        self.assertEqual(self.strike(70), (10, 0, []))
        word(self.u, mastery.radiant.FLAG, 0)
        word(self.u, A + 0x1BC, 0x200)
        self.assertEqual(self.strike(70), (10, 0, []))

    def test_combat_roar_uses_lethality_immunity_only_for_action_lock(self):
        word(self.u, mastery.radiant.FLAG, 1)
        word(self.u, A + 0x1BC, 0x200)
        self.u.hook_del(self.stub_hooks[mastery.radiant.STATUS_IMMUNE])
        marks = []
        self.callbacks[presentation.MARK_ROAR] = lambda: marks.append(self.u.reg_read(reg(4))) or 0
        self.u.hook_add(UC_HOOK_CODE, self.stub,
                        begin=presentation.MARK_ROAR, end=presentation.MARK_ROAR)

        for result, damage, bonus in ((0x50, 10, 4), (0x51, 30, 4)):
            byte(self.u, A + 0x295, result)
            byte(self.u, D + 0x1A5, 0x80)
            marks.clear()
            self.assertEqual(self.strike(70, damage=damage), (damage + bonus, 0, [9]))
            self.assertEqual(self.u.mem_read(D + 0x1A5, 1), b'\x81')
            self.assertEqual(marks, [1])

            for immune_skill in (6, 7):  # SID_BOSS and SID_FINAL
                with self.subTest(result=result, immune_skill=immune_skill):
                    byte(self.u, D + 0x1A5, 0x80)
                    marks.clear()
                    self.assertEqual(self.strike(70, damage=damage, defender_skill=immune_skill),
                                     (damage + bonus, 0, [9]))
                    self.assertEqual(self.u.mem_read(D + 0x1A5, 1), b'\x80')
                    self.assertEqual(marks, [1])

    def test_ire_learning_record_includes_all_dragon_forms(self):
        ire = dragon_mastery
        words = ire.resources()
        record = b''.join(struct.pack('>I', words[address])
                          for address in range(ire.RECORD, max(words) + 4, 4))
        count = record[0x1C]
        restrictions, = struct.unpack_from('>I', record, 0x24)
        job_keys = struct.unpack_from(f'>{count}I', record, restrictions - ire.RECORD)
        self.assertEqual(
            tuple(record[key - ire.RECORD:].split(b'\0', 1)[0].decode('ascii')
                  for key in job_keys),
            ('JID_BLACKDRAGON', 'JID_WHITEDRAGON', 'JID_REDDRAGON', 'JID_REDDRAGON/F',
             'JID_DRAGON_W', 'JID_DRAGON_R', 'JID_DRAGON_R/F', 'JID_DRAGON_B'),
        )

    def test_laguzguard_halves_the_complete_hit_before_miracle(self):
        # Exercise the original accessory lookup, trait test and division.
        def accessory():
            self.assertEqual(self.u.reg_read(reg(3)), D)
            return SLOT

        self.callbacks[0x80036F10] = accessory
        self.callbacks[mastery.SKILL] = lambda: (
            int(laguz) if self.u.reg_read(reg(4)) == 8 else self.has_skill())
        word(self.u, dragon_mastery.FLAG, 1)
        word(self.u, dual.FLAG, 1)
        word(self.u, A + 0x1BC, 0x300)
        word(self.u, A + dragon_mastery.SKILL_WORD, dragon_mastery.BIT)
        half(self.u, JOB + 0x38, 94)
        for sid, item, bonus in ((None, 69, 11), (dual.HAWK, 72, 7), (dual.RAVEN, 189, 7)):
            half(self.u, ITEM + 14, item)
            for guarded, laguz in ((False, True), (True, False), (True, True)):
                word(self.u, TAG + 0x504, 0x20000 if guarded else 0)
                for base in (0, 10, 11, 16, 22):
                    half(self.u, A + 0x298, 24 + base)
                    extra = base if sid is None else bonus
                    for result, damage in ((0x50, base), (0x51, 3 * base), (0x52, 0)):
                        byte(self.u, A + 0x295, result)
                        with self.subTest(item=item, guarded=guarded, laguz=laguz,
                                          base=base, result=result):
                            total = damage + extra if result != 0x52 else 0
                            expected = total // 2 if guarded and laguz else total
                            actual, _, rolls = self.strike(sid, hp=120, damage=damage)
                            self.assertEqual(actual, expected)
                            self.assertEqual(len(rolls), int(result != 0x52))

    def test_ire_uses_one_ordinary_damage_addition_after_hit(self):
        ire = dragon_mastery
        word(self.u, ire.FLAG, 1)
        word(self.u, A + ire.SKILL_WORD, ire.BIT)
        word(self.u, A + 0x1BC, 0x300)
        half(self.u, JOB + 0x38, 94)
        half(self.u, ITEM + 0x0E, 69)
        self.rhythm = -5
        marks = []
        self.callbacks[presentation.MARK_ROAR] = lambda: marks.append(self.u.reg_read(reg(4))) or 0
        self.u.hook_add(UC_HOOK_CODE, self.stub,
                        begin=presentation.MARK_ROAR, end=presentation.MARK_ROAR)
        for result, damage, expected in ((0x50, 10, 20), (0x51, 30, 40), (0x52, 0, 0)):
            with self.subTest(result=result):
                marks.clear()
                byte(self.u, A + 0x295, result)
                self.assertEqual(self.strike(hp=120, damage=damage),
                                 (expected, 0, [] if result == 0x52 else [8]))
                self.assertEqual(marks, [] if result == 0x52 else [ire.IRE_NOTICE])
        byte(self.u, A + 0x295, 0x50)
        self.rn = 8
        self.assertEqual(self.strike(), (10, 0, [8]))
        self.rn = 0
        for address, value, restored, write in (
            (A + 0x1BC, 0x100, 0x300, word),
            (JOB + 0x38, 10, 94, half),
            (ITEM + 0x0E, 66, 69, half),
            (D + 0x1C4, 1 << 31, 0, word),
            (D + 0x1BC, 1 << 23, 0, word),
            (hunt.BATTLE + 0xCAC, 0x4000, 0, word),
            (ire.FLAG, 0, 1, word),
        ):
            with self.subTest(address=hex(address)):
                write(self.u, address, value)
                self.assertEqual(self.strike(), (10, 0, []))
                write(self.u, address, restored)

    def test_ire_supports_the_optional_black_dragon_breath(self):
        from black_dragon_breath_item import ITEM_ID
        from class_critical import JOB_INIT

        ire = dragon_mastery
        word(self.u, ire.FLAG, 1)
        word(self.u, A + ire.SKILL_WORD, ire.BIT)
        word(self.u, A + 0x1BC, 0x300)
        half(self.u, JOB + 0x38, 93)
        half(self.u, ITEM + 0x0E, ITEM_ID)
        code, hooks, _ = ire.build(next_init=JOB_INIT, black_dragon=True)
        install(self.u, code, hooks)
        self.callbacks[presentation.MARK_ROAR] = lambda: 0
        self.u.hook_add(UC_HOOK_CODE, self.stub,
                        begin=presentation.MARK_ROAR, end=presentation.MARK_ROAR)
        self.assertEqual(self.strike(), (20, 0, [13]))
        half(self.u, JOB + 0x38, 80)
        self.assertEqual(self.strike(), (10, 0, []))

    def test_dragon_save_and_recruit_grant_once_with_fixed_boon(self):
        ire = dragon_mastery
        table = 0x806B2000
        boon_record = table + 40 * ire.BOON
        sda = self.u.reg_read(reg(13))
        word(self.u, sda - 0x7BB8, table)
        items = 0x806B5000
        book = items + (ire.IRE_SCROLL - 1) * 72
        word(self.u, sda - 0x7BC0, 201)
        word(self.u, sda - 0x7BBC, items)
        half(self.u, book + 0x0E, ire.IRE_SCROLL)
        self.u.mem_write(boon_record + 24, bytes((73, 41, 20, 1, 6)))
        word(self.u, boon_record + 32, 0x806B4000)
        word(self.u, boon_record + 36, 0x806B4010)
        renewal_record = table + 40 * ire.RENEWAL
        self.u.mem_write(renewal_record + 24, bytes((12, 7, 15)))
        word(self.u, ire.FLAG, 1)

        def call(start, end, *args):
            for r, value in enumerate(args, 3):
                self.u.reg_write(reg(r), value)
            self.u.reg_write(p.UC_PPC_REG_LR, RETURN)
            self.u.emu_start(start, end, count=5000)
            self.assertEqual(self.u.reg_read(p.UC_PPC_REG_PC), end)
            return self.u.reg_read(reg(3))

        call(ire.SKILL_INIT, RETURN, 1)
        self.assertEqual(bytes(self.u.mem_read(boon_record + 24, 5)), bytes((73, 41, 15, 0, 0)))
        self.assertEqual(bytes(self.u.mem_read(boon_record + 32, 8)), bytes(8))
        self.assertEqual(call(0x800195B4, RETURN, ire.IRE), ire.RECORD)
        self.assertEqual(bytes(self.u.mem_read(ire.RECORD + 24, 5)), bytes((100, 95, 20, 1, 8)))
        expected_help = ire.encode_map_help(ire.IRE_HELP) + b'\0'
        for accessor in (0x8010318C, 0x801031E4):
            help_ptr = call(accessor, RETURN, ire.RECORD)
            self.assertEqual(bytes(self.u.mem_read(help_ptr, len(expected_help))), expected_help)
        self.assertEqual(bytes(self.u.mem_read(renewal_record + 24, 3)), bytes((12, 7, 10)))

        for site, end, owner, roster in (
            (ire.ROSTER_SITE, ire.NATIVE_ASSIGN, 49, 0x802C8364),
            (ire.LOAD_SITE, ire.NATIVE_LOAD_END, 58, 0x802C83A0),
            (ire.LOAD_SITE, ire.NATIVE_LOAD_END, 49, 0x802C8370),
            (ire.DEPLOY_SITE, ire.NATIVE_REFRESH_MODEL, 49, 0x802C8364),
            (ire.DEPLOY_SITE, ire.NATIVE_REFRESH_MODEL, 49, 0x802C8370),
        ):
            allowed = roster != 0x802C8370
            half(self.u, PERSON + 0x18, owner)
            word(self.u, A + 0x190, roster)
            word(self.u, A + 0x1C4, 1 << 7)
            word(self.u, A + ire.SKILL_WORD, 4)
            self.u.mem_write(A + 0x1EC, bytes(32))
            call(site, end, A, roster)
            self.assertEqual(int.from_bytes(self.u.mem_read(A + 0x1C4, 4), "big"), (1 << 7) | ((1 << 9) if allowed else 0))
            marked = ire.GRANTED if allowed else 0
            learned = ire.BIT if allowed and owner == ire.NASIR else 0
            placed = struct.pack('>II', book, 0x01000000) if allowed and owner == ire.ENA else bytes(8)
            self.assertEqual(int.from_bytes(self.u.mem_read(A + ire.SKILL_WORD, 4), "big"), 4 | marked | learned)
            self.assertEqual(bytes(self.u.mem_read(A + 0x1EC, 8)), placed)
            if allowed:
                word(self.u, A + ire.SKILL_WORD, ire.GRANTED | 4)
                call(site, end, A, roster)
                self.assertEqual(int.from_bytes(self.u.mem_read(A + ire.SKILL_WORD, 4), "big"), ire.GRANTED | 4)
                self.assertEqual(bytes(self.u.mem_read(A + 0x1EC, 32)), placed + bytes(24))
        half(self.u, PERSON + 0x18, ire.ENA)
        word(self.u, A + 0x190, 0x802C8364)
        word(self.u, A + ire.SKILL_WORD, 0)
        self.u.mem_write(A + 0x1EC, struct.pack('>8I', *([items, 0x01000000] * 4)))
        self.u.mem_write(ire.CONVOY, struct.pack('>2I', items, 0x01000000) * ire.CONVOY_CAPACITY)
        call(ire.LOAD_SITE, ire.NATIVE_LOAD_END, A)
        self.assertEqual(bytes(self.u.mem_read(A + ire.SKILL_WORD, 4)), bytes(4))
        last = ire.CONVOY + (ire.CONVOY_CAPACITY - 1) * 8
        self.u.mem_write(last, bytes(8))
        call(ire.LOAD_SITE, ire.NATIVE_LOAD_END, A)
        self.assertEqual(bytes(self.u.mem_read(last, 8)), struct.pack('>II', book, 0x01000000))
        self.assertEqual(bytes(self.u.mem_read(A + ire.SKILL_WORD, 4)), struct.pack('>I', ire.GRANTED))
        import skills as refunds

        for address, value in ire.protect_refund(refunds.build()).items():
            word(self.u, address, value)
        self.assertEqual(call(refunds.ENTRY, RETURN, A + 0x1BC, ire.BOON), A + 0x1BC)

    def test_fixed_boon_counts_for_capacity_and_never_occupies_a_remove_cursor(self):
        table, panel, status, pad = 0x806B2000, 0x806B4000, 0x806B4100, 0x806B4200
        boon = table + 40 * dragon_mastery.BOON
        shade = table + 40 * 42
        sda = self.u.reg_read(reg(13))
        word(self.u, sda - 0x7BB8, table)
        word(self.u, sda - 0x7B60, pad)
        word(self.u, panel + 0x4C, A)
        word(self.u, status + 0x58, A)
        for sid in (9, 42, dragon_mastery.BOON):
            word(self.u, table + 40 * sid, 0x806B4400 + 4 * sid)
        byte(self.u, table + 40 * 9 + 24, 9)  # Native hidden transformation skill
        word(self.u, JOB + 0x1C, 1 << 9)
        word(self.u, A + 0x1BC, 1 << 9)
        self.u.mem_write(shade + 24, bytes((42, 2, 15)))
        self.u.mem_write(boon + 24, bytes((73, 41, 15)))
        word(self.u, A + 0x1C0, 1 << (42 % 32))
        word(self.u, A + 0x1C4, 1 << (dragon_mastery.BOON % 32))
        word(self.u, A + dragon_mastery.SKILL_WORD, dragon_mastery.BIT)
        self.callbacks[0x80144F04] = lambda: 0  # cursor sound
        self.u.hook_add(UC_HOOK_CODE, self.stub, begin=0x80144F04, end=0x80144F04)

        def call(address, arg=panel):
            self.u.reg_write(reg(3), arg)
            self.u.reg_write(p.UC_PPC_REG_LR, RETURN)
            self.u.emu_start(address, RETURN, count=150000)
            self.assertEqual(self.u.reg_read(p.UC_PPC_REG_PC), RETURN)
            return self.u.reg_read(reg(3))

        def move(button):
            word(self.u, pad + 4, button)
            word(self.u, pad + 0xC, button)
            call(0x80178220)
            return int.from_bytes(self.u.mem_read(panel + 0x3E, 2), 'big', signed=True)

        word(self.u, dragon_mastery.FLAG, 1)
        self.assertEqual(call(0x80179B7C, A), 50)
        self.assertEqual(call(0x80179448), 2)
        half(self.u, panel + 0x3E, 2)  # stale third cursor from older code
        call(0x80179348)
        self.assertEqual(call(0x801790BC), dragon_mastery.RECORD)
        self.assertEqual(move(4), 0)
        self.assertEqual(call(0x801790BC), shade)
        self.assertEqual(move(8), 1)
        self.assertEqual(call(0x801790BC), dragon_mastery.RECORD)
        call(0x8007CAA4, status)
        self.assertEqual(bytes(self.u.mem_read(status + 0x40, 12)),
                         struct.pack('>3I', boon, shade, dragon_mastery.RECORD))

        word(self.u, A + 0x1C0, 0)
        word(self.u, A + dragon_mastery.SKILL_WORD, 0)
        self.assertEqual(call(0x80179B7C, A), 15)
        self.assertEqual(call(0x80179448), 0)
        self.assertEqual(move(4), -1)
        self.assertEqual(call(0x801790BC), 0)

        word(self.u, dragon_mastery.FLAG, 0)
        half(self.u, panel + 0x3E, 0)
        self.assertEqual(call(0x80179448), 1)
        self.assertEqual(call(0x801790BC), boon)

    def test_field_roar_rolls_once_and_ignores_the_old_use_limit(self):
        word(self.u, dual.FLAG, 1)
        word(self.u, mastery.radiant.FLAG, 1)
        word(self.u, hunt.CONTEXT, A)
        word(self.u, hunt.CONTEXT + 4, D)
        word(self.u, A + 0x1A0, 0x1000)
        self.u.reg_write(reg(0), 0x1000)
        self.u.emu_start(0x800757AC, 0x800757BC, count=30)
        self.assertEqual(self.u.reg_read(p.UC_PPC_REG_PC), 0x800757BC)

        self.callbacks[dual.LUCK] = lambda: 14
        sound = 0x80144F04
        self.callbacks[sound] = lambda: 0
        self.u.hook_add(UC_HOOK_CODE, self.stub, begin=sound, end=sound)
        support = []
        self.callbacks[active.START_SUPPORT] = lambda: support.append(self.u.reg_read(reg(3))) or 0
        self.u.hook_add(UC_HOOK_CODE, self.stub, begin=active.START_SUPPORT, end=active.START_SUPPORT)
        for roll, destination in ((77, 0x80026F00), (78, 0x80027348)):
            self.chances.clear()
            self.rn = roll
            self.u.reg_write(reg(31), hunt.CONTEXT)
            self.u.emu_start(0x80026EFC, destination, count=150)
            self.assertEqual(self.u.reg_read(p.UC_PPC_REG_PC), destination)
            self.assertEqual(self.chances, [78])
        for skill, luck, rate in ((5, 40, 35), (20, 20, 65), (40, 5, 85)):
            with self.subTest(skill=skill, luck=luck):
                self.callbacks[dual.SKILL] = lambda: skill
                self.callbacks[dual.LUCK] = lambda: luck
                self.rn = rate - 1
                self.chances.clear()
                self.u.emu_start(0x80026EFC, 0x80026F00, count=150)
                self.assertEqual(self.u.reg_read(p.UC_PPC_REG_PC), 0x80026F00)
                self.assertEqual(self.chances, [rate])
        self.immune = True
        self.chances.clear()
        self.u.emu_start(0x80026EFC, 0x80027348, count=100)
        self.assertEqual(self.u.reg_read(p.UC_PPC_REG_PC), 0x80027348)
        self.assertEqual(self.chances, [])
        self.assertEqual(support, [A, A])  # miss and immunity still spend an action

    def test_field_roar_targets_adjacent_tiles_and_respects_map_bounds(self):
        visited = []
        callback = 0x8002C67C
        self.callbacks[callback] = lambda: visited.append(self.u.reg_read(reg(4))) or 0
        self.u.hook_add(UC_HOOK_CODE, self.stub, begin=callback, end=callback)
        native = 0x80029214
        occupants, units = 0x802C8625, 0x802AF5E4
        map_base = occupants - 0x0D

        def gather(x, y, tiles, expected, *, switches=(1, 1), edges=0xF):
            self.u.mem_write(occupants, bytes(64 * 64))
            half(self.u, map_base + 0x408E + (y * 64 + x) * 2, edges)
            byte(self.u, A + 0x19E, x)
            byte(self.u, A + 0x19F, y)
            for (tx, ty), occupant in tiles.items():
                byte(self.u, occupants + ty * 64 + tx, occupant)
            word(self.u, dual.FLAG, switches[0])
            word(self.u, mastery.radiant.FLAG, switches[1])
            visited.clear()
            self.u.reg_write(reg(3), A)
            self.u.reg_write(p.UC_PPC_REG_LR, RETURN)
            self.u.emu_start(native, RETURN, count=3000)
            self.assertEqual(self.u.reg_read(p.UC_PPC_REG_PC), RETURN)
            self.assertEqual(visited, [units + (i - 1) * 0x280 for i in expected])

        targets = {(20, 19): 1, (21, 20): 2, (20, 21): 3, (19, 20): 4,
                   (20, 18): 5, (21, 19): 6, (22, 20): 7, (21, 21): 8,
                   (20, 22): 9, (19, 21): 10, (18, 20): 11, (19, 19): 12,
                   (20, 20): 13, (23, 20): 14}
        gather(20, 20, targets, [1, 2, 3, 4])
        gather(20, 20, {tile: i for tile, i in targets.items() if i > 4}, [])
        gather(0, 0, {(1, 0): 1, (1, 1): 2, (2, 0): 3, (0, 2): 4,
                      (0, 1): 5, (63, 0): 6}, [1, 5], edges=0b0110)

    def test_active_vortex_awards_native_fixed_exp_and_preserves_the_casters_gauge(self):
        word(self.u, dual.FLAG, 1)
        word(self.u, active.ACTION, A)
        byte(self.u, active.ACTION + 8, active.VORTEX_ACTION)
        byte(self.u, ARMY + 8, 0)
        awarded = []
        self.callbacks[active.NATIVE_FIXED_EXP] = lambda: awarded.append(self.u.reg_read(reg(4))) or 0
        self.u.hook_add(UC_HOOK_CODE, self.stub, begin=active.NATIVE_FIXED_EXP, end=active.NATIVE_FIXED_EXP)
        for form, exp in ((0x100, active.HUMAN_EXP), (0x300, active.BEAST_EXP)):
            word(self.u, A + 0x1BC, form)
            byte(self.u, A + 0x19C, 12)
            self.u.reg_write(reg(3), A)
            self.u.emu_start(0x80027044, 0x80027048, count=60)
            self.assertEqual(awarded[-1], exp)
            self.u.reg_write(reg(3), A)
            self.u.emu_start(0x80025E80, 0x80025E84, count=60)
            self.assertEqual(self.u.reg_read(reg(3)), 0)
            self.assertEqual(self.u.mem_read(A + 0x19C, 1)[0], 12)

    def test_tibarn_great_shield_has_its_own_capacity_and_native_roll(self):
        word(self.u, dual.FLAG, 1)
        self.u.reg_write(reg(3), active.SHIELD_ID)
        self.u.reg_write(p.UC_PPC_REG_LR, RETURN)
        self.u.emu_start(0x800195B4, RETURN, count=30)
        self.assertEqual(self.u.reg_read(reg(3)), active.SHIELD_RECORD)
        self.assertEqual(self.u.mem_read(active.SHIELD_RECORD + 0x18, 3), b'\x62\x26\x0a')
        for person, should_grant in ((64, True), (66, False)):
            half(self.u, PERSON + 0x18, person)
            word(self.u, A + 0x1C8, 0)
            self.u.reg_write(reg(4), PERSON)
            self.u.reg_write(reg(28), A)
            self.u.emu_start(0x8003DEBC, 0x8003DEC0, count=30)
            self.assertEqual(self.u.mem_read(A + 0x1CB, 1)[0], 4 * should_grant)
        self.assertEqual(self.strike(defender_skill=dual.HAWK), (10, 0, []))
        self.assertEqual(self.strike(defender_skill=active.SHIELD_ID)[0], 0)
        self.assertIn(0x45, self.events)

    def test_great_shield_is_safely_skipped_by_native_skill_learning(self):
        for person in (64, 66):  # Tibarn and a unit who cannot receive his skill.
            with self.subTest(person=person):
                half(self.u, PERSON + 0x18, person)
                self.u.reg_write(reg(3), active.SHIELD_RECORD)
                self.u.reg_write(reg(4), A)
                self.u.reg_write(p.UC_PPC_REG_LR, RETURN)
                self.u.emu_start(0x8010323C, RETURN, count=100)
                self.assertEqual(self.u.reg_read(p.UC_PPC_REG_PC), RETURN)
                self.assertEqual(self.u.reg_read(reg(3)), 0)

    def test_bird_masteries_slide_only_on_a_natural_landed_hit(self):
        word(self.u, dual.FLAG, 1)
        word(self.u, HUD_FLAG, 1)
        word(self.u, A + 0x1BC, 0x200)
        for sid, item in ((dual.HAWK, 72), (dual.RAVEN, 189)):
            half(self.u, ITEM + 14, item)
            byte(self.u, A + dual.TONICS, 0x44)
            byte(self.u, D + dual.SLOW_BYTE, 0)
            self.rhythm = -2
            self.assertEqual(self.strike(sid), (17, 0, [12]))
            self.assertEqual(self.u.mem_read(D + dual.SLOW_BYTE, 1)[0], dual.SLOW if sid == dual.RAVEN else 0)
            self.assertEqual(self.u.mem_read(A + dual.TONICS, 1)[0], 0x67 if sid == dual.HAWK else 0x44)
            byte(self.u, A + 0x295, 0x51)
            self.assertEqual(self.strike(sid, damage=30), (37, 0, [12]))
            self.assertEqual(self.u.mem_read(A + 0x295, 1)[0], 0x51)
            byte(self.u, A + 0x295, 0x50)
            byte(self.u, D + dual.SLOW_BYTE, 0)
            self.assertEqual(self.strike(sid, defender_skill=95), (10, 0, []))
            self.immune = True
            self.assertEqual(self.strike(sid), (17, 0, [12]))
            self.assertEqual(self.u.mem_read(D + dual.SLOW_BYTE, 1)[0], 0)
            if sid == dual.HAWK:
                byte(self.u, A + dual.TONICS, 0xE4)
                self.assertEqual(self.strike(sid), (17, 0, [12]))
                self.assertEqual(self.u.mem_read(A + dual.TONICS, 1)[0], 0xE7)
            self.immune = False
        half(self.u, ITEM + 14, dual.VORTEX_ITEM)
        self.assertEqual(self.strike(dual.RAVEN), (10, 0, []))
        half(self.u, ITEM + 14, 189)
        word(self.u, hunt.BATTLE + 0xCAC, 0x4000)
        self.assertEqual(self.strike(dual.RAVEN), (10, 0, []))
        word(self.u, hunt.BATTLE + 0xCAC, 0)
        byte(self.u, A + 0x295, 0x52)
        self.assertEqual(self.strike(dual.RAVEN)[2], [])

    def test_active_vortex_slows_only_a_landed_hit_in_either_form(self):
        word(self.u, dual.FLAG, 1)
        half(self.u, ITEM + 14, dual.VORTEX_ITEM)
        for form in (0x100, 0x300):
            word(self.u, A + 0x1BC, form)
            for action, outcome, immune, slowed in ((active.VORTEX_ACTION, 0x50, False, True),
                                                    (active.VORTEX_ACTION, 0x51, False, True),
                                                    (active.VORTEX_ACTION, 0x52, False, False),
                                                    (active.VORTEX_ACTION, 0x50, True, False),
                                                    (hunt.ATTACK_ACTION, 0x50, False, False)):
                with self.subTest(form=form, action=action, outcome=outcome, immune=immune):
                    byte(self.u, D + dual.SLOW_BYTE, 1)
                    byte(self.u, active.ACTION + 8, action)
                    byte(self.u, A + 0x295, outcome)
                    self.immune = immune
                    self.assertEqual(self.strike(dual.RAVEN), (10, 0, []))
                    self.assertEqual(self.u.mem_read(D + dual.SLOW_BYTE, 1)[0], 1 | (dual.SLOW if slowed else 0))

    def test_vortex_subtracts_floor_quarter_of_current_speed(self):
        # Use the native Speed getter, including its final signed clamp.
        self.u.hook_del(self.stub_hooks[dual.SPEED])
        word(self.u, D + 0x188, PERSON)
        word(self.u, D + 0x18C, JOB)
        byte(self.u, JOB + 0x50, 40)
        native_bonus = 0x80037D38
        self.callbacks[native_bonus] = lambda: bonus & 0xffffffff
        self.u.hook_add(UC_HOOK_CODE, self.stub, begin=native_bonus, end=native_bonus)
        for base, bonus in [(n, 0) for n in range(41)] + [(21, 2), (21, 3), (21, -2), (1, -2)]:
            byte(self.u, D + 0x1AF, base)
            for enabled, status in ((1, 0), (1, 1), (1, dual.SLOW), (1, dual.SLOW | 1), (0, dual.SLOW)):
                with self.subTest(base=base, bonus=bonus, enabled=enabled, status=status):
                    word(self.u, dual.FLAG, enabled)
                    byte(self.u, D + dual.SLOW_BYTE, status)
                    self.u.reg_write(reg(3), D)
                    self.u.reg_write(p.UC_PPC_REG_LR, RETURN)
                    self.u.emu_start(dual.SPEED, RETURN, count=100)
                    self.assertEqual(self.u.reg_read(p.UC_PPC_REG_PC), RETURN)
                    speed = max(0, base + bonus)
                    penalty = speed // 4 if enabled and status & dual.SLOW else 0
                    self.assertEqual(self.u.reg_read(reg(3)), speed - penalty)

    def test_vortex_removes_a_four_point_follow_up_until_native_decay(self):
        word(self.u, dual.FLAG, 1)
        word(self.u, A + 0x1BC, 0x300)
        word(self.u, D + 0x188, PERSON)
        word(self.u, D + 0x18C, JOB)
        word(self.u, D + 0x190, ARMY)
        byte(self.u, JOB + 0x50, 40)
        byte(self.u, A + 0x1AF, 19)
        byte(self.u, D + 0x1AF, 23)
        byte(self.u, hunt.PHASE, 0)
        self.u.hook_del(self.stub_hooks[dual.SPEED])
        native_bonus = 0x80037D38
        self.callbacks[native_bonus] = lambda: 0
        self.u.hook_add(UC_HOOK_CODE, self.stub, begin=native_bonus, end=native_bonus)

        def call(address, unit, side=0):
            self.u.reg_write(reg(3), unit)
            self.u.reg_write(reg(4), side)
            self.u.reg_write(p.UC_PPC_REG_LR, RETURN)
            self.u.emu_start(address, RETURN, count=300)
            self.assertEqual(self.u.reg_read(p.UC_PPC_REG_PC), RETURN)
            return self.u.reg_read(reg(3))

        def check(speed, count):
            # Equal-weight ordinary weapons. Run both sides of the native
            # attack-count routine with the next battle's recomputed speeds.
            self.assertEqual(call(dual.SPEED, D), speed)
            for side in (0, 1):
                half(self.u, hunt.BATTLE + 0x29C, 19 if side else speed)
                half(self.u, hunt.BATTLE + 0x57C, speed if side else 19)
                self.assertEqual(call(0x801A2260, hunt.BATTLE, side), count)
                self.assertEqual(call(0x801A2260, hunt.BATTLE, 1-side), 1)

        for command in (True, False):
            with self.subTest(command=command):
                check(23, 2)
                byte(self.u, active.ACTION + 8, active.VORTEX_ACTION if command else hunt.ATTACK_ACTION)
                half(self.u, ITEM + 14, dual.VORTEX_ITEM if command else 74)
                self.strike(dual.RAVEN)
                check(18, 1)
                call(0x80101F18, D + 0x1A4)
                check(23, 2)

    def test_vortex_slow_does_not_refresh_across_command_and_counter_order(self):
        word(self.u, dual.FLAG, 1)
        word(self.u, A + 0x1BC, 0x300)
        word(self.u, D + 0x190, ARMY)
        enemy_phase = self.u.mem_read(ARMY + 8, 1)[0]

        def hit(command):
            byte(self.u, hunt.PHASE, 0 if command else enemy_phase)
            byte(self.u, active.ACTION + 8, active.VORTEX_ACTION if command else hunt.ATTACK_ACTION)
            half(self.u, ITEM + 14, dual.VORTEX_ITEM if command else 74)
            self.strike(dual.RAVEN)

        def update_status(entry=0x80101F18):
            self.u.reg_write(reg(3), D + 0x1A4)
            self.u.reg_write(reg(4), 0)
            self.u.reg_write(p.UC_PPC_REG_LR, RETURN)
            self.u.emu_start(entry, RETURN, count=100)
            self.assertEqual(self.u.reg_read(p.UC_PPC_REG_PC), RETURN)

        def flags():
            return (self.u.mem_read(D + dual.SLOW_BYTE, 1)[0],
                    self.u.mem_read(D + dual.SLOW_DELAY_BYTE, 1)[0])

        byte(self.u, D + dual.SLOW_DELAY_BYTE, 0x80)
        hit(command=True)
        hit(command=False)
        self.assertEqual(flags(), (dual.SLOW, 0x80))
        update_status()  # Enemy phase ends after an earlier player-phase Vortex.
        self.assertEqual(flags(), (0, 0x80))

        hit(command=False)
        self.assertEqual(flags(), (dual.SLOW, 0x80 | dual.SLOW_DELAY))
        update_status()  # Partial enemy phase, when the counter happened.
        self.assertEqual(flags(), (dual.SLOW, 0x80))
        hit(command=True)
        hit(command=False)
        self.assertEqual(flags(), (dual.SLOW, 0x80))
        update_status()  # First complete enemy phase ends.
        self.assertEqual(flags(), (0, 0x80))

        hit(command=False)
        update_status(0x80101E3C)  # Native Restore clears both fields.
        self.assertEqual(flags(), (0, 0x80))

    def test_dual_skill_and_command_help_use_their_own_text(self):
        word(self.u, dual.FLAG, 1)
        word(self.u, mastery.radiant.FLAG, 1)
        record = TAG + 0x600

        def check(address, text):
            self.u.reg_write(reg(3), record)
            self.u.reg_write(p.UC_PPC_REG_LR, RETURN)
            self.u.emu_start(address, RETURN, count=120)
            self.assertEqual(self.u.reg_read(p.UC_PPC_REG_PC), RETURN)
            payload = encode_map_help(text) + b'\0'
            self.assertEqual(bytes(self.u.mem_read(self.u.reg_read(reg(3)), len(payload))), payload)

        for sid, skill_help, command_help, command in (
            (dual.HAWK, dual.HAWK_SKILL_HELP, dual.GUARD_HELP,
             int.from_bytes(self.u.mem_read(dual.HAWK_VT + 16, 4), 'big')),
            (dual.RAVEN, dual.RAVEN_SKILL_HELP, dual.VORTEX_HELP, 0x800755A8),
            (dual.ROAR, dual.ROAR_SKILL_HELP, dual.ROAR_HELP, 0x80075728),
        ):
            byte(self.u, record + 0x18, sid)
            for address in mastery.radiant.HELP_SITES:
                check(address, skill_help)
            check(command, command_help)

    def test_revised_help_respects_the_gameplay_switches(self):
        record = TAG + 0x600

        def get(address, end):
            self.u.reg_write(reg(1), 0x813FE000)
            self.u.reg_write(reg(3), record)
            self.u.reg_write(p.UC_PPC_REG_LR, RETURN)
            self.u.emu_start(address, end, count=180)
            self.assertEqual(self.u.reg_read(p.UC_PPC_REG_PC), end)
            return self.u.reg_read(reg(3))

        def check(address, expected):
            actual = get(address, RETURN)
            self.assertEqual(bytes(self.u.mem_read(actual, len(expected) + 1)), expected + b'\0')

        for sid, flag, expected in (
            (mastery.ASTRA, mastery.FLAG, encode_map_help(tactical_help.ASTRA_HELP)),
            (mastery.AETHER, mastery.FLAG, encode_map_help(tactical_help.AETHER_HELP)),
            (parity_command.SKILL_ID, parity_command.FLAG, encode_map_help(tactical_help.PARITY_HELP)),
            (dragon_mastery.BOON, dragon_mastery.FLAG,
             tactical_help.BOON_NATIVE + b'\n' + encode_map_help('不能卸下，占15CP')),
        ):
            byte(self.u, record + 0x18, sid)
            for address in mastery.radiant.HELP_SITES:
                word(self.u, flag, 1)
                check(address, expected)
                word(self.u, flag, 0)
                self.assertEqual(get(address, address + 4), record)

        address = beorcguard_movement.HELP_SITE
        half(self.u, record + 14, tactical_help.BLOSSOM_BOOK)
        word(self.u, general_skill_books.FLAG, 1)
        check(address, tactical_help.BLOSSOM_HELP)
        word(self.u, general_skill_books.FLAG, 0)
        self.assertEqual(get(address, address + 4), record)

        half(self.u, record + 14, beorcguard_movement.BEORCGUARD_ID)
        word(self.u, beorcguard_movement.FLAG, 1)
        check(address, beorcguard_movement.HELP_BODY)

    def test_bird_bonus_still_allows_native_miracle(self):
        word(self.u, dual.FLAG, 1)
        word(self.u, A + 0x1BC, 0x200)
        half(self.u, ITEM + 14, 72)
        self.assertEqual(self.strike(dual.HAWK, defender_skill=46, hp=16), (8, 0, [14, 99]))
        self.assertIn(0x46, self.events)

    def test_bird_wrath_selects_private_packs_only_for_matching_instances(self):
        effect_key = 0x80507700
        header = presentation.BIRD_EFFECTS
        _, (hawk_key, raven_key, ire_key), _, _, _ = bird_effect.resources()
        for pending, expected in ((dual.HAWK_NOTICE, hawk_key), (0, effect_key),
                                  (dual.RAVEN_NOTICE, raven_key), (dragon_mastery.IRE_NOTICE, ire_key)):
            byte(self.u, header + presentation.EFFECT_PENDING, pending)
            self.u.reg_write(reg(31), presentation.WRATH_EVENT - 0x35)
            self.u.reg_write(reg(3), effect_key)
            self.u.emu_start(presentation.FULL_LOAD_ENTRY, 0x80054B70, count=50)
            self.assertEqual(self.u.reg_read(reg(3)), expected)
        for key, expected, consumed in (
            (0x80507800, 0x80507800, 0),
            (effect_key, hawk_key, 1),
            (effect_key, effect_key, 2),
            (effect_key, raven_key, 3),
            (effect_key, ire_key, 4),
        ):
            self.u.reg_write(reg(1), 0x813fe000)
            self.u.reg_write(reg(3), key)
            self.u.reg_write(reg(4), 4)
            self.u.emu_start(presentation.FULL_EFFECT_ENTRY, presentation.FULL_EFFECT_SITE + 4, count=60)
            self.assertEqual(self.u.reg_read(reg(3)), expected)
            self.assertEqual(self.u.reg_read(reg(4)), 4)
            self.assertEqual(self.u.mem_read(header + presentation.EFFECT_READ, 1)[0], consumed)

    def test_map_ire_keeps_native_action_selection(self):
        _, hooks, preimages = presentation.build(birds=True)
        site = 0x80097F30
        self.assertNotIn(site, hooks)
        self.assertNotIn(site, preimages)
        self.assertEqual(bytes(self.u.mem_read(site, 4)), bytes.fromhex('4bffd2ad'))

    def test_dragon_map_launch_uses_each_native_strike_only_once(self):
        code, hooks, _ = breath.map_launch()
        install(self.u, code, hooks)
        launch = breath.MAP_LAUNCH_SITE + 4
        end = breath.MAP_LAUNCH_TAIL
        for continuation in (launch, end):
            self.u.hook_add(UC_HOOK_CODE, lambda u, *_: u.emu_stop(),
                            begin=continuation, end=continuation)
        proc, hud = TAG + 0x500, TAG + 0x600
        word(self.u, proc + 0x38, hud)
        word(self.u, hud, A)
        word(self.u, A + 0x28C, ITEM)
        self.u.reg_write(reg(29), proc)
        for item in (breath.WHITE_BREATH, breath.RED_BREATH, BLACK_BREATH, 72):
            half(self.u, ITEM + 0x0E, item)
            for remaining in (2, 1, 0, 0xFF):
                with self.subTest(item=item, remaining=remaining):
                    byte(self.u, proc + 0x41, remaining)
                    expected = end if item != 72 and remaining in (0, 0xFF) else launch
                    self.u.emu_start(breath.MAP_LAUNCH_SITE, RETURN, count=24)
                    self.assertEqual(self.u.reg_read(p.UC_PPC_REG_PC), expected)
                    self.assertEqual(self.u.reg_read(reg(3)), hud)
                    self.assertEqual(self.u.mem_read(proc + 0x41, 1), bytes([remaining]))

    def test_hawk_uses_maximum_resistance_and_native_phase_decay(self):
        word(self.u, dual.FLAG, 1)
        for native_water, result in ((0, 3), (2, 3), (7, 7)):
            with self.subTest(native_water=native_water):
                packed = (native_water << 5) | (4 << 2)
                byte(self.u, A + dual.TONICS, packed)
                self.u.reg_write(reg(3), A)
                self.u.reg_write(p.UC_PPC_REG_LR, RETURN)
                self.u.emu_start(dual.BUFF_CODE, RETURN, count=100)
                self.assertEqual(self.u.mem_read(A + dual.TONICS, 1)[0],
                                 (result << 5) | (4 << 2) | 3)
                self.u.reg_write(reg(3), A + 0x1A4)
                self.u.reg_write(reg(4), 1)
                self.u.reg_write(p.UC_PPC_REG_LR, RETURN)
                self.u.emu_start(0x80101F18, RETURN, count=100)
                self.assertEqual(self.u.mem_read(A + dual.TONICS, 1)[0],
                                 ((result - 1) << 5) | (3 << 2) | 2)

    def test_slow_expires_without_changing_snarl_or_other_statuses(self):
        word(self.u, dual.FLAG, 1)
        byte(self.u, A + dual.SLOW_BYTE, 0x9B)  # other negative effects + Snarl 3
        self.u.reg_write(reg(3), A + 0x1A4)
        self.u.reg_write(reg(4), 0)
        self.u.reg_write(p.UC_PPC_REG_LR, RETURN)
        self.u.emu_start(0x80101F18, RETURN, count=100)
        self.assertEqual(self.u.mem_read(A + dual.SLOW_BYTE, 1)[0], 0x92)


    def test_duel_luna_keeps_standard_luna_independent(self):
        word(self.u, mastery.DUEL_FLAG, 1)
        word(self.u, boss.FLAG, 1)
        byte(self.u, CHAPTER, mastery.BLACK_KNIGHT.chapter)
        half(self.u, PERSON + 0x18, mastery.BLACK_KNIGHT.person_id)
        half(self.u, JOB + 0x38, mastery.BLACK_KNIGHT.job_id)
        self.assertEqual(self.strike(48), (30, 0, [18]))
        byte(self.u, A + 0x295, 0x51)
        self.assertEqual(self.strike(48, damage=30), (50, 0, [18]))
        byte(self.u, A + 0x295, 0x50)
        word(self.u, mastery.FLAG, 0)
        self.assertEqual(self.strike(48), (30, 0, [18]))
        byte(self.u, CHAPTER, mastery.BLACK_KNIGHT.chapter - 1)
        self.assertEqual(self.strike(48), (22, 0, [27]))
        byte(self.u, CHAPTER, 31)
        half(self.u, PERSON + 0x18, boss.FINAL_FORM_ID)
        word(self.u, mastery.FLAG, 1)
        self.assertEqual(self.strike(57), (10, 0, [4]))


if __name__ == '__main__':
    unittest.main()
