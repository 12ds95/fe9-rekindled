"""Exercise the real skill-learning predicate with its item/identity resolver stubbed."""
import unittest

from test_phase1 import UC_HOOK_CODE, machine, p, reg, word
from general_skill_books import FLAG, SKILL_IDS, build


class GeneralSkillBooksTests(unittest.TestCase):
    def setUp(self):
        uc = machine()
        code, hooks, _ = build()
        for address, value in (code | hooks).items():
            word(uc, address, value)
        self.uc = uc
        skill, unit, refs = 0x80500000, 0x80501000, 0x80502000
        book, owner = 0x80503000, 0x80503020
        self.skill, self.unit = skill, unit
        word(uc, skill + 32, refs)
        word(uc, skill + 36, refs + 4)
        word(uc, refs, book)
        word(uc, refs + 4, owner)

        def resolve_condition(uc, address, size, data):
            self.assertEqual(uc.reg_read(reg(3)), unit)
            condition = uc.reg_read(reg(4))
            self.assertIn(condition, (book, owner))
            uc.reg_write(reg(3), int(self.owns_book if condition == book else self.allowed))
            uc.reg_write(p.UC_PPC_REG_PC, uc.reg_read(p.UC_PPC_REG_LR))

        uc.hook_add(UC_HOOK_CODE, resolve_condition, begin=0x80036C50, end=0x80036C50)
        def resolve_skill(uc, address, size, data):
            self.assertEqual(uc.reg_read(reg(3)), 68)
            self.resolutions += 1
            uc.reg_write(reg(3), 0x80504000 if self.available else 0)
            uc.reg_write(p.UC_PPC_REG_PC, uc.reg_read(p.UC_PPC_REG_LR))

        uc.hook_add(UC_HOOK_CODE, resolve_skill, begin=0x800195B4, end=0x800195B4)
        self.initial = uc.context_save()

    def eligible(self, skill_id, *, enabled, owns_book=True, allowed=False,
                 prerequisite=True, available=True):
        uc = self.uc
        uc.context_restore(self.initial)
        word(uc, FLAG, enabled)
        self.resolutions, self.available = 0, available
        word(uc, self.unit + 0x1C4, 16 if prerequisite else 0)
        self.owns_book, self.allowed = owns_book, allowed
        uc.mem_write(self.skill + 24, bytes([skill_id, 1, 15, 1, 1]))
        uc.reg_write(reg(3), self.skill)
        uc.reg_write(reg(4), self.unit)
        uc.emu_start(0x8010323C, 0x80005500, count=1000)
        self.assertEqual(uc.reg_read(p.UC_PPC_REG_PC), 0x80005500)
        return uc.reg_read(reg(3))

    def test_three_books_and_required_book_check(self):
        for skill_id in SKILL_IDS:
            with self.subTest(skill=skill_id):
                self.assertEqual(self.eligible(skill_id, enabled=1), 1)
                self.assertEqual(self.eligible(skill_id, enabled=1, owns_book=False), 0)
                self.assertEqual(self.eligible(skill_id, enabled=0), 0)
                self.assertEqual(self.eligible(skill_id, enabled=0, allowed=True), 1)

    def test_other_person_and_class_limits_still_apply(self):
        for skill_id in (24, 48, 72, 81, 82):
            with self.subTest(skill=skill_id):
                self.assertEqual(self.eligible(skill_id, enabled=1), 0)
                self.assertEqual(self.eligible(skill_id, enabled=1, allowed=True), 1)

    def test_allowlist_for_every_refundable_skill(self):
        from itertools import product
        from skills import SCROLLS

        # Inject both requirements, even for skills without a native owner limit.
        # This guards against broadening the exception to adjacent mastery IDs.
        self.assertEqual(set(SKILL_IDS), {11, 12, 75})
        self.assertEqual(len(set(SCROLLS.values())), 28)
        for sid, enabled, owns, allowed in product(SCROLLS, (0, 1), (False, True), (False, True)):
            expected = owns and (allowed or (enabled and sid in (11, 12, 75)))
            self.assertEqual(self.eligible(sid, enabled=enabled, owns_book=owns, allowed=allowed),
                             int(expected), (sid, enabled, owns, allowed))

    def test_sid_69_also_requires_sid_68(self):
        from itertools import product
        for enabled, owns, allowed, learned, available in product((False, True), repeat=5):
            result = self.eligible(69, enabled=enabled, owns_book=owns, allowed=allowed,
                                   prerequisite=learned, available=available)
            self.assertEqual(self.resolutions, int(owns and learned))
            self.assertEqual(result, int(owns and allowed and learned and available))
