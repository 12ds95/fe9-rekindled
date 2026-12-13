"""Build-only PPC settlement prototype. NO runtime address allocation or installer.
Input r3=unit,r4=pre-event gauge,r5=native transition,r6=1 battle/0 turn.
Called exactly once after native gauge settlement; returns adjusted transition.
An item ID is mandatory; none is approved/defaulted. Test addresses are emulator-only.
"""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def build(base, item_id):
    assert 1 <= item_id <= 190 and base % 4 == 0
    # ID190 requires the separately guarded table extension; this builder allocates nothing.
    words = {}
    labels = {}
    fix = []
    pc = base

    def e(w):
        nonlocal pc
        words[pc] = w
        pc += 4

    def label(n):
        labels[n] = pc

    def j(op, n):
        fix.append((pc, op, n))
        e(0)

    def call(a):
        e(0x48000001 | ((a - pc) & 0x3FFFFFC))

    # r28 native result, r29 event type, r30 old gauge, r31 unit.
    for w in (
        0x9421FFD0,
        0x7C0802A6,
        0x90010034,
        0xBF810020,
        0x7C7F1B78,
        0x7C9E2378,
        0x7CBC2B78,
        0x7CDD3378,
    ):
        e(w)
    e(0x2C1C0001)
    j(0x40820000, "done")
    e(0x881F019C)
    e(0x2C000000)
    j(0x40820000, "done")
    e(0x7FE3FB78)
    call(0x800902D8)
    e(0x2C030000)
    j(0x40820000, "done")
    e(0x7FE3FB78)
    j(0x48000001, "find")
    e(0x2C030000)
    j(0x41800000, "done")
    e(0x2C1D0001)
    j(0x40820000, "protect")
    e(0x2C1E0000)
    j(0x40820000, "protect")
    # Wear positive matching item once; native wrapper compacts on last charge.
    e(0x7C641B78)
    e(0x7FE3FB78)
    call(0x80092F6C)
    e(0x7FE3FB78)
    j(0x48000001, "find")
    e(0x2C030000)
    j(0x41800000, "done")
    label("protect")
    e(0x3B800000)
    label("done")
    for w in (0x7F83E378, 0xBB810020, 0x80010034, 0x7C0803A6, 0x38210030, 0x4E800020):
        e(w)
    label("find")
    e(0x800301BC)
    e(0x70000700)
    e(0x2C000300)
    j(0x40820000, "none")
    e(0x8103018C)
    e(0x28080000)
    j(0x41820000, "none")
    e(0xA0080038)
    allowed = [
        r["id"]
        for r in json.loads((ROOT / "docs/laguz-class-map.json").read_text())["classes"]
        if r["species"] in ("cat", "tiger", "hawk", "raven", "dragon")
    ]
    for cid in allowed:
        e(0x2C000000 | cid)
        j(0x41820000, "scan")
    label("class_fallback")
    j(0x48000000, "none")
    label("scan")
    e(0x390301EC)
    e(0x38800004)
    label("loop")
    e(0x80A80000)
    e(0x28050000)
    j(0x41820000, "next")
    e(0xA005000E)
    e(0x28000000 | item_id)
    j(0x40820000, "next")
    e(0x88080004)
    e(0x28000000)
    j(0x41820000, "next")
    # Reject a wrongly configured unbreakable item instead of infinite protection.
    e(0x80050038)
    e(0x70000100)
    j(0x40820000, "next")
    e(0x7C832378)
    e(0x4E800020)
    label("next")
    e(0x39080008)
    e(0x38840001)
    e(0x2C040008)
    j(0x41800000, "loop")
    label("none")
    e(0x3860FFFF)
    e(0x4E800020)
    for a, op, n in fix:
        delta = labels[n] - a
        assert -0x8000 <= delta < 0x8000
        words[a] = op | (delta & (0x3FFFFFC if op >> 26 == 18 else 0xFFFC))
    return words, labels


