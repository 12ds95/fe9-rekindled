"""Build-only personal-ring native steal gates.
Original generic-item eligibility remains untouched. Trading/storage/discard
flags live in the personal ItemData record; their UI paths need own validation.
"""

from laguz_status_labels_lab import Code
from laguz_transform_lab import rom, branch

SITES = {0x8003CD6C: 0, 0x8003CE50: 2}


def build(entry, personal_id=192):
    c = Code(entry, entry + 0x100)
    hooks = {}
    pre = {}
    for site, result in SITES.items():
        assert rom.u32(site) == 0x9421FFE0
        hooks[site] = branch(site, c.pc)
        pre[site] = rom.u32(site)
        c.e(0x80040000)
        c.e(0x28000000)
        c.j(0x41820000, f"native{site}")
        c.e(0x7C0B0378)  # mr r11,r0: only volatile scratch; input r3/r4 intact
        c.e(0xA00B000E)
        c.e(0x28000000 | personal_id)
        c.j(0x40820000, f"native{site}")
        c.e(0x38600000 | result)
        c.e(0x4E800020)
        c.label(f"native{site}")
        c.e(rom.u32(site))
        c.e(branch(c.pc, site + 4))
    return c.finish(), hooks, pre
