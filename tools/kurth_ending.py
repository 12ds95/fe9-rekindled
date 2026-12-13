"""FE09 individual war record. Keep the original list, sorting and rank sprites."""

from functools import lru_cache
import struct

from laguz_transform_lab import rom
from patch_ppc import PPC, branch

# Lower end of the cold-boot reservation. No overlap with Lab41 mesh operations.
BASE = 0x81695000
RECT, PART, KEY = BASE + 0x200, BASE + 0x218, BASE + 0x250
TPL = BASE + 0x400
LIMIT = 0x816AE000
NAME = b"RID_END_KURTHNAGA\0"
PREIMAGES = {
    0x801F5180: 0x4BF1177D,  # top five prefetch
    0x801F5F9C: 0x4BF10B39,  # individual rank sprite
    0x80107938: 0x4BF05961,  # rect lookup during sprite creation
    0x801084F0: 0x4BF65B35,  # release file-backed texture
}


def glyph_block(source, paper):
    """Composite white type and black shadow without copying the donor paper."""
    from black_dragon_beast_shape import cmpr_fit, cmpr_palette

    def pixels(block):
        a, b, indices = struct.unpack(">HHI", block)
        palette = cmpr_palette(a, b)
        return [palette[(indices >> shift) & 3] for shift in range(30, -1, -2)]

    # The four donors have ochre panels. Their green channel ranges around
    # 115-125. Neutral antialiasing belongs to the type, not the paper grain.
    out = pixels(paper)
    changed = False
    for i, color in enumerate(pixels(source)):
        if color is None:
            continue
        r, g, b = color
        if 92 <= g * 255 <= 146 and r - b > 0.08:
            continue
        out[i] = color
        changed = True
    return cmpr_fit(out, True) if changed else paper


def native_label(data):
    """Use native クルトナーガ strokes and shadow over one continuous panel."""
    from laguz_item_reference_audit import files
    from rom_patch import Gcz

    disc = Gcz(rom.WIDE)
    try:
        index = {path: (off, size) for path, off, size in files(disc)}
        cards = {}
        for name in ("ike", "largo", "gatrie", "ena"):
            src = disc.read(*index[f"ending/{name}.tpl"])
            if len(src) != len(data) or struct.unpack_from(">HHII", src, 20) != (376, 528, 14, 64):
                raise ValueError(f"Unexpected name tiles in {name}")
            cards[name] = src
    finally:
        disc.f.close()

    def tile(x, y):
        return 64 + (y // 8 * 66 + x // 8) * 32 + ((y % 8) // 4 * 2 + (x % 8) // 4) * 8

    # Keep the native 30px advance within the CMPR block grid. Transparent
    # outer tiles also retain the irregular edge of the original parchment.
    for y in range(0, 376, 4):
        for x in range(0, 528, 4):
            if 272 <= x < 500 and 32 <= y < 116:
                off = tile(x, y)
                data[off : off + 8] = cards["gatrie" if x < 320 else "ike"][off : off + 8]
            if x < 8 or x >= 520 or y < 8 or y >= 368:
                off = tile(x, y)
                data[off : off + 8] = cards["ena"][off : off + 8]
    # Source x, destination x, width. Replace Ike's lettering with blank
    # paper from the same columns, preserving the left-to-right gradient.
    spans = [
        ("ike", 400, 296, 28),
        ("largo", 372, 328, 28),
        ("gatrie", 356, 356, 28),
        ("ena", 388, 388, 28),
        ("gatrie", 416, 416, 28),
        ("gatrie", 328, 448, 28),
    ]
    for y in range(64, 104, 4):
        for x in range(336, 440, 4):
            dest, source = tile(x, y), tile(x, y + 44)
            data[dest : dest + 8] = cards["ike"][source : source + 8]
        for card, sx, dx, width in spans:
            for i in range(0, width, 4):
                dest, source = tile(dx + i, y), tile(sx + i, y)
                data[dest : dest + 8] = glyph_block(cards[card][source : source + 8], data[dest : dest + 8])


@lru_cache(maxsize=1)
def texture():
    """Encode the FE09 portrait on the original paper with the native name."""
    from black_dragon_beast_shape import cmpr_fit
    from kurth_card_cv import compose_fe09

    card = compose_fe09()
    if card.size != (528, 376):
        raise ValueError("Unexpected rank texture dimensions")
    pixels = card.load()
    data = bytearray(64)
    struct.pack_into(
        ">5IHH7I", data, 0, 0x0020AF30, 1, TPL + 12, TPL + 20, 0, 376, 528, 14, TPL + 64, 0, 0, 1, 1, 0
    )
    data[55] = 1
    for y in range(0, 376, 8):
        for x in range(0, 528, 8):
            for dx, dy in ((0, 0), (4, 0), (0, 4), (4, 4)):
                block = []
                for i in range(16):
                    r, g, b, a = pixels[x + dx + i % 4, y + dy + i // 4]
                    block.append((r / 255, g / 255, b / 255) if a >= 128 else None)
                data.extend(
                    cmpr_fit(block, None not in block) if any(block) else bytes.fromhex("00000000ffffffff")
                )
    assert len(data) == 99328 and TPL + len(data) <= LIMIT
    native_label(data)
    return bytes(data)


def build():
    words, hooks = {}, {}
    for site, expected in PREIMAGES.items():
        assert rom.u32(site) == expected

    def store(address, data):
        for i, (v,) in enumerate(struct.iter_unpack(">I", data)):
            assert BASE <= address + i * 4 < LIMIT and address + i * 4 not in words
            words[address + i * 4] = v

    # One native type 1 rect element. Static TPL is already loaded. The engine
    # writes the vtable and coordinates here, never to another character's rect.
    store(KEY, NAME.ljust(20, b"\0"))
    store(RECT, struct.pack(">6I", KEY, 0x0100005A, 0, 0, 0, PART))
    store(
        PART, struct.pack(">9I", 0x01000000, 0, KEY, TPL, 0x800000FF, 0x00280024, 0x00280024, 0, 0x02100178)
    )
    store(TPL, texture())
    c = PPC(BASE, RECT)
    for site, native in ((0x801F5180, 0x801068FC), (0x801F5F9C, 0x80106AD4)):
        hooks[site] = branch(site, c.pc, True)
        other = str(site)
        for offset in range(0, len(NAME), 2):
            c.lhz(11, 3, offset)
            c.cmp(11, int.from_bytes(NAME[offset : offset + 2], "big"))
            c.j(0x40820000, other)
        if site == 0x801F5180:
            c.e(0x4E800020)  # no disc request
        else:
            c.load_address(3, RECT)
        c.label(other)
        c.tail(native)
    hooks[0x80107938] = branch(0x80107938, c.pc, True)
    c.load_address(11, RECT)
    c.cmpw(3, 11)
    c.j(0x40820000, "lookup")
    # A previous visit may have cleared the loaded bit.
    c.li(11, 0x80)
    c.load_address(12, PART)
    c.stb(11, 12, 0x10)
    c.e(0x4E800020)
    c.label("lookup")
    c.tail(0x8000D298)
    hooks[0x801084F0] = branch(0x801084F0, c.pc, True)
    c.load_address(11, PART + 12)
    c.cmpw(3, 11)
    c.j(0x40820000, "release")
    c.e(0x4E800020)  # static data does not belong to the file cache
    c.label("release")
    c.tail(0x8006E024)
    words.update(c.finish())
    return words, hooks, PREIMAGES.copy()