def build_beast_eligibility(base):
    """Ordinary combat beast identity, independent of inventory ownership.
    Return4/-1 to retain the finder-style caller contract. Callers additionally
    check gauge0 and native permanent-band status. This does not grant protection:
    settlement still requires find() and consumes actual positive durability.
    """
    words = {}
    fix = []
    pc = base

    def e(v):
        nonlocal pc
        words[pc] = v
        pc += 4

    def j(op, label):
        fix.append((pc, op, label))
        e(0)

    e(0x28030000)
    j(0x41820000, "no")
    e(0x800301BC)
    e(0x70000700)
    e(0x2C000300)
    j(0x40820000, "no")
    e(0x8103018C)
    e(0x28080000)
    j(0x41820000, "no")
    e(0xA0080038)
    allowed = [
        r["id"]
        for r in json.loads((ROOT / "docs/laguz-class-map.json").read_text())["classes"]
        if r["species"] in ("cat", "tiger", "hawk", "raven", "dragon")
    ]
    for cid in allowed:
        e(0x2C000000 | cid)
        j(0x41820000, "yes")
    labels = {"no": pc}
    e(0x3860FFFF)
    e(0x4E800020)
    labels["yes"] = pc
    e(0x38600004)
    e(0x4E800020)
    for a, op, label in fix:
        words[a] = op | ((labels[label] - a) & 0xFFFC)
    return words


def build_event_adapter(base, core, event):
    """Call native gauge updater then core; caller retains native animation dispatch.
    No live hook is emitted. Integrator must replace/compose existing HUD calls,
    not stack another independent billing call on the same event.
    """
    assert event in ("battle", "turn") and base % 4 == 0 and core % 4 == 0
    words = {}
    pc = base

    def e(w):
        nonlocal pc
        words[pc] = w
        pc += 4

    def call(a):
        e(0x48000001 | ((a - pc) & 0x3FFFFFC))

    for w in (0x9421FFE0, 0x7C0802A6, 0x90010024, 0x93C10018, 0x93E1001C, 0x7C7F1B78, 0x8BC3019C):
        e(w)
    call(0x8003B328 if event == "battle" else 0x8003B24C)
    for w in (0x7C651B78, 0x7FE3FB78, 0x7FC4F378, 0x38C00000 | int(event == "battle")):
        e(w)
    call(core)
    for w in (0x83C10018, 0x83E1001C, 0x80010024, 0x7C0803A6, 0x38210020, 0x4E800020):
        e(w)
    return words


def _build_actor_gate(
    base, find, native_callback, blocked_result, blocked_callback=None, revert_after_move=False
):
    """Shared actor eligibility for scoped menu/AI callers; no global weapon hook.
    Menu result3 hides an entry; AI result1 ends its native attack-script loop.
    """
    assert (native_callback, blocked_result) in (
        (0x80077578, 3),
        (0x8007721C, 3),
        (0x800F90B8, 1),
        (0x800F9008, 1),
    )
    assert blocked_callback is None or (
        native_callback == 0x800F9008 and blocked_callback in (0x8017FF88, 0x817E6300)
    )
    words = {}
    labels = {}
    fix = []
    pc = base

    def e(w):
        nonlocal pc
        words[pc] = w
        pc += 4

    def call(a):
        e(0x48000001 | ((a - pc) & 0x3FFFFFC))

    def jump(op, n):
        fix.append((pc, op, n))
        e(0)

    def restore():
        for w in (0x83E1000C, 0x80010014, 0x7C0803A6, 0x38210010):
            e(w)

    for w in (0x9421FFF0, 0x7C0802A6, 0x90010014, 0x93E1000C, 0x3C60802F, 0x83E3D5C8, 0x281F0000):
        e(w)
    jump(0x41820000, "native")
    e(0x881F019C)
    e(0x28000000)
    jump(0x40820000, "native")
    e(0x7FE3FB78)
    call(find)
    e(0x2C030000)
    jump(0x41800000, "native")
    e(0x7FE3FB78)
    call(0x800902D8)
    e(0x2C030000)
    jump(0x40820000, "native")
    if blocked_callback is not None:
        e(0x7FE3FB78)
        call(blocked_callback)
    if revert_after_move:
        assert blocked_callback in (0x8017FF88, 0x817E6300)
        # Only a real queued Wait movement may arm the existing form dispatcher.
        # It consumes/clears this actor marker AFTER native movement completes.
        e(0x3C808033)
        e(0x8804967C)
        e(0x28000000)
        jump(0x40820000, "queued")
        # No legal retreat / movement forbidden: native Wait at current tile.
        # Nine-argument queue ABI: final zero argument at caller stack+8.
        for w in (
            0x38000000,
            0x90010008,
            0x38600001,
            0x889F019E,
            0x7C840774,
            0x88BF019F,
            0x7CA50774,
            0x38C00000,
            0x7C872378,
            0x7CA82B78,
            0x3920FFFF,
            0x39400000,
        ):
            e(w)
        call(0x800F9328)
        labels["queued"] = pc
        e(0x3C80802F)
        e(0x8804D5D0)
        e(0x28000001)
        jump(0x40820000, "move_done")
        e(0x3C808000)
        e(0x80045060)
        e(0x28000000)
        jump(0x40820000, "move_done")
        e(0x93E45060)
        labels["move_done"] = pc
    e(0x38600000 | blocked_result)
    restore()
    e(0x4E800020)
    labels["native"] = pc
    restore()
    e(0x48000000 | ((native_callback - pc) & 0x3FFFFFC))
    for a, op, n in fix:
        words[a] = op | ((labels[n] - a) & 0xFFFC)
    return words


