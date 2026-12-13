"""Increase native JobData skill capacity for Beorc and Laguz jobs."""

import struct

from build import branch


SITE = 0x8001A274
ENTRY = 0x800035B0
TABLE = 0x80003E80
ORIGINAL = 0x981E0040

# One-based GFEJ01 JobData indices. Parallel weapon, gender and enemy variants
# use the same tier. Civilian and dummy jobs retain the native capacity.
BASE_JOBS = (1, 4, 5, 8, 9, 12, 14, 16, *range(18, 26), 36, 39, 40, *range(44, 52), 66, 69, 71, 74)
PROMOTED_JOBS = (
    2,
    3,
    6,
    7,
    10,
    11,
    13,
    15,
    17,
    *range(26, 36),
    37,
    38,
    41,
    42,
    43,
    *range(52, 66),
    67,
    68,
    70,
    72,
    73,
    75,
    106,
    107,
    109,
    110,
    115,
)
# Human and transformed forms, including bird kings. White herons keep 40 CP.
LAGUZ_BONUS_JOBS = (*range(76, 87), *range(89, 100), 111, 112, 113, 114)
FULL_BONUS_JOBS = PROMOTED_JOBS + LAGUZ_BONUS_JOBS


def build(rom):
    assert rom.u32(SITE) == ORIGINAL
    assert rom.u32(SITE - 4) == 0x881F0004  # load native capacity from the data blob
    assert rom.u32(0x80019E40) == 0xB01E0038  # record ID is loop index r29 + 1
    jobs = BASE_JOBS + FULL_BONUS_JOBS
    assert len(set(jobs)) == len(jobs)
    # Four base-4 digits per byte: 0 = unchanged, 1 = +5, 2 = +10.
    tiers = bytearray(32)
    for ids, tier in ((BASE_JOBS, 1), (FULL_BONUS_JOBS, 2)):
        for job_id in ids:
            index = job_id - 1
            tiers[index // 4] |= tier << (2 * (index % 4))
    code = (
        0x3D808000,  # lis r12,0x8000
        0x618C0000 | (TABLE & 0xFFFF),
        0x57ABF0BE,  # srwi r11,r29,2
        0x7D8C58AE,  # lbzx r12,r12,r11
        0x57AB0F7C,  # rlwinm r11,r29,1,29,30 (packed digit shift)
        0x7D8C5C30,  # srw r12,r12,r11
        0x558C07BE,  # clrlwi r12,r12,30
        0x1D8C0005,  # mulli r12,r12,5
        0x7C006214,  # add r0,r0,r12
        ORIGINAL,
        branch(ENTRY + 40, SITE + 4),
    )
    assert ENTRY + len(code) * 4 == 0x800035DC
    words = {ENTRY + i * 4: word for i, word in enumerate(code)}
    words.update({TABLE + i * 4: word for i, (word,) in enumerate(struct.iter_unpack(">I", tiers))})
    assert max(words) < 0x80003EA4 and all(rom.u32(address) == 0 for address in words)
    return words | {SITE: branch(SITE, ENTRY)}, {SITE: ORIGINAL}
