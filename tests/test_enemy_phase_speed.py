"""Exercise the actual emitted PowerPC, with native contact calls traced separately."""
from pathlib import Path
import struct
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from test_phase1 import Uc, UC_ARCH_PPC, UC_MODE_32, UC_MODE_BIG_ENDIAN, UC_HOOK_CODE, p, reg, rom, word
import enemy_phase_speed as ep

PROC = 0x80500000
PLAYER, CONFIG = (ep.GAME + x for x in ep.OPTIONS)


class EnemyPhase(unittest.TestCase):
    def setUp(self):
        self.u = u = Uc(UC_ARCH_PPC, UC_MODE_32 | UC_MODE_BIG_ENDIAN)
        u.mem_map(0x80000000, 0x01800000)
        for a, end, off in rom.SECTIONS:
            u.mem_write(a, rom.D[off:off + end-a])
        code, hooks, pre = ep.build()
        self.assertEqual(set(hooks), set(pre))
        for a, v in {**code, **hooks}.items():
            word(u, a, v)
        u.reg_write(reg(1), 0x81600000)
        u.reg_write(reg(2), 0x8036E520)
        u.reg_write(reg(31), PROC)
        u.reg_write(reg(27), PROC)
        u.reg_write(p.UC_PPC_REG_MSR, 0x2000)
        self.calls = []

    def put(self, addr, value):
        self.u.mem_write(addr, bytes([value]))

    def byte(self, addr):
        return self.u.mem_read(addr, 1)[0]

    def run_to(self, site, end):
        self.u.emu_start(site, end, count=2500)
        self.assertEqual(self.u.reg_read(p.UC_PPC_REG_PC), end, hex(site))

    def stub(self, addr, result=0):
        def call(u, pc, size, data):
            self.calls.append((pc, *(u.reg_read(reg(j)) for j in (3, 4, 5, 6))))
            u.reg_write(reg(3), result)
        word(self.u, addr, 0x4E800020)
        self.u.hook_add(UC_HOOK_CODE, call, begin=addr, end=addr)

    def test_options(self):
        u = self.u
        for count in (21, 22):
            for player in range(4):
                for enemy in range(4):
                    self.put(PLAYER, 0xa0 | player)
                    self.put(CONFIG, 0xfc | enemy)
                    self.put(PROC+0x31, count)
                    self.run_to(0x801A8C8C, 0x801A8C90)
                    self.assertEqual(self.byte(PROC+0x31), count + 2)
                    self.assertEqual(self.byte(PROC+ep.DRAFT), player)
                    self.assertEqual(self.byte(PROC+ep.DRAFT+1), enemy)
                    self.put(PROC+ep.DRAFT, enemy)
                    self.put(PROC+ep.DRAFT+1, player)
                    u.reg_write(reg(3), PROC)
                    self.run_to(0x801A8D6C, 0x801A8D78)
                    self.assertEqual(self.byte(CONFIG), 0xfc | player)
                    self.assertEqual(self.byte(PLAYER), 0xa0 | enemy)
        for row in range(24):
            for delta, code in ((-1, 1), (1, 2)):
                for old in range(4):
                    u.mem_write(PROC+ep.DRAFT, bytes([old, old]))
                    self.put(PROC+0x3c, row)
                    u.reg_write(reg(30), code)
                    idx = row - ep.INSERT
                    if idx not in (0, 1):
                        self.run_to(0x801A8178, 0x801A8184)
                        self.assertEqual(u.reg_read(reg(0)), row-2*int(idx>1))
                    else:
                        want = min(3, max(0, old+delta))
                        self.run_to(0x801A8178, 0x801A8AB4 if want != old else 0x801A8AC8)
                        self.assertEqual(self.byte(PROC+ep.DRAFT+idx), want)
                        self.assertEqual(self.byte(PROC+ep.DRAFT+1-idx), old)

    def test_zeroed_save_defaults_to_first_choice_on_both_rows(self):
        self.put(PROC+0x31, 21)
        for option in (PLAYER, CONFIG):
            self.put(option, 0)
        self.u.mem_write(PROC+ep.DRAFT, bytes([3, 3]))
        self.run_to(0x801A8C8C, 0x801A8C90)
        self.assertEqual(self.u.mem_read(PROC+ep.DRAFT, 2), bytes(2))
        self.assertEqual(ep.MODES[0], '无')

    def test_render(self):
        self.assertEqual(ep.MODES, ('无', '正常', '快速', '极简'))
        self.assertEqual(ep.TITLES, ('我方回合', '敌方回合'))
        self.assertEqual(ep.HELP, '选无时使用游戏速度。快速只加速移动。极简跳过攻击动作。')
        self.assertIn('友军和中立军也适用', ep.ENEMY_HELP)
        self.assertTrue(ep.ENEMY_HELP.endswith('快速只加速移动。极简跳过攻击动作。'))
        self.assertLessEqual(len(ep.encode_chinese(ep.ENEMY_HELP)), len(ep.encode_chinese(ep.HELP)))
        self.stub(0x8000F844)
        for idx, title in enumerate(ep.TITLES):
            for mode in range(4):
                self.put(PROC+ep.DRAFT+idx, mode)
                self.put(PROC+ep.DRAFT+1-idx, (mode+1) % 4)
                self.u.reg_write(reg(30), ep.INSERT+idx)
                self.run_to(0x801A9678, 0x801AA950)
                values = self.calls[-5:]
                self.assertEqual([r[1] for r in values], [1]+[20 if i == mode else 1 for i in range(4)])
                for text, args in zip([title, *ep.MODES], values):
                    s = ep.encode_chinese(text)+b'\0'
                    self.assertEqual(self.u.mem_read(args[-1], len(s)), s)
        for row in range(24):
            self.u.reg_write(reg(0), row)
            if row in (ep.INSERT, ep.INSERT+1):
                self.run_to(0x801AB428, 0x801AB438)
                expected = ep.HELP if row == ep.INSERT else ep.ENEMY_HELP
                help_text = ep.encode_chinese(expected) + b'\0'
                self.assertEqual(self.u.mem_read(self.u.reg_read(reg(3)), len(help_text)), help_text)
            else:
                self.run_to(0x801AB428, 0x801AB42C)
                self.assertEqual(self.u.reg_read(reg(0)), (row-2*int(row>ep.INSERT))*12)

    def test_phase_and_mode_matrix(self):
        u = self.u
        for faction in (0, 1, 2, 3, 4, 0xFF):
            for player in range(4):
                for enemy in range(4):
                    self.put(ep.GAME+17, faction)
                    self.put(CONFIG, 0xB8 | enemy)
                    self.put(PLAYER, 0x80 | player)
                    mode = {0: player, 1: enemy, 2: enemy, 3: enemy}.get(faction)
                    self.check_speed(mode)
                    for count in (0, 1, 2, 5):
                        self.put(PROC+0x41, count)
                        word(u, PROC+4, 0)
                        direct = mode == 3 and count
                        self.run_to(ep.ROUTE, 0x800983A4 if direct else ep.ROUTE+4)
                        self.assertEqual(u.mem_read(PROC+4, 4), struct.pack('>I', ep.TICK if direct else 0))

    def check_speed(self, mode):
        u = self.u
        u.reg_write(p.UC_PPC_REG_LR, 0x80192344)
        for protected in (False, True):
            self.put(PROC+0x53, 128 if protected else 0)
            u.reg_write(p.UC_PPC_REG_FPR3, 0x3ff0000000000000)
            self.run_to(ep.MOVE, ep.MOVE+4)
            self.assertEqual(u.reg_read(p.UC_PPC_REG_FPR3), 0x4010000000000000
                             if mode in (2, 3) and not protected else 0x3ff0000000000000)
        for global_speed in (0, 1):
            for anim in range(4):
                settings = anim*64 + global_speed*32 + 13
                self.put(ep.GAME+0x9c, settings)
                for site in ep.NATIVE_SPEED + ep.SELECT:
                    u.reg_write(reg(3), ep.GAME)
                    for r in (9, 10):
                        u.reg_write(reg(r), r+10)
                    self.run_to(site, site+8)
                    if site in ep.NATIVE_SPEED:
                        expected = global_speed if mode in (0, None) else int(mode >= 2)
                    else:
                        expected = 1 if mode == 3 else anim
                    self.assertEqual(u.reg_read(reg(0)), expected, hex(site))
                    self.assertEqual(self.byte(ep.GAME+0x9c), settings)
                    self.assertEqual(u.reg_read(p.UC_PPC_REG_LR), 0x80192344)
                    self.assertEqual([u.reg_read(reg(i)) for i in (1, 9, 10)], [0x81600000, 19, 20])

    def test_native_speed_and_hold_a_after_confirmation(self):
        # Walk through the game's own input check following the patched load.
        # The confirming A press can accelerate even the first normal-speed step.
        for faction in range(4):
            selected, other = (PLAYER, CONFIG) if faction == 0 else (CONFIG, PLAYER)
            self.put(ep.GAME + 17, faction)
            self.put(other, 3)
            for mode in (0, 1):
                self.put(selected, mode)
                for speed in (0, 1):
                    self.put(ep.GAME + 0x9C, 0x48 | (speed << 5))
                    for input_mode in (1, 2):
                        self.put(ep.GAME + 0x57, input_mode)
                        for keys in (0x100, 0):
                            self.u.reg_write(reg(3), ep.GAME)
                            self.u.reg_write(reg(4), keys)
                            self.run_to(0x80186C90, 0x80186CC8)
                            fast = (mode == 0 and speed == 1) or (input_mode == 2 and keys != 0)
                            self.assertEqual(self.u.reg_read(reg(0)), int(fast))
                            self.assertEqual(self.byte(other), 3)

    def test_story_event_in_last_process_slot(self):
        word(self.u, ep.PROCS + 255 * 0x70, ep.EVENT)
        for faction in range(4):
            self.put(ep.GAME+17, faction)
            self.put(CONFIG, 3)
            self.put(PLAYER, 3)
            self.check_speed(None)
            self.put(PROC+0x41, 5)
            self.run_to(ep.ROUTE, ep.ROUTE+4)

    def test_each_contact_once(self):
        u = self.u
        u.mem_write(PROC+0x44, struct.pack('>H', ep.DIRECT))
        for addr, result in [(0x8017BA08, 0), (0x8009562C, 0x50), (0x8009575C, 0),
                             (0x80095CA4, 13), (0x800965F8, 31), (0x80096600, 32),
                             (0x8000C158, 0)]:
            self.stub(addr, result)
        for count in range(1, 6):
            self.calls.clear()
            self.put(PROC+0x41, count)
            for n in reversed(range(count)):
                self.run_to(ep.CONTACT, 0x80097914)
                self.put(PROC+0x41, n)  # native impact decrements this
                self.run_to(ep.RECOVER, 0x80097E6C)
                for left in reversed(range(ep.GAP)):
                    self.run_to(ep.CONTACT, 0x80097E6C)
                    self.assertEqual(self.byte(PROC+0x43), left)
            self.run_to(ep.CONTACT, 0x80097E6C)
            trace = [r[0] for r in self.calls]
            self.assertEqual(trace.count(0x8009562C), count)
            self.assertEqual(trace.count(0x80095CA4), count-1)
            self.assertEqual(trace.count(0x8000C158), 1)
