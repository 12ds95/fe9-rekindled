"""Regression tests for real Trial Map roster diffs and the C96 focus case."""
import unittest

from trial_wave_acceptance import admitted, audit, check
from trial_focus_pressure import FOCUS, pressure
from trial_map_simulation import Fighter, cohorts, equipment, load


def enemy(addr, weapon='IID_SILVERLANCE'):
    return dict(addr=hex(0x802b0000 + addr*0x280), pidnum=322, jidnum=17, level=14,
                current_hp=45, stats=[45], skills=[0]*4, items=[[weapon, 25, 128]])


class TrialWaveAudit(unittest.TestCase):
    def test_map3_group_limit(self):
        wave = list(range(8))
        for present, permitted in [(70, 8), (75, 4), (76, 2), (77, 2), (78, 0), (79, 0)]:
            self.assertEqual(admitted(wave, present), wave[:permitted])
        with self.assertRaises(ValueError):
            admitted([1], 0)

    def test_deaths_do_not_cancel_reinforcements(self):
        u = dict(key=(91, 322, 17, (15, 14, 15, 13)), job=17, level=13, iid=23,
                 kit=['IID_STEELLANCE'], drops=0)
        ids = {24: 'IID_SILVERLANCE'}
        def compare(first, last):
            return check(first, last, [u], 2, ids)
        self.assertEqual(compare([enemy(1)], [enemy(2)]),
                         dict(before=1, left=1, arrived=1, after=1))
        for rows in ([], [enemy(1)], [enemy(2), enemy(2)], [enemy(2, 'IID_STEELLANCE')],
                     [dict(enemy(2), skills=[0, 1 << 16, 0, 0])], [dict(enemy(2), level=13)], [dict(enemy(2), current_hp=0)]):
            with self.assertRaises(ValueError):
                compare([enemy(1)], rows)

    def test_opening_only_or_no_reinforcement_not_accepted(self):
        initial = [2, 2, [enemy(i) for i in range(22)]]
        for case in ([initial], [initial, initial], [initial, [3, 2, initial[2]]]):
            with self.assertRaises(ValueError):
                audit(case)

    def test_six_peak_detects_stale_rom_and_incorrect_buff(self):
        units, schedule = load()
        peak = cohorts(6, schedule[6], units)[9]
        _, _, ids = equipment()
        rows = []
        for index, unit in enumerate(peak, 2):
            _, pid, job, xy = unit['key']
            kit = list(unit['kit'])
            if job == 6 and xy[2:] == (36,21):
                kit[0] = ids[197]
            rows.append(dict(enemy(index), pidnum=pid, jidnum=job, level=15+(job==41),
                             items=[[k,25,128] for k in kit]))
        self.assertEqual(check([enemy(1)], rows, peak, 2, ids)['arrived'], 16)
        for job, field, value in ((41,'level',15), (6,'level',16),
                                  (6,'items',[['IID_SILVERSWORD',25,128]])):
            i = next(i for i,r in enumerate(rows) if r['jidnum']==job and
                     (job!=6 or r['items'][0][0]==ids[197]))
            wrong = list(rows)
            wrong[i] = dict(rows[i], **{field:value})
            with self.assertRaises(ValueError):
                check([enemy(1)], wrong, peak, 2, ids)

    def test_focus_keeps_native_levels_and_real_siege_loadout(self):
        units, schedule = load()
        opening = cohorts(6, schedule[6], units)[0]
        weapons, _, _ = equipment()
        hero = Fighter((60, 26, 9, 26, 28, 22, 26, 21), weapons['IID_RAGNELL'])
        def run(diff, version):
            return pressure(opening, weapons, hero, diff, version)
        self.assertEqual(len(set(xy for xy, _, _ in FOCUS)), 7)
        for diff in range(3):
            self.assertEqual(run(diff, 'base'), run(diff, 'tuned'))
        self.assertEqual(run(2, 'tuned')[-1]['lethal'], 49.368)
        self.assertEqual(run(2, 'dev188')[-1]['lethal'], 91.676)


if __name__ == '__main__':
    unittest.main()
