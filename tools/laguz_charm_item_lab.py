"""Experimental native-table charm record, GFEJ01 only; NOT approved release ID.
Explicit isolated installer only. Preserve unknown fields and pointer identity.
ID120 is region-sensitive: Soldier Band is obtainable in international versions.
"""

import struct

ITEM_ID = 120
RECORD_SIZE = 72
VERSION = "charm-item-lab0"
# Proven compiled-record fields; do not zero adjacent opaque data or pointers.
PRICE = 0x10
USES = 0x18
GROWTH_START = 0x2A
GROWTH_END = 0x32


def record_candidate(original, price=500, uses=5):
    assert len(original) == RECORD_SIZE
    assert struct.unpack_from(">H", original, 0xE)[0] == ITEM_ID
    assert struct.unpack_from(">H", original, PRICE)[0] == 4000
    assert original[USES] == 1
    assert original[GROWTH_START:GROWTH_END] == bytes([5, 0, 0, 0, 0, 0, 5, 0])
    assert 0 < price <= 65535 and 1 <= uses <= 127
    out = bytearray(original)
    struct.pack_into(">H", out, PRICE, price)
    out[USES] = uses
    out[GROWTH_START:GROWTH_END] = bytes(8)
    return bytes(out)
