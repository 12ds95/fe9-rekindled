"""Build a guarded GFEJ01 OnFrame experiment for particle color FIFO writes."""

from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "rom")]
import rom


GROUP = "FE09 - Particle FIFO color packing (lab0)"
OUT = ROOT / "patches/experimental"
STEM = "guest-particle-fifo-lab0"
COLOR_SITES = (
    (0x8014D14C, 0x8014D180, 0x8014D1B4, 0x8014D1E8),
    (0x8014D5F8, 0x8014D62C, 0x8014D660, 0x8014D694),
)
NATIVE_COLOR = (
    0x88BA0028,
    0x889A002B,
    0x887A002A,
    0x881A0029,  # alpha, blue, green, red
    0x98068000,
    0x98668000,
    0x98868000,
    0x98A68000,  # red, green, blue, alpha
)
LOAD_ARGB = 0x80BA0028  # lwz r5, 0x28(r26)
ROTATE_TO_RGBA = 0x54A5403E  # rotlwi r5, r5, 8
WRITE_RGBA = 0x90A68000  # stw r5, -0x8000(r6)
RESTORE_ALPHA = 0x54A5063E  # clrlwi r5, r5, 24


def outgoing_branches():
    for start, offset, size in zip(rom.ADDRESSES[:7], rom.OFFSETS[:7], rom.SIZES[:7]):
        for index in range(0, size, 4):
            address = start + index
            word = int.from_bytes(rom.D[offset + index : offset + index + 4], "big")
            opcode = word >> 26
            if opcode in (16, 18):
                bits = 26 if opcode == 18 else 16
                displacement = word & ((1 << bits) - 4)
                if displacement & (1 << (bits - 1)):
                    displacement -= 1 << bits
                yield address, displacement + (0 if word & 2 else address)


def color_patches():
    words = {}
    for sites in COLOR_SITES:
        # Compact the native sequence in place, keeping the order of all FIFO
        # bytes. One branch skips the now-unused tail of the original code.
        replacement = [LOAD_ARGB, ROTATE_TO_RGBA, WRITE_RGBA]
        for index, site in enumerate(sites):
            original = tuple(rom.u32(site + offset) for offset in range(0, 32, 4))
            assert original == NATIVE_COLOR, f"Native color block changed at {site:08X}"
            if index < 3:
                for address in range(site + 32, sites[index + 1], 4):
                    word = rom.u32(address)
                    assert word & 0xFC1FFFFF == 0xD0068000, hex(address)
                    replacement.append(word)
                replacement.append(WRITE_RGBA)

        # Restore the four live-out integer registers to their native values.
        replacement.extend((*NATIVE_COLOR[1:4], RESTORE_ALPHA))
        end = sites[-1] + 32
        branch = sites[0] + 4 * len(replacement)
        assert branch < end
        replacement.append(0x48000000 | (end - branch))
        for index, word in enumerate(replacement):
            address = sites[0] + 4 * index
            original = rom.u32(address)
            if word != original:
                words[address] = (original, word)

    for source, target in outgoing_branches():
        for sites in COLOR_SITES:
            if sites[0] < target < sites[-1] + 32:
                raise ValueError(
                    f"Unexpected entry into particle FIFO sequence {source:08X} -> {target:08X}"
                )
    return words


def build():
    patches = color_patches()
    text = f"# GFEJ01 baked widescreen base. Experimental, disabled by default.\n[OnFrame]\n${GROUP}\n"
    text += "".join(
        f"0x{address:08X}:dword:0x{word:08X}:0x{before:08X}\n"
        for address, (before, word) in sorted(patches.items())
    )
    text += f"\n[OnFrame_Disabled]\n${GROUP}\n"
    manifest = {
        "version": "lab0",
        "base_game_id": "GFEJ01",
        "baked_base_dol_sha256": sha256(rom.D).hexdigest(),
        "ini_sha256": sha256(text.encode()).hexdigest(),
        "group": GROUP,
        "default_enabled": False,
        "color_blocks": [[f"{site:08X}" for site in sites] for sites in COLOR_SITES],
        "patched_words": len(patches),
        "validation": "docs/guest-particle-fifo.md",
    }
    (OUT / f"{STEM}.ini").write_text(text, encoding="utf-8")
    (OUT / f"{STEM}.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return patches
