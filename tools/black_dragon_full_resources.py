"""Build the recruited dragon's private full battle presentation."""

from collections import defaultdict, deque
from functools import lru_cache
import struct

from black_dragon_assets import black_dragon_battle_atlas
from black_dragon_battle_lab import build_resource_gate, overlay_battle
from black_dragon_beast_shape import full_shape
from black_dragon_breath_aim import build as aim, build_plume_opening
from black_dragon_breath_fx import FULL_ALIAS, FULL_SOURCE, full_overlay, load as load_plume
from black_dragon_breath_impact import (
    CRITICAL_TEXTURE,
    FULL_HIT,
    NAMES,
    REGISTER_PACK,
    full_hit,
    load as load_impact,
)
from black_dragon_framing import (
    BASE_SCALE,
    CRITICAL_CLIP,
    CRITICAL_FRAME,
    FRAME_MODEL,
    SCALE,
    build as framing,
    framing_table,
)
from black_dragon_grounded import grounded_assets
import black_dragon_full_human as human
from laguz_item_extension_init_probe import REGISTER
from laguz_item_reference_audit import files
from laguz_strike import BATTLE, BATTLE_UNIT_SIZE
from laguz_transform_lab import rom
from patch_ppc import PPC, branch
from ranged_sword_effects import OPEN_SITE
from rom_patch import Gcz


ARENA_BASE = 0x816EA000
# The expanded rendering variant adds four 12-byte records to the hook table.
# Keep its upper bound below the decompressor, without moving existing code.
RENDER_TABLE = ARENA_BASE - 0x100
MESH_EDITS, MESH_EDITS_END = 0x816AE000, 0x816B2000
DECOMPRESS = ARENA_BASE + 0x2000
OPEN, PUBLISH, SCENE = ARENA_BASE + 0x2400, ARENA_BASE + 0x2640, ARENA_BASE + 0x2700
HUMAN_OPEN, HUMAN_KEY, HUMAN_PACK_EXISTS = OPEN + 0x80, OPEN + 0x140, OPEN + 0x180
PACK, AIM, FADE = ARENA_BASE + 0x2A00, ARENA_BASE + 0x2F00, ARENA_BASE + 0x3200
HIT, CAMERA = ARENA_BASE + 0x3300, ARENA_BASE + 0x3380
STATE, PATHS, DATA = ARENA_BASE + 0x3500, ARENA_BASE + 0x3600, ARENA_BASE + 0x4000
START, LOADED, SCENE_END, MAP_RETURN = 0x800D31D0, 0x800D311C, 0x800D30CC, 0x800280CC
JOB_TABLE = 0x80364BDC
DEFENDER_MODEL = 0x800C8EF0
PACK_EXISTS, NATIVE_EXISTS = 0x800CB7F4, 0x8005B448
BEAST, HOODED_HUMAN = 1, 2
NORMAL, CRITICAL = STATE + 0x10, STATE + CRITICAL_CLIP
BEQ, BNE, BLT = 0x41820000, 0x40820000, 0x41800000


def compress_edits(raw):
    """Pack an overlay using the game's short-window LZ token format."""
    history = defaultdict(lambda: deque(maxlen=24))
    result = bytearray()
    pos = 0
    while pos < len(raw):
        flags_at = len(result)
        result.append(0)
        for flag in range(7, -1, -1):
            if pos == len(raw):
                break
            longest = 0
            distance = 0
            for prior in reversed(history[raw[pos : pos + 3]]):
                if pos - prior > 4096:
                    break
                limit = min(18, len(raw) - pos)
                size = 3
                while size < limit and raw[prior + size] == raw[pos + size]:
                    size += 1
                if size > longest and size <= limit:
                    longest, distance = size, pos - prior
                if longest == limit:
                    break
            if longest >= 3:
                result[flags_at] |= 1 << flag
                result.extend(struct.pack(">H", (longest - 3) << 12 | (distance - 1)))
                step = longest
            else:
                result.append(raw[pos])
                step = 1
            for previous in range(pos, pos + step):
                history[raw[previous : previous + 3]].append(previous)
            pos += step
    return bytes(result)


