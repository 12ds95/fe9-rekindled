"""Experimental combined seed/poll bootstrap. Replaces seed-lab0, never stack it.
Integrity checksum gates execution of the reserved activation stage; that stage
then checks the payload, dependencies and all hook preimages before activation.
The checksum detects accidental incomplete loads; it is not a security boundary.
"""

from charm_loader_activate import build as activation, ENTRY
from charm_loader_seed import tag, BASE, END, SITE as INIT_SITE
from laguz_transform_lab import branch

POLL_SITE = 0x80024E34
NATIVE_POLL = 0x8020D18C
REGIONS = (
    (0x800034E0, 0x80003500),
    (0x800035E0, 0x80003600),
    (0x800036F8, 0x80003700),
    (0x800038E8, 0x800038F0),
    (0x80003EE0, 0x80003F00),
    (0x800049E0, 0x80004A00),
    (0x80004CE0, 0x80004D00),
    (0x80004DE0, 0x80004E00),
    (0x80004EE0, 0x80004F00),
    (0x80004FE0, 0x80005000),
    (0x80005058, 0x80005060),
)


def checksum(values):
    h = 0
    for v in values:
        h = ((h * 31) & 0xFFFFFFFF) ^ v
    return h


def build(
    localized=False,
    status_labels=False,
    charm_text=False,
    charm_icon=False,
    *,
    activation_factory=None,
    activation_entry=ENTRY,
    reservation_base=BASE,
    used=None,
):
    from laguz_transform_lab import occupied
    from half_shift_menu import candidate as half
    from laguz_healing_lab import build as healing
    from laguz_arena_reservation_lab import MAX_RESERVATION, candidate as reserve, rom
    from laguz_charm_item_init_lab import build as item

    if used is None:
        used = (
            occupied()
            | set(half(True, localized=localized))
            | set(healing()[0])
            | set(healing()[1])
            | set(reserve())
            | set(range(0x80003E40, 0x80003ED0, 4))
        )
    # Independent190 supplies its own reserved post-init code. Building the
    # retired120 initializer here falsely reserves its low-memory padding and
    # prevents independent modules from reusing that retired-only space.
    if activation_factory is None:
        legacy = item()
        used |= set(legacy[0]) | set(legacy[1])
    assert (
        reservation_base <= BASE
        and 0 < END - reservation_base <= MAX_RESERVATION
        and reservation_base % 32 == 0
    )
    size = END - reservation_base

    def image_tag(a):
        assert reservation_base <= a < END and a % 4 == 0
        return a ^ 0x4C475A31

    b = (
        activation_factory()
        if activation_factory
        else activation(
            localized=localized, status_labels=status_labels, charm_text=charm_text, charm_icon=charm_icon
        )
    )
    image = {a: image_tag(a) for a in range(reservation_base, END, 4)}
    for key in ("payload", "stage", "tables"):
        assert all(reservation_base <= a < END and a % 4 == 0 for a in b[key])
        image.update(b[key])
    expected = checksum(image.values())
    # Contiguous intermediate code; relocate internal branches across checked padding.
    origin = 0x80610000
    pc = origin
    words = {}
    labels = {}
    fix = []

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

    # Both call sites have ABI-volatile registers. Preserve original r3 argument/result.
    def pro(mode):
        e(0x9421FFE0)
        e(0x7C0802A6)
        e(0x90010024)
        e(0x90610008)
        e(0x39800000 | mode)
        j(0x48000001, "body")

    def epilogue():
        e(0x80610008)
        e(0x80010024)
        e(0x7C0803A6)
        e(0x38210020)

    label("init")
    e(0x9421FFE0)
    e(0x90610008)
    e(0x39800000)
    j(0x48000001, "body")
    e(0x80610008)
    e(0x38210020)
    e(0x80010014)
    e(branch(pc, INIT_SITE + 4))
    label("poll")
    pro(1)
    epilogue()
    e(branch(pc, NATIVE_POLL))
    label("body")
    const(4, reservation_base)
    for load in (0x80ED96F0, 0x80ED8ABC):
        e(load)
        e(0x7C072040)
        j(0x40820000, "return")
    # One-shot latch written only after complete native activation.
    if size < 0x8000:
        e(0x80E40000 | (size - 4))
    else:
        assert END >> 16 == (END - 4) >> 16 and (END & 0xFFFF) < 0x8000
        e(0x3CE00000 | (END >> 16))
        e(0x80E70000 | ((END - 4) & 0xFFFF))
    e(0x2C070001)
    j(0x41820000, "return")
    count = size // 4

    def loop_count():
        if count < 0x8000:
            e(0x38A00000 | count)
        elif count <= 0xFFFF:
            e(0x61050000 | count)  # ori from the zero accumulator, without sign extension
        else:
            const(5, count)
        e(0x7CA903A6)

    e(0x7C862378)
    e(0x39000000)
    e(0x39200000)
    loop_count()
    label("scan")
    e(0x80E60000)
    e(0x7D083B78)
    e(0x1D29001F)
    e(0x7D293A78)
    e(0x38C60004)
    j(0x42000000, "scan")
    e(0x2C0C0000)
    j(0x41820000, "seed_check")
    const(7, expected)
    e(0x7C093800)
    j(0x40820000, "return")
    e(branch(pc, activation_entry))
    label("seed_check")
    e(0x2C080000)
    j(0x40820000, "return")
    e(0x7C862378)
    if count <= 0xFFFF:
        loop_count()
    else:
        e(0x7CA903A6)  # The scan leaves the full count in r5.
    label("seed")
    e(0x6CC74C47)
    e(0x68E75A31)
    e(0x90E60000)
    e(0x38C60004)
    j(0x42000000, "seed")
    label("return")
    e(0x4E800020)
    for a, op, n in fix:
        words[a] = op | ((labels[n] - a) & (0x3FFFFFC if op >> 26 == 18 else 0xFFFC))
    positions = [
        a
        for i, (lo, hi) in enumerate(REGIONS)
        for a in range(lo, hi if i == len(REGIONS) - 1 else hi - 4, 4)
    ]
    assert len(words) <= len(positions), (len(words), len(positions))
    mapping = dict(zip(words, positions))
    out = {}
    for a, w in words.items():
        dest = mapping[a]
        if w >> 26 in (16, 18):
            mask = 0xFFFC if w >> 26 == 16 else 0x3FFFFFC
            delta = w & mask
            sign = (mask + 4) // 2
            if delta & sign:
                delta -= 2 * sign
            target = mapping.get(a + delta, a + delta)
            w = (w & ~mask) | ((target - dest) & mask)
        out[dest] = w
    for (_, hi), (nxt, _) in zip(REGIONS, REGIONS[1:]):
        if hi - 8 in out:
            out[hi - 4] = branch(hi - 4, nxt)
    for a in out:
        assert a not in used and rom.u32(a) == 0, hex(a)
    assert rom.u32(INIT_SITE) == 0x80010014 and rom.u32(POLL_SITE) == branch(POLL_SITE, NATIVE_POLL, True)
    return (
        b,
        image,
        out,
        {
            INIT_SITE: branch(INIT_SITE, mapping[labels["init"]]),
            POLL_SITE: branch(POLL_SITE, mapping[labels["poll"]], True),
        },
        expected,
    )


