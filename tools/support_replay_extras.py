"""Expose the native support conversations through the title file menu's Extras."""

from functools import lru_cache
import struct

import base_intel_replay as intel
from laguz_transform_lab import rom
from patch_ppc import PPC, branch


BASE, DATA, END = 0x81781700, 0x81781C00, 0x81784D00
ACTIVE = DATA - 4
ARCHIVE_MODE = 0x4C
PLAYING = 0x50
MAP_COMMON = 0x54
WAIT_FOR_RELEASE = 0x100
MENU_MODE = 4
DECLINE_NEW_SAVE = 0x801D2EC4
EXTRAS_GATE, EXTRAS_APPEND, EXTRAS_SELECT = 0x801D327C, 0x801D574C, 0x801D580C
EXTRAS_NATIVE_ROWS = 0x801D56A8
TITLE_BACKGROUND = 0x800A668C
TITLE_DRAW = {
    0x801D6888: 0x9421FF10,  # file menu, including its background and cursor
    TITLE_BACKGROUND: 0x9421FFE0,
    0x800A64CC: 0x9421FF80,  # individual floating text objects
}
ROW_TYPE, ROW_SIZE, ROW_BASE = 12, 0x34, 0x7C
# Same title-font glyphs as the suffix of the native FM_MOVIE label.
TITLE_LABEL = b"#F03\x89\xf1\x91\x7a"  # 回想
BUILD_ROW, COPY_TEXT = 0x801D666C, 0x8022EB38
FILE_CONFIRM, FILE_RETURN = 0x801D5870, 0x801D6234
TEXT_LOOKUP_CALL, LOOKUP_TEXT = 0x8011B140, 0x8000D8EC
MAP_COMMON_PATH, OPEN_MAP_COMMON, CLOSE_MAP_COMMON = 0x80263284, 0x8005BB50, 0x8005BACC
BEQ, BNE, BLT, BGE = 0x41820000, 0x40820000, 0x41800000, 0x40800000
BLR = 0x4E800020


@lru_cache(maxsize=1)
def authored_pairs():
    from black_dragon_recruitment import table_entries
    from support_replay import VARIANTS, pairs, resource

    raw = resource("yell.m")
    entries = {key for key, offset in table_entries(raw).items() if raw[offset]}
    variants = {(frozenset((a, b)), rank): parts for a, b, rank, parts in VARIANTS}
    catalog = []
    used = set()
    for (a, b), ids in pairs().items():
        first, second = sorted((a[4:], b[4:]))
        records = []
        for rank, label in enumerate("CBA", start=1):
            prefix = f"MYELL_{first}_{second}_{label}"
            parts = variants.get((frozenset((a, b)), rank))
            if parts:
                for index, version in enumerate("ab", start=1):
                    suffixes = ("_1", "_2") if parts == 2 else ("",)
                    records.append(
                        (f"{label} {index}", tuple(f"{prefix}_{version}{suffix}" for suffix in suffixes))
                    )
            else:
                records.append((label, (prefix,)))
        used.update(key for _, keys in records for key in keys)
        catalog.append((ids[:2], tuple(records)))
    # Empty entries in the message table are unused placeholders.
    assert used == entries, (sorted(entries - used), sorted(used - entries))
    return tuple(catalog)


def archive_data():
    catalog = authored_pairs()
    raw = bytearray(8 * len(catalog))
    strings = {}

    def append(data):
        address = DATA + len(raw)
        raw.extend(data)
        raw.extend(bytes(-len(raw) % 4))
        return address

    def address(value):
        if value not in strings:
            strings[value] = append(value + b"\0")
        return strings[value]

    title = append(TITLE_LABEL.ljust(16, b"\0"))
    for pair, (ids, records) in enumerate(catalog):
        rows = []
        for label, keys in records:
            message = [address(key.encode("ascii")) for key in keys]
            rows.append(
                append(
                    struct.pack(
                        ">3I",
                        address(label.encode("ascii")),
                        message[0],
                        message[1] if len(message) == 2 else 0,
                    )
                )
            )
        table = append(struct.pack(f">{len(rows) + 1}I", *rows, 0))
        struct.pack_into(">HHI", raw, 8 * pair, *ids, table)
    assert DATA + len(raw) <= END
    return title, {DATA + 4 * i: value for i, (value,) in enumerate(struct.iter_unpack(">I", raw))}


