"""Add the V1.2 native Chinese UI to a validated dev189 OnFrame profile."""

import argparse
import hashlib
import json
from pathlib import Path
import struct
import sys

if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    sys.path[:0] = [str(root / "tools"), str(root / "rom"), str(root / "patches")]

import chinese_notices
from native_layout import (
    COMMON,
    MODES,
    PLUS,
    END,
    TAG,
    table,
    check_text,
    groups,
    UI_SIZE,
    HD,
)

PROGRAM_SHA256 = "48be824cab96f24aaf8189b75f322f3dda80f673848f8a19f2139a2f27d7da5e"
SITES = (0x8006E0A4, 0x8006E1B4)
ORIGINAL = 0x38030001
CLAIM = "$FE09 Plus - Claim arena"
BOOT = "$FE09 Plus - Bootstrap"


def payload(base):
    from patch_ppc import PPC

    path = Path(__file__).with_suffix(".json")
    info = json.loads(path.read_text(encoding="utf-8"))
    source = path.with_suffix(".c")
    if (
        source.exists()
        and hashlib.sha256(source.read_bytes()).hexdigest() != info["source"]
    ):
        raise ValueError("Recompile native UI after editing the renderer")
    code = bytes.fromhex(info["code"])
    data = bytes.fromhex("".join(info["program"]))
    entry = base + 96
    if (
        info["version"] != 2
        or hashlib.sha256(code + data).hexdigest() != PROGRAM_SHA256
    ):
        raise ValueError("Revalidate the UI program before updating its pinned digest")
    if len(code) + len(data) + 96 > UI_SIZE or len(code) % 4:
        raise ValueError("Invalid UI program size")
    c = PPC(base, entry)
    c.enter()
    c.stw(3, 1, 8)
    c.stw(5, 1, 12)
    c.mr(3, 5)
    c.load_address(4, entry + len(code))
    c.call(entry)
    c.lwz(5, 1, 12)
    c.lwz(3, 1, 8)
    c.leave(returns=False)
    c.addi(0, 3, 1)
    c.e(0x4E800020)
    result = c.finish()
    result.update(
        {
            entry + 4 * i: v
            for i, (v,) in enumerate(struct.iter_unpack(">I", code + data))
        }
    )
    return result


def extend(defs, mode, rom):
    from patch_ppc import branch
    from charm_loader_bootstrap import checksum

    plus = mode == CLAIM
    owners = (*PLUS, CLAIM, BOOT) if plus else (COMMON, mode)
    image = {}
    locations = {}
    for name in owners:
        for i, row in enumerate(defs[name]):
            addr, _, v, *_ = row.split(":")
            a = int(addr, 16)
            if a in image:
                raise ValueError(f"Overlapping word {a:#x}")
            image[a] = int(v, 16)
            locations[a] = name, i

    def replace(a, old, new):
        name, i = locations[a]
        if image[a] != old or (not plus and name == COMMON):
            raise ValueError(f"Unexpected word at {a:#x} in {name}")
        fields = defs[name][i].split(":")
        fields[2] = f"0x{new:08X}"
        defs[name][i] = ":".join(fields)
        image[a] = new

    def pair(a, high, low, old, new):
        replace(a, high << 16 | old >> 16, high << 16 | new >> 16)
        replace(a + 4, low << 16 | old & 65535, low << 16 | new & 65535)

    def add(a, value, group):
        if a in image:
            raise ValueError(f"Collision at {a:#x}")
        image[a] = value
        defs[group if plus else mode].append(
            f"0x{a:08X}:dword:0x{value:08X}:0x{a^TAG:08X}"
        )

    def crc(start):
        return checksum(image.get(a, a ^ TAG) for a in range(start, END, 4))

    old = {CLAIM: 0x816C4000, MODES[0]: 0x816B6000, MODES[1]: 0x81695000}[mode]
    base = (old if plus else 0x81695000) - UI_SIZE
    prior = crc(old)
    for a in (0x800039F4, 0x80003EEC):
        pair(a, 0x3C80, 0x6084, old, base)
    pair(0x80004CF0, 0x3CA0, 0x60A5, (END - old) // 4, (END - base) // 4)
    if not plus:
        deps = [
            a + 4
            for a, v in image.items()
            if v in (0x8036525C, 0x80365E90) and image.get(a + 4) == old
        ]
        if len(deps) != 2:
            raise ValueError("Unknown arena dependencies")
        for a in deps:
            replace(a, old, base)
    stages = [0x81700000, 0x8170002C] if plus else [0x817E3B70]
    _, end = table(image, stages[0], plus)
    for stage in stages:
        replace(stage + 8, image[stage + 8], image[stage + 8] + len(SITES))
    bypass = []
    for site in SITES:
        if rom.u32(site) != ORIGINAL:
            raise ValueError(f"Different TPL loader at {site:#x}")
        hook = branch(site, base, True)
        for value in (site, ORIGINAL, hook):
            add(end, value, PLUS[1])
            end += 4
        bypass.append(f"0x{site:08X}:dword:0x{ORIGINAL:08X}:0x{hook:08X}")
    program = payload(base)
    if mode == MODES[1]:
        if any(image.get(a) != v for a, v in program.items()):
            raise ValueError("The two modes require different UI programs")
    else:
        for a, value in sorted(program.items()):
            if a in image:
                raise ValueError(f"UI overlaps {a:#x}")
            image[a] = value
            defs[PLUS[0] if plus else COMMON].append(
                f"0x{a:08X}:dword:0x{value:08X}:0x{a^TAG:08X}"
            )
    pair(0x80004EE4, 0x3CE0, 0x60E7, prior, crc(base))
    return bypass


def attach(text, rom):
    text = chinese_notices.attach(text, rom)
    defs, enabled = groups(text)
    if HD in defs:
        raise ValueError("UI already installed")
    bypass = []
    for mode in (MODES if COMMON in defs else [CLAIM]):
        bypass.extend(extend(defs, mode, rom))
    start, tail = text.split("[OnFrame]\n")
    _, end = tail.split("[OnFrame_Enabled]\n")
    rows = [line for k, v in defs.items() for line in [k, *v]]
    rows.extend([HD, *dict.fromkeys(bypass), "[OnFrame_Enabled]"])
    import re

    if re.search(r"(?im)^HiresTextures\s*=\s*(True|1)\s*$", text):
        rows.append(HD)
    out = start + "[OnFrame]\n" + "\n".join(rows) + "\n" + end
    check_text(out)
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    import rom
    result = attach(args.source.read_text(), rom)
    with args.output.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(result)
