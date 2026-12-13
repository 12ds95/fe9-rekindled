"""Build-only Stone half->full extension for experimental half marker.
Separate from release. Native human use and all non-half eligibility unchanged.
"""

import json
import laguz_half_lab as half
from laguz_transform_lab import branch, rom, occupied

REGIONS = [
    (0x80003950, 0x80003960),
    (0x80003B24, 0x80003B40),
    (0x80005064, 0x80005080),
    (0x80005680, 0x800056A0),
]


class Code(half.Code):
    def __init__(self):
        super().__init__()
        self.pc = REGIONS[0][0]

    def room(self):
        if self.pc == REGIONS[self.i][1] - 4:
            self.i += 1
            assert self.i < len(REGIONS), "Stone padding exhausted"
            dst = REGIONS[self.i][0]
            self.words[self.pc] = branch(self.pc, dst)
            self.pc = dst


def build():
    c = Code()
    e = c.emit
    # Existing eligibility has already required SID8. r3 points at unit+1bc.
    c.label("eligible")
    e(0x80A3FFE4)
    e(0x74A04000)
    c.jump(0x41820000, "native_eligible")
    e(0x74A00080)
    c.jump(0x40820000, "native_eligible")  # permanent band remains excluded
    e(0x38600000)
    e(0x4E800020)  # pretend SID9 false for native !beast check
    c.label("native_eligible")
    a = e(0)
    c.words[a] = branch(a, 0x80103538)
    # Full body is already displayed: bypass the native reverse-form animation.
    c.label("animation")
    e(0x800301A0)
    e(0x74004000)
    c.jump(0x41820000, "native_animation")
    e(0x4E800020)
    c.label("native_animation")
    a = e(0)
    c.words[a] = branch(a, 0x801814FC)
    c.label("commit")
    e(0x800301A0)
    e(0x74054000)
    c.jump(0x41820000, "native_commit")
    e(0x54000080)
    e(0x900301A0)
    e(0x38000014)
    e(0x9803019C)
    e(0x4E800020)
    c.label("native_commit")
    a = e(0)
    c.words[a] = branch(a, 0x8003B140)
    words = c.finish()
    hooks = {}
    pre = {}
    for site, n, target in [
        (0x800A49D0, "eligible", 0x80103538),
        (0x800A4984, "animation", 0x801814FC),
        (0x800A4954, "commit", 0x8003B140),
    ]:
        pre[site] = branch(site, target, True)
        assert rom.u32(site) == pre[site]
        hooks[site] = branch(site, c.labels[n], True)
    hw, _, _, _ = half.build()
    active, _ = half.active_build(json.loads((half.ROOT / "docs/laguz-menu-layout.json").read_text()))
    used = (
        occupied()
        | set(hw)
        | {a + i for a, b in active.items() for i in range(0, len(b), 4)}
        | set(range(0x80003E40, 0x80003ECC, 4))
    )
    for a in words:
        assert a not in used and rom.u32(a) == 0 and (a & 255) < 0xAC, hex(a)
    return words, hooks, pre, c.labels
