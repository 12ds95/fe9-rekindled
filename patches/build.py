"""Generate runtime-only GFEJ01 patches on top of the verified v1.0.0 ROM."""

import json
import pathlib
import struct

ROOT = pathlib.Path(__file__).resolve().parent
CAVE = 0x80003800
SITE = 0x80108448
FILL_SITE = 0x8010823C
FILL_ENTRY = 0x800039A0
TARGET = 0x80007790
DIALOG_FLAG = 0x80003960
DRAGON_FLAG = 0x80003964
SHIFT = 0x80003968
UV_CAVE = 0x80003A00
UV_FILL_ENTRY = 0x80003AA0
UV_SITE = 0x801084A4
UV_FILL_SITE = 0x80108298
UV_FLAG = 0x8000396C
MAP_GUARD = 0x80003B00
MARKER_CAVE = 0x80003B40
MARKER_FLAG = 0x80003B20
MARKER_SITES = (0x8004C750, 0x8004C800)
VERSION = (ROOT.parent / "VERSION").read_text().strip()


def branch(a, b, link=False):
    assert (b - a) % 4 == 0 and -0x2000000 <= b - a < 0x2000000
    return 0x48000000 | ((b - a) & 0x3FFFFFC) | int(link)


def build():
    words, labels, fixups = [], {}, []

    # The low-memory area contains exception vectors at xxAC. Use only verified
    # zero padding before them, and branch across the occupied vector block.
    def address(i):
        return CAVE + i * 4 if i < 40 else 0x80003900 + (i - 40) * 4

    def emit(w):
        words.append(w)

    def label(name):
        labels[name] = len(words)

    def cond(op, name):
        fixups.append((len(words), op, name))
        emit(0)

    def match(off, value, fail):
        emit(0x816C0000 | off)  # lwz r11,off(r12)
        emit(0x3C000000 | (value >> 16))
        emit(0x60000000 | (value & 65535))
        emit(0x7C0B0000)  # cmpw r11,r0
        cond(0x40820000, fail)

    def flag(addr):
        emit(0x3D808000)
        emit(0x816C0000 | (addr & 65535))
        emit(0x2C0B0000)
        cond(0x41820000, "done")

    emit(0x819E0008)  # lwz r12,8(r30), resource path of this texture object
    # Original and wide ROM share GFEJ01. Leave original rendering unchanged.
    emit(0x3D608000)
    emit(0x800B3C20)
    emit(0x3D604398)  # exact baseline center constant 304.0
    emit(0x7C005800)
    cond(0x40820000, "done")
    emit(0x2C0C0000)
    cond(0x41820000, "done")
    for off, value in [(0, 0x77696E64), (4, 0x6F772F74), (8, 0x616C6B32), (12, 0x2E74706C)]:
        match(off, value, "dragon")
    emit(0x896C0010)  # trailing NUL for exact window/talk2.tpl match
    emit(0x2C0B0000)
    cond(0x40820000, "done")
    flag(DIALOG_FLAG)
    emit(0xC00C3C20)  # f0=304, existing v1.0.0 constant
    emit(0xC0AC3C24)  # f5=4/3
    for f in (1, 3):
        emit((59 << 26) | (f << 21) | (f << 16) | (20 << 1))  # fsubs
        emit((59 << 26) | (f << 21) | (f << 16) | (5 << 6) | (25 << 1))  # fmuls
        emit((59 << 26) | (f << 21) | (f << 16) | (21 << 1))  # fadds
    cond(0x48000000, "done")
    label("dragon")
    match(0, 0x732F756D, "done")  # s/umv\0, the chapter 4 wyvern illustration
    emit(0xA16C0004)
    emit(0x280B7600)
    cond(0x40820000, "done")
    flag(DRAGON_FLAG)
    emit(0xC00C0000 | (SHIFT & 65535))
    for f in (1, 3):
        emit((59 << 26) | (f << 21) | (f << 16) | (20 << 1))  # x -= 608/6, keep sprite aspect
    label("done")
    emit(branch(address(len(words)), TARGET))  # tail call: retain the call site's LR
    for i, op, name in fixups:
        words[i] = op | (address(labels[name]) - address(i))
    assert address(len(words)) <= DIALOG_FLAG
    result = {address(i): w for i, w in enumerate(words)}
    result[CAVE + 40 * 4] = branch(CAVE + 40 * 4, 0x80003900)
    # Gradient/textured fill objects use r31 rather than r30 at their draw site.
    result[FILL_ENTRY] = 0x819F0008
    result[FILL_ENTRY + 4] = branch(FILL_ENTRY + 4, CAVE + 4)
    result[SHIFT] = struct.unpack(">I", struct.pack(">f", 608 / 6))[0]
    # Map dialogue frames use the atlas strip v=0..118; the story frame
    # uses v=0..140 and backing v=0..152. Preserve map geometry entirely.
    guard = [
        0xA01E0022,
        0x28000076,
        0x40820014,
        0xA01E001E,
        0x28000000,
        0x40820008,
        branch(MAP_GUARD + 24, TARGET),
        branch(MAP_GUARD + 28, CAVE),
    ]
    result.update({MAP_GUARD + i * 4: w for i, w in enumerate(guard)})
    result[SITE] = branch(SITE, MAP_GUARD, True)
    result[FILL_SITE] = branch(FILL_SITE, FILL_ENTRY, True)
    return result


