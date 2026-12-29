"""Run the shipped field rules and weapon hooks in a PPC machine."""
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/'tools'), str(ROOT/'tests')]
from test_phase1 import machine, p, reg, word, UC_HOOK_CODE
from build_playtest_bundle import groups
import field_balance as f
import laguz_strike as s
from fe9_text import encode_map_help
import tactical_help

UNIT, PERSON, JOB, ARMY, RAW, ITEM = range(0x80501000, 0x80507000, 0x1000)
ACTOR, TARGET = s.BATTLE, s.BATTLE + s.BATTLE_UNIT_SIZE
END = 0x80005500


class FieldBalance(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        text = (ROOT/'patches/tactical/GFEJ01.ini').read_text()
        rows = groups(text)[0]['$FE09 - Tactical and Laguz infrastructure']
        data = {int(line[:10], 16): int(line.split(':')[2], 16) for line in rows}
        count = 0x817E3B78
        table = (data[count-8] & 65535) << 16 | (data[count-4] & 65535)
        cls.hooks = {data[a]: data[a+8] for a in range(table, table+12*(data[count] & 65535), 12)}
        cls.payload = {a: v for a, v in data.items() if a >= 0x81000000}

    def setUp(self):
        u = self.u = machine()
        for a, v in self.payload.items():
            word(u, a, v)
        for a in (*f.GROUPS.values(), s.FLAG):
            word(u, a, 1)
        for a, v in self.hooks.items():
            if a in (s.MIGHT_SITE, 0x80104F60, 0x801A37B0, 0x801A380C, 0x800F9924,
                     0x8001BCC8, 0x8001BE48, 0x8001CB08, 0x8003BEC0, 0x8003BD50):
                word(u, a, v)
        for a, v in ((0x188, PERSON), (0x18C, JOB), (0x190, ARMY)):
            word(u, UNIT+a, v)
        self.put(PERSON+0x18, 337, 2)
        self.put(ARMY+8, 1)
        self.put(UNIT+0x19A, 19)
        self.put(UNIT+0x198, 22)
        self.put(JOB+0x38, f.RED, 2)
        self.put(f.GAME+0x10, 31)
        self.put(f.GAME+0xA6, 2)
        self.put(ACTOR+0x295, 0x50)
        self.put(TARGET+0x198, 22)
        self.put(TARGET+0x298, 55, 2)
        self.put(TARGET+0x2C8, 26)
        for off in (0x284, 0x28C):
            word(u, TARGET+off, ITEM)
            self.put(TARGET+off+4, 26)
        word(u, TARGET+0x280, UNIT)
        self.put(ITEM+14, 1, 2)
        self.power = 11
        self.rolls = []
        def stub(cpu, pc, size, _):
            if pc == 0x8000CE38:
                self.rolls.append(cpu.reg_read(reg(3)))
            cpu.reg_write(reg(3), {s.NATIVE_MIGHT: self.power, 0x8003A218: 21}.get(pc, 1))
            cpu.reg_write(p.UC_PPC_REG_PC, cpu.reg_read(p.UC_PPC_REG_LR))
        for pc in (0x80103538, 0x8003A218, 0x8000CE38, 0x80033358, s.NATIVE_MIGHT):
            hook = u.hook_add(UC_HOOK_CODE, stub, begin=pc, end=pc)
            if pc == 0x80103538:
                self.skill_stub = hook

    def put(self, addr, value, n=1):
        self.u.mem_write(addr, value.to_bytes(n, 'big'))

    def get(self, addr, n=1):
        return int.from_bytes(self.u.mem_read(addr, n), 'big')

    def call(self, start, stop, *args):
        u = self.u
        for index, val in args:
            u.reg_write(reg(index), val)
        u.reg_write(p.UC_PPC_REG_LR, END)
        u.emu_start(start, stop, count=6000)
        self.assertEqual(u.reg_read(p.UC_PPC_REG_PC), stop)
        return u.reg_read(reg(3))

    def rank(self):
        ptr = self.call(f.VIEW, END, (3, UNIT))
        return self.get(ptr) if ptr else None

    def deploy(self, row):
        ch, diff, job, sid, xy = row
        self.put(f.GAME+0x10, ch)
        self.put(f.GAME+0xA6, diff)
        self.put(JOB+0x38, job, 2)
        self.u.mem_write(RAW+0x5C, bytes(xy))
        self.u.mem_write(UNIT+0x1BC, bytes(16))
        self.put(UNIT+f.STATUS, 1)
        self.assertEqual(self.call(0x80104F60, 0x80104F64, (30, RAW), (31, UNIT)), UNIT)

    def test_opening(self):
        self.assertEqual(len(f.OPENING), 22)
        for row in f.OPENING:
            self.deploy(row)
            sid = row[3]
            self.assertEqual(self.get(UNIT+f.STATUS), 1 if sid else 129)
            skills = [self.get(UNIT+0x1BC+i*4, 4) for i in range(4)]
            self.assertEqual(sum(v << (i*32) for i, v in enumerate(skills)), 1 << sid if sid else 0)
            if row[2] == f.RED:
                self.assertEqual(self.rank(), 60 if sid else 135)
        self.deploy((31, 2, f.RED, 0, (31, 28, 32, 28)))
        self.assertEqual(self.get(UNIT+0x1BC, 16), 0)
        word(self.u, f.ELITES, 0)
        self.deploy(f.OPENING[0])
        self.assertEqual(self.get(UNIT+0x1BC, 16), 0)

    def test_campaign_weapon_use(self):
        """Replay the two issue hooks and native WEXP loop on actual Dispos rows."""
        self.u.hook_del(self.skill_stub)
        import ranged_sword_distribution as policy
        import ranged_swords as swords
        import ranged_knives as knives
        from collections import Counter
        from fe9_boss_audit import DIFFICULTIES
        disc = policy.Gcz(policy.rom.WIDE)
        try:
            paths = {n: (o, s) for n, o, s in policy.files(disc)}
            data = disc.read(*paths['FE8Data.bin'])
        finally:
            disc.f.close()
        sections, ref, _ = policy.metadata(data)
        ids = {ref(sections['ItemData'] + 4 + 96*i): i+1 for i in range(189)}
        chapters = [n.split('/')[1][4:] for n in paths
                    if n.startswith('zmap/bmap') and n.endswith('/dispos.cmp')]
        groups = policy.inspect(chapters, include_common=True)['groups']
        # Common event rows have no difficulty suffix. Replay them with
        # each actual issue mask, without changing the distribution planner.
        cases = [(g, mode) for g in groups for mode in DIFFICULTIES
                 if g['member'][7] in ('c', mode)]
        self.assertEqual(len(chapters), 44)
        self.assertEqual(sum(g['member'][7] == 'c' for g in groups), 389)
        people, jobs = policy.native_profiles()
        ranks = dict(E=1, D=31, C=71, B=121, A=181, S=251)
        counts = Counter()
        for flag in (swords.FLAG, knives.FLAG):
            word(self.u, flag, 1)
        word(self.u, 0x80364BE4, ITEM)
        for iid in range(1, 202):
            base = ITEM + 72*(iid-1)
            self.put(base+14, iid, 2)
            source = swords.SWORDS[iid-195].original_id if 195 <= iid <= 197 else iid
            if source in (1, 4, 5, 59, 60, 61, 199, 200, 201):
                knife = source >= 59
                self.put(base+18, 8 if knife else 0)
                if not knife:
                    self.put(base+22, ranks[ref(sections['ItemData']+4+96*(source-1)+20)])
                self.put(base+24, 20)
                self.put(base+30, 2 if iid >= 195 else 1)
                self.put(base+63, 1)
        for group, mode in cases:
            ch = int(group['file'].split('/')[1][4:].split('_')[0])
            self.put(f.GAME+16, ch)
            self.put(f.GAME+0xA6, DIFFICULTIES.index(mode))
            for row in group['units']:
                if row['faction'] != 1 or row['pid'] not in people:
                    continue
                pid, default, personal = people[row['pid']]
                job, base, intrinsic = jobs[row['job'] or default]
                skills = set(row['skills']) | personal | intrinsic
                if 'SID_EQUIPKNIFE' not in skills and not any(
                        s.source in row['items'][:4] for s in swords.SWORDS):
                    continue
                self.u.mem_write(UNIT+0x1BC, bytes(88))
                self.put(PERSON+24, pid, 2)
                self.put(JOB+56, job, 2)
                rank = ranks.get((base or '-')[0], 0)
                self.put(JOB+44, rank)
                self.put(UNIT+0x20C, rank or int('SID_EQSW' in skills))
                for sid, name in [(2,'HIGHER'), (6,'BOSS'), (34,'EQUIPKNIFE'), (36,'EQSW'), (92,'IMMORTAL')]:
                    if 'SID_'+name in skills:
                        a = UNIT+0x1BC+4*(sid//32)
                        self.put(a, self.get(a,4) | 1 << (sid%32), 4)
                self.u.mem_write(RAW+8, bytes([row['deployment_flags'], 1, row['level'],
                                               *row['spawn_xy'], *row['destination_xy']]))
                for i, item in enumerate(row['items']):
                    if item:
                        addr = UNIT+0x1CC+i*8
                        word(self.u, addr, ITEM+72*(ids[item]-1))
                        self.put(addr+5, 64 if i in row['native_drop_slots'] else 0)
                args = (28, UNIT), (29, RAW)
                self.call(swords.DEPLOY, END, *args)
                self.call(knives.DEPLOY, knives.NATIVE_SETUP, *args)
                issued = [self.get(UNIT+0x1CC+i*8,4) for i in range(4)]
                for item in issued:
                    if not item or self.get(item+14,2) < 195:
                        continue
                    iid = self.get(item+14,2)
                    counts[group['member'][7] == 'c', iid] += 1
                    if iid <= 197:
                        self.assertTrue(row['deployment_flags'] & 1)
                        self.call(0x8003E20C, 0x8003E348, *args)
                    self.assertEqual(self.call(knives.NATIVE_USABLE, END,
                                               (3, UNIT), (4, item)), 1, (group['group'], row, iid))
        self.assertEqual(counts, {
            (False, 195): 14, (False, 196): 51, (False, 197): 15,
            (False, 199): 8, (False, 200): 10, (False, 201): 9,
            (True, 195): 3, (True, 196): 1,
        })

    def test_trial_deployment(self):
        self.u.hook_del(self.skill_stub)
        import trial_balance as t
        import ranged_swords as swords
        calls = []
        decoded = RAW+0x100

        def create(cpu, pc, size, _):
            self.assertEqual(cpu.reg_read(reg(3)), UNIT)
            self.assertEqual(cpu.reg_read(reg(4)), decoded)
            calls.append(self.get(decoded+10))
            cpu.reg_write(p.UC_PPC_REG_PC, cpu.reg_read(p.UC_PPC_REG_LR))

        word(self.u, t.SITE, self.hooks[t.SITE])
        self.u.hook_add(UC_HOOK_CODE, create, begin=t.CREATE, end=t.CREATE)
        word(self.u, 0x80364BE4, ITEM)
        for ch, minimum, pid, job, pos, skill, old, new in t.ROWS:
            self.put(f.GAME+16, ch)
            self.put(PERSON+24, pid, 2)
            self.put(JOB+56, job, 2)
            self.u.mem_write(RAW+92, bytes(pos))
            for diff, flag, army, switches, drop, rank in (
                    (0,8,1,1,0,71), (1,8,1,1,0,71), (2,8,1,1,0,71),
                    (2,0,1,1,0,71), (2,8,0,1,0,71), (2,8,1,0,0,71), (2,8,1,1,64,71),
                    (2,8,1,1,0,0), (2,8,1,1,0,251), (2,8,1,1,0,1)):
                self.put(f.GAME+0xA6, diff)
                self.put(f.GAME+0x9F, flag)
                word(self.u, swords.FLAG, switches)
                word(self.u, f.ELITES, switches)
                self.put(decoded+9, army)
                level = 12 if ch == 91 else 15
                self.put(decoded+10, level)
                self.u.mem_write(UNIT+0x1BC, bytes(16))
                weapon = ITEM + (max(old,1)-1)*72
                word(self.u, UNIT+0x1CC, weapon)
                self.put(UNIT+0x1D1, 128+drop)
                ranks = bytearray(range(71, 79))
                if old:
                    kind = {4:0, 5:0, 23:1, 36:2}[old]
                    need = 31 if new == 196 else 181
                    ranks[kind] = rank
                    self.put(weapon+18, kind)
                    self.put(ITEM+(new-1)*72+18, kind)
                    self.put(ITEM+(new-1)*72+22, need)
                    self.put(weapon+14, old, 2)
                    self.put(ITEM+(new-1)*72+14, new, 2)
                    self.put(ITEM+(new-1)*72+24, 18)
                self.u.mem_write(UNIT+0x20C, bytes(ranks))
                calls.clear()
                self.call(t.SITE, t.SITE+4, (3, UNIT), (4, decoded), (30, RAW), (31, UNIT))
                use = bool(flag and army and diff)
                inc = t.LEVELS.get((ch, level), (0,0))[diff-1] if use else 0
                self.assertEqual(calls, [level+inc])
                if ch == 96:
                    self.assertEqual(calls, [level])
                match = use and diff >= minimum
                learned = match and skill and (job < 90 or switches)
                bits = sum(self.get(UNIT+0x1BC+i*4,4) << (32*i) for i in range(4))
                self.assertEqual(bits, (1 << skill) if learned else 0)
                changed = match and new and rank and not drop and (new < 195 or switches)
                if changed:
                    ranks[kind] = max(rank, need)
                self.assertEqual(self.u.mem_read(UNIT+0x20C, 8), ranks)
                self.assertEqual(self.get(UNIT+0x1CC,4), ITEM+(new-1)*72 if changed else weapon)
                self.assertEqual(self.get(UNIT+0x1D1), 128+drop)
                if changed:
                    self.assertEqual(self.get(UNIT+0x1D0), 18)
                    item = self.get(UNIT+0x1CC,4)
                    self.put(JOB+44+kind, 71)
                    self.put(item+63, 1)
                    word(self.u, UNIT+0x1BC, 4)  # SID_HIGHER allows A-rank weapons.
                    self.assertEqual(self.call(0x80091900, END, (3, UNIT), (4, item)), 1)
                self.assertEqual(self.u.mem_read(RAW+92,4), bytes(pos))

        # Both western groups are reused on turn 9. Only change the private
        # level passed to CREATE. Never feed the earlier result back into it.
        for xy in ((20,20,21,23), (20,32,20,31), (20,21,20,21), (35,21,37,20)):
            self.u.mem_write(RAW+92, bytes(xy))
            for ch, diff, flag, army, level in (
                    (96,2,8,1,15), (96,2,8,1,15), (96,1,8,1,15),
                    (96,0,8,1,15), (96,2,0,1,15), (96,2,8,0,15),
                    (96,2,8,1,20), (94,2,8,1,15)):
                self.put(f.GAME+16, ch)
                self.put(f.GAME+0xA6, diff)
                self.put(f.GAME+0x9F, flag)
                self.put(decoded+9, army)
                self.put(decoded+10, level)
                self.put(JOB+56, 41, 2)
                calls.clear()
                self.call(t.SITE, t.SITE+4, (3, UNIT), (4, decoded), (30, RAW), (31, UNIT))
                applies = (ch,diff,flag,army,level)==(96,2,8,1,15) and xy[1] in (20,32)
                self.assertEqual(calls, [level+int(applies)])
                self.assertEqual(bytes(self.u.mem_read(RAW+92,4)), bytes(xy))

    def test_trial_strike(self):
        for ch, person, job, level, diff, expected in (
                (92,322,98,16,2,60), (92,322,98,15,2,None), (92,322,98,16,1,None),
                (92,326,98,16,2,None), (94,326,90,15,1,60), (94,326,91,15,2,60),
                (94,326,90,15,0,None), (94,326,98,16,2,None), (31,322,98,16,2,None)):
            self.put(f.GAME+16, ch)
            self.put(f.GAME+0xA6, diff)
            self.put(PERSON+24, person, 2)
            self.put(JOB+56, job, 2)
            self.put(UNIT+0x19A, level)
            self.put(f.GAME+0x9F, 8)
            self.assertEqual(self.rank(), expected)
            self.put(f.GAME+0x9F, 0)
            self.assertIsNone(self.rank())

    def test_tiers(self):
        self.put(JOB+0x38, f.TIGER, 2)
        for ch, diff, lv, expected in ((23, 2, 20, 0), (24, 1, 11, 0), (24, 1, 12, 60),
                                        (28, 2, 20, 60), (30, 2, 17, 60), (30, 2, 18, 135),
                                        (31, 0, 20, 0), (31, 1, 20, 60), (31, 2, 20, 135)):
            self.put(f.GAME+0x10, ch)
            self.put(f.GAME+0xA6, diff)
            self.put(UNIT+0x19A, lv)
            self.assertEqual(self.rank(), expected)
        for addr, old, new, n in ((ARMY+8, 1, 0, 1), (UNIT+0x1BC, 0, 64, 4),
                                  (PERSON+0x18, 337, 336, 2), (f.STRIKE, 1, 0, 4)):
            self.put(addr, new, n)
            self.assertIsNone(self.rank())
            self.put(addr, old, n)

    def test_campaign_strike_boundaries(self):
        from itertools import product

        # A delayed Shatter must not change the underlying Strike tier.
        for ch, difficulty, job, level, high in product(
                (23, 24, 27, 28, 29, 30, 31, 32), range(3),
                (f.CAT, f.TIGER, f.HAWK, f.CROW, f.RED), (11, 12, 17, 18), (0, f.HIGH)):
            self.put(f.GAME+16, ch)
            self.put(f.GAME+0xA6, difficulty)
            self.put(JOB+0x38, job, 2)
            self.put(UNIT+0x19A, level)
            status = high | f.NATURAL | f.DELAY | 1
            self.put(UNIT+f.STATUS, status)
            expected = 0
            if difficulty and 24 <= ch <= 31:
                if job == f.RED:
                    if ch >= 30:
                        expected = 135 if difficulty == 2 and high else 60
                elif level >= 12:
                    expected = 135 if difficulty == 2 and ch >= 30 and level >= 18 else 60
            case = (ch, difficulty, job, level, high)
            self.assertEqual(self.rank(), expected, case)
            self.assertEqual(self.get(UNIT+f.STATUS), status, case)

    def test_strike_after_army_change_and_during_shatter(self):
        # Same Unit pointer throughout. Named recruits use only their own record.
        self.power = 10
        self.put(ITEM+14, 69, 2)
        self.put(TARGET+0x294, 255)
        for marked in (False, True):
            status = 1 | f.HIGH | ((f.NATURAL | f.DELAY) if marked else 0)
            for base in (UNIT, TARGET):
                self.put(base+f.STATUS, status)
            for idx, profile in enumerate(s.PROFILES):
                for exp, bonus in ((0, 0), (59, 0), (60, 3), (134, 3), (135, 6)):
                    self.put(s.STATE+4+idx, exp)
                    saved = bytes(self.u.mem_read(s.STATE, s.SIZE))
                    for pid, side, rank, boost in (
                            (337, 1, 135, 6), (337, 0, None, 0),
                            (profile.id, 1, None, 0), (profile.id, 0, exp, bonus),
                            (profile.id, 5, exp, bonus), (profile.id, 2, None, 0),
                            (profile.id, 0, exp, bonus), (337, 1, 135, 6)):
                        self.put(PERSON+24, pid, 2)
                        self.put(ARMY+8, side)
                        case = (profile.name, exp, marked, pid, side)
                        self.assertEqual(self.rank(), rank, case)
                        power = self.power + boost
                        self.assertEqual(self.might(), power - (min(6, power//2) if marked else 0), case)
                        self.assertEqual(self.u.mem_read(s.STATE, s.SIZE), saved, case)
                        self.assertEqual(self.get(UNIT+f.STATUS), status, case)
                        self.assertEqual(self.get(TARGET+f.STATUS), status, case)

    def test_opening_requires_both_coordinates_and_difficulty(self):
        for ch, difficulty, job, sid, xy in f.OPENING:
            for index in range(4):
                shifted = list(xy)
                shifted[index] += 1
                self.deploy((ch, difficulty, job, sid, shifted))
                self.assertEqual(self.get(UNIT+0x1BC, 16), 0, (ch, job, shifted))
                self.assertEqual(self.get(UNIT+f.STATUS), 1, (ch, job, shifted))
            self.deploy((ch, 0, job, sid, xy))
            self.assertEqual(self.get(UNIT+0x1BC, 16), 0, (ch, job, xy))
            self.assertEqual(self.get(UNIT+f.STATUS), 1, (ch, job, xy))

    def hit(self, counter=False):
        self.call(0x801A37B0, 0x801A3864, (28, RAW), (27, RAW+32), (29, TARGET if counter else ACTOR),
                  (30, TARGET), (31, ACTOR))

    def might(self):
        return self.call(s.MIGHT_SITE, s.MIGHT_SITE+4, (3, TARGET+0x284), (30, TARGET))

    def settle(self):
        self.call(0x800F9924, END, (3, TARGET), (0, 1))

    def test_normal(self):
        self.hit()
        self.assertEqual(self.rolls, [21])
        self.assertEqual(self.might(), 6)
        self.assertEqual(self.get(TARGET+0x2C8), 26)
        self.assertEqual(self.get(TARGET+0x298, 2), 50)
        self.hit()
        self.assertEqual(self.get(TARGET+0x298, 2), 50)
        self.assertEqual(self.get(UNIT+f.STATUS), 0)
        self.assertEqual(self.get(TARGET+0x292, 2), f.TAG | 22)
        self.put(TARGET+0x198, 21)
        self.assertEqual(self.might(), 11)
        self.put(TARGET+0x198, 22)
        self.put(TARGET+0x28A, 0, 2)
        self.assertEqual(self.might(), 11)
        self.put(TARGET+0x28A, f.TAG | 22, 2)
        self.assertEqual(self.might(), 6)
        from hunting_pursuit import CONTEXT, SETTLE
        word(self.u, CONTEXT, TARGET)
        self.call(f.PLAYER_SETTLE, SETTLE)
        self.assertEqual(self.might(), 11)

    def test_forecast_reads_existing_tag_without_allocating_a_slot(self):
        self.power = 5
        self.hit()
        self.assertEqual(self.might(), 3)
        # Native selection uses 0xff until attack confirmation.
        self.put(TARGET + 0x294, 0xFF)
        self.assertEqual(self.might(), 3)
        self.put(TARGET + 0x28A, 0, 2)
        self.assertEqual(self.might(), 5)
        self.put(TARGET + 0x28A, f.TAG | 23, 2)
        self.assertEqual(self.might(), 5)
        self.hit()
        self.assertEqual(self.rolls, [21])
        self.assertEqual(self.get(TARGET + 0x28A, 2), f.TAG | 23)

    def test_dragon(self):
        self.power = 10
        self.put(ITEM+14, 69, 2)
        self.put(UNIT+f.STATUS, 129)
        self.put(TARGET+f.STATUS, 129)
        self.put(TARGET+0x294, 255)
        self.assertEqual(self.might(), 16)
        self.hit(True)
        self.assertEqual(self.get(TARGET+0x298, 2), 49)
        self.assertEqual(self.might(), 10)
        self.settle()
        self.assertEqual(self.might(), 10)
        self.settle()
        self.assertEqual(self.might(), 16)
        self.assertEqual(self.get(TARGET+f.STATUS), 129)

    def test_skip(self):
        for item, hit in ((1, 0x52), (18, 80), (19, 80), (20, 81)):
            self.put(ACTOR+0x295, hit)
            self.put(ITEM+14, item, 2)
            self.hit()
        self.assertEqual(self.rolls, [])
        self.assertEqual(self.get(TARGET+f.STATUS), 0)
        word(self.u, f.SHATTER, 0)
        self.call(0x801A380C, 0x801A3810, (29, ACTOR))
        self.assertEqual(self.u.reg_read(reg(3)), ACTOR+0x8A0)

    def test_item_identity(self):
        self.hit()
        dst = TARGET+0x1DC
        self.call(0x8001BCC8, 0x8001BCCC, (31, dst), (4, TARGET+0x28C))
        self.call(0x8003BEC0, 0x80101B1C, (30, TARGET))
        self.assertEqual(self.get(TARGET+f.STATUS), 8)
        self.call(0x8001CB08, 0x8001CB0C, (31, dst), (3, 0))
        self.assertEqual(self.get(dst+6, 2), 0)
        self.call(0x8003BD50, 0x8003BD54, (30, TARGET), (31, RAW))
        self.assertEqual(self.get(dst+6, 2), f.TAG | 22)
        self.call(0x8001BE48, 0x8001BE4C, (3, dst), (4, RAW))
        self.assertEqual(self.get(dst+6, 2), 0)

    def exchange(self, transfer, second_proc):
        target = TARGET
        owner = s.UNIT_POOL + 21 * s.UNIT_STRIDE
        other = owner + s.UNIT_STRIDE
        self.put(owner + 0x198, 22)
        self.put(other + 0x198, 23)

        def copy(dst, src):
            self.call(0x8001BCA8, END, (3, dst), (4, src))
            self.assertEqual(self.get(dst, 6), self.get(src, 6))

        def move(dst, src):
            copy(dst, src)
            self.call(0x8001CAF0, END, (3, src))
            self.assertEqual(self.get(src, 8), 0)

        def equip(src):
            for battle in (target + 0x284, target + 0x28C):
                copy(battle, src)

        def sync_status(dst, src):
            self.put(dst + f.STATUS, self.get(src + f.STATUS))

        first, second = owner + 0x1CC, owner + 0x1D4
        copy(first, target + 0x284)
        copy(second, first)
        self.hit()
        copy(first, target + 0x28C)
        sync_status(owner, target)
        self.assertEqual(self.might(), 6)
        self.assertEqual(self.get(first + 6, 2), f.TAG | 22)
        if transfer:
            move(other + 0x1CC, first)
        equip(second)
        self.assertEqual(self.might(), 11)
        self.call(0x800F9924, END, (3, owner), (0, 1))
        self.assertEqual(self.get(owner + f.STATUS), 0)
        if transfer:
            self.assertEqual(self.get(other + 0x1D2, 2), 0)
            move(first, other + 0x1CC)
        sync_status(target, owner)
        equip(first)
        self.assertEqual(self.might(), 11)
        equip(second)
        if second_proc:
            self.hit()
            copy(second, target + 0x28C)
            sync_status(owner, target)
            self.assertEqual(self.might(), 6)
        equip(first)
        self.assertEqual(self.might(), 11)
        return self.get(first + 6, 2), self.might()

    def test_expiry_after_trade_and_new_proc(self):
        self.assertEqual(self.exchange(True, True), (0, 11))

    def test_expiry_only_touches_owner_weapons_and_convoy(self):
        owner = s.UNIT_POOL + 21 * s.UNIT_STRIDE
        self.put(owner + 0x198, 22)
        self.put(owner + f.STATUS, f.DELAY | f.HIGH | 3)
        locations = [s.UNIT_POOL + 0x1D2, s.ARMY - s.UNIT_STRIDE + 0x1EA,
                     0x8031E172, 0x8031E172 + 199 * 8]
        controls = {owner + 0x1D2: f.TAG | 23, owner + 0x1DA: 0xA316,
                    owner + 0x1F2: f.TAG | 22, 0x8031E17A: f.TAG | 23,
                    0x8031E172 + 200 * 8: f.TAG | 22}
        for slot in locations:
            self.put(slot - 2, 0x1780, 2)
            self.put(slot, f.TAG | 22, 2)
        for slot, val in controls.items():
            self.put(slot, val, 2)
        for status, tag in ((f.HIGH | 3, f.TAG | 22), (f.HIGH | 1, 0)):
            self.call(0x800F9924, END, (3, owner), (0, 1))
            self.assertEqual(self.get(owner + f.STATUS), status)
            for slot in locations:
                self.assertEqual(self.get(slot - 2, 4), 0x17800000 | tag)
            for slot, val in controls.items():
                self.assertEqual(self.get(slot, 2), val)

    def test_help(self):
        self.put(RAW+0x18, 52)
        for pc in (tactical_help.SKILL_HELP_FIRST, tactical_help.SKILL_HELP_SECOND):
            self.assertEqual(self.call(pc, END, (3, RAW)), f.HELP)
        raw = encode_map_help(f.DESCRIPTION) + b'\0'
        self.assertEqual(bytes(self.u.mem_read(f.HELP, len(raw))), raw)

    def test_forged_might_cap_and_effectiveness(self):
        for power in (1, 2, 7, 10, 11, 12, 13, 16, 30):
            self.power = power
            self.put(TARGET+0x296, 1)
            self.put(TARGET+0x298, 90, 2)
            self.hit()
            loss = min(power//2, 6)
            self.assertEqual(self.get(TARGET+0x298, 2), 90-2*loss)
            self.assertEqual(self.might(), power-loss)
            word(self.u, f.SHATTER, 0)
            self.assertEqual(self.might(), power)
            word(self.u, f.SHATTER, 1)
            self.settle()

    def test_transformation_and_refresh(self):
        self.power = 10
        self.put(ITEM+14, 70, 2)
        self.assertEqual(self.might(), 13)
        self.hit()
        self.assertEqual(self.might(), 7)
        self.put(ITEM+14, 1, 2)
        self.assertEqual(self.might(), 10)
        self.put(ITEM+14, 70, 2)
        self.assertEqual(self.might(), 7)
        self.hit(True)
        self.settle()
        self.assertEqual(self.might(), 7)
        self.settle()
        self.assertEqual(self.might(), 13)

    def test_excluded_deployments(self):
        for ch, diff, job, sid, xy in f.OPENING:
            for row in ((ch, 0, job, sid, xy), (ch, diff, job, sid, (*xy[:3], 255))):
                self.deploy(row)
                self.assertEqual(self.get(UNIT+0x1BC, 16), 0)
                self.assertEqual(self.get(UNIT+f.STATUS), 1)
        self.put(PERSON+0x18, 336, 2)
        self.deploy(f.OPENING[0])
        self.assertEqual(self.get(UNIT+0x1BC, 16), 0)
