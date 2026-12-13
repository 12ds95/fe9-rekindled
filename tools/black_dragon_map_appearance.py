"""Keep the black dragon's map draw separate from the shared Ashnard mesh."""

from functools import lru_cache
import struct

from black_dragon_assets import (
    GS_HEADER,
    MODEL_FOLDERS,
    black_dragon_atlas,
    split_primitives,
    without_gold_tack,
)
from black_dragon_map_lab import BLACK_DRAGON, GX_IMAGE, GX_LIST, MAP_DRAW, MAP_DRAW_END
from laguz_assets import decompress, unpack
from laguz_item_reference_audit import files
from laguz_transform_lab import branch, rom
from patch_ppc import PPC
from rom_patch import Gcz
from tactical_pull_targets import UNITS

BASE, DATA, TABLE_END = 0x817C0000, 0x817C0500, 0x817C1000
# Each entry holds a complete writable mesh and atlas. Keep both away from
# the guest render code and data in the main Tactical image.
BUFFERS = (0x816B6000, 0x816BCE20)
BUFFER_END = 0x816C4000
SHAPE_BASE, SHAPE_END = 0x816B2000, BUFFERS[0]
POSITION_ARRAY, POSITION_HOOK = 0x8006B804, 0x817C1200
FLAG = 0x80003AF8
DRAW_FRAME, CACHE_READY, TABLE = DATA, DATA + 4, DATA + 0x20
MEMCPY, FLUSH = 0x800054F4, 0x801FFA38
MODEL_OFFSET, UNIT_STRIDE, UNIT_CAPACITY = 0x1C, 0x280, 160
ATLAS_BYTES = 8192
BEQ, BNE, BGE = 0x41820000, 0x40820000, 0x40800000


@lru_cache(maxsize=4)
def layouts(recolor=False, dragonkin=False):
    """Read only the offsets and changes used by the two stock map packs."""
    disc = Gcz(rom.WIDE)
    try:
        entries = {name: (offset, size) for name, offset, size in files(disc)}
        variants = []
        for folder in MODEL_FOLDERS:
            raw = decompress(disc.read(*entries[f"ymu/{folder}/pack.cmp"]))
            pack = unpack(raw)
            offsets = {
                raw[key : raw.index(0, key)].decode(): offset
                for _, key, offset, _ in struct.iter_unpack(">4I", raw[8 : 8 + len(pack) * 16])
            }
            mesh, atlas = pack["body.gs"], pack["tex_0.tpl"]
            atlas_offset = offsets["tex_0.tpl"] + 0x40 - offsets["body.gs"]
            assert atlas_offset == len(mesh) + 0x40
            assert len(atlas[0x40:]) == ATLAS_BYTES
            assert mesh[0x24:0x2C] == bytes.fromhex("2004072346bbe8f6")
            hidden, _ = split_primitives(pack["skeleton.g"], mesh)
            shape = b""
            if recolor:
                changes = black_dragon_atlas(atlas)
                if dragonkin:
                    from black_dragon_beast_shape import map_shape

                    shape, changes = map_shape(pack["skeleton.g"], mesh, changes)
                changes = changes[0x40:]
            else:
                clean_atlas = without_gold_tack(atlas)[0x40:]
                changes = tuple(
                    (i, *struct.unpack_from(">2I", clean_atlas, i))
                    for i in range(0, ATLAS_BYTES, 8)
                    if clean_atlas[i : i + 8] != atlas[0x40 + i : 0x48 + i]
                )
            variant = (len(mesh), atlas_offset, tuple((p.offset, p.length) for p in hidden), changes)
            variants.append((*variant, shape) if dragonkin else variant)
        return tuple(variants)
    finally:
        disc.f.close()


