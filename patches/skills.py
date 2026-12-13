"""GFEJ01 base-menu skill refunds; no inventory tracking or save-format changes."""

ENTRY = 0x80004C00
FLAG = 0x80004F00
TABLE = 0x80004F10
CLEAR = 0x80103664
SITES = (0x801798C8, 0x80179980, 0x80179AD8)
CONVOY = 0x8031E16C
# Native IID indices (1 based). Mastery skills return the shared Occult scroll.
SCROLLS = {
    11: 154,
    12: 183,
    14: 155,
    16: 157,
    17: 158,
    18: 159,
    19: 160,
    22: 161,
    24: 174,
    41: 162,
    42: 163,
    43: 164,
    44: 175,
    46: 166,
    50: 178,
    52: 165,
    55: 167,
    59: 168,
    61: 169,
    62: 170,
    63: 171,
    65: 172,
    69: 173,
    72: 180,
    75: 179,
    81: 181,
    82: 182,
}
MASTERY = (15, 45, 47, 48, 49, 51, 53, 56, 57, 67, 70, 73, 74, 76, 90)
SCROLLS.update({sid: 156 for sid in MASTERY})


def branch(a, b, link=False):
    return 0x48000000 | ((b - a) & 0x3FFFFFC) | int(link)


def build(extra_scrolls=None, skill_count=97):
    assert type(skill_count) is int and 97 <= skill_count <= 101
    assert skill_count <= 100 or (extra_scrolls and 100 in extra_scrolls)
    # Extension mappings are build-time opt-in and must not mutate native data.
    # A missing/failed extended item initializer must leave the skill installed.
    mapping = dict(SCROLLS)
    if extra_scrolls:
        assert not mapping.keys() & extra_scrolls.keys()
        assert all(
            type(sid) is int and 0 < sid < skill_count and type(iid) is int and 0 < iid < 256
            for sid, iid in extra_scrolls.items()
        )
        mapping.update(extra_scrolls)
    w = []
    labels = {}
    fix = []

    def emit(x):
        w.append(x)

    def label(n):
        labels[n] = ENTRY + 4 * len(w)

    def jump(op, n):
        fix.append((len(w), op, n))
        emit(0)

    def d(op, t, a, imm):
        emit((op << 26) | (t << 21) | (a << 16) | (imm & 65535))

    # Only CR0 and volatile GPRs change; no nested calls, stack, LR, or FP use.
    d(15, 12, 0, 0x8000)
    d(32, 0, 12, FLAG & 65535)
    d(11, 0, 0, 0)
    jump(0x41820000, "vanilla")
    d(10, 0, 4, skill_count)
    jump(0x40800000, "done")
    d(14, 12, 12, TABLE & 65535)
    emit(0x7D0C20AE)  # lbzx r8,r12,r4 (IID)
    d(11, 0, 8, 0)
    jump(0x41820000, "done")  # no known scroll: retain skill
    if extra_scrolls:
        d(32, 0, 13, -0x7BC0)  # actual successfully published ItemData count
        emit(0x7C080040)  # cmplw r8,r0
        jump(0x41810000, "done")  # never refund a pointer beyond the registered table
    emit(0x5485D97E)  # srwi r5,r4,5
    emit(0x54A5103A)  # slwi r5,r5,2
    emit(0x7CA32A14)  # add r5,r3,r5
    emit(0x548606FE)  # clrlwi r6,r4,27
    d(14, 0, 0, 1)
    emit(0x7C063030)  # slw r6,r0,r6
    d(32, 7, 5, 0)
    emit(0x7CE03039)  # and. r0,r7,r6
    jump(0x41820000, "done")  # animation/cleanup cannot refund twice
    # Resolve the item from the current loaded data table, not a heap address.
    d(32, 12, 13, -0x7BBC)
    d(11, 0, 12, 0)
    jump(0x41820000, "done")
    d(14, 8, 8, -1)
    d(7, 8, 8, 0x48)
    emit(0x7D0C4214)  # add r8,r12,r8
    d(15, 9, 0, 0x8032)
    d(14, 9, 9, -0x1E94)
    d(14, 10, 0, 200)
    label("scan")
    d(32, 0, 9, 0)
    d(11, 0, 0, 0)
    jump(0x41820000, "found")
    d(14, 9, 9, 8)
    d(13, 10, 10, -1)
    jump(0x40820000, "scan")
    jump(0x48000000, "done")  # full convoy: no deletion or replacement
    label("found")
    d(15, 0, 0, 0x0100)
    d(36, 0, 9, 4)  # exactly one use; clear flags/padding
    d(36, 8, 9, 0)
    emit(0x7CE73078)  # andc r7,r7,r6
    d(36, 7, 5, 0)  # commit deletion only after scroll exists
    label("done")
    emit(0x4E800020)
    label("vanilla")
    emit(branch(ENTRY + 4 * len(w), CLEAR))
    for i, op, n in fix:
        delta = labels[n] - (ENTRY + 4 * i)
        w[i] = op | (delta & (0x3FFFFFC if op == 0x48000000 else 0xFFFC))
    assert ENTRY + len(w) * 4 < FLAG
    out = {ENTRY + i * 4: v for i, v in enumerate(w)}
    table_size = max(100, (skill_count + 3) & ~3)
    data = bytes(mapping.get(i, 0) for i in range(table_size))
    out.update({TABLE + i: int.from_bytes(data[i : i + 4], "big") for i in range(0, table_size, 4)})
    out.update({a: branch(a, ENTRY, True) for a in SITES})
    return out
