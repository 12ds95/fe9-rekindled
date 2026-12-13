"""One point of max HP on otherwise empty native level-ups."""

from laguz_status_labels_lab import Code
from laguz_transform_lab import branch, rom

FLAG = 0x80003EA4
MAX_BASE_HP = 0x8003A948
GROWTH_SITES = {
    0x80033A80: (0x817E1A60, 29),  # Random growth
    0x80034158: (0x817E1AE0, 30),  # Fixed growth
}


def build():
    words, hooks, preimages = {}, {}, {}
    assert rom.u32(FLAG) == 0
    for site, (entry, unit_reg) in GROWTH_SITES.items():
        # Native caps are already applied; level-up events are emitted next.
        hp_delta_load = 0x88A002D7 | (unit_reg << 16)
        assert rom.u32(site) == hp_delta_load
        assert rom.u32(site - 4) == 0x980002DE | (unit_reg << 16)
        assert rom.u32(site + 4) == 0x7CA00775  # extsb. r0,r5
        code = Code(entry, entry + 0x80)
        code.e(0x3D808000)
        code.e(0x818C3EA4)
        code.e(0x2C0C0001)
        code.j(0x40820000, "resume")
        code.e(hp_delta_load)
        code.e(0x800002D8 | (unit_reg << 16))  # four aligned delta bytes
        code.e(0x808002DC | (unit_reg << 16))  # three delta bytes + unrelated byte
        code.e(0x5484002E)  # clear the unrelated low byte
        code.e(0x7C002378)  # or r0,r0,r4
        code.e(0x7C002B79)  # or. r0,r0,r5
        code.j(0x40820000, "resume")
        code.e(0x38600000 | (unit_reg << 16))  # addi r3,unit,0
        code.call(MAX_BASE_HP)
        code.e(0x8080018C | (unit_reg << 16))
        code.e(0x8804004C)  # class HP cap
        code.e(0x7C030000)  # cmpw r3,r0
        code.j(0x40800000, "resume")
        code.e(0x38000001)
        code.e(0x980002D7 | (unit_reg << 16))
        code.label("resume")
        code.e(hp_delta_load)
        code.e(branch(code.pc, site + 4))
        words.update(code.finish())
        hooks[site] = branch(site, entry)
        preimages[site] = hp_delta_load
    return words, hooks, preimages
