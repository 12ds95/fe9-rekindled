"""Resume native irreversible action menu after a manual form animation.
Only the laboratory/manual commit call is redirected; no global form routine.
Action7 is assigned AFTER target/action dispatch to avoid native Talk targeting.
"""

from laguz_status_labels_lab import Code
from laguz_transform_lab import branch, rom

ENTRY = 0x817E6200
GATE = 0x817E6190
NATIVE = 0x80072A08
CONTEXT = 0x802ED5C8


def build(manual_words):
    sites = [a for a, w in manual_words.items() if w == branch(a, NATIVE, True)]
    assert len(sites) == 1, sites
    site = sites[0]
    assert rom.u32(site) == 0
    # Native player post-action7 returns to menu label6, without Canto yet;
    # context16 bit1 makes this committed so B cannot undo the movement/form.
    for a, w in {
        0x80027F88: 0x2C000007,
        0x80027FDC: 0x38800006,
        0x80028234: 0x88040016,
        0x80028238: 0x60000001,
    }.items():
        assert rom.u32(a) == w, hex(a)
    c = Code(ENTRY, ENTRY + 0x100)
    for w in (0x9421FFF0, 0x7C0802A6, 0x90010014):
        c.e(w)
    c.call(NATIVE)
    # AI reuses this form proc but must retain Wait; only players return to menu.
    for w in (0x3C80802F, 0x3884D5C8, 0x80A40000, 0x80A50190, 0x88050008, 0x28000000):
        c.e(w)
    c.j(0x40820000, "done")
    for w in (0x38000007, 0x98040008, 0x88040016, 0x60000001, 0x98040016):
        c.e(w)
    c.label("done")
    for w in (0x80010014, 0x7C0803A6, 0x38210010, 0x4E800020):
        c.e(w)
    words = c.finish()
    # The native menu gate is also rechecked by the action handler; wrapping
    # its entry protects both displayed availability and stale menu activation.
    from laguz_menu_preview import VT

    gate = manual_words[VT + 0x20]
    assert rom.u32(0x80076E04) == 0x88030012  # native Shove Canto gate
    assert manual_words[gate] == 0x9421FFE0
    c = Code(GATE, GATE + 0x40)
    for w in (0x3C80802F, 0x8804D5DA, 0x2C000000):
        c.e(w)
    c.j(0x41820000, "normal")
    c.e(0x38600003)
    c.e(0x4E800020)
    c.label("normal")
    c.e(0x9421FFE0)
    c.e(branch(c.pc, gate + 4))
    words.update(c.finish())
    return (
        words,
        {site: branch(site, ENTRY, True), gate: branch(gate, GATE)},
        {site: manual_words[site], gate: manual_words[gate]},
    )