def build_attack_menu_gate(base, find, native_callback):
    return _build_actor_gate(base, find, native_callback, 3)


def build_ai_attack_gate(base, find):
    """Scoped native AI attack-script step; return1 to end attack planning.
    Does not change AI keys/indices, movement planning or counterattack eligibility.
    Live native caller800f9554 exits its loop on return1.
    """
    return _build_actor_gate(base, find, 0x800F90B8, 1)


def build_ai_move_gate(base, find, revert_after_move=False, ordered_callback=False):
    """Candidate only: depleted actor runs native ally Avoid, then ends move loop.
    Native callback queues movement. Optional revert arms the existing manual
    form dispatcher; it must be verified before use outside the isolated lab.
    Kept out of bundle until faction danger-map initialization is live-verified.
    """
    return _build_actor_gate(
        base, find, 0x800F9008, 1, 0x817E6300 if ordered_callback else 0x8017FF88, revert_after_move
    )


def build_counter_damage(base, find):
    """Pure build-only adapter: r3 context,r4 striker copy,r5 resolved damage.
    Returns r3 damage and r4=eligible defender flag. Supply final post-skill damage; negative sentinel
    remains untouched and must be resolved by the eventual native integration.
    Does not mutate totals/recovery; their integration is separately required.
    """
    words = {}
    labels = {}
    fix = []
    pc = base

    def e(w):
        nonlocal pc
        words[pc] = w
        pc += 4

    def j(op, n):
        fix.append((pc, op, n))
        e(0)

    def call(a):
        e(0x48000001 | ((a - pc) & 0x3FFFFFC))

    for w in (
        0x9421FFE0,
        0x7C0802A6,
        0x90010024,
        0x93A10014,
        0x93E1001C,
        0x7CBD2B78,
        0x7C9F2378,
        0x38000000,
        0x90010008,
    ):
        e(w)
    e(0x380302E0)
    e(0x7C1F0040)
    j(0x40820000, "done")  # cmplw r4,r0
    e(0x881F019C)
    e(0x28000000)
    j(0x40820000, "done")
    e(0x7FE3FB78)
    call(find)
    e(0x2C030000)
    j(0x41800000, "done")
    e(0x7FE3FB78)
    call(0x800902D8)
    e(0x2C030000)
    j(0x40820000, "done")
    e(0x38000001)
    e(0x90010008)  # eligibility, separate from damage value
    e(0x2C1D0000)
    j(0x40810000, "done")
    e(0x57BDF87E)  # srwi r29,r29,1: floor of already-resolved positive damage
    labels["done"] = pc
    for w in (
        0x7FA3EB78,
        0x80810008,
        0x83A10014,
        0x83E1001C,
        0x80010024,
        0x7C0803A6,
        0x38210020,
        0x4E800020,
    ):
        e(w)
    for a, op, n in fix:
        words[a] = op | ((labels[n] - a) & 0xFFFC)
    return words


