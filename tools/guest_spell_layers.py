"""Shared spell layer lookup and scissor writes."""

from patch_ppc import PPC

LAYERS = (
    "EID_K_WIND3",
    "EID_K_WIND3_2D",
    "EID_K_FIRE4",
    "EID_K_FIRE4_2",
    "EID_K_FIRE4_3",
    "EID_K_FIRE4_2D",
)

CODE, CONTROL = 0x817C1000, 0x817CA000
LOOKUP = CONTROL + 0x20
FRAME = 0x80365FEC
MAP_FRAME = 8
BLR, EQ, NE, LT = 0x4E800020, 0x41820000, 0x40820000, 0x41800000
CONTEXT, REFRESH = CODE + 0x180, CODE + 0x2E0


def refresh(*, entry=REFRESH, limit=CODE + 0x620, guarded=False, layers=None, lookup=None):
    layers = LAYERS if layers is None else layers
    code = PPC(entry, limit)
    code.load_address(3, LOOKUP if lookup is None else lookup)
    code.li(0, 0)
    for offset in range(0, len(layers) * 4, 4):
        code.stw(0, 3, offset)
    code.load_address(4, 0x802A4898)
    code.load_address(5, 0x802A4898 + 256 * 0x70)
    code.load_address(6, 0x802804E8)
    code.load_address(7, 0x80292D1C)
    if guarded:
        code.load_address(11, 0x80000000)
        code.load_address(12, 0x817FFF80)

    def valid_pointer(register):
        if guarded:
            code.cmpw(register, 11, unsigned=True)
            code.j(LT, "next")
            code.cmpw(register, 12, unsigned=True)
            code.j(0x40800000, "next")  # bge
        else:
            code.cmp(register, 0)
            code.j(EQ, "next")

    code.label("slot")
    code.lwz(0, 4, 0)
    code.cmpw(0, 6)
    code.j(EQ, "proc")
    code.cmpw(0, 7)
    code.j(NE, "next")
    code.label("proc")
    code.lwz(8, 4, 0x30)
    valid_pointer(8)
    code.lwz(9, 8, 0x5C)
    if guarded:
        valid_pointer(9)
    code.lwz(8, 8, 0x2C)
    valid_pointer(8)
    code.lwz(8, 8, 0)
    valid_pointer(8)
    for i, layer in enumerate(layers):
        next_name = f"layer_{i}"
        name = layer.encode() + b"\0"
        for offset in range(0, len(name), 4):
            part = name[offset : offset + 4]
            code.lwz(0, 8, offset)
            if len(part) != 4:
                code.srwi(0, 0, 8 * (4 - len(part)))
            code.load_address(10, int.from_bytes(part, "big"))
            code.cmpw(0, 10)
            code.j(NE, next_name)
        code.stw(9, 3, i * 4)
        code.jmp("next")
        code.label(next_name)
    code.label("next")
    code.addi(4, 4, 0x70)
    code.cmpw(4, 5)
    code.j(LT, "slot")
    code.e(BLR)
    return code.finish()


def write_scissor(code, first, last):
    code.load_address(8, 0xCC008000)
    code.li(0, 0x61)
    for value in (first, last):
        code.stb(0, 8, 0)
        code.stw(value, 8, 0)
