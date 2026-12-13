"""Disarm eligibility guard, r3=target, r4=item instance -> bool.
Both the roll and settlement protect Boss, Final and Immortal independently.
Reject locked, personal, natural, training and emplacement weapons. Ordinary
magic (including siege magic) remains eligible; no arbitrary strength bypass.
"""

from laguz_status_labels_lab import Code

PROTECTED_SKILLS = (6, 7, 92)  # SID_BOSS, SID_FINAL, SID_IMMORTAL


def build(entry):
    # Typed profile starts at 817dfc20 and the settlement code starts at 817dfce0.
    c = Code(entry, entry + 0xC0)
    e = c.e
    for w in (0x9421FFE0, 0x7C0802A6, 0x90010024, 0x93E1001C, 0x7C7F1B78):
        e(w)
    for r in (3, 4):
        e(0x28000000 | r << 16)
        c.j(0x41820000, "no")
    e(0x80040000)
    e(0x28000000)
    c.j(0x41820000, "no")
    e(0x88A40005)
    e(0x70A50080)
    c.j(0x41820000, "no")
    e(0x7C040378)  # mr r4,r0: definition
    e(0x80040038)
    e(0x70000200)
    c.j(0x40820000, "no")
    e(0x8004003C)
    e(0x70050001)
    c.j(0x41820000, "no")
    e(0x70007200)
    c.j(0x40820000, "no")
    for sid in PROTECTED_SKILLS:
        e(0x387F01BC)
        e(0x38800000 | sid)
        c.call(0x80103538)
        e(0x28030000)
        c.j(0x40820000, "no")
    e(0x38600001)
    c.j(0x48000000, "exit")
    c.label("no")
    e(0x38600000)
    c.label("exit")
    for w in (0x83E1001C, 0x80010024, 0x7C0803A6, 0x38210020, 0x4E800020):
        e(w)
    return c.finish()
