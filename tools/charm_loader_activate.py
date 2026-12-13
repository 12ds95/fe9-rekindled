"""Build-only native activation stage. Not callable until an external bootstrap
has authenticated this stage AND its tables. No runtime hook or INI is emitted.
Checks every payload/dependency word before publishing any charm hook.
Volatile r3-r12/CR0 may change; r12 holds LR across the leaf item converter.
"""

from build_charm_payload import build as payload
from half_shift_menu import candidate as half
from laguz_charm_item_init_lab import build as item
from charm_loader_seed import BASE, END, ARENA_HI, POOL_HI
from laguz_charm_consumable_lab import build_runtime
from laguz_transform_lab import branch

ENTRY = 0x817E3600
VERIFY = 0x817E3700


def build(localized=False, status_labels=False, charm_text=False, charm_icon=False):
    p = payload()
    code = {int(a, 16): int(v, 16) for a, v in p["code"].items()}
    dependencies = half(True, localized=localized)
    dependencies.pop(0x80005060)
    iw, ih = item()
    dependencies.update(iw)
    dependencies.update(ih)
    dependencies.update({ARENA_HI: BASE, POOL_HI: BASE, 0x80005060: 0})
    assert not set(code) & set(dependencies)
    checks = sorted({**code, **dependencies}.items())
    hooks = [(int(a, 16), int(p["preimages"][a], 16), int(v, 16)) for a, v in p["hooks"].items()]
    status_code = {}
    if status_labels:
        from laguz_status_labels_lab import build as status_build

        status_code, status_hooks, status_pre = status_build()
        assert not set(status_hooks) & {a for a, _, _ in hooks}
        hooks.extend((a, status_pre[a], v) for a, v in sorted(status_hooks.items()))
    if charm_text:
        assert localized and status_labels, "Text candidate requires the current localized status loader"
        from laguz_charm_text_lab import build as text_build

        text_code, text_hooks, text_pre = text_build()
        assert not set(text_code) & set(status_code)
        assert not set(text_hooks) & {a for a, _, _ in hooks}
        status_code.update(text_code)
        hooks.extend((a, text_pre[a], v) for a, v in sorted(text_hooks.items()))
    if charm_icon:
        assert charm_text, "Icon candidate requires Chinese text loader"
        from laguz_charm_icon_lab import build as icon_build

        icon_code = icon_build()
        assert not set(icon_code) & set(status_code)
        status_code.update(icon_code)
    hooktable = VERIFY + len(checks) * 8
    conversion = hooktable + len(hooks) * 12
    converter = build_runtime(conversion, END - 4, charm_icon=charm_icon)
    words = {}
    labels = {}
    fix = []
    pc = ENTRY

    def e(w):
        nonlocal pc
        words[pc] = w
        pc += 4

    def label(n):
        labels[n] = pc

    def j(op, n):
        fix.append((pc, op, n))
        e(0)

    def const(r, v):
        e(0x3C000000 | (r << 21) | (v >> 16))
        e(0x60000000 | (r << 21) | (r << 16) | (v & 65535))

    const(4, VERIFY)
    e(0x38A00000 | len(checks))
    label("verify")
    e(0x81240000)
    e(0x81440004)
    e(0x81690000)
    e(0x7C0B5000)
    j(0x40820000, "fail")
    e(0x38840008)
    e(0x34A5FFFF)
    j(0x40820000, "verify")
    const(4, hooktable)
    e(0x38A00000 | len(hooks))
    label("preimages")
    e(0x81240000)
    e(0x81440004)
    e(0x81690000)
    e(0x7C0B5000)
    j(0x41820000, "next")
    e(0x81440008)
    e(0x7C0B5000)
    j(0x40820000, "fail")
    label("next")
    e(0x3884000C)
    e(0x34A5FFFF)
    j(0x40820000, "preimages")
    # All hook preimages were checked. Convert item before publishing any hook.
    e(0x7D8802A6)
    e(branch(pc, conversion, True))
    e(0x7D8803A6)
    e(0x2C030001)
    j(0x40820000, "fail")
    const(4, hooktable)
    e(0x38A00000 | len(hooks))
    label("install")
    e(0x81240000)
    e(0x81440008)
    e(0x81690000)
    e(0x7C0B5000)
    j(0x41820000, "installed")
    e(0x91490000)
    # Publish each code/data word with native PPC cache coherency operations.
    e(0x7C00486C)
    e(0x7C0004AC)
    e(0x7C004FAC)
    label("installed")
    e(0x3884000C)
    e(0x34A5FFFF)
    j(0x40820000, "install")
    e(0x7C0004AC)
    e(0x4C00012C)
    e(0x38600001)
    const(4, END - 4)
    e(0x90640000)
    e(0x4E800020)
    label("fail")
    e(0x38600000)
    e(0x4E800020)
    for a, op, n in fix:
        words[a] = op | ((labels[n] - a) & 0xFFFC)
    assert max(words) < VERIFY
    data = {}
    for i, (a, v) in enumerate(checks):
        data[VERIFY + i * 8] = a
        data[VERIFY + i * 8 + 4] = v
    for i, (a, old, new) in enumerate(hooks):
        for off, v in enumerate((a, old, new)):
            data[hooktable + i * 12 + off * 4] = v
    assert not set(words) & set(data) and not (set(words) | set(data)) & set(code)
    assert not set(converter) & (set(words) | set(data) | set(code))
    assert max(converter) + 4 <= END - 4, "Converter overlaps activation latch"
    words.update(converter)
    # As with the activation stage/converter, UI code is protected by the outer
    # image checksum. Native hook preimages are checked before publishing it.
    assert not set(status_code) & (set(words) | set(data) | set(code))
    words.update(status_code)
    return {
        "stage": words,
        "tables": data,
        "payload": code,
        "dependencies": dependencies,
        "hooks": hooks,
        "verify_count": len(checks),
        "hook_table": hooktable,
        "conversion_entry": conversion,
        "end": max(converter) + 4,
    }
