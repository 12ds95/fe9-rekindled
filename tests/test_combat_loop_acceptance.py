"""Negative controls for the trace verifier, not live acceptance evidence."""
import unittest

from combat_loop_acceptance import check_astra_death, check_direct_contacts, extract_hits, validate
from mastery_impact_acceptance import require_full_astra


class CombatLoopTests(unittest.TestCase):
    def test_astra_stops_on_second_or_fourth_contact(self):
        for op, counter in ((9, 21), (21, 9)):
            for damage in ((11, 6), (11, 11, 11, 1)):
                with self.subTest(op=op, hits=len(damage)):
                    hp = [40, 40]
                    hp[int(op == 21)] = sum(damage)
                    hits = []
                    for i, amount in enumerate(damage):
                        hits.extend([(55, 0, 0), (op, 0, -amount), (80+i%2, 0, 0)])
                    death = [(op+2, 0, 0)]
                    check_astra_death(hits + death, hp)
                    check_astra_death(hits[:-3], hp)
                    overkill = hits[:-2] + [(op, 0, -damage[-1]-1), (81, 0, 0)]
                    for invalid in (hits, hits + death*2, hits + [(counter+2, 0, 0)],
                                    overkill + death, hits + death + [(55, 0, 0)],
                                    hits[:-3] + death + hits[-3:],
                                    hits + death + [(op, 0, 0), (80, 0, 0)],
                                    hits + death + [(counter, 0, -1), (81, 0, 0)]):
                        with self.assertRaises(ValueError):
                            check_astra_death(invalid, hp)

    def test_reject_overfilled_fixture(self):
        for marker in ('(3,0,59),', '(15,0,42),'):
            rows = [r.replace('[(4,0,60)', '[' + marker + '(4,0,60)') for r in self.fixture()]
            with self.assertRaisesRegex(ValueError, 'invalid initial HP'):
                validate(rows)

    def test_direct_contact_negative_controls(self):
        hits = [(1, -4, False), (1, -11, True)]
        required = (0x80097914, 0x80097C64, 0x80098608, 0x80098998, 0x8017BA3C, 0x8017C9D4)

        def run(changes=None, times=(10, 23)):
            rows = dict.fromkeys(required, times)
            rows[0x80098340] = times[:1]
            rows[0x80097048] = (88,)
            rows.update(changes or {})
            check_direct_contacts(lambda pc: [('EVENT', str(t), hex(pc), '0', '0', 'result=0', 'lr=0x8179af0c') for t in rows.get(pc, ())], hits)

        run()
        for stamps in ((), (23,), (10, 23)):
            with self.assertRaises(ValueError):
                run({0x80098340: stamps})
        for pc in (*required, 0x80097048):
            for stamps in ((), (10,), (10, 23, 36)):
                with self.subTest(pc=pc, stamps=stamps), self.assertRaises(ValueError):
                    run({pc: stamps})
        for pc in (0x80097FEC, 0x80097920, 0x80097CB8, 0x800D31D0):
            with self.subTest(pc=pc), self.assertRaises(ValueError):
                run({pc: (10,)})
        with self.assertRaises(ValueError):
            run(times=(10, 22))

    def test_counter_order(self):
        self.assertEqual(extract_hits([(9, 0, -5), (80, 0, 0), (21, 0, -15), (81, 0, 0)]),
                         [(0, -5, False), (1, -15, True)])
        for events in ([], [(9, 0, -5)], [(9, 0, -5), (82, 0, 0)]):
            with self.assertRaises(ValueError):
                extract_hits(events)

    def fixture(self):
        def unit(addr, hp, uses, status):
            return [[addr, 'PID', (0, 0), hp, '0x0', status, [(1, uses, 0, 0, 0)]], '00', '00']
        left, right = unit('a', 60, 30, '0x0'), unit('b', 43, 8, '0x0')
        right[1] = '00'*28 + '00000200' + '00'*8
        end_left, end_right = unit('a', 55, 29, '0x0'), unit('b', 28, 8, '0x0')
        return [
            'CASE cat map', f'START {left} {right}',
            'TIMELINE [(4,0,60),(16,0,43),(9,0,-5),(80,0,0),(21,0,-15),(81,0,0)]',
            'EVENT 1 0x80097fec 0 0 result=0 lr=0 00000000802a1234',
            'EVENT 2 0x817dd260 0x29 0 result=0 lr=0 00000000802a1234',
            'EVENT 3 0x80098998 0 0 result=0x50 lr=0 00000000802a1234',
            'EVENT 3 0x80052eec 0 0 result=0 lr=0 00000000802a1234 EID_ATTACK',
            'EVENT 3 0x8017ba3c 0x80310190 0xfffffffb result=0 lr=0 00000000802a1234',
            'EVENT 3 0x8017c9d4 0x80310190 0xfffffffb result=0 lr=0 00000000802a1234',
            'EVENT 4 0x80098998 0 0 result=0x51 lr=0 00000000802a1234',
            'EVENT 4 0x80052eec 0 0 result=0 lr=0 00000000802a1234 EID_SP_ATTACK',
            'EVENT 4 0x8017ba3c 0x803101a4 0xfffffff1 result=0 lr=0 00000000802a1234',
            'EVENT 4 0x8017c9d4 0x803101a4 0xfffffff1 result=0 lr=0 00000000802a1234',
            'EVENT 5 0x80097048 0 0 result=0 lr=0 0000000000000000',
            f'FINISH {end_left} {end_right}', "RETURN 0x8027f65c [6, '0x0', 0]", 'RETURN 0x8027f65c 7',
            "OPEN_STATUS 0x8028437c 0x802843cc 8 [8, '0x0', 0]",
            'STATUS 0x0 8', 'NEXT 0x8027f65c 9', "AFTER_STATUS False [10, '0x0', 0]",
            "CLOSED cat map [11, '0x0', 0] []",
        ]

    def test_must_finish_next_command(self):
        rows = self.fixture()
        validate(rows)
        for index in range(len(rows)):
            with self.subTest(index=index), self.assertRaises(ValueError):
                validate(rows[:index] + rows[index+1:])
        for a, b in (("11, '0x0', 0", "11, '0x0', 255"), ("0x0 8", "0x10 8"),
                     ("False", "True"), ("0x8028437c", "0x0"), ("8, '0x0', 0", "8, '0x0', 255"),
                     ('0xfffffffb', '0xfffffff9'), ('0x8027f65c', '0x8027f714'),
                     ('0x80310190', '0x803101a4'), ('0x51', '0x50'), ('[]', '[1]')):
            with self.subTest(change=b), self.assertRaises(ValueError):
                validate([line.replace(a, b) for line in rows])

    def test_native_swordmaster_not_a_blanket_exception(self):
        lines = [
            'TIMELINE [(55,0,0),(9,0,-6),(81,0,0),(55,0,0),(9,0,-2),(80,0,0)]',
            'EVENT 1 0x80052eec 0 0 result=0 lr=0 00 EID_K_SP_SSTAR',
            'EVENT 2 0x80112380 0 1 result=0 lr=0x800cf2d8 00 0000000100000000FFFFFFFA 0 0',
            'EVENT 2 0x801128d0 0 0 result=0 lr=0',
            'EVENT 2 0x801946b0 0 0xfffffffa result=0 lr=0x800cf2ec',
            'EVENT 3 0x80112380 0 0 result=0 lr=0x800cf2d8 00 0000000000000000FFFFFFFE 0 0',
            'EVENT 3 0x801946b0 0 0xfffffffe result=0 lr=0x800cf2ec',
        ]
        require_full_astra(lines, [True, False])
        lethal = [s.replace('(80,0,0)]', '(80,0,0),(11,0,0)]')
                  .replace('0000000000000000FFFFFFFE 0 0', '0000000300000000FFFFFFFE 0 1') for s in lines]
        require_full_astra(lethal, [True, False])
        for invalid in (lethal + lines[-2:], lines[:3] + lines[4:],
                        [s.replace('0x80112380 0 1', '0x80112380 0 3') for s in lines],
                        [s.replace('FE 0 1', 'FE 0 0') for s in lethal],
                        lines[1:], lines[:-1], lines[:1]+lines[2:], lines+lines[-2:],
                        [s.replace('00000001', '00000000') for s in lines],
                        [s.replace('800cf2d8', '800cf05c') for s in lines],
                        [s.replace('0xfffffffa', '0xfffffffe') for s in lines]):
            with self.assertRaises(ValueError):
                require_full_astra(invalid, [True, False])

    def test_reject_phantom_impact_even_after_return(self):
        rows = self.fixture()
        for extra in (rows[9:11], [rows[10]]):
            with self.assertRaises(ValueError):
                validate(rows[:13] + extra + rows[13:])
