"""Publish the accepted black dragon map clips and effects on cold boot."""

import struct

import black_dragon_breath_clip as clips
import black_dragon_breath_fx as plume
import black_dragon_breath_impact as impact
import black_dragon_map_hover as hover_pose
import black_dragon_map_lab as map_cast
from laguz_item_extension_init_probe import LOOKUP, REGISTER
from patch_ppc import PPC, branch
from ranged_sword_effects import OPEN_SITE
from rom_patch import Gcz
from laguz_transform_lab import rom


ARENA_BASE, TABLE_BASE = impact.CRITICAL_TEXTURE, 0x81790000
MAP_ATLASES, BASE, END = 0x8179C000, 0x817A0000, 0x817B1000
PUBLISH = BASE
OPEN, PACK = BASE + 0x100, BASE + 0x200
CAST, PROJECTILE, IMPACT = BASE + 0x580, BASE + 0x6C0, BASE + 0x720
REACH, DATA = BASE + 0x7C0, BASE + 0xA00
NORMAL, CRITICAL = BASE + 0x1000, BASE + 0x3200
PLUME_TEXTURE, HIT_TEXTURE = BASE + 0x5600, BASE + 0x7700
DECOMPRESS = BASE + 0x10400
HOVER_POSE, HOVER, HOVER_END = 0x817B9C00, 0x817BA000, 0x817BD000
CLIP_RELEASE, RELEASE_ENTRY = 0x80062BF4, HOVER_POSE + 0x200
BEQ, BNE = 0x41820000, 0x40820000


def release_clips():
    """Release stock clips normally and keep the immutable OnFrame clips resident."""
    from black_dragon_human_motion import ACTIONS, MOTIONS

    assert sorted(MOTIONS) == list(range(min(MOTIONS), max(MOTIONS) + 1))
    native = rom.u32(CLIP_RELEASE)
    assert native == 0x9421FFF0
    code = PPC(RELEASE_ENTRY, HOVER)
    for clip in (NORMAL, CRITICAL, HOVER):
        code.load_address(12, clip)
        code.cmpw(3, 12)
        code.j(BEQ, "resident")
    code.load_address(12, ACTIONS + 4 * min(MOTIONS))
    code.li(11, len(MOTIONS))
    code.label("human")
    code.lwz(10, 12, 0)
    code.cmpw(3, 10)
    code.j(BEQ, "resident")
    code.addi(12, 12, 4)
    code.addi(11, 11, -1)
    code.cmp(11, 0)
    code.j(BNE, "human")
    code.e(native)
    code.tail(CLIP_RELEASE + 4)
    code.label("resident")
    code.e(0x4E800020)  # blr
    return code.finish(), (native, branch(CLIP_RELEASE, RELEASE_ENTRY))