def build_uv():
    # At 3x resolution UV=304 samples the adjacent gold frame in the atlas.
    # Keep the shared mirrored blue edge at the center of its final texel.
    words = [0x819E0008, 0x2C0C0000, 0]
    branches = [2]
    for off, value in [(0, 0x77696E64), (4, 0x6F772F74), (8, 0x616C6B32), (12, 0x2E74706C)]:
        words.extend(
            [0x816C0000 | off, 0x3C000000 | (value >> 16), 0x60000000 | (value & 65535), 0x7C0B0000, 0]
        )
        branches.append(len(words) - 1)
    words.extend([0x896C0010, 0x2C0B0000, 0])
    branches.append(len(words) - 1)
    words.extend([0x3D808000, 0x816C396C, 0x2C0B0000, 0])
    flag_branch = len(words) - 1
    branches.append(flag_branch)
    words.extend([0xC00C3970, 0xC0AC3974])
    for f in (1, 3):
        words.extend([(63 << 26) | (f << 16), 0x40820008, (63 << 26) | (f << 21) | (5 << 11) | (72 << 1)])
    end = len(words)
    words.append(branch(UV_CAVE + 4 * end, 0x80007770))
    for i in branches:
        words[i] = (0x41820000 if i in (2, flag_branch) else 0x40820000) | ((end - i) * 4)
    assert UV_CAVE + len(words) * 4 <= UV_FILL_ENTRY
    result = {UV_CAVE + i * 4: w for i, w in enumerate(words)}
    result.update(
        {
            0x80003970: 0x43980000,
            0x80003974: 0x4397C000,
            UV_FILL_ENTRY: 0x819F0008,
            UV_FILL_ENTRY + 4: branch(UV_FILL_ENTRY + 4, UV_CAVE + 4),
            UV_SITE: branch(UV_SITE, UV_CAVE, True),
            UV_FILL_SITE: branch(UV_FILL_SITE, UV_FILL_ENTRY, True),
        }
    )
    return result


def build_markers():
    # Unit status and range icons share projected anchor coordinates. Undo the
    # HUD's 0.75 x transform only at their translation calls, preserving size.
    w = [
        0x3D808000,
        0x800C3C20,
        0x3D604398,
        0x7C005800,
        0,
        0x800C3B20,
        0x2C000000,
        0,
        0xC00C3C20,
        0xC0AC3C24,
        0xEC210028,
        0xEC210172,
        0xEC21002A,
    ]
    end = len(w) * 4
    w[4] = 0x40820000 | (end - 16)
    w[7] = 0x41820000 | (end - 28)
    w.append(branch(MARKER_CAVE + end, 0x80009D44))
    result = {MARKER_CAVE + i * 4: x for i, x in enumerate(w)}
    result.update({a: branch(a, MARKER_CAVE, True) for a in MARKER_SITES})
    return result


