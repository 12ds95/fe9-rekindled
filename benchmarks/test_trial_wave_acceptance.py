"""Regression tests for real Trial Map roster diffs and the C96 focus case."""
import unittest

from trial_wave_acceptance import admitted, audit, check, check_opening
from trial_focus_pressure import FOCUS, pressure
from trial_map_simulation import Fighter, cohorts, equipment, load


def enemy(addr, weapon='IID_SILVERLANCE'):
    return dict(addr=hex(0x802b0000 + addr*0x280), pidnum=322, jidnum=17, level=14,
                current_hp=45, stats=[45], skills=[0]*4, items=[[weapon, 25, 128]])


class TrialWaveAudit(unittest.TestCase):
    def test_opening_matches_location_gear_and_skill_before_counting_waves(self):
        units, scripts = load()
        ids = equipment()[2]
        opening = [u for u in cohorts(3, scripts[3], units)[0]
                   if u['key'][3][:2] in ((2, 2), (7, 7))]
        self.assertEqual(len(opening), 2)
        warrior = next(u for u in opening if u['job'] == 13)
        axe = dict(enemy(2), pidnum=325, jidnum=13, level=20, xy=[7, 7],
                   items=[[iid, 25, 128] for iid in warrior['kit']])
        sword = dict(enemy(1, ids[197]), pidnum=325, jidnum=6, level=20, xy=[2, 2])
        elite = dict(axe, skills=[0, 1 << 20, 0, 0])
        check_opening([elite, sword], opening, 2, ids)
        check_opening([axe, sword], opening, 1, ids)
        native = dict(sword, items=[['IID_SILVERSWORD', 25, 128]])
        check_opening([native, axe], opening, 0, ids)
        for rows in ([sword, axe], [native, elite], [dict(sword, level=19), elite],
                     [dict(sword, current_hp=40), elite], [dict(sword, xy=[2, 3]), elite],
                     [dict(sword, addr=axe['addr']), elite], [dict(sword, items=[]), elite],
                     [dict(sword, addr=axe['addr']), sword]):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                check_opening(rows, opening, 2, ids)

    def test_corrosion_does_not_leak_to_other_warriors_or_lower_difficulties(self):
        units, scripts = load()
        warriors = [u for u in cohorts(3, scripts[3], units)[0] if u['job'] == 13]
        self.assertGreater(len(warriors), 1)
        ids = equipment()[2]
        for i, unit in enumerate(warriors):
            xy = unit['key'][3][:2]
            normal = dict(enemy(i), pidnum=325, jidnum=13, level=unit['level'],
                          xy=xy, items=[[iid, 25, 128] for iid in unit['kit']])
            elite = dict(normal, skills=[0, 1 << 20, 0, 0])
            for diff in range(3):
                with self.subTest(xy=xy, diff=diff):
                    valid, invalid = (elite, normal) if xy == (7, 7) and diff == 2 else (normal, elite)
                    check_opening([valid], [unit], diff, ids)
                    with self.assertRaisesRegex(ValueError, 'elite skill 52'):
                        check_opening([invalid], [unit], diff, ids)
                    with self.assertRaisesRegex(ValueError, 'elite skill 52'):
                        check([enemy(40)], [elite], [dict(unit, key=(93, 325, 13, (0, 0, 0, 0)))],
                              diff, ids)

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
        units, scripts = load()
        initial = [2, 0, [
            dict(enemy(i), pidnum=u['key'][1], jidnum=u['job'], level=u['level'],
                 xy=list(u['key'][3][:2]), items=[[iid, 25, 128] for iid in u['kit']])
            for i, u in enumerate(cohorts(2, scripts[2], units)[0])
        ]]
        with self.assertRaisesRegex(ValueError, 'Need consecutive'):
            audit([initial])
        with self.assertRaisesRegex(ValueError, 'No wave observed'):
            audit([initial, initial])
        with self.assertRaisesRegex(ValueError, 'Map or difficulty changed'):
            audit([initial, [3, 0, initial[2]]])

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
