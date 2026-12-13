"""Independent battle effects for the three GFEJ01 physical ranged swords."""

from functools import lru_cache
import struct

from fe9_boss_audit import Gcz, files, metadata
from laguz_assets import decompress, unpack
from laguz_item_extension_init_probe import LOOKUP, REGISTER
from laguz_transform_lab import branch, rom
from patch_ppc import PPC
import pursuit_effect_assets as pursuit
import bird_wrath_assets as bird
import fear_effect_assets as fear
import wing_guard_assets as wing

ENTRY, DATA, END = 0x817DC300, 0x817DC8A0, 0x817DCA00
BLADE_ENTRY, BLADE_CODE_END = 0x817DE820, 0x817DF000
DBX_DATA, DBX_END = 0x817DB880, 0x817DBB00
OPEN_SITE, DVD_OPEN = 0x8005D49C, 0x80206EA0
PACK_SITE, PACK_PROLOGUE = 0x8005CCAC, 0x9421FFB0
DBX_EXISTS, DBX_READ, DBX_RELEASE = 0x800CA954, 0x800C6CC8, 0x800C6CE8
FLUSH_RANGE = 0x801FFA38
PALETTES = ((10, 22, 9), (6, 28, 7), (4, 33, 12))  # Pale, grass, and emerald RGB565 peaks.
MAP_PALETTES = ((8, 17, 7), (5, 22, 5), (3, 26, 9))
PLANE_SCALE, PLANE_STRIDE = 0x50, 0xF4
NATIVE_SCALES = (
    ((5.0, 23.0, 28.0), (0.95, 0.90, 0.95), (0.90, 0.80, 0.90), (2.0, 1.0, 0.0)),
    ((12.0, 9.0, 1.0), (12.0, 9.0, 1.0)),
)
FULL_FACTORS = (
    ((0.55, 0.46, 0.40), (0.70, 0.66, 0.58)),
    ((0.66, 0.58, 0.52), (0.79, 0.75, 0.69)),
    ((0.78, 0.72, 0.65), (0.89, 0.85, 0.81)),
)
MAP_SCALES = (
    ((4.5, 3.25, 1.0), (2.25, 1.5, 1.0)),
    ((5.75, 4.25, 1.0), (3.0, 2.0, 1.0)),
    ((7.0, 5.25, 1.0), (4.0, 2.75, 1.0)),
)
EFFECTS = tuple(f"EID_GREEN{i}" for i in range(1, len(PALETTES) + 1))
BLADE = "EID_GREEN4"
BLADE_DATA, BLADE_DATA_END = 0x817D8C00, 0x817D9600
BLADE_PALETTE = (17, 36, 20)
BLADE_TINT = (14, 29, 17)
BLADE_FULL = ((0.36, 0.21, 0.29), (0.12, 0.10, 0.11))
BLADE_MAP = ((3.2, 1.15, 1.0), (1.3, 0.48, 1.0))
SOURCE = "EID_REPPU1"


def plane_scales(map_mode, tier):
    if map_mode:
        return (*MAP_SCALES, BLADE_MAP)[tier]
    main, trail = (*FULL_FACTORS, BLADE_FULL)[tier]
    return tuple(
        tuple(value * factor for value, factor in zip(native, factors, strict=True))
        for native, factors in zip(NATIVE_SCALES[0], (main, trail, trail, trail), strict=True)
    )


