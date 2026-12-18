import unittest
from types import SimpleNamespace

from enemy_ai_benchmark import (
    EnemyPlan, LocalStudy, MAX_PHASE_PROBES, StaffStudy, arsenal, healing, local_task,
    pair_value, probability,
)


class BenchmarkTests(unittest.TestCase):
    def test_two_rn(self):
        for hit in (0, 1, 49, 50, 51, 69, 81, 100):
            success = sum((a + b) // 2 < hit for a in range(100) for b in range(100))
            self.assertAlmostEqual(probability(hit), success / 10000)

    def test_continuation_respects_occupied_tile_and_overkill(self):
        target = SimpleNamespace(health=15)
        first = EnemyPlan('attack', (1, 2), target=target, damage=20, hit=50)
        blocked = EnemyPlan('attack', (1, 2), target=target, damage=20, hit=100)
        free = EnemyPlan('attack', (2, 1), target=target, damage=20, hit=100)
        self.assertAlmostEqual(pair_value(first, [blocked]), 35 * probability(50))
        self.assertAlmostEqual(pair_value(first, [blocked, free]), 35)
        self.assertEqual(target.health, 15)

    def test_chapter_20_replay_and_boundary(self):
        for case, expected in (('chapter20', (0, 1, 1, 1)), ('staff_positive', (0, 0, 1, 1)),
                               ('alternative_tile', (0, 0, 0, 0)), ('all_zero', (0, 0, 0, 0))):
            for arm, swaps in zip(('native', 'local', 'two', 'narrow'), expected):
                game = LocalStudy(case, 35001, arm, arsenal())
                row = game.play(False)
                self.assertEqual(row['decisions'].get('tile_yields', 0), swaps, (case, arm))
                self.assertLessEqual(row['decisions']['peak_probes'], MAX_PHASE_PROBES)
                game.occupied()

    def test_staff_priority(self):
        for case, key in (('mend', 'IID_SHINE'), ('physic', 'IID_SHINE'),
                          ('critical', 'IID_REBLOW'), ('fortify', 'IID_RESERVE'),
                          ('sleep', 'IID_SLEEP'), ('silence', 'IID_SILENCE'),
                          ('restore', 'IID_REST'), ('chip', 'IID_REBLOW'), ('low_hit', 'IID_REBLOW')):
            study = StaffStudy(case, 35000, 'triage', arsenal())
            unit = study.enemies[0]
            plan = study.plan(unit, study.allies, study.occupied())
            self.assertEqual(plan.weapon, key, case)
            self.assertFalse(study.draws)

    def test_group_heal_uses_one_charge_and_caps_each_patient(self):
        study = StaffStudy('fortify', 35000, 'native', arsenal())
        unit, front, archer = study.enemies
        unit.health -= 10
        archer.health = 41
        plan = study.plan(unit, study.allies, study.occupied())
        study.execute_enemy_plan(unit, plan)
        self.assertEqual((unit.health, front.health, archer.health), (28, 42, 42))
        self.assertEqual(unit.items[plan.weapon], 2)
        self.assertEqual(study.decisions['healed_hp'], 20)
        front.health = 1
        self.assertEqual(healing(unit, 'IID_RECOVER', front), 41)
        self.assertEqual(healing(unit, 'IID_RELIVE', front), 40)
        self.assertEqual(healing(unit, 'IID_REBLOW', front), 30)

    def test_rod_only_and_silence(self):
        study = StaffStudy('physic', 35000, 'attack', arsenal())
        unit = study.enemies[0]
        unit.attack_order = 'SEQ_ALLUNITROD100'
        self.assertEqual(study.plan(unit, study.allies, study.occupied()).action, 'heal')
        unit.silence = 1
        self.assertIsNone(study.plan(unit, study.allies, study.occupied()))

    def test_paired_rolls_repeat(self):
        for case in ('chapter20', 'restore-front', 'sleep-bishop'):
            first, second = [local_task((case, 35009, False)) for _ in range(2)]
            for group in (first, second):
                for row in group.values():
                    self.assertTrue(row.pop('phase_ns'))
            self.assertEqual(first, second)


if __name__ == '__main__':
    unittest.main()
