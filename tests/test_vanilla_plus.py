"""Exercise both the PPC hooks and the independent Vanilla+ build in memory."""
import hashlib
from pathlib import Path
import struct
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / path) for path in ('tools', 'patches', 'rom')]
from unicorn import Uc, UC_ARCH_PPC, UC_MODE_32, UC_MODE_BIG_ENDIAN, ppc_const as p
from build_playtest_bundle import groups
from build_vanilla_plus import generate, ENTRY, TRIAL, VERSION
from charm_loader_bootstrap import NATIVE_POLL, POLL_SITE
from charm_loader_seed import ARENA_HI, POOL_HI, TAG_XOR
from laguz_arena_reservation_lab import ARENA_LO
from laguz_transform_lab import rom
import combat_skill_hud as hud
import fear_presentation as fear
import skills
import preparation_skills
import trial_record, enemy_phase_speed
import chinese_prompts, chinese_dialogue, marcia_blink, extras_gallery
import shared_chapter_support as support


def read(u, a):
    return int.from_bytes(u.mem_read(a, 4), 'big')


def write(u, a, v):
    u.mem_write(a, struct.pack('>I', v))


class VanillaPlus(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        text, cls.meta = generate()
        raw = text.encode()
        assert hashlib.sha256(raw).hexdigest() == cls.meta['ini_sha256']
        cls.base, cls.end = (int(x, 16) for x in cls.meta['arena'])
        definitions, enabled = groups(raw.decode())
        assert list(definitions) == enabled == cls.meta['enabled']
        cls.low, cls.high = {}, {}
        common = {a: old for a, old, _ in chinese_prompts.guarded(chinese_prompts.PLUS_BASE)}
        for name in enabled:
            assert definitions[name]
            for line in definitions[name]:
                address, kind, value, guard = line.split(':')
                a, v, g = (int(x, 16) for x in (address, value, guard))
                assert kind == 'dword' and not a % 4 and a not in cls.low and a not in cls.high
                if cls.base <= a < cls.end:
                    assert g == a ^ TAG_XOR
                    cls.high[a] = v
                else:
                    assert (common[a] if name == chinese_prompts.NAME else rom.u32(a)) == (v if name == enabled[0] else g), hex(a)
                    cls.low[a] = v
        cls.native = {int(a, 16): int(pair[0], 16) for a, pair in cls.meta['hooks'].items()}
        cls.installed = {int(a, 16): int(pair[1], 16) for a, pair in cls.meta['hooks'].items()}

    def test_shared_fixes(self):
        self.assertEqual(self.low[marcia_blink.FLAG], 1)
        for a, (_, v) in extras_gallery.words(rom).items():
            self.assertEqual(self.low[a], v)
        for a, _, v in chinese_prompts.guarded(chinese_prompts.PLUS_BASE):
            self.assertEqual(self.low[a], v)
        self.assertEqual(self.low[preparation_skills.FLAG], 1)
        for code, sites, _ in (chinese_dialogue.extension(chinese_prompts.PLUS_BASE),
                               marcia_blink.extension(), preparation_skills.build(),
                               trial_record.build(plus=True), enemy_phase_speed.build()):
            for a, v in code.items():
                self.assertEqual(self.high.get(a, a ^ TAG_XOR), v)
            for a, v in sites.items():
                self.assertEqual(self.installed[a], v)

    def test_scope(self):
        self.assertEqual(self.meta['version'], VERSION)
        self.assertEqual((self.meta['support_pairs'], self.meta['intel']), (68, 70))
        # dev191 adds only the phase controls to the dev190 native hook set.
        _, speed, originals = enemy_phase_speed.build()
        self.assertEqual(len(speed), 19)
        self.assertEqual({int(a, 16) for a in self.meta['modules']['enemy_phase_speed']['hooks']},
                         set(speed))
        self.assertEqual({a: self.native[a] for a in speed}, originals)
        baseline = sorted(self.native.keys() - speed.keys())
        self.assertEqual(len(baseline), 81)
        pairs = b''.join(struct.pack('>II', a, self.native[a]) for a in baseline)
        self.assertEqual(hashlib.sha256(pairs).hexdigest(),
                         'ad4e1d753751a9a6dc6583f74c17c1182ebf8cd5e0807ab74c105f7b1d538520')
        self.assertFalse(self.low.keys() & self.native.keys())
        self.assertTrue(all(self.low[a] == 0x60000000 for a in TRIAL))
        self.assertTrue(all(self.low.get(a, 0) == v for a, v in skills.build().items()))
        self.assertFalse((self.low.keys() | self.native.keys()) & {
            support.FLAG, support.STAGE, support.READY, support.GRANT, support.GRANT_OTHER,
            fear.BOSS_FLAG, 0x80019D78, 0x80028274, 0x80033444, 0x80034604, 0x8003B4EC,
            0x8003B2C0, 0x8003B2C8, 0x80174984, 0x801A49DC, 0x801A57B4, 0x801A5A20,
            0x801A3070, 0x801A4774, 0x801A6DF4, 0x800B6E94, 0x80104E54, 0x80014F00,
            0x8003BD60, 0x80104F64})
        self.assertNotIn(fear.BOSS_OWNER, self.high)
        for start, end in [(support.STATE, support.END), (hud.CLIPS, hud.EXTRA + 256),
                           (hud.BUFFER, hud.SCRIPT), (fear.STATE, fear.STATE + fear.TILE_ALPHA + 4)]:
            self.assertTrue(all(self.high[a] == 0 for a in range(start, end, 4)))

    def test_support_and_intel_catalogs_are_native(self):
        import base_intel_replay as intel
        import support_replay as replay
        import support_replay_extras as extras
        words, hooks, _ = replay.build(recruitment=False)
        self.assertEqual({a: self.high[a] for a in words}, words)
        self.assertEqual({a: self.installed[a] for a in hooks}, hooks)
        self.assertEqual(sum(len(rows) for _, rows in intel.native_catalog()), 70)
        pairs = extras.authored_pairs()
        self.assertEqual(len(pairs), 68)
        for _, entries in pairs:
            self.assertEqual({label[0] for label, _ in entries}, set('CBA'))

    def boot(self):
        # Original executable with just the 87 reference edits. No phase1 or tactical hooks.
        u = Uc(UC_ARCH_PPC, UC_MODE_32 | UC_MODE_BIG_ENDIAN)
        u.mem_map(0x80000000, 0x1800000)
        for a, e, o in rom.SECTIONS:
            u.mem_write(a, rom.D[o:o+e-a])
        for a, v in self.low.items():
            write(u, a, v)
        u.reg_write(p.UC_PPC_REG_1, 0x815FF000)
        u.reg_write(p.UC_PPC_REG_13, 0x8036C7A0)
        u.reg_write(p.UC_PPC_REG_LR, 0x80005500)
        write(u, ARENA_LO, 0x80484020)
        write(u, ARENA_HI, self.end)
        write(u, NATIVE_POLL, 0x4E800020)  # Only replace physical controller polling.
        u.emu_start(0x800C3240, 0x80005500, count=5000000)
        self.assertEqual(u.reg_read(p.UC_PPC_REG_PC), 0x80005500)
        self.assertEqual((read(u, ARENA_HI), read(u, POOL_HI)), (self.base, self.base))
        for a, v in self.high.items():
            self.assertEqual(read(u, a), a ^ TAG_XOR)
            write(u, a, v)
        return u

    def poll(self, u, expected, active=False):
        u.emu_start(POLL_SITE, POLL_SITE+4, count=3000000)
        self.assertEqual(u.reg_read(p.UC_PPC_REG_PC), POLL_SITE+4)
        self.assertEqual({a: read(u, a) for a in expected}, expected)
        self.assertEqual(read(u, self.end-4), 1 if active else (self.end-4) ^ TAG_XOR)

    def test_incomplete_and_unreserved_images(self):
        u = self.boot()
        write(u, ENTRY, ENTRY ^ TAG_XOR)
        self.poll(u, self.native)
        write(u, ENTRY, self.high[ENTRY])
        write(u, POOL_HI, self.end)
        self.poll(u, self.native)
        write(u, POOL_HI, self.base)
        self.poll(u, self.installed, True)
        write(u, hud.BUFFER, 0x80500000)
        self.poll(u, self.installed, True)
        self.assertEqual(read(u, hud.BUFFER), 0x80500000)

    def test_last_hook_conflict_rejects_all(self):
        u = self.boot()
        site = max(self.native)
        write(u, site, 0xDEAD0000)
        self.poll(u, self.native | {site: 0xDEAD0000})

    def test_fear_keeps_native_penalty_even_with_foreign_flag(self):
        u = self.boot()
        self.poll(u, self.installed, True)
        write(u, fear.BOSS_FLAG, 1)
        u.mem_write(fear.GAME+0x10, b'\x1f')
        for pid in (46, 281):
            write(u, 0x80500188, 0x80501000)
            u.mem_write(0x80501018, struct.pack('>H', pid))
            write(u, 0x80502004, 15)
            for reg, val in ((0, 15), (26, 0x80500000), (27, 0x80503000),
                             (28, 0x80502000), (30, 0x80502004)):
                u.reg_write(getattr(p, f'UC_PPC_REG_{reg}'), val)
            u.emu_start(fear.AURA, fear.AURA+4, count=120)
            self.assertEqual(u.reg_read(p.UC_PPC_REG_PC), fear.AURA+4)
            self.assertEqual(u.mem_read(0x80502000, 8), struct.pack('>II', 15, 15))
