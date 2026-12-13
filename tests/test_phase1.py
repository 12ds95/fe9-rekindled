import copy, pathlib, struct, sys, unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "patches"), str(ROOT / "rom")]
import phase1, rom
from unicorn import Uc, UC_ARCH_PPC, UC_MODE_32, UC_MODE_BIG_ENDIAN, UC_HOOK_CODE
from unicorn import ppc_const as p


def reg(i):
    return getattr(p, f"UC_PPC_REG_{i}")


def word(u, a, v):
    u.mem_write(a, struct.pack(">I", v))


def machine(enabled=True, config=None):
    if config is None:
        config = copy.deepcopy(phase1.load_config())
        config["laguz_gauge"]["profile"] = "global"
    u = Uc(UC_ARCH_PPC, UC_MODE_32 | UC_MODE_BIG_ENDIAN)
    u.mem_map(0x80000000, 0x1800000)
    for a, e, o in rom.SECTIONS:
        u.mem_write(a, rom.D[o : o + e - a])
    for a, w in phase1.build(config).items():
        word(u, a, w)
    for on, off, _ in phase1.groups(config).values():
        for a, w in (on if enabled else off).items():
            word(u, a, w)
    for i in range(32):
        u.reg_write(reg(i), 0x12340000 + i)
    u.reg_write(reg(1), 0x81700000)
    u.reg_write(reg(13), 0x8036C7A0)
    u.reg_write(p.UC_PPC_REG_LR, 0x80005500)
    u.reg_write(p.UC_PPC_REG_CR, 0x5A5A5A5A)
    return u