def generate():
    common = build()
    assert not set(common) & set(build_uv())
    common.update(build_uv())
    assert not set(common) & set(build_markers())
    common.update(build_markers())
    from skills import build as build_skills, FLAG as SKILL_FLAG

    skill_words = build_skills()
    assert not set(common) & set(skill_words)
    common.update(skill_words)
    import phase1

    config = phase1.load_config()
    phase1.verify_rom(config)
    phase_words = phase1.build(config)
    assert not set(common) & set(phase_words)
    common.update(phase_words)
    import portrait, sys

    sys.path.insert(0, str(ROOT.parent / "rom"))
    import rom
    import bexp_report

    bexp_report.verify_rom(rom)
    portrait_preimages = portrait.verify_rom(rom)
    portrait_words = portrait.build()
    assert not set(common) & (set(portrait_words) | {portrait.FLAG})
    common.update(portrait_words)
    import weapon_preview

    preview_preimages = weapon_preview.verify_rom(rom)
    preview_words = weapon_preview.build()
    assert not set(common) & (set(preview_words) | {weapon_preview.FLAG})
    common.update(preview_words)
    import unit_silhouette

    silhouette_preimages = unit_silhouette.verify_rom(rom)
    hover_preimages = unit_silhouette.verify_hover(rom)
    silhouette_words = unit_silhouette.build()
    assert not set(common) & (set(silhouette_words) | {unit_silhouette.FLAG} | set(hover_preimages))
    common.update(silhouette_words)
    groups = {
        f"FE09 {VERSION} - Runtime dispatcher": common,
        "FE09 - Dialogue full width ON": {DIALOG_FLAG: 1},
        "FE09 - Dialogue full width OFF": {DIALOG_FLAG: 0},
        "FE09 - Wyvern left anchor ON": {DRAGON_FLAG: 1},
        "FE09 - Wyvern left anchor OFF": {DRAGON_FLAG: 0},
        "FE09 - Dialogue seam ON": {UV_FLAG: 1},
        "FE09 - Dialogue seam OFF": {UV_FLAG: 0},
        "FE09 - Unit markers ON": {MARKER_FLAG: 1},
        "FE09 - Unit markers OFF": {MARKER_FLAG: 0},
        "FE09 - Skill refunds ON": {SKILL_FLAG: 1},
        "FE09 - Skill refunds OFF": {SKILL_FLAG: 0},
        "FE09 - Portrait scissor ON": {portrait.FLAG: 1},
        "FE09 - Portrait scissor OFF": {portrait.FLAG: 0},
        "FE09 - Weapon preview ON": {weapon_preview.FLAG: 1},
        "FE09 - Weapon preview OFF": {weapon_preview.FLAG: 0},
        "FE09 - Unit silhouette ON": {unit_silhouette.FLAG: 1},
        "FE09 - Unit silhouette OFF": {unit_silhouette.FLAG: 0},
        "FE09 - Smooth hover HUD ON": unit_silhouette.HOVER_SMOOTH,
        "FE09 - Smooth hover HUD OFF": unit_silhouette.HOVER_ORIGINAL,
        "FE09 - First-run BEXP report ON": bexp_report.ON,
        "FE09 - First-run BEXP report OFF": bexp_report.OFF,
    }
    for name, (on, off, enabled) in phase1.groups(config).items():
        groups[f"FE09 - {name} ON"] = on
        groups[f"FE09 - {name} OFF"] = off
    text = ["[OnFrame]"]
    for name, patches in groups.items():
        text.append("$" + name)
        text.extend(f"0x{a:08X}:dword:0x{v:08X}" for a, v in patches.items())
    text += [
        "[OnFrame_Enabled]",
        "$" + next(iter(groups)),
        "$FE09 - Dialogue full width ON",
        "$FE09 - Wyvern left anchor ON",
        "$FE09 - Dialogue seam ON",
        "$FE09 - Unit markers ON",
        "$FE09 - Skill refunds ON",
    ]
    text += [
        f"$FE09 - {name} " + ("ON" if enabled else "OFF")
        for name, (_, _, enabled) in phase1.groups(config).items()
    ]
    text.append("$FE09 - Portrait scissor ON")
    text.append("$FE09 - Weapon preview ON")
    text.extend(("$FE09 - Unit silhouette ON", "$FE09 - Smooth hover HUD ON"))
    text.append("$FE09 - First-run BEXP report OFF")
    (ROOT / "GFEJ01.ini").write_text("\n".join(text) + "\n")
    (ROOT / "manifest.json").write_text(
        json.dumps(
            {
                "version": VERSION,
                "base": "1.0.0",
                "phase1_config": config,
                "silhouette_preimages": {
                    f"0x{a:08x}": f"0x{v:08x}" for a, v in sorted(silhouette_preimages.items())
                },
                "hover_preimages": {f"0x{a:08x}": f"0x{v:08x}" for a, v in sorted(hover_preimages.items())},
                "weapon_preview_preimages": {
                    f"0x{a:08x}": f"0x{v:08x}" for a, v in sorted(preview_preimages.items())
                },
                "portrait_preimages": {
                    f"0x{a:08x}": f"0x{v:08x}" for a, v in sorted(portrait_preimages.items())
                },
                "phase1_preimages": {
                    f"0x{a:08x}": f"0x{v:08x}" for a, v in phase1.preimages(config).items()
                },
                "groups": {
                    n: {f"0x{a:08x}": f"0x{v:08x}" for a, v in p.items()} for n, p in groups.items()
                },
            },
            indent=2,
        )
        + "\n"
    )
