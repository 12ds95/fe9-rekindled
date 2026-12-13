"""Pass adapters shared by movement-range calculation and UI route rebuilding.

Only verified player callers are hooked. r9 carries the skill predicate while
r7/r8 retain their native routing modes. Clear faction obstruction only during
the solver call; preserve occupancy, terrain, directional edges and budget.
"""

from laguz_status_labels_lab import Code
from laguz_transform_lab import rom

SOLVER = 0x800207C8
ROUTE_SITES = (0x800EEB30, 0x800EEB9C, 0x800EEDA0)
ROUTE_ENTRY = 0x817E2FF0
PLAYER_SITES = {0x800A908C: 29, 0x800A88DC: 30}


def build_unit_adapter(entry, solver_adapter, unit_register, enabled_flag=None):
    """Verified player call sites keep their actor in a nonvolatile register.

    Preserve all six native path arguments, including r7/r8 routing modes. Query the actual actor's SID21; do not reuse another caller's flag.
    """
    assert unit_register in (*PLAYER_SITES.values(), None)
    c = Code(entry, entry + (0xA0 if unit_register is None else 0x80))
    for value in (0x9421FFD0, 0x7C0802A6, 0x90010034):
        c.e(value)
    for r in range(3, 9):
        c.e(0x90010000 | r << 21 | (8 + 4 * (r - 3)))
    if enabled_flag is not None:
        c.e(0x3D200000 | enabled_flag >> 16)
        c.e(0x61290000 | enabled_flag & 65535)
        c.e(0x81290000)
        c.e(0x2C090000)
        c.j(0x41820000, "restore")
    if unit_register is None:
        c.e(0x3C60802F)
        c.e(0x8063D5C8)
        c.e(0x2C030000)
        c.j(0x41820000, "no_actor")
        c.e(0x386301BC)
    else:
        c.e(0x386001BC | unit_register << 16)
    c.e(0x38800015)
    c.call(0x80103538)
    c.e(0x7C691B78)  # mr r9,r3; leave native r8 untouched
    if unit_register is None:
        c.j(0x48000000, "restore")
        c.label("no_actor")
        c.e(0x39200000)
    c.label("restore")
    for r in range(3, 9):
        c.e(0x80010000 | r << 21 | (8 + 4 * (r - 3)))
    c.call(solver_adapter)
    for value in (0x80010034, 0x7C0803A6, 0x38210030, 0x4E800020):
        c.e(value)
    return c.finish()


def build(entry):
    # Native setup confirms the four bytes are exclusively faction obstruction.
    expected = {
        0x80021B50: 0x98034EE4,
        0x80021B54: 0x98034EE5,
        0x80021B58: 0x98034EE6,
        0x80021B5C: 0x98034EE7,
        SOLVER: 0x9421FFE0,
    }
    for address, word in expected.items():
        assert rom.u32(address) == word, hex(address)
    c = Code(entry, entry + 0x100)
    for word in (
        0x9421FFE0,
        0x7C0802A6,
        0x90010024,
        0x93E1001C,
        0x93C10018,
        0x3FE30002,  # addis r31,r3,2
        0x83DF4EE4,  # lwz r30,0x4ee4(r31)
        0x2C090000,
    ):  # cmpwi r9,0 (Pass predicate, not native routing mode)
        c.e(word)
    c.j(0x41820000, "solve")
    c.e(0x38000000)
    c.e(0x901F4EE4)
    c.label("solve")
    c.call(SOLVER)
    for word in (0x93DF4EE4, 0x83C10018, 0x83E1001C, 0x80010024, 0x7C0803A6, 0x38210020, 0x4E800020):
        c.e(word)
    return c.finish()
