"""Reconstruct texture data from the local FE09 patch and its source files."""

import struct
from pathlib import Path
from unicorn import Uc, UC_ARCH_PPC, UC_MODE_32, UC_MODE_BIG_ENDIAN, UC_HOOK_CODE
from unicorn import ppc_const as p
import gx
import bird_wrath_assets as bird
import fear_effect_assets as fear
import fear_vortex_texture as vortex
import laguz_strike_label as strike
import pursuit_effect_assets as pursuit
import ranged_sword_effects as swords
import skill_icon_colors as icons
import wing_guard_assets as wing
from build_playtest_bundle import groups


def variants():
    for suffix in ("", "_2D"):
        for alias in (*swords.EFFECTS, swords.BLADE):
            yield swords.SOURCE + suffix, alias + suffix
    for module in (pursuit, bird, fear):
        for alias in module.KEYS:
            yield module.SOURCE, alias
    yield wing.SOURCE, wing.KEY


def pages(tpl):
    magic, count, table = struct.unpack_from(">III", tpl)
    assert magic == 0x20AF30
    for i in range(count):
        header, pal = struct.unpack_from(">II", tpl, table + i * 8)
        h, w, fmt, off = struct.unpack_from(">HHII", tpl, header)
        yield gx.decode(w, h, fmt, tpl[off:], tpl, pal)


class Assets:
    """Run the enabled pack conversion, including CMPR rounding and block swaps."""

    def __init__(self, ini):
        definitions, enabled = groups(Path(ini).read_text())
        words = {}
        for name in enabled:
            for line in definitions[name]:
                address, kind, value, *_ = line.split(":")
                if kind == "dword":
                    words[int(address, 16)] = int(value, 16)
        cpu = self.cpu = Uc(UC_ARCH_PPC, UC_MODE_32 | UC_MODE_BIG_ENDIAN)
        base = 0x80000000
        mem = bytearray(0x1800000)
        for address, value in words.items():
            if base <= address < base + len(mem):
                struct.pack_into(">I", mem, address - base, value)
        cpu.mem_map(base, len(mem))
        cpu.mem_write(base, bytes(mem))
        for site, original in (
            (swords.PACK_SITE, swords.PACK_PROLOGUE),
            (icons.LOAD_SITE, 0x7FC3F378),
        ):
            hooks = {
                words[a + 8]
                for a, v in words.items()
                if v == site and words.get(a + 4) == original
            }
            (branch,) = hooks
            assert branch >> 26 == 18 and not branch & 3
            cpu.mem_write(site, struct.pack(">I", branch))
        for addr in (swords.FLUSH_RANGE, 0x800054F4, 0x80006298):
            cpu.hook_add(UC_HOOK_CODE, self.service, begin=addr, end=addr)
        assert self.read(strike.PIXELS, 480) == strike.texture()
        assert self.read(icons.PIXELS, 2048) == b"".join(icons.tiles())
        assert self.read(vortex.TEXTURE, 544) == vortex.data()
        assert self.read(fear.BOSS_TEXTURE, 544) == vortex.data(
            vortex.BOSS_CRIMSON_COLORS, boss=True
        )

    def read(self, address, length):
        return bytes(self.cpu.mem_read(address, length))

    def service(self, cpu, pc, size, data):
        dest, source, length = (cpu.reg_read(p.UC_PPC_REG_0 + i) for i in (3, 4, 5))
        if pc == swords.FLUSH_RANGE:
            self.flushed.append((dest, source))
        elif pc == 0x800054F4:
            cpu.mem_write(dest, self.read(source, length))
        else:
            cpu.mem_write(dest, bytes([source]) * length)
        cpu.reg_write(p.UC_PPC_REG_PC, cpu.reg_read(p.UC_PPC_REG_LR))

    def effect(self, stock, alias):
        raw = gx.read(f"yme/{stock}.cmp")
        cpu = self.cpu
        self.flushed = []
        path, buffer = 0x80500000, 0x80600000
        filename = f"yme/{alias.lower()}.cmp".encode()
        cpu.mem_write(
            path, filename.ljust(56, b"\0") + struct.pack(">II", buffer, len(raw))
        )
        cpu.mem_write(buffer, raw)
        cpu.reg_write(p.UC_PPC_REG_1, 0x81200000)
        cpu.reg_write(p.UC_PPC_REG_3, path)
        cpu.reg_write(p.UC_PPC_REG_LR, 0x80005500)
        cpu.emu_start(swords.PACK_SITE, swords.PACK_SITE + 4, count=8000000)
        assert cpu.reg_read(p.UC_PPC_REG_PC) == swords.PACK_SITE + 4, alias
        assert self.flushed == [(buffer, len(raw))], (alias, self.flushed)

        # The .gs member in EID_ANGER has a nonzero flag. Only parse the TPL.
        def layers(pack, key):
            assert pack[:6] == b"pack\0\4"
            name, start, length = struct.unpack_from(">III", pack, 60)
            assert pack[name:].split(b"\0", 1)[0] == (key + ".tpl").encode()
            return list(pages(pack[start : start + length]))

        return layers(self.read(buffer, len(raw)), alias), layers(raw, stock)

    def atlas(self):
        raw = gx.read(icons.PATH)
        start = 0x80600000
        cpu = self.cpu
        tpl = bytearray(raw)
        (header,) = struct.unpack_from(">I", tpl, 20)
        (offset,) = struct.unpack_from(">I", tpl, header + 8)
        cpu.mem_write(start, raw)
        for a, v in (
            (icons.ATLAS, start),
            (start + 8, start + 12),
            (start + 20, start + header),
            (start + header + 8, start + offset),
        ):
            cpu.mem_write(a, struct.pack(">I", v))
        cpu.reg_write(p.UC_PPC_REG_30, icons.ATLAS)
        cpu.emu_start(icons.LOAD_SITE, icons.LOAD_SITE + 4, count=10000)
        assert cpu.reg_read(p.UC_PPC_REG_PC) == icons.LOAD_SITE + 4
        tpl[offset : offset + 98304] = self.read(start + offset, 98304)
        return list(pages(bytes(tpl)))[1], list(pages(raw))[1]
