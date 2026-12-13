"""Explicit isolated AI Avoid+Revert candidate; requires reserved lab2/lab3 fixture.
No item/unit edits, no ROM/config edits, no release dispatcher integration.
"""

from pathlib import Path
from laguz_charm_bundle_lab import bundle, branch
from laguz_charm_core_lab import build_ai_move_gate, build_ai_planner_gate

ROOT = Path(__file__).resolve().parents[1]
ENTRY = 0x817E2B00
SITE = 0x800F94E4
WAIT_TABLE = 0x80289478
WAIT_ENTRY = 0x817E2C20
SAME_SITE = 0x800F9C30
SAME_ENTRY = 0x817E2C40
PLANNER_SITE = 0x800F9BAC
PLANNER_ENTRY = 0x817E2C60


def candidate(item_id=120, localized=True):
    _, _, _, entries = bundle(item_id)
    w = build_ai_move_gate(ENTRY, entries["eligible"], True, ordered_callback=True)
    from half_shift_menu import candidate as half

    call = half(True, localized=localized)[0x80028274]
    delta = call & 0x3FFFFFC
    if delta & 0x2000000:
        delta -= 0x4000000
    dispatch = 0x80028274 + delta
    # Entered by native switch bctr inside800fcd80, retaining its stack/LR frame.
    stub = [
        0x80030000,
        0x3CA08000,
        0x80A55060,
        0x7C002800,
        0x40820008,
        branch(WAIT_ENTRY + 20, dispatch, True),
        branch(WAIT_ENTRY + 24, 0x800FCDD0),
    ]
    assert max(w) < WAIT_ENTRY, "Overlapping AI code"
    w.update({WAIT_ENTRY + i * 4: v for i, v in enumerate(stub)})
    same = [
        0x3C608000,
        0x80035060,
        0x7C00F000,
        0x40820008,
        branch(SAME_ENTRY + 16, 0x800F9C54),
        0x801E0254,
        branch(SAME_ENTRY + 24, 0x800F9C34),
    ]
    assert max(w) < SAME_ENTRY
    w.update({SAME_ENTRY + i * 4: v for i, v in enumerate(same)})
    assert max(w) < PLANNER_ENTRY
    w.update(build_ai_planner_gate(PLANNER_ENTRY, entries["eligible"], ENTRY))
    # Respect explicit partner directives, using native order decoder and planner.
    from laguz_status_labels_lab import Code

    c = Code(0x817E6300, 0x817E6400)
    for v in (0x9421FFF0, 0x7C0802A6, 0x90010014, 0x93E1000C, 0x7C7F1B78, 0x80830190, 0x28040000):
        c.e(v)
    c.j(0x41820000, "avoid")
    c.e(0x88040008)
    c.e(0x28000003)
    c.j(0x40820000, "avoid")
    c.e(0x387F0236)
    c.call(0x80016ADC)
    for directive in (4, 7, 8):
        c.e(0x28030000 | directive)
        c.j(0x41820000, "ordered")
    c.label("avoid")
    c.e(0x7FE3FB78)
    c.call(0x8017FF88)
    c.j(0x48000000, "done")
    c.label("ordered")
    c.e(0x7FE3FB78)
    c.call(0x800F93B4)
    c.label("done")
    for v in (0x83E1000C, 0x80010014, 0x7C0803A6, 0x38210010, 0x4E800020):
        c.e(v)
    extra = c.finish()
    assert not set(w) & set(extra)
    w.update(extra)
    return w


def manifest(item_id=120):
    w = candidate(item_id)
    return {
        "version": "charm-ai-avoid-revert-lab6",
        "scope": "isolated only; requires manual-half dispatcher and reserved lab2/lab3 fixture",
        "item_id": item_id,
        "release_enabled": False,
        "code": {hex(a): hex(v) for a, v in w.items()},
        "hooks": {
            hex(SITE): hex(branch(SITE, ENTRY, True)),
            hex(WAIT_TABLE): hex(WAIT_ENTRY),
            hex(SAME_SITE): hex(branch(SAME_SITE, SAME_ENTRY)),
            hex(PLANNER_SITE): hex(branch(PLANNER_SITE, PLANNER_ENTRY, True)),
        },
        "preimages": {
            hex(SITE): hex(branch(SITE, 0x800F9008, True)),
            hex(WAIT_TABLE): hex(0x800FCDD0),
            hex(SAME_SITE): hex(0x801E0254),
            hex(PLANNER_SITE): hex(0x4E800421),
        },
        "pending": "80005060 existing manual-form dispatcher actor marker; set only for queued native Wait and empty marker",
    }
