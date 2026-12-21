"""Audit the actual six scripts, reinforcement weights and every selected row."""
import unittest
from collections import Counter

import trial_balance as t
from trial_map_simulation import cohorts, load, plan


class TrialMapAudit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.units, scripts = load()
        cls.maps = {n: cohorts(n, events, cls.units) for n, events in scripts.items()}

    def test_waves(self):
        self.assertEqual(len(self.units), 327)
        self.assertEqual([len(g[0]) for g in self.maps.values()], [31,22,17,47,40,36])
        self.assertEqual([sum(map(len,g.values())) for g in self.maps.values()], [49,68,89,62,68,84])
        self.assertEqual([len(self.maps[2][t]) for t in (3,5,7,8)], [12,12,8,14])
        self.assertEqual(len(self.maps[6][9]),16)
        self.assertEqual(max(self.maps[4]),15)
        self.assertEqual(len(self.maps[5]),6)
        self.assertEqual(set(u['level'] for wave in self.maps[3].values() for u in wave), {20})

    def test_eligibility(self):
        keys = Counter(u['key'] for u in self.units.values())
        for ch, diff, pid, jid, xy, sid, old, new in t.ROWS:
            key = ch, pid, jid, xy
            self.assertEqual(keys[key], 1)
            row = next(u for u in self.units.values() if u['key']==key)
            if new:
                self.assertEqual((row['iid'],row['drops']), (old,0))
            self.assertEqual(plan(row, diff, 'tuned')[1:3], (sid,new))
            self.assertEqual(plan(row, diff-1, 'tuned')[1:3], (0,0))
        for u in self.units.values():
            self.assertTrue(u['auto'])
            self.assertEqual(plan(u, 0, 'tuned'), (u['level'],0,0,0))
        for n in (2,3,4):
            for rows in self.maps[n].values():
                self.assertTrue(all(plan(u,2,'tuned')[0]==u['level'] for u in rows))
        for u in self.maps[2][8]:
            self.assertEqual(plan(u,2,'tuned'), (15,0,0,0))

    def test_six_relief_and_repeated_western_groups(self):
        levels, swords = Counter(), Counter()
        for turn, wave in self.maps[6].items():
            for u in wave:
                lv, sid, weapon, strike = plan(u,2,'tuned')
                self.assertEqual(plan(u,1,'tuned')[0],u['level'])
                west = bool(turn and u['job']==41)
                self.assertEqual(u['key'][3][:2] in t.WYVERN_STARTS, west)
                self.assertEqual(lv,u['level']+west)
                if west:
                    levels[turn] += 1
                if turn and weapon:
                    self.assertEqual((u['job'],weapon,sid,strike),(6,197,0,0))
                    swords[turn] += 1
                    self.assertEqual(plan(u,1,'tuned')[2],0)
        self.assertEqual(levels, {4:5,5:4,7:5,8:4,9:9})
        self.assertEqual(swords, {3:1,7:1,9:1})

    def test_no_elite_stacks_on_repeated_waves(self):
        for n, by_turn in self.maps.items():
            for turn, wave in by_turn.items():
                if turn:
                    self.assertFalse(any(plan(u,2,'tuned')[1] for u in wave))
        for n in (1,4,5,6):
            for u in self.maps[n][0]:
                level, skill, weapon, strike = plan(u,2,'tuned')
                self.assertFalse(skill and weapon)
                self.assertLessEqual(level,20)
                self.assertIn(strike,(0,3))


if __name__ == '__main__':
    unittest.main()