def build(script, yell_resource, catalog_buffer, *, recruitment=False):
    from support_replay import (
        CATALOG_COUNT,
        CHOICE,
        FLAG,
        HISTORY,
        NEXT_TEXT,
        OFFSET,
        PAIR_CURSOR,
        PROC_START,
        QUEUE_YELL,
        RANK_CURSOR,
        ROOT,
        SCREEN,
    )

    title, data = archive_data()
    c = PPC(BASE, ACTIVE)
    hooks = {}

    def hook(site, expected, *, link=False):
        assert rom.u32(site) == expected, hex(site)
        hooks[site] = expected, branch(site, c.pc, link)

    def flag_off(label):
        c.load_address(12, FLAG)
        c.lwz(12, 12, 0)
        c.cmp(12, 1)
        c.j(BNE, label)

    hook(DECLINE_NEW_SAVE, 0x38000008)
    flag_off("original_no_file")
    c.li(0, 0x32)  # build the title menu after declining the offer to create a file
    c.tail(DECLINE_NEW_SAVE + 4)
    c.label("original_no_file")
    c.e(0x38000008)
    c.tail(DECLINE_NEW_SAVE + 4)

    hook(EXTRAS_GATE, 0x4182002C)
    c.j(BNE, "show_extras")  # native unlock
    flag_off("hide_extras")
    c.label("show_extras")
    c.tail(EXTRAS_GATE + 4)
    c.label("hide_extras")
    c.tail(0x801D32A8)

    hook(EXTRAS_NATIVE_ROWS, 0x418200A4)
    c.j(BNE, "build_native_rows")
    flag_off("skip_native_rows")
    # The native trial row is already present if a cleared slot was found.
    # A transferred card can contain that slot without the global clear bit.
    c.lbz(0, 31, 0x15)
    c.cmp(0, 0)
    c.j(BEQ, "skip_native_rows")
    c.label("build_native_rows")
    c.tail(EXTRAS_NATIVE_ROWS + 4)
    c.label("skip_native_rows")
    c.tail(EXTRAS_APPEND)

    hook(EXTRAS_APPEND, 0x800D9538)
    flag_off("return_append")
    c.enter(29, 48)
    c.lbz(29, 31, 0x15)
    c.cmp(29, 6)
    c.j(BGE, "rows_full")
    c.d(7, 3, 29, ROW_SIZE)
    c.add(3, 31, 3)
    c.addi(3, 3, ROW_BASE)
    c.mr(30, 3)
    c.mr(4, 29)
    c.li(5, 6)  # initialize the native row geometry and styling
    c.call(BUILD_ROW)
    c.li(0, ROW_TYPE)
    c.d(44, 0, 30, 8)
    c.addi(3, 30, 0x18)
    c.load_address(4, title)
    c.call(COPY_TEXT)
    c.addi(29, 29, 1)
    c.stb(29, 31, 0x15)
    c.label("rows_full")
    c.leave(29, 48, returns=False)
    c.label("return_append")
    c.e(0x800D9538)
    c.tail(EXTRAS_APPEND + 4)

    hook(EXTRAS_SELECT, 0x2C000009)
    c.cmp(0, ROW_TYPE)
    c.j(BNE, "regular_selection")
    flag_off("regular_selection")
    c.enter(29, 48)
    c.mr(4, 30)
    c.load_address(3, script)
    c.call(PROC_START)
    c.cmp(3, 0)
    c.j(BEQ, "selection_failed")
    c.li(0, 0)
    for field in (CHOICE, OFFSET, PAIR_CURSOR, RANK_CURSOR, NEXT_TEXT, PLAYING, MAP_COMMON):
        c.stw(0, 3, field)
    c.li(0, ROOT)
    c.stw(0, 3, SCREEN)
    c.li(0, WAIT_FOR_RELEASE | MENU_MODE)
    c.stw(0, 3, ARCHIVE_MODE)
    c.load_address(12, ACTIVE)
    c.stw(3, 12, 0)
    c.leave(29, 48, returns=False)
    c.tail(FILE_CONFIRM)
    c.label("selection_failed")
    c.leave(29, 48, returns=False)
    c.tail(FILE_RETURN)
    c.label("regular_selection")
    c.e(0x2C000009)
    c.tail(EXTRAS_SELECT + 4)

    for site, expected in TITLE_DRAW.items():
        hook(site, expected)
        c.load_address(12, ACTIVE)
        c.lwz(12, 12, 0)
        c.cmp(12, 0)
        if site == TITLE_BACKGROUND:
            c.j(BEQ, "draw_title_background")
            c.lwz(12, 12, PLAYING)
            c.cmp(12, 0)
        c.e(0x4C820020)  # bnelr, including gaps between successive dialogues
        if site == TITLE_BACKGROUND:
            c.label("draw_title_background")
        c.e(expected)
        c.tail(site + 4)

    select_catalog = c.pc
    c.li(0, HISTORY)
    c.stw(0, 3, SCREEN)
    c.li(0, 0)
    c.stw(0, 3, OFFSET)
    c.stw(0, 3, PAIR_CURSOR)
    c.cmp(4, 1)
    c.j(BNE, "intel_catalog")
    c.li(0, WAIT_FOR_RELEASE | 1)
    c.li(6, len(authored_pairs()))
    c.jmp("publish_catalog")
    c.label("intel_catalog")
    # Snow in a report uses common.tpl from the map archive, which the title
    # screen never mounts. Hold one native reference until this archive closes.
    c.lwz(0, 3, MAP_COMMON)
    c.cmp(0, 0)
    c.j(BNE, "intel_ready")
    c.enter(31)
    c.mr(31, 3)
    c.load_address(3, MAP_COMMON_PATH)
    c.call(OPEN_MAP_COMMON)
    c.stw(3, 31, MAP_COMMON)
    c.cmp(3, 0)
    c.mr(3, 31)
    c.leave(31, returns=False)
    c.j(BNE, "intel_ready")
    c.li(0, ROOT)
    c.stw(0, 3, SCREEN)
    c.e(BLR)
    c.label("intel_ready")
    c.li(4, 0)  # The native package loader can clobber the catalog selector.
    c.li(0, WAIT_FOR_RELEASE | intel.MODE)
    c.li(6, len(intel.catalog()))
    c.label("publish_catalog")
    c.stw(0, 3, ARCHIVE_MODE)
    c.stw(6, 3, CATALOG_COUNT)
    c.load_address(5, catalog_buffer)
    c.li(3, 0)
    c.label("catalog_loop")
    c.stb(3, 5, 0)
    c.addi(3, 3, 1)
    c.addi(5, 5, 1)
    c.cmpw(3, 6)
    c.j(BNE, "catalog_loop")
    c.cmp(4, 1)
    c.e(0x4C820020)  # bnelr
    c.load_address(5, yell_resource)
    c.li(0, -1)
    c.stw(0, 5, 0)
    c.tail(QUEUE_YELL)

    hook(TEXT_LOOKUP_CALL, branch(TEXT_LOOKUP_CALL, LOOKUP_TEXT, True), link=True)
    c.load_address(5, intel.BASE)
    c.cmpw(3, 5)
    c.j(BLT, "resolve_key")
    c.load_address(5, intel.END)
    c.cmpw(3, 5)
    c.e(0x4D800020)  # bltlr, a direct pointer into the read-only report texts
    c.label("resolve_key")
    c.tail(LOOKUP_TEXT)

    rank_rows = c.pc
    c.lwz(5, 3, 4)
    c.li(3, 0)
    c.label("rank_row")
    c.lwz(0, 5, 0)
    c.cmp(0, 0)
    c.e(0x4D820020)  # beqlr
    c.stw(0, 4, 0)
    c.addi(3, 3, 1)
    c.addi(4, 4, 4)
    c.addi(5, 5, 4)
    c.jmp("rank_row")
    reports, _ = intel.archive(recruitment)
    return c.finish() | {ACTIVE: 0} | data | reports, hooks, rank_rows, select_catalog