@lru_cache(maxsize=1)
def source_layouts():
    """Check the two source packs and their effect records on the target disc."""
    disc = Gcz(rom.WIDE)
    try:
        entries = {name: (offset, size) for name, offset, size in files(disc)}
        raw = disc.read(*entries["FE8Effect.bin"])
        table, reference, _ = metadata(raw)
        rows = {
            reference(pos): pos
            for pos in range(
                table["EffectData"] + 4,
                table["EffectData"] + 4 + 12 * struct.unpack_from(">I", raw, table["EffectData"])[0],
                12,
            )
        }
        assert raw[rows[SOURCE] + 4 : rows[SOURCE] + 8] == b"\x04\x00\x05\x00"
        assert raw[rows[SOURCE + "_2D"] + 4 : rows[SOURCE + "_2D"] + 8] == b"\x06\x00\x05\x00"
        assert reference(rows[SOURCE] + 8) == SOURCE + "_2D"
        assert all(key + suffix not in rows for key in EFFECTS for suffix in ("", "_2D"))
        layouts = []
        for mode, suffix in enumerate(("", "_2D")):
            key = SOURCE + suffix
            pack = decompress(disc.read(*entries[f"yme/{key}.cmp"]))
            names = [struct.unpack_from(">I", pack, 12 + i * 16)[0] for i in range(4)]
            members = unpack(pack)
            assert list(members) == [key + ext for ext in (".g", ".ga", ".gs", ".tpl")]
            tpl = members[key + ".tpl"]
            tex = struct.unpack_from(">I", pack, 64)[0]
            assert pack[tex : tex + len(tpl)] == tpl
            assert struct.unpack_from(">3I", tpl) == (0x0020AF30, 2, 12)
            for i in range(2):
                header, palette = struct.unpack_from(">2I", tpl, 12 + 8 * i)
                assert palette == 0 and struct.unpack_from(">I", tpl, header + 4)[0] == 14
            assert struct.unpack_from(">I", tpl, 36)[0] == 128
            assert (len(tpl) - 128) % 8 == 0
            model = struct.unpack_from(">I", pack, 16)[0]
            shape = members[key + ".g"]
            scales = NATIVE_SCALES[mode]
            assert pack[model : model + len(shape)] == shape
            assert struct.unpack_from(">I", shape, 8)[0] == len(scales)
            assert shape.endswith(b"".join(f"pPlane{i + 1}\0".encode() for i in range(len(scales))))
            for i, scale in enumerate(scales):
                offset = PLANE_SCALE + i * PLANE_STRIDE
                assert shape[offset : offset + 12] == struct.pack(">3f", *scale)
            layouts.append((len(pack), names, tex + 128, (len(tpl) - 128) // 8, model))
        return tuple(layouts)
    finally:
        disc.f.close()


def effect_names(blade=False):
    return (*EFFECTS, BLADE) if blade else EFFECTS


def resources(blade=False):
    raw, ptr = bytearray(), {}
    base, end = (BLADE_DATA, BLADE_DATA_END) if blade else (DATA, END)
    names = effect_names(blade)

    def put(key, value):
        ptr[key] = base + len(raw)
        raw.extend(value)

    for suffix in ("", "_2D"):
        for key in names:
            put(key + suffix, (key + suffix).encode() + b"\0")
        put("dvd" + suffix, f"yme/{SOURCE.lower()}{suffix.lower()}.cmp\0".encode())
    put("prefix", b"yme/eid_green\0")
    raw.extend(bytes(-len(raw) % 4))
    for key in names:
        for suffix in ("", "_2D"):
            # The native renderer draws this child in screen space in both
            # battle modes. The sword projectile itself is the primary effect.
            overlay = ptr[key + "_2D"] if key == BLADE and not suffix else 0
            put(
                "record_" + key + suffix,
                struct.pack(">III", ptr[key + suffix], 0x06000500 if suffix else 0x04000500, overlay),
            )
    palette = (*PALETTES, BLADE_PALETTE) if blade else PALETTES
    map_palette = (*MAP_PALETTES, BLADE_TINT) if blade else MAP_PALETTES
    put("palette", bytes(n for row in palette for n in (*row, 0)))
    put("map_palette", bytes(n for row in map_palette for n in (*row, 0)))
    # The upper half of each float is sufficient for cosmetic model scales.
    # Store the tiers consecutively for each mode.
    for mode, name in enumerate(("scales", "map_scales")):
        put(
            name,
            b"".join(
                struct.pack(">f", scale)[:2]
                for tier in range(len(names))
                for plane in plane_scales(mode, tier)
                for scale in plane
            ),
        )
    assert base + len(raw) <= end
    return raw, ptr


def check_registry(c, ptr, failure):
    for key in EFFECTS:
        for suffix in ("", "_2D"):
            c.load_address(3, ptr[key + suffix])
            c.call(LOOKUP)
            c.cmp(3, 0)
            c.j(0x40820000, failure)


def publish_registry(c, ptr):
    for key in EFFECTS:
        for suffix in ("", "_2D"):
            c.load_address(3, ptr[key + suffix])
            c.load_address(4, ptr["record_" + key + suffix])
            c.call(REGISTER)


def weapon_dbx(weapons, *, base=DBX_DATA, limit=DBX_END, thrown=False):
    raw, paths, payloads = bytearray(), [], []
    effects = (None,) * len(weapons) if thrown else EFFECTS
    for (name, model), effect in zip(weapons, effects, strict=True):
        paths.append(base + len(raw))
        raw.extend(f"xwp/{name}.dbx\0".lower().encode())
        payloads.append(base + len(raw))
        kind, missile = (5, 1) if thrown else (0, 0)
        effect_line = f"effectId {effect}\n" if effect else ""
        raw.extend(
            (
                f"{{\nclass Model\nname {name}\nfolder xwp/{model}\nmodel {model}\n}}\n"
                f"{{\nclass Weapon\nname {name}\nmodel {name}\nshow 1\nkind {kind}\n"
                f"missile {missile}\n{effect_line}}}\n\\\n\0"
            ).encode()
        )
    assert base + len(raw) <= limit
    return raw, paths, payloads


def build(weapons, *, knife_dbx=None, publish_more=None, extra_dbx=None, additional_dbx=(), dbx_table=None):
    blade = knife_dbx is not None
    raw, ptr = resources(blade)
    dbx, paths, payloads = weapon_dbx(weapons)
    data_blocks = [(BLADE_DATA if blade else DATA, raw), (DBX_DATA, dbx)]
    if knife_dbx is not None:
        knives, base, limit = knife_dbx
        knife_data, knife_paths, knife_payloads = weapon_dbx(knives, base=base, limit=limit, thrown=True)
        data_blocks.append((base, knife_data))
        paths += knife_paths
        payloads += knife_payloads
    extra = () if extra_dbx is None else (extra_dbx,)
    for path, raw_dbx, payload in (*extra, *additional_dbx):
        data_blocks.append((path, bytearray(raw_dbx)))
        paths.append(path)
        payloads.append(payload)
    layouts = source_layouts()
    c = PPC(BLADE_ENTRY, BLADE_CODE_END) if blade else PPC(ENTRY, DATA)

    # The resource cache keeps the alias path. Only the DVD open sees the
    # original filename, so the three decompressed packs have separate buffers.
    c.label("open")
    c.enter()
    c.stw(3, 1, 8)
    c.jmp("variant", link=True)
    c.cmp(3, 0)
    c.j(0x41820000, "open_native")
    if blade:
        c.cmp(3, fear.FIRST_VARIANT)
        c.j(0x40800000, "open_fear")
        c.cmp(3, bird.FIRST_VARIANT)
        c.j(0x40800000, "open_bird")
    c.cmp(3, pursuit.FIRST_VARIANT)
    c.j(0x40800000, "open_pursuit")
    c.cmp(3, 4)
    c.j(0x41810000, "open_map")
    c.load_address(3, ptr["dvd"])
    c.jmp("open_done")
    c.label("open_map")
    c.load_address(3, ptr["dvd_2D"])
    c.jmp("open_done")
    c.label("open_pursuit")
    c.load_address(3, pursuit.resources()[4])
    c.jmp("open_done")
    if blade:
        c.label("open_fear")
        c.call(wing.DVD_PATH)
        c.e(0x60000000)  # Retain the published DBX entry addresses.
        c.jmp("open_done")
        c.label("open_bird")
        c.load_address(3, bird.resources()[4])
        c.jmp("open_done")
    c.label("open_native")
    c.lwz(3, 1, 8)
    c.label("open_done")
    c.leave(returns=False)
    c.tail(DVD_OPEN)

    c.label("variant")
    c.mr(5, 3)
    c.lbz(6, 5, 0)
    c.cmp(6, ord("/"))
    c.j(0x40820000, "prefix")
    c.addi(5, 5, 1)
    c.label("prefix")
    c.mr(12, 5)
    c.load_address(6, ptr["prefix"])
    c.label("prefix_byte")
    c.lbz(7, 6, 0)
    c.cmp(7, 0)
    c.j(0x41820000, "tier")
    c.lbz(8, 5, 0)
    c.cmpw(7, 8)
    c.j(0x40820000, "unrecognized")
    c.addi(6, 6, 1)
    c.addi(5, 5, 1)
    c.jmp("prefix_byte")
    c.label("tier")
    c.lbz(3, 5, 0)
    c.addi(3, 3, -ord("0"))
    c.cmp(3, 1)
    c.j(0x41800000, "unrecognized")
    c.cmp(3, len(effect_names(blade)))
    c.j(0x41810000, "unrecognized")
    c.lbz(6, 5, 1)
    c.cmp(6, ord("_"))
    c.j(0x40820000, "extension")
    for offset, char in ((2, "2"), (3, "d")):
        c.lbz(6, 5, offset)
        c.cmp(6, ord(char))
        c.j(0x40820000, "unrecognized")
    c.addi(3, 3, 4)
    c.addi(5, 5, 3)
    c.label("extension")
    for offset, char in enumerate(b".cmp\0", 1):
        c.lbz(6, 5, offset)
        c.cmp(6, char)
        c.j(0x40820000, "unrecognized")
    c.e(0x4E800020)
    c.label("unrecognized")
    c.mr(3, 12)
    c.tail(wing.VARIANT if blade else pursuit.VARIANT)

    # Rename the pack members before the native parser indexes their paths.
    # Adjust only the cloned pack's CMPR endpoints. Never write to the ROM or
    # the buffer registered under the original effect name.
    c.label("pack")
    c.enter(24, 64)
    c.mr(31, 3)
    c.jmp("variant", link=True)
    c.cmp(3, 0)
    c.j(0x41820000, "pack_done")
    c.lwz(30, 31, 0x38)
    c.lwz(29, 31, 0x3C)
    c.lwz(5, 30, 0)
    c.load_address(6, 0x7061636B)  # pack
    c.cmpw(5, 6)
    c.j(0x40820000, "pack_done")
    if blade:
        c.cmp(3, fear.FIRST_VARIANT)
        c.j(0x40800000, "fear_pack")
        c.cmp(3, bird.FIRST_VARIANT)
        c.j(0x40800000, "bird_pack")
    c.cmp(3, pursuit.FIRST_VARIANT)
    c.j(0x40800000, "pursuit_pack")
    c.cmp(3, 4)
    c.j(0x41810000, "map_pack")
    for index, (size, names, texture, blocks, model) in enumerate(layouts):
        if index:
            c.label("map_pack")
            c.addi(3, 3, -4)
        c.cmp(29, size)
        c.j(0x40820000, "pack_done")
        c.addi(7, 3, ord("0"))
        for offset, char in enumerate(b"GREEN", 4):
            c.li(6, char)
            for name in names:
                c.stb(6, 30, name + offset)
        for name in names:
            c.stb(7, 30, name + 9)
        c.addi(28, 30, texture)
        c.li(27, blocks)
        c.load_address(11, ptr["map_palette" if index else "palette"])
        c.addi(3, 3, -1)
        c.addi(8, 30, model + PLANE_SCALE)
        planes = len(NATIVE_SCALES[index])
        c.li(7, planes)
        c.d(7, 5, 3, 6 * planes)  # mulli, scale record for this tier
        c.load_address(6, ptr["map_scales" if index else "scales"])
        if not index:
            c.jmp("scale_planes")
    # Scale the luminous planes in place. Their offsets, motion and impact
    # markers are native. The smaller secondary planes cut back the trail.
    c.label("scale_planes")
    c.add(6, 6, 5)
    c.label("scale_plane")
    for axis in range(3):
        c.lhz(4, 6, 2 * axis)
        c.slwi(4, 4, 16)
        c.stw(4, 8, 4 * axis)
    c.addi(6, 6, 6)
    c.addi(8, 8, PLANE_STRIDE)
    c.d(13, 7, 7, -1)  # addic.
    c.j(0x40820000, "scale_plane")
    c.slwi(3, 3, 2)
    c.add(11, 11, 3)
    c.lbz(9, 11, 0)
    c.lbz(10, 11, 1)
    c.lbz(11, 11, 2)
    c.li(7, 0)
    c.load_address(24, 0x55555555)
    c.label("block")
    c.lhz(25, 28, 0)
    c.lhz(26, 28, 2)
    c.mr(3, 25)
    c.jmp("color", link=True)
    c.mr(8, 3)
    c.mr(3, 26)
    c.jmp("color", link=True)
    c.cmpw(25, 26, unsigned=True)
    c.j(0x40810000, "three_colors")
    c.cmpw(8, 3, unsigned=True)
    c.j(0x41810000, "store_colors")
    c.j(0x41800000, "swap_opaque")
    c.addi(8, 8, 1)  # RGB565 blue peak is below 31, including at equality.
    c.jmp("store_colors")
    c.label("swap_opaque")
    c.mr(4, 24)
    c.jmp("swap_colors")
    c.label("three_colors")
    c.cmpw(8, 3, unsigned=True)
    c.j(0x40810000, "store_colors")
    c.lwz(4, 28, 4)
    c.srwi(4, 4, 1)
    c.x(60, 24, 4, 4)  # andc r4,r24,r4. Preserve selectors 2 and 3.
    c.label("swap_colors")
    c.lwz(5, 28, 4)
    c.x(316, 4, 5, 5)  # xor r5,r4,r5
    c.stw(5, 28, 4)
    c.mr(5, 8)
    c.mr(8, 3)
    c.mr(3, 5)
    c.label("store_colors")
    c.d(44, 8, 28, 0)
    c.d(44, 3, 28, 2)
    c.addi(28, 28, 8)
    c.d(13, 27, 27, -1)  # addic.
    c.j(0x40820000, "block")
    c.mr(3, 30)
    c.mr(4, 29)
    c.call(FLUSH_RANGE)
    c.label("pack_done")
    c.mr(3, 31)
    c.leave(24, 64, returns=False)
    c.e(PACK_PROLOGUE)
    c.tail(PACK_SITE + 4)
    c.label("pursuit_pack")
    c.tail(pursuit.PACK)

    c.label("color")
    if blade:
        c.cmp(7, 2)
        c.j(0x41820000, "bird_color")
    c.tail(pursuit.COLOR)
    if blade:
        bird_words, bird_labels = bird.build(c.labels["block"], c.labels["pack_done"], pursuit.VARIANT)
        fear_words, _ = fear.build(c.labels["pack_done"], bird.ENTRY)
        assert not bird_words.keys() & fear_words.keys()
        bird_words.update(fear_words)
        wing_words = wing.build(c.labels["pack_done"], publish_more=publish_more)
        assert not bird_words.keys() & wing_words.keys()
        bird_words.update(wing_words)
        c.label("fear_pack")
        c.tail(wing.PACK_DISPATCH)
        c.label("bird_pack")
        c.tail(bird_labels["pack"])
        c.label("bird_color")
        c.tail(bird_labels["color"])
        # Keep the adjacent, separately hooked DBX entry points stable when
        # refreshing the presentation in a pre-battle development fixture.
        for _ in range(3):
            c.e(0x60000000)

    # Full animation loads a separate Weapon object from DBX. Give the new
    # weapon names their own definitions while using the stock blade models.
    # Only the DBX parser receives static data, and only it skips releasing it.
    for label, native, result in (("dbx_exists", 0x8005B448, 0x3000), ("dbx_read", 0x8005BB0C, None)):
        c.label(label)
        c.enter()
        c.stw(3, 1, 8)
        c.jmp("dbx_lookup", link=True)
        c.cmp(3, 0)
        c.j(0x41820000, label + "_native")
        if result is not None:
            c.li(3, result)
        c.leave()
        c.label(label + "_native")
        c.lwz(3, 1, 8)
        c.leave(returns=False)
        c.tail(native)
    c.label("dbx_release")
    release_table = c.pc
    c.load_address(11, 0)
    c.li(10, len(paths))
    c.label("release_next")
    c.lwz(12, 11, 4)
    c.cmpw(3, 12)
    c.e(0x4D820020)  # beqlr
    c.addi(11, 11, 8)
    c.d(13, 10, 10, -1)  # addic.
    c.j(0x40820000, "release_next")
    c.tail(0x8005BAEC)

    c.label("dbx_lookup")
    c.enter()
    lookup_table = c.pc
    c.load_address(11, 0)
    c.li(10, len(paths))
    c.label("lookup_next")
    c.lwz(5, 11, 0)
    c.jmp("dbx_match", link=True)
    c.cmp(6, 0)
    c.j(0x40820000, "dbx_match_found")
    c.addi(11, 11, 8)
    c.d(13, 10, 10, -1)
    c.j(0x40820000, "lookup_next")
    c.li(3, 0)
    c.label("dbx_found")
    c.leave()
    c.label("dbx_match_found")
    c.lwz(3, 11, 4)
    c.jmp("dbx_found")

    c.label("dbx_match")
    c.mr(7, 3)
    c.label("dbx_next")
    c.lbz(6, 5, 0)
    c.lbz(8, 7, 0)
    c.cmp(8, 0)
    c.j(0x41820000, "dbx_final")
    c.cmp(6, 0)
    c.j(0x41820000, "dbx_different")
    c.d(24, 6, 9, 0x20)  # ASCII case fold for these fixed paths
    c.d(24, 8, 8, 0x20)
    c.cmpw(9, 8)
    c.j(0x40820000, "dbx_different")
    c.addi(5, 5, 1)
    c.addi(7, 7, 1)
    c.jmp("dbx_next")
    c.label("dbx_final")
    c.cmp(6, 0)
    c.j(0x40820000, "dbx_different")
    c.li(6, 1)
    c.e(0x4E800020)
    c.label("dbx_different")
    c.li(6, 0)
    c.e(0x4E800020)

    table = dbx_table or (0x817D3E00 if blade else c.pc)
    entries = PPC(table, table + 8 * len(paths)) if table != c.pc else c
    for path, payload in zip(paths, payloads, strict=True):
        entries.e(path)
        entries.e(payload)
    for site in (release_table, lookup_table):
        c.words[site] |= table >> 16
        c.words[site + 4] |= table & 0xFFFF
    code = c.finish()
    if entries is not c:
        table_words = entries.finish()
        assert not code.keys() & table_words.keys()
        code.update(table_words)
    if blade:
        assert not code.keys() & bird_words.keys()
        code.update(bird_words)
    pursuit_words = pursuit.build(c.labels["block"], c.labels["pack_done"])
    assert not code.keys() & pursuit_words.keys()
    code.update(pursuit_words)
    for start, data in data_blocks:
        data.extend(bytes(-len(data) % 4))
        code.update({start + i: int.from_bytes(data[i : i + 4], "big") for i in range(0, len(data), 4)})
    hooks = {
        OPEN_SITE: branch(OPEN_SITE, c.labels["open"], True),
        PACK_SITE: branch(PACK_SITE, c.labels["pack"]),
        DBX_EXISTS: branch(DBX_EXISTS, c.labels["dbx_exists"], True),
        DBX_READ: branch(DBX_READ, c.labels["dbx_read"], True),
        DBX_RELEASE: branch(DBX_RELEASE, c.labels["dbx_release"], True),
    }
    preimages = {OPEN_SITE: branch(OPEN_SITE, DVD_OPEN, True), PACK_SITE: PACK_PROLOGUE}
    preimages.update(
        {
            site: branch(site, native, True)
            for site, native in (
                (DBX_EXISTS, 0x8005B448),
                (DBX_READ, 0x8005BB0C),
                (DBX_RELEASE, 0x8005BAEC),
            )
        }
    )
    return code, hooks, preimages
