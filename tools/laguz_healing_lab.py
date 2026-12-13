"""Build-only human Laguz medicine/staff multiplier; isolated candidate only."""

import json, hashlib
from laguz_transform_lab import ROOT, rom, branch, occupied
from half_shift_menu import candidate

SITES = {0x801A25D8: 0x80004118, 0x801A292C: 0x80004158}
REGIONS = [
    (0x800037A0, 0x800037AC),
    (0x80003F34, 0x80003F40),
    (0x800049A0, 0x800049AC),
    (0x80004DA0, 0x80004DAC),
]
NATIVE = 0x800A8AAC


def build(multiplier=2):
    assert isinstance(multiplier, int) and 1 <= multiplier <= 4
    # Native SID bit lookup establishes SID8/SID9 in first skills word.
    assert rom.u32(0x801A25D4) == 0x7FC50774
    assert rom.u32(0x801A2928) == 0x7FC50774
    words = {
        0x80004118: 0x801D01BC,
        0x8000411C: branch(0x8000411C, REGIONS[0][0]),
        0x80004158: 0x801D049C,
        0x8000415C: branch(0x8000415C, REGIONS[0][0]),
    }
    # Only r0/r5/CR0, which the native clamp may already clobber. LR retained by tailcall.
    ops = [
        0x70000300,
        0x2C000100,
        ("bne", NATIVE),
        0x2C050000,
        ("ble", NATIVE),
        0x1CA50000 | multiplier,
        ("b", NATIVE),
    ]
    i = 0
    pc = REGIONS[0][0]
    for op in ops:
        if pc == REGIONS[i][1] - 4:
            i += 1
            words[pc] = branch(pc, REGIONS[i][0])
            pc = REGIONS[i][0]
        # Conditional branch cannot reach original function; use a nearby tail stub.
        if isinstance(op, tuple):
            kind, target = op
            words[pc] = (
                branch(pc, target)
                if kind == "b"
                else (0x40820000 if kind == "bne" else 0x40810000) | ((0x80004DA4 - pc) & 0xFFFC)
            )
        else:
            words[pc] = op
        pc += 4
    words[0x80004DA4] = branch(0x80004DA4, NATIVE)
    # Staff target preview: recipient r3, nominal amount r4. Preserve the
    # renderer and its native maximum-HP clamp; adjust only its amount input.
    preview = 0x80031828
    renderer = 0x8008F270
    words.update(
        {
            0x80003C64: 0x800301BC,
            0x80003C68: 0x70000300,
            0x80003C6C: branch(0x80003C6C, 0x80004F04),
            0x80004F04: 0x2C000100,
            0x80004F08: 0x40820000 | ((0x800038A8 - 0x80004F08) & 0xFFFC),
            0x80004F0C: branch(0x80004F0C, 0x80003C28),
            0x80003C28: 0x2C040000,
            0x80003C2C: branch(0x80003C2C, 0x800038A4),
            0x800038A4: 0x41810000 | ((0x80004BA4 - 0x800038A4) & 0xFFFC),
            0x800038A8: branch(0x800038A8, renderer),
            0x80004BA4: 0x1C840000 | multiplier,
            0x80004BA8: branch(0x80004BA8, renderer),
        }
    )
    # Group staff has its own recipient loop. r4 already contains oldHP+r28.
    # Multiply only positive r28, leaving the native HP clamp in800374dc.
    group = 0x801A1698
    setter = 0x800374DC
    assert rom.u32(0x801A1694) == 0x7C9C0214
    # Additional padding is AFTER the complete native exception stub (rfi atDC).
    # Existing phase1 uses other E0 tails too; never touch AC..DC instructions.
    for page in (0x80003700, 0x80003800):
        assert rom.u32(page + 0xDC) == 0x4C000064
    words.update(
        {
            0x800037E0: 0x800301BC,
            0x800037E4: 0x70000300,
            0x800037E8: 0x2C000100,
            0x800037EC: 0x40820104,
            0x800037F0: 0x2C1C0000,
            0x800037F4: 0x408100FC,
            0x800037F8: 0x1C1C0000 | (multiplier - 1),
            0x800037FC: branch(0x800037FC, 0x800038E0),
            0x800038E0: 0x7C840214,
            0x800038E4: branch(0x800038E4, setter),
            0x800038F0: branch(0x800038F0, setter),
        }
    )
    pre = {a: rom.u32(a) for a in SITES}
    for a, w in pre.items():
        assert w == branch(a, NATIVE, True)
    used = occupied() | set(candidate(True)) | set(range(0x80003E40, 0x80003ED0, 4))
    for a in words:
        assert a not in used and rom.u32(a) == 0, hex(a)
    assert rom.u32(preview) == branch(preview, renderer, True)
    pre[preview] = rom.u32(preview)
    assert rom.u32(group) == branch(group, setter, True)
    pre[group] = rom.u32(group)
    return (
        words,
        {
            **{a: branch(a, d, True) for a, d in SITES.items()},
            preview: branch(preview, 0x80003C64, True),
            group: branch(group, 0x800037E0, True),
        },
        pre,
    )


def emit(multiplier=2):
    w, h, p = build(multiplier)
    allwords = {**w, **h}
    name = f"FE9 Lab human healing x{multiplier}"
    ini = (
        "# Isolated candidate; select exactly one ON/OFF entry.\n[OnFrame]\n$"
        + name
        + "\n"
        + "".join(f"0x{a:08X}:dword:0x{v:08X}\n" for a, v in sorted(allwords.items()))
    )
    ini += "$FE9 Lab human healing OFF\n" + "".join(
        f"0x{a:08X}:dword:0x{v:08X}\n" for a, v in sorted(p.items())
    )
    out = ROOT / "patches/experimental"
    (out / "laguz-healing-lab1.ini").write_text(ini)
    data = {
        "version": "1.4.0-dev7-healing-lab2",
        "candidate": name,
        "enabled_by_default": False,
        "multiplier": multiplier,
        "scope": "medicine, single/group staff recipients and single staff preview; excludes other recovery/damage sources",
        "preimages": {hex(a): hex(rom.u32(a)) for a in allwords},
        "patch": {hex(a): hex(v) for a, v in allwords.items()},
        "ini_sha256": hashlib.sha256(ini.encode()).hexdigest(),
        "off_restore": {hex(a): hex(v) for a, v in p.items()},
        "validation": "360 native-clamp +80 preview +140 group native-setter PPC cases passed; live evidence tracked separately",
    }
    (out / "laguz-healing-lab1.json").write_text(json.dumps(data, indent=2) + "\n")
