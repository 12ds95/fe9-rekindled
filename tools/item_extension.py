"""Explicit isolated debug cold-boot probe; no inventory or save writes.
Run only while stopped at native pool-init epilogue800c32e0, before ItemData.
Uses verified fresh16KB reservation. Incompatible with charm-loader labs1-5.
"""

from laguz_transform_lab import branch, rom
from laguz_item_extension_probe import build as allocation
from laguz_item_extension_init_probe import build as initialize

BASE, END = 0x817E2440, 0x817E6440
WRAPPER, INIT, DATA, RESULT = BASE + 0x80, BASE + 0x100, BASE + 0x800, BASE + 0x900
POST_SITE = 0x80019D78


def build(
    *,
    allocation_base=BASE,
    wrapper=WRAPPER,
    initializer=INIT,
    data=DATA,
    result=RESULT,
    after_init=None,
    allocation_count=190,
    extra_initializer=None,
):
    words, hooks = allocation(allocation_base, count=allocation_count)
    code, raw, ptrs = initialize(initializer, data, allocation_count=allocation_count)
    assert not set(words) & set(code)
    words.update(code)
    seq = [
        0x9421FFE0,
        0x7C0802A6,
        0x90010024,
        0x90610008,
        0x9081000C,
        branch(wrapper + 20, initializer, True),
    ]
    initializers = (
        extra_initializer
        if isinstance(extra_initializer, (tuple, list))
        else ([] if extra_initializer is None else [extra_initializer])
    )
    for extra_initializer in initializers:
        seq += [0x2C030001, 0x40820008, branch(wrapper + len(seq) * 4 + 8, extra_initializer, True)]
    seq += [0x3C800000 | (result >> 16), 0x60840000 | (result & 65535), 0x90640000]
    if after_init is not None:
        seq.append(branch(wrapper + len(seq) * 4, after_init, True))
    seq += [0x80610008, 0x8081000C, 0x80010024, 0x7C0803A6, 0x38210020, 0x80010024]
    seq.append(branch(wrapper + len(seq) * 4, POST_SITE + 4))
    extra = {wrapper + i * 4: v for i, v in enumerate(seq)}
    extra.update({data + i: int.from_bytes(raw[i : i + 4], "big") for i in range(0, len(raw), 4)})
    assert not set(words) & set(extra)
    words.update(extra)
    assert all(BASE <= a < END for a in words) and result not in words
    assert rom.u32(POST_SITE) == 0x80010024
    hooks[POST_SITE] = branch(POST_SITE, wrapper)
    return words, hooks, ptrs