def decompressor(entry=DECOMPRESS):
    """Expand compiler-generated edits directly into their destination buffer."""
    code = PPC(entry, entry + 0x180)
    code.add(5, 3, 5)
    code.label("flags")
    code.lbz(6, 4, 0)
    code.addi(4, 4, 1)
    code.li(7, 8)
    code.label("token")
    code.cmpw(3, 5)
    code.e(0x4D820020)  # beqlr
    code.andi(0, 6, 0x80)
    code.j(BNE, "match")
    code.lbz(8, 4, 0)
    code.stb(8, 3, 0)
    code.addi(3, 3, 1)
    code.addi(4, 4, 1)
    code.jmp("advance")
    code.label("match")
    code.lbz(8, 4, 0)
    code.lbz(9, 4, 1)
    code.addi(4, 4, 2)
    code.srwi(11, 8, 4)
    code.addi(11, 11, 3)
    code.andi(8, 8, 0xF)
    code.slwi(8, 8, 8)
    code.add(8, 8, 9)
    code.addi(8, 8, 1)
    code.sub(9, 3, 8)
    code.label("match_byte")
    code.lbz(8, 9, 0)
    code.stb(8, 3, 0)
    code.addi(9, 9, 1)
    code.addi(3, 3, 1)
    code.d(13, 11, 11, -1)
    code.j(BNE, "match_byte")
    code.label("advance")
    code.slwi(6, 6, 1)
    code.d(13, 7, 7, -1)
    code.j(BNE, "token")
    code.cmpw(3, 5)
    code.j(BNE, "flags")
    code.e(0x4E800020)
    return code.finish()


@lru_cache(maxsize=1)
def resources():
    disc = Gcz(rom.WIDE)
    try:
        entries = {name: (offset, size) for name, offset, size in files(disc)}
        mount_path = "zu/asnd/asnd_sw.pak"
        native = disc.read(*entries[mount_path])
        mount = grounded_assets(disc, slender=True, dragonkin=True)
        source_atlas = disc.read(*entries["zu/asnd/asnd.tpl"])
        mount["wht1.gs"], mount["wht1.tpl"] = full_shape(
            mount["wht1.g"],
            mount["wht1.gs"],
            black_dragon_battle_atlas(source_atlas),
            mount["red1_poi_no.ga"],
        )
        overlay = overlay_battle(native, mount, replace_skeleton=True)
        header = overlay[0][1]
        animations = {}
        for _, name, start, _ in struct.iter_unpack(">4I", header[8 : 8 + len(mount) * 16]):
            key = header[name : header.index(0, name)]
            if key in (b"red1_at1_no.ga", b"red1_cr1_no.ga"):
                animations[key] = start
        plume = load_plume(disc, full=True)
        hits = load_impact(disc)
        return (
            mount_path,
            len(native),
            overlay,
            tuple(animations[k] for k in (b"red1_at1_no.ga", b"red1_cr1_no.ga")),
            plume,
            hits,
            human.assets(disc, entries),
        )
    finally:
        disc.f.close()


def human_dbx():
    return resources()[-1][0]


