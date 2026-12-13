"""Allow three native skill books to be learned by any otherwise eligible unit."""

from laguz_status_labels_lab import Code
from laguz_transform_lab import branch, rom

SITE = 0x801032CC
ENTRY = 0x817E1A00
FLAG = 0x80003EA8
SKILL_IDS = (11, 12, 75)  # Elite, Renewal, Blossom


def build():
    preimage = 0x3BA00000  # li r29,0: no match in the native allowlist yet
    assert rom.u32(SITE) == preimage
    assert rom.u32(SITE - 16) == 0x7C1E0000  # cmpw r30,r0: required items
    assert rom.u32(0x8010331C) == 0x3BA00001  # li r29,1: native unrestricted path
    assert rom.u32(FLAG) == 0
    code = Code(ENTRY, ENTRY + 0x60)
    code.e(0x3D808000)  # lis r12,0x8000
    code.e(0x818C3EA8)  # lwz r12,FLAG@l(r12)
    code.e(0x2C0C0001)  # cmpwi r12,1
    code.j(0x40820000, "native")
    code.e(0x881B0018)  # lbz r0,skill_id(r27)
    for skill_id in SKILL_IDS:
        code.e(0x28000000 | skill_id)
        code.j(0x41820000, "eligible")
    code.label("native")
    code.e(preimage)
    code.e(branch(code.pc, SITE + 4))
    code.label("eligible")
    code.e(branch(code.pc, 0x8010331C))
    return code.finish(), {SITE: branch(SITE, ENTRY)}, {SITE: preimage}
