"""Branch identifiers packed into the three reserved bytes of SUP1."""

VARIANT_TAG = 0xA8
# Pair, support rank (1=C), and the number of consecutive native text resources.
VARIANTS = (
    ("PID_JILL", "PID_MIST", 3, 2),
    ("PID_MAKAROV", "PID_STELLA", 1, 1),
    ("PID_MAKAROV", "PID_STELLA", 3, 1),
    ("PID_MIST", "PID_TIAMAT", 1, 1),
    ("PID_SOTHE", "PID_TOPUCK", 3, 1),
)


def valid_variant_bytes(data):
    if len(data) != 3:
        return False
    if data == bytes(3):
        return True
    tag, packed = data[0], int.from_bytes(data[1:], "big")
    return (
        tag == VARIANT_TAG
        and 0 < packed < 1 << (len(VARIANTS) * 2)
        and all(((packed >> (2 * i)) & 3) != 3 for i in range(len(VARIANTS)))
    )