def build(*, recruit_pid=None, recolor_at=None, status_preview=None, dragonkin=False):
    assert rom.u32(FLAG) == 0
    assert not dragonkin or recolor_at is not None
    payload = {DRAW_FRAME: 0, CACHE_READY: 0, CACHE_READY + 4: 0}
    variants = layouts(recolor_at is not None, dragonkin)
    records = []
    cursor = TABLE
    shape_cursor = SHAPE_BASE
    limits = (*BUFFERS[1:], BUFFER_END)
    for i, (buffer, limit, variant) in enumerate(zip(BUFFERS, limits, variants, strict=True)):
        size, atlas, hidden, changes, *shape = variant
        assert buffer + atlas + ATLAS_BYTES <= limit
        records.append(cursor)
        descriptor = len(changes)
        if recolor_at is not None:
            assert len(changes) == ATLAS_BYTES
            descriptor = recolor_at + i * ATLAS_BYTES
            payload.update(
                {descriptor + 4 * n: v for n, (v,) in enumerate(struct.iter_unpack(">I", changes))}
            )
        data = struct.pack(">6I", size, atlas, buffer, CACHE_READY + 4 * i, len(hidden), descriptor)
        if dragonkin:
            (raw,) = shape
            raw += bytes(-len(raw) % 32)
            assert shape_cursor + len(raw) <= SHAPE_END
            data += struct.pack(">I", shape_cursor)
            payload.update(
                {shape_cursor + 4 * n: v for n, (v,) in enumerate(struct.iter_unpack(">I", raw))}
            )
            shape_cursor += len(raw)
        data += b"".join(struct.pack(">HH", pos, count) for pos, count in hidden)
        if recolor_at is None:
            data += b"".join(struct.pack(">3I", *change) for change in changes)
        payload.update({cursor + 4 * n: v for n, (v,) in enumerate(struct.iter_unpack(">I", data))})
        cursor += len(data)
    assert cursor <= TABLE_END

    code = PPC(BASE, DATA)
    code.label("draw")
    code.mr(30, 3)  # native mesh pointer, already preserved by the drawing function
    code.load_address(12, DRAW_FRAME)
    code.lwz(11, 12, 0)
    code.stw(11, 1, 8)
    code.li(11, 0)
    code.stw(11, 12, 0)  # nested native draws have their own scope
    code.load_address(11, FLAG)
    code.lwz(11, 11, 0)
    code.cmp(11, 1)
    code.j(BNE, "stock")
    code.cmp(30, 0)
    code.j(BEQ, "stock")
    if status_preview is not None:
        assert recruit_pid is not None
        code.load_address(12, status_preview)
        code.lwz(11, 12, 0)
        code.cmp(11, 0)
        code.j(BEQ, "map_owner")
        code.cmpw(23, 11)
        code.j(BEQ, "check_mount")
        code.label("map_owner")
    code.load_address(11, UNITS + MODEL_OFFSET)
    code.sub(11, 23, 11)
    code.load_address(10, UNIT_STRIDE * UNIT_CAPACITY)
    code.cmpw(11, 10, unsigned=True)
    code.j(BGE, "stock")
    code.li(10, UNIT_STRIDE)
    code.x(459, 9, 11, 10)  # divwu r9,r11,r10
    code.d(7, 9, 9, UNIT_STRIDE)
    code.cmpw(11, 9)
    code.j(BNE, "stock")
    code.lwz(11, 23, 0x18C - MODEL_OFFSET)
    code.cmp(11, 0)
    code.j(BEQ, "stock")
    code.lhz(11, 11, 0x38)
    code.cmp(11, BLACK_DRAGON)
    if recruit_pid is None:
        code.j(BNE, "stock")
    else:
        code.j(BEQ, "check_mount")
        # The event puts the mount in the unit's model before the job changes.
        # The private PID identifies the owner throughout both transform directions.
        code.lwz(11, 23, 0x188 - MODEL_OFFSET)
        code.cmp(11, 0)
        code.j(BEQ, "stock")
        code.lwz(11, 11, 0)
        code.load_address(10, recruit_pid)
        code.cmpw(11, 10)
        code.j(BNE, "stock")
        code.label("check_mount")
    for offset, signature in ((4, 0x20040723), (8, 0x46BBE8F6)):
        code.lwz(11, 30, offset)
        code.load_address(10, signature)
        code.cmpw(11, 10)
        code.j(BNE, "stock")
    code.addi(3, 30, -GS_HEADER)
    code.lwz(11, 3, 0)
    for i, (size, *_) in enumerate(variants):
        code.cmp(11, size)
        code.j(BEQ, f"variant_{i}")
    code.jmp("stock")
    for i, record in enumerate(records):
        code.label(f"variant_{i}")
        code.load_address(4, record)
        code.jmp("scope")

    code.label("scope")
    code.stw(3, 1, 12)
    code.stw(4, 1, 16)
    code.lwz(11, 4, 12)
    code.lwz(11, 11, 0)
    code.cmp(11, 1)
    code.j(BEQ, "enable")
    # The enclosing draw has already saved its caller's LR.
    code.jmp("make_cache", link=True)
    code.label("enable")
    code.load_address(12, DRAW_FRAME)
    code.stw(1, 12, 0)
    code.label("stock")
    code.tail(MAP_DRAW + 4)

    code.label("make_cache")
    # The cache supplies only FIFO display-list bytes and the CMPR image.
    # The native renderer still follows the original mesh's pointers.
    code.enter(first=27, size=48)
    code.mr(27, 4)
    code.mr(4, 3)
    code.lwz(28, 27, 8)
    code.lwz(5, 27, 4)
    code.addi(29, 5, ATLAS_BYTES)
    code.mr(5, 29)
    code.mr(3, 28)
    code.call(MEMCPY)
    code.addi(31, 27, 28 if dragonkin else 24)
    code.lwz(30, 27, 16)
    code.li(0, 0)
    code.label("primitive")
    code.lhz(3, 31, 0)
    code.lhz(4, 31, 2)
    code.add(3, 28, 3)
    code.e(0x7C8903A6)  # mtctr r4
    code.addi(3, 3, -1)
    code.label("zero_byte")
    code.d(39, 0, 3, 1)  # stbu r0,1(r3)
    code.j(0x42000000, "zero_byte")
    code.addi(31, 31, 4)
    code.d(13, 30, 30, -1)
    code.j(BNE, "primitive")
    code.lwz(3, 27, 4)
    code.add(3, 28, 3)
    if recolor_at is not None:
        code.lwz(4, 27, 20)
        code.li(5, ATLAS_BYTES)
        code.call(MEMCPY)
    else:
        code.lwz(30, 27, 20)
        code.e(0x7FC903A6)  # mtctr r30
        code.label("atlas")
        code.lwz(4, 31, 0)
        code.add(4, 3, 4)
        for offset in (0, 4):
            code.lwz(5, 31, 4 + offset)
            code.stw(5, 4, offset)
        code.addi(31, 31, 12)
        code.j(0x42000000, "atlas")
    code.mr(3, 28)
    code.mr(4, 29)
    code.call(FLUSH)
    code.lwz(4, 27, 12)
    code.li(3, 1)
    code.stw(3, 4, 0)
    code.leave(first=27, size=48)

    code.label("end")
    code.load_address(12, DRAW_FRAME)
    code.lwz(11, 1, 8)
    code.stw(11, 12, 0)
    code.e(rom.u32(MAP_DRAW_END))
    code.tail(MAP_DRAW_END + 4)

    code.label("image")
    code.load_address(12, DRAW_FRAME)
    code.lwz(12, 12, 0)
    code.cmp(12, 0)
    code.j(BEQ, "stock_image")
    code.lwz(10, 12, 16)
    code.lwz(11, 10, 4)
    code.lwz(12, 12, 12)
    code.add(12, 12, 11)
    code.srwi(12, 12, 5)
    code.e(0x558C023E)  # clrlwi r12,r12,8
    code.e(0x5409023E)  # clrlwi r9,r0,8
    code.cmpw(12, 9)
    code.j(BNE, "stock_image")
    code.lwz(12, 10, 8)
    code.add(12, 12, 11)
    code.srwi(12, 12, 5)
    code.e(0x558C023E)
    code.e(0x5400000E)  # preserve the BP register byte
    code.e(0x7C006378)  # or r0,r0,r12
    code.label("stock_image")
    code.e(rom.u32(GX_IMAGE))
    code.tail(GX_IMAGE + 4)

    code.label("list")
    code.load_address(12, DRAW_FRAME)
    code.lwz(12, 12, 0)
    code.cmp(12, 0)
    code.j(BEQ, "stock_list")
    code.lwz(11, 12, 12)
    code.lwz(12, 12, 16)
    code.sub(10, 30, 11)
    code.lwz(11, 12, 0)
    code.cmpw(10, 11, unsigned=True)
    code.j(BGE, "stock_list")
    code.lwz(11, 12, 8)
    code.add(30, 11, 10)
    code.label("stock_list")
    code.e(rom.u32(GX_LIST))
    code.tail(GX_LIST + 4)

    hooks = {
        site: branch(site, code.labels[label])
        for site, label in (
            (MAP_DRAW, "draw"),
            (MAP_DRAW_END, "end"),
            (GX_IMAGE, "image"),
            (GX_LIST, "list"),
        )
    }
    if dragonkin:
        array = PPC(POSITION_HOOK, POSITION_HOOK + 0x40)
        assert rom.u32(POSITION_ARRAY) == 0x809E0024
        array.e(rom.u32(POSITION_ARRAY))
        array.load_address(12, DRAW_FRAME)
        array.lwz(12, 12, 0)
        array.cmp(12, 0)
        array.j(BEQ, "native")
        array.lwz(12, 12, 16)
        array.lwz(4, 12, 24)
        array.label("native")
        array.tail(POSITION_ARRAY + 4)
        hooks[POSITION_ARRAY] = branch(POSITION_ARRAY, POSITION_HOOK)
        payload.update(array.finish())
    from black_dragon_map_breath_origin import build as breath_origin

    breath_entry = BASE + 0x2C0
    assert code.pc <= breath_entry
    breath_words, breath_hooks, breath_original = breath_origin(breath_entry, DATA, FLAG)
    return (
        code.finish() | payload | breath_words,
        hooks | breath_hooks,
        {site: rom.u32(site) for site in hooks} | breath_original,
    )
