"""Chinese text fixes must work without a custom texture directory."""

import unittest

from test_phase1 import machine, p, reg, word
import chinese_dialogue as dialogue
import chinese_prompts as prompts


class ChineseMessages(unittest.TestCase):
    def test_common(self):
        bank = dialogue.bank("Mess/common.m")
        raw = bytearray(dialogue.raw_bank("Mess/common.m"))
        self.assertEqual(len(prompts.guarded()), 25)
        for addr, old, new in list(prompts.words(raw)):
            i = addr - prompts.BASE
            raw[i : i + 4] = new.to_bytes(4, "big")
        self.assertEqual(
            raw[0x8610:0x8622].hex(), "408e679770407b307d508c6f95c0984a8148"
        )
        self.assertEqual(raw[0x9AC4:0x9AC8], b"@{0}")
        self.assertIn(b"@$0", bank["MESS_EDU_EXP_BONUS_CONFIRM"])

    def test_native_bank_addresses(self):
        # Read through the game's key lookup on cold boot. A wrong base silently
        # fails every guard, including the switch for chapter message correction.
        for base, confirm, rest in (
            (prompts.BASE, 0x8096AED0, 0x8096C378),
            (prompts.NO_RECRUIT_BASE, 0x8096AE90, 0x8096C338),
            (prompts.PLUS_BASE, 0x8096AB30, 0x8096BFD8),
        ):
            rows = {a: (old, new) for a, old, new in prompts.guarded(base)}
            self.assertEqual(rows[confirm], (0x40402430, 0x408E6797))
            self.assertEqual(rows[rest + 12], (0x40243020, 0x407B307D))
            self.assertEqual(len(rows), 25)

    def test_registration(self):
        self.assertEqual(len(prompts.full_rows()), 50)
        for base in (prompts.BASE, prompts.NO_RECRUIT_BASE, prompts.PLUS_BASE):
            with self.subTest(base=hex(base)):
                self.check_registration(base)

    def check_registration(self, base):
        words, hooks, _ = dialogue.extension(base)
        u = machine()
        ptr = 0x80500000
        stop = 0x80005500
        for a, v in (words | hooks).items():
            word(u, a, v)
        expected = {}
        for h, key, raw, pos, old, new in dialogue.changes():
            before, intermediate = expected.get(h, (raw, raw))
            self.assertEqual(raw, intermediate)
            expected[h] = (before, raw[:pos] + new + raw[pos + len(old) :])
        for h, (before, after) in expected.items():
            for site in hooks:
                for enabled, source, dst in [
                    (False, before, before),
                    (True, before, after),
                    (True, after, after),
                    (True, b"abc", b"abc"),
                ]:
                    word(u, base + prompts.CONFIRM, 0x408E6797 if enabled else 0x40402430)
                    u.mem_write(ptr, source + b"\0END")
                    for n, v in [(3, 123), (4, ptr), (7, h)]:
                        u.reg_write(reg(n), v)
                    u.reg_write(p.UC_PPC_REG_LR, stop)
                    u.emu_start(site, stop, count=350000)
                    self.assertEqual(u.reg_read(p.UC_PPC_REG_PC), stop)
                    self.assertEqual(u.reg_read(reg(3)), 123)
                    self.assertEqual(u.mem_read(ptr, len(dst) + 1), dst + b"\0", hex(h))
                    self.assertEqual(u.mem_read(ptr + len(source) + 1, 3), b"END")

    def test_visible_kana_and_script_controls(self):
        import re

        corrected = {}
        for h, key, raw, pos, old, new in dialogue.changes():
            corrected[h] = (key, raw[:pos] + new + raw[pos + len(old) :])
        replacements = unused = total = 0
        for stem in [f"c{i:02}" for i in range(1, 32)] + [
            "tut",
            "yell",
            "ending",
            "progressive",
        ]:
            for key, before in dialogue.bank("Mess/" + stem + ".m").items():
                total += 1
                match = corrected.get(dialogue.keyhash(key))
                after = before
                if match:
                    self.assertEqual(match[0], key)
                    replacements += 1
                    after = match[1]
                    self.assertLessEqual(len(after), len(before))
                    self.assertEqual(
                        re.findall(rb"\$[a-zA-Z0-9]+|\n|\|", after),
                        re.findall(rb"\$[a-zA-Z0-9]+|\n|\|", before),
                    )
                text = after.decode("cp932", "replace")
                visible = re.sub(r"\$[a-zA-Z0-9]+[^|\n$]*\|", "", text)
                if "このメッセージ" in visible:
                    unused += 1
                    continue
                self.assertIsNone(re.search("[ぁ-ヺ]", visible), key)
        self.assertEqual((total, replacements, unused), (2628, 52, 131))
