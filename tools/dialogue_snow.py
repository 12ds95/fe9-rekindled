"""Widen the native S2D dialogue snow field in place, with no new processes."""

from patch_ppc import PPC

GROUP = "$FE09 - Dialogue widescreen snow"
LEFT, RIGHT = -102, 710
WIDTH = RIGHT - LEFT
# Each S2D process updates three particles in separate copies of the draw loop.
WRAP = (0x801FA3B0, 0x801FA508, 0x801FA660)
SPAWN = (
    (0x801F9EB0, 28, 607, 0x801F9EF0, (0x7C1B1816, 0x5400463E, 0x7C00E1D6, 0x7C001850)),
    (0x801FA080, 30, 608, 0x801FA0C8,
     (0x7C9D1816, 0x7C041850, 0x5400F87E, 0x7C002214, 0x54003E7E, 0x7C00F1D6, 0x7C001850)),
)


def words(rom):
    changes = {}

    def replace(site, old, new):
        if rom.u32(site) != old or site in changes:
            raise ValueError(f"Unexpected S2D instruction at {site:#x}")
        if old != new:
            changes[site] = (old, new)

    for load, reg, native, start, sequence in SPAWN:
        lis = 0x3C000000 | (reg << 21)
        replace(load, lis | native, lis | WIDTH)
        # Replace the compiler's two constant-divisor sequences. Use unsigned
        # remainder in 16.16 units. r4 is volatile and dead before the next RNG call.
        end = start + 4 * len(sequence)
        code = PPC(start, end)
        code.x(459, 0, 3, reg)  # divwu r0,r3,width
        code.x(235, 4, 0, reg)  # mullw r4,r0,width
        code.x(40, 4, 4, 3)     # subf r4,r4,r3
        code.d(15, 0, 4, LEFT)  # addis r0,r4,left
        while code.pc < end:
            code.e(0x60000000)
        for address, old in zip(range(start, end, 4), sequence, strict=True):
            replace(address, old, code.words[address])
    for start in WRAP:
        for offset, old, new in ((0, -8, LEFT-8), (44, 608, RIGHT),
                                 (56, 609, RIGHT+1), (68, -7, LEFT-7)):
            replace(start + offset, 0x3C000000 | (old & 65535), 0x3C000000 | (new & 65535))
    return dict(sorted(changes.items()))


def add(definitions, enabled, rom):
    changes = words(rom)
    for state, index in (("ON", 1), ("OFF", 0)):
        definitions[f"{GROUP} {state}"] = [
            f"0x{addr:08X}:dword:0x{pair[index]:08X}:0x{pair[1-index]:08X}"
            for addr, pair in changes.items()
        ]
    enabled.append(GROUP + " ON")
