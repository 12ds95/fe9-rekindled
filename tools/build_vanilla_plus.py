"""Build the independent Vanilla+ profile from a clean Chinese V1.2 GCZ."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
VERSION = 'dev196-plus.1'
ENTRY, TABLE = 0x81700000, 0x81700100
TRIAL = {0x801F3E68: 0x41820028, 0x801F3E98: 0x41820034, 0x801F3ED4: 0x41820034,
         0x801F3F10: 0x41820034, 0x801F3F4C: 0x41820034, 0x801F3F88: 0x41820034}


def activate(payload, hooks, end):
    """The outer checksum covers code and tables. Check ALL original sites before writing any."""
    from patch_ppc import PPC
    c = PPC(ENTRY, TABLE)
    data = {}
    assert 0 < len(hooks) < 32768
    for i, (addr, (old, new)) in enumerate(sorted(hooks.items())):
        for j, word in enumerate((addr, old, new)):
            data[TABLE + i*12 + j*4] = word
    for label in ('check', 'publish'):
        c.load_address(4, TABLE)
        c.li(5, len(hooks))
        c.label(label)
        c.lwz(9, 4, 0)
        if label == 'check':
            c.lwz(10, 4, 4)
            c.lwz(11, 9, 0)
            c.cmpw(10, 11)
            c.j(0x40820000, 'return')
        else:
            c.lwz(10, 4, 8)
            c.stw(10, 9, 0)
            for op in (0x7C00486C, 0x7C0004AC, 0x7C004FAC):  # dcbst, sync, icbi
                c.e(op)
        c.addi(4, 4, 12)
        c.e(0x34A5FFFF)  # addic. r5,r5,-1
        c.j(0x40820000, label)
    c.e(0x7C0004AC)
    c.e(0x4C00012C)
    c.load_address(4, end-4)
    c.li(3, 1)
    c.stw(3, 4, 0)
    c.label('return')
    c.e(0x4E800020)
    stage = c.finish()
    assert not payload.keys() & (stage.keys() | data.keys())
    assert max(data) < end-4 and max(payload) < end-4
    return dict(payload=payload, stage=stage, tables=data)


def generate():
    if not __debug__:
        raise ValueError('Build requires Python assertions')
    sys.path[:0] = [str(ROOT / x) for x in ('tools', 'patches', 'rom')]
    import rom
    import widescreen
    import chinese_prompts, chinese_dialogue, marcia_blink, extras_gallery
    import build
    import portrait, weapon_preview, unit_silhouette, skills, laguz_hud, laguz_map_hud
    import build_help_clip_lab, dialogue_snow
    import base_intel_replay as intel, support_replay as replay, support_replay_extras as extras
    import shared_chapter_support as shared
    import combat_skill_hud as hud, fear_presentation as fear
    import castle_collapse_widescreen as castle, native_hud_frame, story_edge_anchor
    import dragon_breath_flash_wide, fimbulvetr_fog_wide
    import commander_after_action, chapter_bexp_preview, demi_base_gauge, class_skill_display
    import charm_loader_bootstrap as loader, laguz_arena_reservation_lab as arena
    from charm_loader_seed import TAG_XOR, END
    base = intel.BASE
    groups, owners, payload, hooks, modules = {}, {}, {}, {}, {}

    def group(name, values):
        label = '$FE09 Plus - ' + name
        assert label not in groups and values
        lines = []
        for a, v in sorted(values.items()):
            assert not a % 4 and a not in owners and a not in hooks, (name, hex(a), owners.get(a))
            owners[a] = name
            old = a ^ TAG_XOR if base <= a < END else rom.u32(a)
            if old == v:
                assert v == 0 and a < 0x80006000
                continue
            lines.append(f'0x{a:08X}:dword:0x{v:08X}:0x{old:08X}')
        groups[label] = lines

    def component(name, words, sites=None, pre=None):
        sites = sites or {}
        assert not words.keys() & payload.keys() and name not in modules, name
        assert all(base <= a < END-4 and not a % 4 for a in words)
        assert sites.keys() == (pre or {}).keys()
        for site, value in sites.items():
            assert site not in owners and site not in hooks and rom.u32(site) == pre[site] != value, hex(site)
            hooks[site] = pre[site], value
        payload.update(words)
        modules[name] = dict(words=len(words), hooks=[hex(a) for a in sorted(sites)])

    for name, values in [('Dialogue', build.build()), ('Seams', build.build_uv()),
                         ('Unit markers', build.build_markers()), ('Native refunds', skills.build())]:
        group(name, values)
    for m in (portrait, weapon_preview, unit_silhouette):
        m.verify_rom(rom)
        group(m.__name__, m.build())
    unit_silhouette.verify_hover(rom)
    group('Hover', unit_silhouette.HOVER_SMOOTH)
    for m in (laguz_hud, laguz_map_hud):
        assert all(rom.u32(a) == v for a, v in m.preimages().items())
        group(m.__name__, m.build() | m.hooks(True))
    _, help_clip = build_help_clip_lab.build()
    group('Help', {int(help_clip['site'], 16): int(help_clip['value'], 16)})
    group('Snow', {a: v for a, (_, v) in dialogue_snow.words(rom).items()})
    assert all(rom.u32(a) == v for a, v in TRIAL.items())
    group('Trial maps after clear', dict.fromkeys(TRIAL, 0x60000000))

    group('Extras all illustrations', {a: new for a, (_, new) in extras_gallery.words(rom).items()})
    group('Marcia blink', {marcia_blink.FLAG: 1})
    assert rom.u32(marcia_blink.FLAG) == 0
    assert replay.TABLE_END <= marcia_blink.START < marcia_blink.END <= ENTRY
    import preparation_skills
    component('preparation_skills', *preparation_skills.build())
    import trial_record, enemy_phase_speed
    component("enemy_phase_speed", *enemy_phase_speed.build())
    component("trial_record", *trial_record.build(plus=True))
    group(preparation_skills.GROUP, {preparation_skills.FLAG: 1})
    component('marcia_blink', *marcia_blink.extension())
    component('chinese_dialogue', *chinese_dialogue.extension(chinese_prompts.PLUS_BASE))
    # These guards compare the loaded common.m bank, not executable words.
    chinese_prompts.add(groups, base=chinese_prompts.PLUS_BASE)
    for a, _, _ in chinese_prompts.guarded(chinese_prompts.PLUS_BASE):
        assert a not in owners and a not in hooks
        owners[a] = chinese_prompts.NAME

    for m in (native_hud_frame, castle):
        component(m.__name__, m.build())
    component('story', *story_edge_anchor.build(continuation=castle.FINALE_ENTRY))
    components = (commander_after_action, chapter_bexp_preview, demi_base_gauge,
                  dragon_breath_flash_wide, fimbulvetr_fog_wide)
    for m in (*components, class_skill_display):
        component(m.__name__, *m.build())
    component('combat', *hud.build(native_fear=True))
    component('replay', *replay.build(recruitment=False))
    # Empty private rank/variant cache. No SUP1 marker, progression, serialization or grants.
    component('empty_support_cache', dict.fromkeys(range(shared.STATE, shared.END, 4), 0))
    flags = [build.DIALOG_FLAG, build.DRAGON_FLAG, build.UV_FLAG, build.MARKER_FLAG,
             castle.FINALE_FLAG, *(m.FLAG for m in (portrait, weapon_preview, unit_silhouette,
             skills, castle, replay, hud, fear, *components))]
    assert len(flags) == len(set(flags)) and all(rom.u32(a) == 0 for a in flags)
    group('Enable presentation and QoL', dict.fromkeys(flags, 1))
    assert not (owners.keys() | hooks.keys()) & {shared.FLAG, shared.GRANT, shared.GRANT_OTHER,
        shared.READY, shared.STAGE, fear.BOSS_FLAG, 0x80028274, 0x8003B2C0, 0x8003B2C8}
    # The loader must not reserve a second profile's manual transformation holes.
    group('Claim arena', arena.candidate(size=END-base, used=set(owners)))
    parts, image, low, startup, digest = loader.build(
        activation_factory=lambda: activate(payload, hooks, END), activation_entry=ENTRY,
        reservation_base=base, used=set(owners))
    assert not low.keys() & startup.keys()
    group('Bootstrap', low | startup)
    for key in ('payload', 'tables', 'stage'):
        assert all(image[a] == v for a, v in parts[key].items())
        group(key, parts[key])
    assert not (owners.keys() | hooks.keys()) & widescreen.words().keys()
    body = ''.join(label+'\n'+'\n'.join(lines)+'\n' for label, lines in groups.items())
    text = widescreen.compose('[OnFrame]\n'+body+'[OnFrame_Enabled]\n'+'\n'.join(groups)+'\n')
    meta = dict(version=VERSION, source_sha256=widescreen.TABLE['source_sha256'],
                ini_sha256=hashlib.sha256(text.encode()).hexdigest(), modules=modules,
                enabled=[widescreen.GROUP, *groups], arena=[hex(base), hex(END)],
                checksum=hex(digest), activation=hex(END-4), hooks={
                    hex(a): [hex(old), hex(new)] for a, (old, new) in sorted(hooks.items())},
                chinese_messages=chinese_prompts.metadata(chinese_prompts.PLUS_BASE), gallery=list(extras_gallery.COUNTS),
                support_pairs=len(extras.authored_pairs()), intel=sum(len(rows) for _, rows in intel.catalog()))
    from native_layout import check_text, check_zero_references
    check_zero_references(rom)
    check_text(text)
    return text, meta


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--rom', type=Path, default=os.environ.get('FE9_ROM'),
                        help='Unmodified V1.2 GCZ (or set FE9_ROM)')
    parser.add_argument('--out', type=Path, required=True, help='New output directory')
    args = parser.parse_args()
    if not args.rom or not args.rom.is_file():
        parser.error('Supply the Chinese V1.2 GCZ with --rom or FE9_ROM')
    if args.out.exists():
        parser.error('Use a new directory. Existing profiles are never overwritten.')
    os.environ['FE9_ROM'] = str(args.rom)
    text, meta = generate()
    if meta["ini_sha256"] != "662e05b7d7101415727e702ce9fe80c421e797133de0f6618c30a0db4bdf5919":
        raise ValueError("Unexpected Vanilla+ output")
    args.out.mkdir(parents=True)
    (args.out/'GFEJ01.ini').write_text(text, encoding='utf-8', newline='\n')
    (args.out/'manifest.json').write_text(json.dumps(meta, indent=2)+'\n')
    print(meta['ini_sha256'], len(meta['hooks']), meta['support_pairs'], meta['intel'])
