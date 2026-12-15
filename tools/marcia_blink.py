"""Shape Marcia's closed lash on both CN palettes and cover the static iris."""

from patch_ppc import PPC, branch

GROUP = "$FE09 - Marcia blink"
# Padding between the terminating NUL of an error message and the next
# aligned constant group. Never borrow the input bridge or the loader arena.
START = 0x802715C0
END = 0x80271600
# First word of the third CI8 tile row, unique among all 4347 Face images.
SMALL, LARGE = 0xA1AF8A8E, 0x91957D75
SITES = ((0x8007941C, 0x80079420, 30), (0x8007A02C, 0x8007A034, 29))
FLIP = 0x540007FF

# Two bottom CI8 scanlines. Only the first 12 pixels can intersect the lash.
# Tiled 8x4 ordering means that the last four columns use a second GX block.
OFFSETS = (208, 212, 216, 220, 240, 248)
LASH = {
    SMALL: (0xF2C9B7C5, 0xBBBBC5C7, 0xB7C9FCFC, 0xCACAFCFC, 0x04D0BBA4, 0x04C4C5AB),
    LARGE: (0xFA02A39D, 0x9D9DA6A8, 0xA39C6969, 0xABAA6969, 0x06C29D94, 0x06A3A694),
}
# Verified zero alignment tails in the DOL, outside the RPC bridge and heap.
DATA = (0x80272E38, 0x802622F8)
SELECT = 0x80273B28
COPY = (0x8027D728, 0x8027DF48, 0x800055EC)


def eyelash(done):
    image = {}
    for i, sig in enumerate((SMALL, LARGE)):
        for j, value in enumerate(LASH[sig]):
            image[DATA[i] + 4 * j] = value
        addr = SELECT + 12 * i
        c = PPC(addr, addr + 12)
        c.load_address(10, DATA[i])
        c.tail(COPY[0])
        image.update(c.finish())
    # Keep r3, LR and the mirror bit intact. The texture already belongs to
    # the running game. Repeating the draw writes exactly the same six words.
    for i, start in enumerate(COPY):
        c = PPC(start, start + (20 if i == 2 else 24))
        if i == 0:
            c.li(12, 18)
        for j in (2 * i, 2 * i + 1):
            c.lwz(11, 10, j * 4)
            c.stw(11, 9, OFFSETS[j])
        c.tail(COPY[i + 1] if i < 2 else done)
        image.update(c.finish())
    return image


def words(rom):
    # Both non-leaf eye renderers have saved LR. r9-r12 are dead here.
    # Read the GX bytes only after checking that this is a 16x16 tile.
    c = PPC(START, END)
    c.lwz(12, 3, 0)
    c.d(27, 12, 11, 16)  # xoris r11,r12,16
    c.d(10, 0, 11, 16)
    c.srwi(12, 12, 16)
    c.j(0x40820000, "done")
    c.lwz(9, 3, 8)
    c.lwz(11, 9, 128)
    for sig in (SMALL, LARGE):
        c.d(27, 11, 10, sig >> 16)
        c.d(10, 0, 10, sig & 0xFFFF)
        if sig == SMALL:
            c.e(0x41820000 | (SELECT - c.pc))
        else:
            c.j(0x40820000, "done")
    c.tail(SELECT + 12)
    c.label("done")
    c.e(FLIP)  # reconstruct the caller's mirror condition
    c.e(0x4E800020)
    changes = {a: (0, v) for a, v in c.finish().items()}
    changes.update({a: (0, v) for a, v in eyelash(c.labels["done"]).items()})
    for site, load, reg in SITES:
        changes[site] = (FLIP, branch(site, START, True))
        changes[load] = (0xA0030000 | (reg << 21), 0x7D806378 | (reg << 16))
    # S2D draws at the same depth can be batched behind the static base.
    # Advance the closed eye only. Keep UVs at the source tile height.
    z = PPC(0x80273FA0, 0x80273FD0)
    z.cmp(30, 18)
    z.j(0x41820000, "advance")
    z.jmp("normal")
    other = z.pc
    z.cmp(29, 18)
    z.j(0x40820000, "normal")
    z.label("advance")
    z.lwz(3, 13, -0x7C60)
    z.d(48, 0, 3, 0x28)
    z.d(48, 1, 2, -0x7EA0)
    z.e(0xEC00082A)
    z.d(52, 0, 3, 0x28)
    z.label("normal")
    z.tail(0x8000A218)
    changes.update({a: (0, v) for a, v in z.finish().items()})
    for site, entry in [(0x80079490, 0x80273FA0), (0x8007A05C, other)]:
        changes[site] = (branch(site, 0x8000A218, True), branch(site, entry, True))
    for entry, reg, calls in [
        (0x80261B48, 30, (0x80079558, 0x8007960C)),
        (0x80261B70, 29, (0x8007A140, 0x8007A210)),
    ]:
        uv = PPC(entry, entry + 16)
        uv.cmp(reg, 18)
        uv.j(0x40820000, "draw")
        uv.d(48, 4, 2, -0x7F94)
        uv.label("draw")
        uv.tail(0x80007818)
        changes.update({a: (0, v) for a, v in uv.finish().items()})
        for site in calls:
            changes[site] = (branch(site, 0x80007818, True), branch(site, entry, True))
    for a, (old, _) in changes.items():
        if rom.u32(a) != old:
            raise ValueError(f"Unexpected Marcia draw preimage at {a:#x}")
    return changes


def add(definitions, enabled, rom):
    changes = words(rom)
    for state, index in (("ON", 1), ("OFF", 0)):
        definitions[f"{GROUP} {state}"] = [
            f"0x{addr:08X}:dword:0x{pair[index]:08X}:0x{pair[1 - index]:08X}"
            for addr, pair in changes.items()
        ]
    enabled.append(GROUP + " ON")
