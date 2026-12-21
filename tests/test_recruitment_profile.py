"""Compare the complete public write sets with recruitment switched both ways."""
from pathlib import Path
import unittest
from unittest.mock import patch


class RecruitmentProfileTests(unittest.TestCase):
    def test_switch_retains_other_tactical_writes_in_both_variants(self):
        from build_playtest_bundle import groups
        import black_dragon_profile as installer

        import chinese_prompts as prompts

        def effective_writes(text, prompt_base=None):
            definitions, enabled = groups(text)
            writes = {}
            for group in enabled:
                rows = definitions[group]
                if group == prompts.NAME and prompt_base is not None:
                    # Both common.m layouts are present in a switchable INI.
                    # full_rows simulates both guarded passes on each bank.
                    self.assertEqual(rows, prompts.full_rows())
                    rows = prompts.rows(prompt_base)
                for line in rows:
                    address = int(line.split(':', 1)[0], 16)
                    self.assertEqual(writes.setdefault(address, line), line, (group, hex(address)))
            return writes

        baseline = (Path(__file__).resolve().parents[1] / 'patches/tactical/GFEJ01.ini').read_text()
        candidate = installer.candidate(swords=True, knives=True, recruitment=True, recruitment_full=True)
        with patch.object(installer, 'candidate', return_value=candidate):
            isolated, _ = installer.generate(baseline)
            stock_writes = effective_writes(baseline)
            recruited_writes = effective_writes(isolated)
            self.assertNotEqual(stock_writes, recruited_writes)
            for switch, expected in ((False, stock_writes), (True, recruited_writes)):
                with self.subTest(switch=switch):
                    text, manifest = installer.generate(baseline, switch=switch)
                    choice = f'{installer.RECRUITMENT} {"ON" if switch else "OFF"}'
                    self.assertEqual(manifest['recruitment_switch']['enabled'], choice)
                    self.assertEqual([name for name in groups(text)[1] if name != choice], groups(baseline)[1])
                    base = prompts.BASE if switch else prompts.NO_RECRUIT_BASE
                    self.assertEqual(effective_writes(text, base), expected)