def build(recruit_pid, native_open, map_pack):
    from black_dragon_recruitment import BEAST_JOB, HUMAN_JOB

    assert rom.u32(START) == 0x9421FFF0 and rom.u32(LOADED) == 0x80010094
    assert rom.u32(SCENE_END) == 0x806D8AD4 and rom.u32(MAP_RETURN) == 0x9421FFE0
    assert rom.u32(DEFENDER_MODEL) == 0x9421FFD0
    mount, mount_length, overlay, animation_offsets, plume, hits, human_assets = resources()
    words, cursor = {}, DATA

    def store(raw):
        nonlocal cursor
        start = cursor
        raw += bytes(-len(raw) % 4)
        words.update({start + 4 * i: v for i, (v,) in enumerate(struct.iter_unpack(">I", raw))})
        cursor += len(raw)
        return start

    records = []
    for index, (key, flags) in enumerate(
        (
            (FULL_ALIAS, 0x04000500),
            *((alias, item[0]) for (_, alias), item in zip(NAMES, hits, strict=True)),
        )
    ):
        key_address = store(key.encode() + b"\0")
        next_key = key_address + ((len(key) + 4) & -4) + 12 if index == 1 else 0
        records.append((key_address, store(struct.pack(">3I", key_address, flags, next_key))))
    assert words[records[1][1] + 8] == records[2][0]

    def changes(operations, *, mesh_range=range(0)):
        mesh_cursor = MESH_EDITS
        rows = []
        for offset, raw in operations:
            compact = compress_edits(raw) if len(raw) > 32 else raw
            compressed = len(compact) + 4 < len(raw)
            data = compact if compressed else raw
            if offset in mesh_range:
                data += bytes(-len(data) % 4)
                address = mesh_cursor
                mesh_cursor += len(data)
                assert mesh_cursor <= MESH_EDITS_END
                words.update({address + 4 * i: v for i, (v,) in enumerate(struct.iter_unpack(">I", data))})
            else:
                address = store(data)
            rows.append((offset, address, len(raw) | (0x80000000 if compressed else 0)))
        return store(b"".join(struct.pack(">3I", *row) for row in rows) + bytes(12))

    pack_header = overlay[0][1]
    _, mesh_name, mesh_offset, mesh_length = struct.unpack_from(">4I", pack_header, 8)
    assert pack_header[mesh_name:].startswith(b"wht1.gs\0")
    wyvern = changes(overlay, mesh_range=range(mesh_offset, mesh_offset + mesh_length))
    paths = {f"zu/wht1/wht1_{type_}.pak": mount for type_ in ("br", "no")}
    for target, source in (
        ("wht1", "asnd"),
        ("nasir", "asnd"),
        ("wht11", "asnd1"),
        ("wht12", "asnd2"),
        ("wht13", "asnd3"),
    ):
        paths[f"zu/wht1/{target}.tpl"] = f"zu/asnd/{source}.tpl"
    replacements = [(f"zu/wht1/wht1_{type_}.pak", mount_length, wyvern, 1) for type_ in ("br", "no")]
    replacements.append((f"yme/{FULL_ALIAS.lower()}.cmp", plume.pack_size, changes(full_overlay(plume)), 0))
    paths[f"yme/{FULL_ALIAS.lower()}.cmp"] = f"yme/{FULL_SOURCE.lower()}.cmp"
    for (source, alias), (_, variant) in zip(NAMES, hits, strict=True):
        path = f"yme/{alias.lower()}.cmp"
        paths[path] = f"yme/{source.lower()}.cmp"
        edits = [(offset, alias.encode()) for offset in variant.names] + [(variant.texture, variant.data)]
        replacements.append((path, variant.pack_size, changes(edits), 0))

    def replacement_rows(rows):
        return store(
            b"".join(
                struct.pack(">4I", store(path.encode() + b"\0"), length, ops, kind)
                for path, length, ops, kind in rows
            )
            + bytes(16)
        )

    def path_rows(base, aliases, limit):
        packed = b"".join(
            struct.pack(">2I", store(alias.encode() + b"\0"), store(native.encode() + b"\0"))
            for alias, native in aliases.items()
        ) + bytes(8)
        assert base + len(packed) <= limit
        words.update({base + 4 * i: v for i, (v,) in enumerate(struct.iter_unpack(">I", packed))})

    replacement_table = replacement_rows(replacements)
    _, hood_pack, donor_length = human_assets
    hood_paths = {human.PACK_PATH: human.DONOR}
    hood_table = replacement_rows([(human.PACK_PATH, donor_length, changes(((0, hood_pack),)), 0)])
    hood_paths_base = PATHS + 0xC0
    path_rows(PATHS, paths, hood_paths_base)
    path_rows(hood_paths_base, hood_paths, DATA)
    words.update({STATE + off: 0 for off in range(0, CRITICAL_FRAME + 4, 4)})
    words[STATE + BASE_SCALE] = struct.unpack(">I", struct.pack(">f", SCALE))[0]
    climb_table = store(framing_table())
    assert cursor <= human.DBX_BASE < human.DBX_END <= CRITICAL_TEXTURE, (hex(cursor), hex(human.DBX_BASE))
    words.update(decompressor())
    gate_words, _ = build_resource_gate(OPEN, PATHS, STATE, native_open, mode=BEAST)
    assert max(gate_words) < HUMAN_OPEN
    words.update(gate_words)
    hood_gate, open_hook = build_resource_gate(HUMAN_OPEN, hood_paths_base, STATE, OPEN, mode=HOODED_HUMAN)
    assert max(hood_gate) < HUMAN_KEY
    words.update(hood_gate)

    exists_words, _ = build_resource_gate(
        HUMAN_PACK_EXISTS, hood_paths_base, STATE, NATIVE_EXISTS, mode=HOODED_HUMAN
    )
    assert max(exists_words) < PUBLISH
    assert rom.u32(PACK_EXISTS) == branch(PACK_EXISTS, NATIVE_EXISTS, True)
    words.update(exists_words)

    code = PPC(HUMAN_KEY, HUMAN_PACK_EXISTS)
    code.load_address(12, STATE)
    code.lwz(0, 12, 0)
    code.cmp(0, HOODED_HUMAN)
    code.j(BNE, "native_key")
    code.load_address(4, store(human.MODEL.encode() + b"\0"))
    code.addi(5, 1, 8)
    code.tail(0x800C7474)  # The caller supplies an uninitialized result string.
    code.label("native_key")
    code.e(rom.u32(DEFENDER_MODEL))
    code.tail(DEFENDER_MODEL + 4)
    words.update(code.finish())
    assert cursor <= human.DBX_BASE

    code = PPC(PUBLISH, SCENE)
    code.enter()
    for key, record in reversed(records):
        code.load_address(3, key)
        code.load_address(4, record)
        code.call(REGISTER)
    code.leave()
    words.update(code.finish())

    code = PPC(SCENE, PACK)
    code.label("begin")
    code.load_address(12, STATE)
    code.lwz(11, 12, 0)
    code.cmp(11, 0)
    code.j(BNE, "native_begin")
    code.load_address(10, BATTLE)
    for offset in (0, BATTLE_UNIT_SIZE):
        code.lwz(8, 10, offset + 0x188)
        code.cmp(8, 0)
        code.j(BEQ, f"next_{offset}")
        code.lwz(8, 8, 0)
        code.load_address(9, recruit_pid)
        code.cmpw(8, 9)
        code.j(BNE, f"next_{offset}")
        code.lwz(11, 10, offset + 0x18C)
        code.cmp(11, 0)
        code.j(BEQ, f"next_{offset}")
        code.lhz(9, 11, 0x38)
        code.cmp(9, BEAST_JOB)
        code.j(BEQ, "select")
        if offset == BATTLE_UNIT_SIZE:
            code.cmp(9, HUMAN_JOB)
            code.j(BEQ, "hooded")
        code.label(f"next_{offset}")
    code.jmp("native_begin")
    code.label("select")
    code.stw(11, 12, 4)
    code.lwz(9, 11, 0)
    code.stw(9, 12, 8)
    code.load_address(9, JOB_TABLE)
    code.lwz(9, 9, 0)
    code.lwz(9, 9, (94 - 1) * 100)
    code.stw(
        9, 11, 0
    )  # Same black class. Route its resource selector through the dragon battle descriptor.
    code.li(9, BEAST)
    code.jmp("set_scene")
    code.label("hooded")
    code.li(9, HOODED_HUMAN)
    code.label("set_scene")
    code.stw(9, 12, 0)
    code.label("native_begin")
    code.e(rom.u32(START))
    code.tail(START + 4)

    code.label("loaded")
    code.load_address(12, STATE)
    code.lwz(11, 12, 4)
    code.cmp(11, 0)
    code.j(BEQ, "native_loaded")
    code.lwz(9, 12, 8)
    code.stw(9, 11, 0)
    code.li(9, 0)
    code.stw(9, 12, 4)
    code.label("native_loaded")
    code.e(rom.u32(LOADED))
    code.tail(LOADED + 4)

    code.label("clear_state")
    code.load_address(12, STATE)
    code.lwz(11, 12, 0)
    code.cmp(11, 0)
    code.j(BEQ, "clear_done")
    code.lwz(11, 12, 4)
    code.cmp(11, 0)
    code.j(BEQ, "clear")
    code.lwz(9, 12, 8)
    code.stw(9, 11, 0)
    code.label("clear")
    code.li(9, 0)
    for off in (*range(0, 0x18, 4), FRAME_MODEL, CRITICAL_FRAME):
        code.stw(9, 12, off)
    code.label("clear_done")
    code.e(0x4E800020)
    for label, site in (("scene_end", SCENE_END), ("map_return", MAP_RETURN)):
        code.label(label)
        code.enter()
        code.jmp("clear_state", link=True)
        code.leave(returns=False)
        code.e(rom.u32(site))
        code.tail(site + 4)
    words.update(code.finish())
    scene_hooks = {
        START: branch(START, code.labels["begin"]),
        LOADED: branch(LOADED, code.labels["loaded"]),
        SCENE_END: branch(SCENE_END, code.labels["scene_end"]),
        DEFENDER_MODEL: branch(DEFENDER_MODEL, HUMAN_KEY),
        MAP_RETURN: branch(MAP_RETURN, code.labels["map_return"]),
    }

    code = PPC(PACK, AIM)
    code.load_address(12, STATE)
    code.lwz(11, 12, 0)
    code.cmp(11, 0)
    code.j(BEQ, "stock")
    code.cmp(11, HOODED_HUMAN)
    code.j(BEQ, "hood_pack")
    code.load_address(10, replacement_table)
    code.jmp("next")
    code.label("hood_pack")
    code.load_address(10, hood_table)
    code.label("next")
    code.lwz(8, 10, 0)
    code.cmp(8, 0)
    code.j(BEQ, "stock")
    code.mr(9, 3)
    code.label("byte")
    code.lbz(11, 8, 0)
    code.lbz(12, 9, 0)
    code.cmpw(11, 12)
    code.j(BNE, "skip")
    code.cmp(11, 0)
    code.j(BEQ, "verify")
    code.addi(8, 8, 1)
    code.addi(9, 9, 1)
    code.jmp("byte")
    code.label("skip")
    code.addi(10, 10, 16)
    code.jmp("next")
    code.label("verify")
    code.lwz(11, 3, 0x3C)
    code.lwz(12, 10, 4)
    code.cmpw(11, 12, unsigned=True)
    code.j(BLT, "stock")
    code.enter(first=28, size=0x30)
    code.mr(28, 3)
    code.lwz(29, 10, 12)
    code.lwz(30, 3, 0x38)
    code.lwz(31, 10, 8)
    code.label("copy")
    code.lwz(5, 31, 8)
    code.cmp(5, 0)
    code.j(BEQ, "copied")
    code.lwz(3, 31, 0)
    code.add(3, 30, 3)
    code.lwz(4, 31, 4)
    code.j(BLT, "expand")  # The size comparison also identifies a packed edit.
    code.call(0x800054F4)
    code.jmp("next_edit")
    code.label("expand")
    code.e(0x54A5007E)  # clrlwi r5,r5,1
    code.call(DECOMPRESS)
    code.label("next_edit")
    code.addi(31, 31, 12)
    code.jmp("copy")
    code.label("copied")
    code.mr(3, 30)
    code.lwz(4, 28, 0x3C)
    code.call(0x801FFA38)
    code.load_address(12, STATE)
    code.cmp(29, 1)
    code.j(BNE, "done")
    for offset, destination in zip(animation_offsets, (NORMAL, CRITICAL), strict=True):
        code.load_address(11, offset)
        code.add(11, 30, 11)
        code.stw(11, 12, destination - STATE)
    code.label("done")
    code.mr(3, 28)
    code.leave(first=28, size=0x30, returns=False)
    code.label("stock")
    code.tail(map_pack)
    words.update(code.finish())

    aiming, aim_hooks = aim(AIM, (NORMAL, CRITICAL), records[0][0])
    opening, (fade_before, fade_hook) = build_plume_opening(FADE, records[0][0])
    impact, (hit_before, hit_hook) = full_hit(HIT, NORMAL, records[1][0], CRITICAL)
    camera, camera_hooks = framing(CAMERA, STATE, climb_table)
    words.update(aiming | opening | impact | camera)
    from black_dragon_breath_aim import PLUME_DRAW

    hooks = (
        open_hook
        | scene_hooks
        | {
            REGISTER_PACK: branch(REGISTER_PACK, PACK),
            PLUME_DRAW: fade_hook,
            PACK_EXISTS: branch(PACK_EXISTS, HUMAN_PACK_EXISTS, True),
            FULL_HIT: hit_hook,
        }
        | {site: value for site, (_, value) in (aim_hooks | camera_hooks).items()}
    )
    preimages = {site: rom.u32(site) for site in hooks}
    assert preimages[PLUME_DRAW] == fade_before and preimages[FULL_HIT] == hit_before
    assert all(preimages[site] == before for site, (before, _) in camera_hooks.items())
    assert OPEN_SITE in open_hook
    return words, hooks, preimages