def build(native_open_hook, *, recruit_pid, full_publish=None):
    from black_dragon_full_resources import compress_edits, decompressor

    disc = Gcz(rom.WIDE)
    try:
        normal = clips.relocate(clips.load(disc), NORMAL)
        critical = clips.relocate(clips.load(disc, critical=True), CRITICAL)
        hover = clips.relocate(hover_pose.load(disc), HOVER)
        projectile = plume.load(disc)
        (hit_flags, hit), (critical_flags, critical_hit) = impact.load(disc, map_mode=True)
    finally:
        disc.f.close()

    words = {}

    def store(address, data, limit):
        data += bytes(-len(data) % 4)
        assert address % 4 == 0 and address + len(data) <= limit
        for offset, (word,) in enumerate(struct.iter_unpack(">I", data)):
            assert address + 4 * offset not in words
            words[address + 4 * offset] = word

    store(NORMAL, normal, CRITICAL)
    store(CRITICAL, critical, PLUME_TEXTURE)
    store(HOVER, hover, HOVER_END)
    store(PLUME_TEXTURE, projectile.data, HIT_TEXTURE)
    store(HIT_TEXTURE, hit.data, DECOMPRESS)
    store(impact.CRITICAL_TEXTURE, compress_edits(critical_hit.data), TABLE_BASE)
    decoder = decompressor(DECOMPRESS)
    assert max(decoder) < END
    words.update(decoder)

    names = ((plume.SOURCE, plume.ALIAS), impact.MAP_NAME, impact.MAP_CRITICAL_NAME)
    variants, records, paths = [], [], []
    for index, ((source, alias), texture, flags, variant) in enumerate(
        zip(
            names,
            (PLUME_TEXTURE, HIT_TEXTURE, impact.CRITICAL_TEXTURE),
            (0x04000500, hit_flags, critical_flags),
            (projectile, hit, critical_hit),
            strict=True,
        )
    ):
        base = DATA + 0x80 * index
        key, record, path, disc_path, witness = (base + offset for offset in (0, 0x10, 0x20, 0x40, 0x60))
        store(key, alias.encode() + b"\0", record)
        store(record, struct.pack(">3I", key, flags, 0), path)
        store(path, f"yme/{alias.lower()}.cmp\0".encode(), disc_path)
        store(disc_path, f"yme/{source.lower()}.cmp\0".encode(), witness)
        words[witness] = 0
        records.append((key, record))
        paths.append((path, disc_path))
        variants.append((path, key, texture, witness, variant))

    code = PPC(PUBLISH, OPEN)
    code.enter()
    for index, (key, record) in enumerate(records):
        code.load_address(3, key)
        code.call(LOOKUP)
        code.cmp(3, 0)
        code.j(BNE, f"published_{index}")
        code.load_address(3, key)
        code.load_address(4, record)
        code.call(REGISTER)
        code.label(f"published_{index}")
    if full_publish is not None:
        code.call(full_publish)
    code.leave()
    words.update(code.finish())

    assert native_open_hook >> 26 == 18 and native_open_hook & 3 == 1
    displacement = native_open_hook & 0x03FFFFFC
    native_open = OPEN_SITE + displacement - (1 << 26 if displacement & (1 << 25) else 0)
    code = PPC(OPEN, PACK)
    for index, (path, disc_path) in enumerate(paths):
        code.mr(11, 3)
        code.lbz(8, 11, 0)
        code.cmp(8, ord("/"))
        code.j(BNE, f"path_{index}")
        code.addi(11, 11, 1)
        code.label(f"path_{index}")
        code.load_address(12, path)
        code.label(f"compare_{index}")
        code.lbz(8, 11, 0)
        code.lbz(9, 12, 0)
        code.cmpw(8, 9)
        code.j(BNE, f"next_{index}")
        code.cmp(8, 0)
        code.j(BEQ, f"open_{index}")
        code.addi(11, 11, 1)
        code.addi(12, 12, 1)
        code.jmp(f"compare_{index}")
        code.label(f"open_{index}")
        code.load_address(3, disc_path)
        code.tail(native_open)
        code.label(f"next_{index}")
    code.tail(native_open)
    words.update(code.finish())

    cast_words, hooks = map_cast.build(CAST, NORMAL, critical_clip=CRITICAL)
    hover_words, hover_hooks = hover_pose.build(HOVER_POSE, HOVER, recruit_pid)
    assert not hooks.keys() & hover_hooks.keys()
    hooks.update(hover_hooks)
    release_words, hooks[CLIP_RELEASE] = release_clips()
    assert max(hover_words) < RELEASE_ENTRY
    pack_words, hooks[impact.REGISTER_PACK] = impact.register_packs(
        PACK, variants, names=names, compressed=(impact.CRITICAL_TEXTURE, DECOMPRESS)
    )
    hit_words, hooks[impact.MAP_HIT] = impact.map_hit(IMPACT, records[1][0], records[2][0])
    assert max(pack_words) < CAST and max(cast_words) < PROJECTILE and max(hit_words) < REACH
    words.update(cast_words | pack_words | hit_words | hover_words | release_words)

    code = PPC(PROJECTILE, IMPACT)
    # r30 is the live emitter, not the copy of its weapon in r3.
    code.lwz(11, 30, 0x18C)
    code.lhz(11, 11, 0x38)
    code.cmp(11, map_cast.BLACK_DRAGON)
    code.j(BNE, "stock_projectile")
    code.load_address(3, records[0][0])
    code.e(0x4E800020)
    code.label("stock_projectile")
    code.tail(plume.NATIVE_EFFECT)
    words.update(code.finish())
    hooks[plume.EFFECT_SITE] = (
        branch(plume.EFFECT_SITE, plume.NATIVE_EFFECT, True),
        branch(plume.EFFECT_SITE, PROJECTILE, True),
    )
    assert all(rom.u32(site) == before for site, (before, _) in hooks.items())
    hooks[OPEN_SITE] = (rom.u32(OPEN_SITE), branch(OPEN_SITE, OPEN, True))
    return (
        words,
        {site: after for site, (_, after) in hooks.items()},
        {site: before for site, (before, _) in hooks.items()},
    )