def emit(localized=False, status_labels=False, charm_text=False, charm_icon=False):
    import json, hashlib
    from pathlib import Path
    from laguz_arena_reservation_lab import candidate as reserve, rom

    b, image, code, hooks, digest = build(
        localized=localized, status_labels=status_labels, charm_text=charm_text, charm_icon=charm_icon
    )
    low = {**reserve(), **code, **hooks}
    version = (
        "charm-loader-lab5"
        if charm_icon
        else "charm-loader-lab4"
        if charm_text
        else "charm-loader-lab3"
        if status_labels
        else ("charm-loader-lab2" if localized else "charm-loader-lab1")
    )
    name = (
        "FE9 Lab guarded charm loader v5 consumable icon"
        if charm_icon
        else "FE9 Lab guarded charm loader v4 Chinese charm text"
        if charm_text
        else "FE9 Lab guarded charm loader v3 status labels"
        if status_labels
        else ("FE9 Lab guarded charm loader v2 Chinese" if localized else "FE9 Lab guarded charm loader v1")
    )
    ini = "# ISOLATED TEST ONLY; replaces standalone arena/seed candidates.\n"
    ini += "# Requires combined half Lv10 and native ID120 item initializer; no live OFF rollback.\n"
    ini += "[OnFrame]\n$" + name + "\n"
    ini += "".join(f"0x{a:08X}:dword:0x{v:08X}:0x{rom.u32(a):08X}\n" for a, v in sorted(low.items()))
    # No unconditional writes into high memory. Ownership tags originate only from
    # the native verified cold-boot seed stage; original old states lack them.
    staged = {a: v for a, v in image.items() if v != tag(a)}
    ini += "".join(f"0x{a:08X}:dword:0x{v:08X}:0x{tag(a):08X}\n" for a, v in sorted(staged.items()))
    root = Path(__file__).resolve().parents[1]
    out = root / "patches/experimental"
    (out / ("laguz-" + version + ".ini")).write_text(ini)
    meta = {
        "version": version,
        "localized": localized,
        "status_labels": status_labels,
        "charm_text": charm_text,
        "charm_icon": charm_icon,
        "enabled_by_default": False,
        "name": name,
        "scope": "Experimental ID120 only; no approved release item allocation",
        "dependencies": [
            "1.4.0-dev7 global gauge",
            "half/Stone Lv10 Chinese lab2" if localized else "half/Stone Lv10 combined candidate",
            "native ID120 charm initializer",
        ],
        "replaces": ["arena-reservation-lab0", "charm-seed-lab0", "charm-loader-lab0"]
        + (["charm-loader-lab1"] if localized else [])
        + (["charm-loader-lab2"] if status_labels else [])
        + (["charm-loader-lab3"] if charm_text else [])
        + (["charm-loader-lab4"] if charm_icon else []),
        "ini_sha256": hashlib.sha256(ini.encode()).hexdigest(),
        "image_checksum": hex(digest),
        "checksum_note": "32-bit integrity check for incomplete/corrupt load, not cryptographic authentication",
        "bootstrap": {hex(a): hex(v) for a, v in low.items()},
        "item_conversion_entry": hex(b["conversion_entry"]),
        "activation_entry": hex(ENTRY),
        "verify_words": b["verify_count"],
        "hook_count": len(b["hooks"]),
        "staged_word_count": len(staged),
        "reservation": [hex(BASE), hex(END)],
        "rollback": "Disable loader, then cold boot. Never enlarge a live heap or load an old code-bearing state as rollback.",
        "activation_latch": hex(END - 4),
        "mutable_excluded_from_onframe": [hex(END - 4), "0x80005060"],
        "validation": (
            "Ten icon/loader tests passed; fresh ordinary-Suspend cold boot verified native Talisman icon, Chinese name/help, consumable fields, no borrowed stat effect; see docs/laguz-charm-icon-evidence.json"
            if charm_icon
            else "Five text/loader tests passed; isolated fresh cold boot with ordinary Suspend verified name/help, neighboring native help, 21 hooks and unchanged native buffers; see docs/laguz-charm-text-loader-evidence.json"
            if charm_text
            else "Six status-label instruction tests passed; isolated cold boot + native Suspend verified 19 hooks, HALF/EXH in detail and map popup, native Revert clears label; see docs/laguz-status-label-evidence.json"
            if status_labels
            else "Localized6-test suite including overlap rejection passed; isolated cold boot, three native Chinese menu labels and Revert verified; see docs/laguz-menu-localization-evidence.json"
            if localized
            else "16 instruction tests passed; isolated debug cold boot and ordinary chapter8 load verified; see docs/laguz-charm-consumable-coldboot-evidence.json"
        ),
        "remaining": [
            "old-state live rejection",
            "ordinary-save lifecycle",
            "formal consumable item resource",
        ],
    }
    (out / ("laguz-" + version + ".json")).write_text(json.dumps(meta, indent=2) + "\n")
    return meta