class PhaseOneTests(unittest.TestCase):
    def test_preimages_and_no_existing_patch_overlap(self):
        phase1.verify_rom()
        import build, skills

        old = set(build.build()) | set(build.build_uv()) | set(build.build_markers()) | set(skills.build())
        self.assertFalse(old & set(phase1.preimages()))

    def test_growth_and_initial_hooks_all_characters_on_off(self):
        for name, person in phase1.BASELINE.items():
            for site, (_, _, unit, dest) in phase1.HOOKS.items():
                with self.subTest(name=name, site=hex(site)):
                    config = copy.deepcopy(phase1.load_config())
                    config["laguz_gauge"]["initial_enabled"] = True
                    u = machine(config=config)
                    unitptr = 0x80500000
                    ptr = 0x80600000
                    u.reg_write(reg(unit), unitptr)
                    word(u, unitptr + 0x188, ptr)
                    word(u, ptr, 0x80610000)
                    u.mem_write(0x80610000, person["pid"].encode() + b"\0")
                    u.mem_write(ptr + 0x18, struct.pack(">H", person["id"]))
                    u.mem_write(ptr + 0x25, bytes(person["growths"].values()))
                    u.mem_write(ptr + 0x56, bytes([person["initial_gauge"]]))
                    before = bytes(u.mem_read(ptr, 100))
                    regs = [u.reg_read(reg(i)) for i in range(32)]
                    u.emu_start(site, site + 4, count=2000)
                    self.assertEqual(u.reg_read(p.UC_PPC_REG_PC), site + 4)
                    expected = bytearray(before)
                    for i, o, old, new, _ in phase1.entries(phase1.load_config()):
                        if i == person["id"]:
                            expected[o] = new
                    self.assertEqual(bytes(u.mem_read(ptr, 100)), expected)
                    self.assertEqual(u.reg_read(reg(dest)), ptr)
                    for i in range(32):
                        if i != dest:
                            self.assertEqual(u.reg_read(reg(i)), regs[i], f"r{i}")
                    self.assertEqual(u.reg_read(p.UC_PPC_REG_CR), 0x5A5A5A5A)
                    # Explicit OFF restores only this module's fields, even from a patched state.
                    word(u, phase1.GROWTH_FLAG, 0)
                    word(u, phase1.INITIAL_FLAG, 0)
                    for i, v in enumerate(regs):
                        u.reg_write(reg(i), v)
                    u.emu_start(site, site + 4, count=2000)
                    self.assertEqual(bytes(u.mem_read(ptr, 100)), before)

    def test_unknown_growth_value_not_overwritten(self):
        u = machine()
        ptr = 0x80600000
        u.reg_write(reg(3), ptr)
        word(u, ptr, ptr + 0x100)
        u.mem_write(ptr + 0x100, b"PID_GATRIE\0")
        u.mem_write(ptr + 0x18, b"\0\x0c")
        u.mem_write(ptr + 0x25, b"\x63")
        u.emu_start(phase1.HELPER, 0x80005500, count=2000)
        self.assertEqual(bytes(u.mem_read(ptr + 0x25, 1)), b"\x63")

    def test_native_triangle_all_type_pairs_reaver_and_neutral(self):
        # Execute the native relation-table selection and reaver reversal code.
        for enabled in (False, True):
            u = machine(enabled)
            for a in range(12):
                for b in range(12):
                    for reaver in (False, True):
                        left, right, context = 0x80500000, 0x80501000, 0x80502000
                        u.reg_write(reg(3), context)
                        u.reg_write(reg(4), left)
                        u.reg_write(reg(5), right)
                        u.reg_write(reg(6), 0)
                        for ptr, weapon, kind in ((left, 0x80600000, a), (right, 0x80600100, b)):
                            word(u, ptr + 0x28C, weapon)
                            u.mem_write(weapon + 0x13, bytes([kind]))

                        def stub(uc, pc, size, data):
                            if pc == 0x8001C310:
                                flag = 0x80 if reaver and uc.reg_read(reg(3)) == left + 0x28C else 0
                                word(uc, 0x80600200, 0)
                                word(uc, 0x80600204, flag)
                                uc.reg_write(reg(3), 0x80600200)
                                uc.reg_write(p.UC_PPC_REG_PC, uc.reg_read(p.UC_PPC_REG_LR))

                        hook = u.hook_add(UC_HOOK_CODE, stub, begin=0x8001C310, end=0x8001C310)
                        u.emu_start(0x801A3DAC, 0x801A3FCC, count=2000)
                        u.hook_del(hook)
                        relation = next(
                            (w for w in phase1.TRIANGLE if w >> 24 == a and (w >> 16) & 255 == b), None
                        )
                        sign = (1 if relation & 255 == 1 else -1) if relation else 0
                        if reaver:
                            sign = -sign
                        self.assertEqual(
                            struct.unpack(">hh", bytes(u.mem_read(left + 0x2C2, 4))),
                            (sign, sign * (15 if enabled else 10)),
                        )
                        # Stop before native epilogue; undo its 32-byte stack frame.
                        u.reg_write(reg(1), 0x81700000)

    def test_native_laguz_clamps_special_and_combat_unchanged(self):
        for enabled in (False, True):
            for transformed in (False, True):
                for special in ("normal", "beorc", "royal", "demi"):
                    for gauge in range(21):
                        for combat in (False, True):
                            u = machine(enabled)
                            unit = 0x80500000
                            u.reg_write(reg(3), unit)
                            u.mem_write(unit + 0x19C, bytes([gauge]))

                            def stub(uc, pc, size, data):
                                if pc == 0x80103538:
                                    sid = uc.reg_read(reg(4))
                                    value = {
                                        8: special != "beorc",
                                        9: transformed,
                                        10: special == "royal",
                                    }.get(sid, False)
                                elif pc == 0x800902D8:
                                    value = special == "demi"
                                else:
                                    return
                                uc.reg_write(reg(3), int(value))
                                uc.reg_write(p.UC_PPC_REG_PC, uc.reg_read(p.UC_PPC_REG_LR))

                            h = u.hook_add(UC_HOOK_CODE, stub)
                            u.emu_start(0x8003B328 if combat else 0x8003B24C, 0x80005500, count=1000)
                            delta = (
                                (-1 if transformed else 2)
                                if combat
                                else ((-2 if enabled else -3) if transformed else (5 if enabled else 4))
                            )
                            expected = gauge if special != "normal" else max(0, min(20, gauge + delta))
                            self.assertEqual(u.mem_read(unit + 0x19C, 1)[0], expected)

    def test_forge_gate_does_not_clear_saved_flag(self):
        for enabled in (False, True):
            for used in (0, 1):
                u = machine(enabled)
                u.mem_write(0x8032E7D9, bytes([used]))
                u.emu_start(0x80174978, 0x80005500, count=50)
                self.assertEqual(u.reg_read(reg(3)), 0 if enabled or not used else 2)
                self.assertEqual(u.mem_read(0x8032E7D9, 1)[0], used)

    def test_unsafe_configuration_rejected(self):
        c = phase1.load_config()
        c["convoy"]["enabled"] = True
        import tempfile, json

        with tempfile.TemporaryDirectory() as d:
            path = pathlib.Path(d) / "config.json"
            path.write_text(json.dumps(c))
            with self.assertRaises(AssertionError):
                phase1.load_config(path)


class LiteGaugeDefaultsTests(unittest.TestCase):
    def test_default_global_rules_restore_prior_initial_overrides(self):
        c = phase1.load_config()
        l = c["laguz_gauge"]
        on, off, enabled = phase1.groups(c)["Laguz gauge"]
        self.assertEqual(l["profile"], "global")
        self.assertTrue(enabled)
        self.assertEqual(on[0x8003B2C0], 0x38600005)
        self.assertEqual(on[0x8003B2C8], 0x3860FFFE)
        self.assertEqual(on[phase1.INITIAL_FLAG], 0)
        # Keep old/new rows so disabling overrides also restores recognized
        # experimental Person values already present in an isolated savestate.
        for name, value in l["initial"].items():
            u = machine(config=c)
            ptr = 0x80600000
            person = phase1.BASELINE[name]
            word(u, ptr, ptr + 0x100)
            u.mem_write(ptr + 0x100, person["pid"].encode() + b"\0")
            u.mem_write(ptr + 0x18, struct.pack(">H", person["id"]))
            u.mem_write(ptr + 0x56, bytes([value]))
            u.reg_write(reg(3), ptr)
            u.emu_start(phase1.HELPER, 0x80005500, count=2000)
            self.assertEqual(u.mem_read(ptr + 0x56, 1)[0], person["initial_gauge"])
        import build

        self.assertEqual(build.VERSION, (ROOT / "VERSION").read_text().strip())