def build_post_skill_damage_hook(base, damage_adapter):
    """Candidate for native801a3cc8; scale before native recovery/total copies.
    Not installed. Eligible negative sentinel resolves with the same native
    attack-minus-defence/clamp formula before recovery and total accumulation.
    """
    from laguz_transform_lab import rom

    for a, expected in {
        0x801A3CC8: 0x7FE3FB78,
        0x801A4684: 0x2C038000,
        0x801A4690: 0xA87F029A,
        0x801A4694: 0xA81E0298,
        0x801A4698: 0x7C030050,
        0x801A469C: 0x7C030735,
    }.items():
        assert rom.u32(a) == expected, f"Unexpected native damage instruction {a:x}"
    words = {}
    pc = base

    def e(w):
        nonlocal pc
        words[pc] = w
        pc += 4

    for w in (
        0x9421FFA0,
        0x90010008,
        0x7C0802A6,
        0x90010064,
        0x7C000026,
        0x9001000C,
        0x7C0102A6,
        0x90010038,
        0x7C0902A6,
        0x9001003C,
    ):
        e(w)
    for r in range(3, 13):
        e(0x90010000 | (r << 21) | (16 + (r - 3) * 4))
    for w in (0x7FA3EB78, 0x7FE4FB78, 0xA8BF02AA):
        e(w)
    e(0x48000001 | ((damage_adapter - pc) & 0x3FFFFFC))
    # Only the eligible sentinel path is resolved early. Other native paths unchanged.
    pending = []
    e(0x2C040000)
    pending.append(pc)
    e(0)
    e(0x2C038000)
    pending.append(pc)
    e(0)
    e(0xA8BF0298)
    e(0xA81E029A)
    e(0x7CA02850)  # subf r5,r0,r5
    e(0x7CA50735)  # extsh. r5,r5, as native fallback uses signed halfword
    nonnegative = pc
    e(0)
    e(0x38A00000)
    words[nonnegative] = 0x40800000 | ((pc - nonnegative) & 0xFFFC)
    e(0x7FA3EB78)
    e(0x7FE4FB78)
    e(0x48000001 | ((damage_adapter - pc) & 0x3FFFFFC))
    for i, a in enumerate(pending):
        words[a] = (0x41820000 if i == 0 else 0x40820000) | ((pc - a) & 0xFFFC)
    e(0xB07F02AA)
    e(0x80010038)
    e(0x7C0103A6)
    e(0x8001003C)
    e(0x7C0903A6)
    e(0x8001000C)
    e(0x7C0FF120)
    for r in range(3, 13):
        e(0x80010000 | (r << 21) | (16 + (r - 3) * 4))
    for w in (0x80010064, 0x7C0803A6, 0x80010008, 0x38210060, 0x7FE3FB78):
        e(w)
    e(0x48000000 | ((0x801A3CCC - pc) & 0x3FFFFFC))
    return words


def build_simple_forecast_hook(base, damage_adapter):
    """Live-traced simple forecast defender damage only, at8002f370.
    Native andc clamps attack-defence into r7. Keep render inputs/CR/LR intact;
    helper uses integer-only native eligibility path and touches no FPRs.
    """
    from laguz_transform_lab import rom

    assert rom.u32(0x8002F370) == 0x7C670078
    words = {}
    pc = base

    def e(w):
        nonlocal pc
        words[pc] = w
        pc += 4

    e(0x7C670078)  # displaced andc r7,r3,r0
    for w in (
        0x9421FFA0,
        0x90010008,
        0x7C0802A6,
        0x90010064,
        0x7C000026,
        0x9001000C,
        0x7C0102A6,
        0x90010038,
        0x7C0902A6,
        0x9001003C,
    ):
        e(w)
    for r in range(3, 13):
        e(0x90010000 | (r << 21) | (16 + (r - 3) * 4))
    for w in (0x7FE3FB78, 0x389F02E0, 0x7CE53B78):
        e(w)
    e(0x48000001 | ((damage_adapter - pc) & 0x3FFFFFC))
    e(0x90610020)  # overwrite saved r7 only
    for w in (0x80010038, 0x7C0103A6, 0x8001003C, 0x7C0903A6, 0x8001000C, 0x7C0FF120):
        e(w)
    for r in range(3, 13):
        e(0x80010000 | (r << 21) | (16 + (r - 3) * 4))
    for w in (0x80010064, 0x7C0803A6, 0x80010008, 0x38210060):
        e(w)
    e(0x48000000 | ((0x8002F374 - pc) & 0x3FFFFFC))
    return words


