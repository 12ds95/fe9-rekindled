"""GFEJ01: player human Laguz wait at full gauge; AI keeps native auto-form.

Intercept only the upper-clamp transition return, after native royal/band
exclusions. Never touch the lower-clamp automatic untransform return.
Not enabled by the release builder yet: used by isolated C/D experiments.
"""

ENTRY = 0x80003B78
SITES = (0x8003B304, 0x8003B3E0)
ORIGINAL = 0x38600001


def branch(a, b, link=False):
    assert (b - a) % 4 == 0 and -0x2000000 <= b - a < 0x2000000
    return 0x48000000 | ((b - a) & 0x3FFFFFC) | int(link)


def build():
    # SID9 is bit9 of unit+1bc, verified native80103538/80103594.
    # r0 holds the clamp value20 and must survive. r4/CR are volatile.
    words = [
        0x38600001,
        0x809F01BC,
        0x70840200,
        0x40820020,
        0x809F0190,
        0x28040000,
        0x41820014,
        0x88840008,
        0x2C040000,
        0x40820008,
        0x38600000,
        0x4E800020,
    ]
    return {ENTRY + 4 * i: w for i, w in enumerate(words)}


def hooks(enabled=True):
    return {a: branch(a, ENTRY, True) if enabled else ORIGINAL for a in SITES}


def preimages():
    return {**{a: 0 for a in build()}, **{a: ORIGINAL for a in SITES}}
