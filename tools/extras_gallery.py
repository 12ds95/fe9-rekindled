"""Read-only title gallery for GFEJ01. No persistent unlock bits or new buffers."""

from patch_ppc import PPC, branch

GROUP = "$FE09 - Extras all illustrations"
COUNTS = (46, 64, 53, 11)
TABLE = 0x80298E28
INIT, CONTINUE = 0x801F01C8, 0x801F0230
TITLE, ROW_GATE = 0x801D3274, 0x801D56A4
BUILD_ROW, APPEND = 0x801D666C, 0x801D574C
# Previous / next, confirmation and name drawing. Leave the shared save reader intact.
CHECKS = {
    0x801EF5D8: 0x4BFF0955,
    0x801EF770: 0x4BFF07BD,
    0x801EFA84: 0x4BFF04A9,
    0x801F13D8: 0x4BFEEB55,
}
ORIGINAL = (
    0x38000001,
    0x3C608033,
    0x981E0002,
    0x3883FFF0,
    0x38A00001,
    0xA0040010,
    0x54000739,
    0x41820010,
    0x38000002,
    0x38A00002,
    0x981E0003,
    0xA0040010,
    0x540006F7,
    0x41820014,
    0x7C7E2A14,
    0x38000003,
    0x98030002,
    0x38A50001,
    0xA0040010,
    0x540006B5,
    0x41820014,
    0x7C7E2A14,
    0x38000004,
    0x98030002,
    0x38A50001,
    0x98BE0001,
)


def words(rom):
    original = {INIT + 4 * i: v for i, v in enumerate(ORIGINAL)}
    original.update(CHECKS)
    original.update({TITLE: 0x4800CB45, ROW_GATE: 0x5460063F})
    for a, v in original.items():
        if rom.u32(a) != v:
            raise ValueError(f"Unexpected gallery instruction at {a:#x}")

    c = PPC(INIT, CONTINUE)
    # Native six-byte menu state at +0x20: active, count, four series IDs.
    c.load_address(0, 0x01040102)
    c.stw(0, 30, 0)
    c.li(0, 0x0304)
    c.d(44, 0, 30, 4)
    c.tail(CONTINUE)

    # Use the space freed by the link tests. The file menu already saved LR.
    # A cleared card follows the normal row builder (including the replay hook).
    # Without a clear, build just row 9 before the optional replay row.
    entry = c.pc
    c.e(original[ROW_GATE])
    c.j(0x40820000, "normal")
    c.lbz(4, 31, 0x15)
    c.cmp(4, 0)
    c.j(0x40820000, "normal")
    c.addi(3, 31, 0x7C)
    c.li(5, 9)
    c.call(BUILD_ROW)
    c.li(0, 1)
    c.stb(0, 31, 0x15)
    c.tail(APPEND)
    c.label("normal")
    c.tail(ROW_GATE + 4)
    changes = c.finish()
    changes[ROW_GATE] = branch(ROW_GATE, entry)
    changes[TITLE] = 0x38600001
    changes.update(dict.fromkeys(CHECKS, 0x38600001))
    return {a: (original[a], v) for a, v in changes.items() if original[a] != v}


def add(definitions, enabled, rom):
    changes = words(rom)
    for state, index in (("ON", 1), ("OFF", 0)):
        definitions[f"{GROUP} {state}"] = [
            f"0x{addr:08X}:dword:0x{pair[index]:08X}:0x{pair[1 - index]:08X}"
            for addr, pair in changes.items()
        ]
    enabled.append(GROUP + " ON")
