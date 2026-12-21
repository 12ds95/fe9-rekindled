import unittest
from random import Random

from trial_six_tactics import (Actor, Board, Fighter, Scenario, fight, report, weapon_data,
                               LAYOUT, DEFENSE, COVER, SCREEN, distance)


class Pursuit(unittest.TestCase):
    def test_screen_uses_legal_slots_and_range(self):
        for lineup in (DEFENSE, COVER):
            self.assertEqual(set(lineup),set(LAYOUT))
            self.assertEqual(set(lineup.values()),set(LAYOUT.values()))
            self.assertEqual(lineup['IKE'],LAYOUT['IKE'])
        (origin, target), = SCREEN['LOFA']
        self.assertEqual(COVER['LOFA'], origin)
        self.assertEqual(distance(origin,target),3)
        self.assertEqual(target, SCREEN['LETHE'][1][1])

    def setUp(self):
        self.scenario = Scenario.__new__(Scenario)
        self.scenario.board = Board(dict(box=(30,35,37,35), tiles=[[0]*8],
                                         terrain_parameters={0:[1]*20}, edges=[[255]*8]))
        self.ally = self.unit(30,0)
        self.ally.pursuit = True
        self.ally.gauge = 20
        self.ally.opening_move = 2

    def unit(self,x,side=1):
        weapon = dict(type='fang',damage_type='fang',range=(1,1),weight=1,hit=160,
                      might=10,crit=0,traits=())
        f = Fighter((20,12,0,0,10,0,0,0),weapon)
        return Actor('LETHE' if not side else 'ENEMY',side,(x,35),7,0,{'a':f},'a',20)

    def play(self,*xs):
        targets = [self.unit(x) for x in xs]
        targets[0].staff = 1
        self.scenario.act(self.ally,[self.ally,*targets],Random(1),True,opening=True)
        return [u.hp for u in targets]

    def test_spent_movement_is_not_reissued(self):
        self.assertEqual(self.play(32,33,34),[0,0,20])
        self.assertEqual(self.ally.pos,(32,35))
        self.assertEqual((self.ally.gauge,self.ally.extra,self.ally.from_bishop),(18,1,1))

    def test_zero_budget_adjacent_and_exhaustion(self):
        self.ally.pos=(31,35)
        self.ally.opening_move=0
        self.assertEqual(self.play(32,30),[0,0])
        self.assertEqual(self.ally.pos,(31,35))
        self.assertEqual(self.ally.extra,1)
        self.ally.gauge = 1
        self.assertEqual(self.play(32,30),[0,20])
        self.assertEqual(self.ally.gauge,0)

    def test_no_ring(self):
        self.ally.pursuit=False
        self.assertEqual(self.play(32,33),[0,20])
        self.assertEqual(self.ally.extra,0)

    def test_half_form_pays_only_for_combat(self):
        self.ally.half=True
        self.ally.gauge=10
        self.ally.spend()
        self.ally.start_turn()
        self.assertEqual(self.ally.gauge,9)
        self.ally.half=False
        self.ally.start_turn()
        self.assertEqual(self.ally.gauge,7)

    def test_miss_ends_chain_without_refunding_gauge(self):
        self.ally.current.weapon['hit']=0
        self.ally.hp=50
        self.assertEqual(self.play(32,33),[20,20])
        self.assertEqual((self.ally.gauge,self.ally.extra),(19,0))

    def test_weak_counter_and_charm(self):
        self.ally.gauge=0
        self.ally.charm=1
        enemy=self.unit(31)
        enemy.current.weapon['hit']=0
        fight(enemy,self.ally,Random(2))
        self.assertEqual((self.ally.charm,enemy.hp),(0,9))

    def test_actual_forge_instance(self):
        table=[[0,0,0,0],[5,0,0,0]]
        base=dict(might=6)
        self.assertEqual([weapon_data(base,flag,table)['might'] for flag in (128,129,130,2)],
                         [6,6,11,11])
        self.assertEqual(base['might'],6)
        with self.assertRaises(ValueError):
            weapon_data(base,131,table)

    def test_no_empty_run(self):
        with self.assertRaises(ValueError):
            report(self.scenario,'tuned',0)