def build_range_weapon_gate(base, find):
    """Scoped movement attack-range eligibility; never replace global weapon use.
    Native args r3=unit,r4=item. Depleted protected beasts contribute no attack
    tiles; other units tail-call native80091900 with both original arguments.
    """
    words = {}
    fix = []
    pc = base

    def e(w):
        nonlocal pc
        words[pc] = w
        pc += 4

    def j(op):
        fix.append((pc, op))
        e(0)

    def call(a):
        e(0x48000001 | ((a - pc) & 0x3FFFFFC))

    def restore():
        for w in (0x83C10018, 0x83E1001C, 0x80010024, 0x7C0803A6, 0x38210020):
            e(w)

    for w in (
        0x9421FFE0,
        0x7C0802A6,
        0x90010024,
        0x93C10018,
        0x93E1001C,
        0x7C7F1B78,
        0x7C9E2378,
        0x8803019C,
        0x28000000,
    ):
        e(w)
    j(0x40820000)
    call(find)
    e(0x2C030000)
    j(0x41800000)
    e(0x7FE3FB78)
    call(0x800902D8)
    e(0x2C030000)
    j(0x40820000)
    e(0x38600000)
    restore()
    e(0x4E800020)
    native = pc
    e(0x7FE3FB78)
    e(0x7FC4F378)
    restore()
    e(0x48000000 | ((0x80091900 - pc) & 0x3FFFFFC))
    for a, op in fix:
        words[a] = op | ((native - a) & 0xFFFC)
    return words


def build_ai_planner_gate(base, find, move_entry):
    """Wrap native800f9bac bctrl, BEFORE any selected AI planner callback.
    r3=actor,r12=selected callback. Eligible depleted actor uses our Avoid/Revert;
    every ordinary actor tail-calls the exact selected callback with original r3.
    This covers partner directive and alternative attack/heal planners too.
    """
    words = {}
    labels = {}
    fix = []
    pc = base

    def e(w):
        nonlocal pc
        words[pc] = w
        pc += 4

    def call(a):
        e(0x48000001 | ((a - pc) & 0x3FFFFFC))

    def jump(op, n):
        fix.append((pc, op, n))
        e(0)

    def restore():
        for w in (0x83E1001C, 0x80010024, 0x7C0803A6, 0x38210020):
            e(w)

    for w in (
        0x9421FFE0,
        0x7C0802A6,
        0x90010024,
        0x93E1001C,
        0x90610008,
        0x9181000C,
        0x7C7F1B78,
        0x281F0000,
    ):
        e(w)
    jump(0x41820000, "native")
    e(0x881F019C)
    e(0x28000000)
    jump(0x40820000, "native")
    e(0x7FE3FB78)
    call(find)
    e(0x2C030000)
    jump(0x41800000, "native")
    e(0x7FE3FB78)
    call(0x800902D8)
    e(0x2C030000)
    jump(0x40820000, "native")
    e(0x7FE3FB78)
    call(move_entry)
    restore()
    e(0x4E800020)
    labels["native"] = pc
    for w in (0x80610008, 0x8181000C, 0x7D8903A6):
        e(w)
    restore()
    e(0x4E800420)
    for a, op, n in fix:
        words[a] = op | ((labels[n] - a) & 0xFFFC)
    return words
