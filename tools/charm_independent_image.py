"""Unified build-only image: original189 + independent190 + charm behavior.
No installer/OnFrame emission. Native item hooks and gameplay hooks are separate:
the latter must not be published until initialization and dependencies verify.
"""

from item_extension import build as extension, BASE, END
from build_charm_payload import build as behavior
from laguz_status_labels_lab import build as status
from half_shift_menu import candidate as half
from laguz_transform_lab import rom

ALLOCATION = 0x817E3600
WRAPPER = 0x817E3680
INITIALIZER = 0x817E3700
DATA = 0x817E3A00
RESULT = 0x817E3A80


def build(
    after_init=None,
    shop=False,
    distribution=False,
    hunting=False,
    tactical_pass=False,
    tactical_disarm_entry=None,
    ranged_swords_entry=None,
    flying_ring_entry=None,
    ranged_knives=False,
    black_dragon=False,
):
    assert not tactical_pass or hunting, "Pass extension builds on the complete192 profile"
    assert tactical_disarm_entry is None or tactical_pass
    assert ranged_swords_entry is None or tactical_disarm_entry is not None
    assert flying_ring_entry is None or ranged_swords_entry is not None
    assert not ranged_knives or flying_ring_entry is not None
    assert not black_dragon or ranged_knives
    initializers = [
        entry
        for entry in (
            0x817E5700 if hunting else None,
            0x817E5B58 if tactical_pass else None,
            tactical_disarm_entry,
            ranged_swords_entry,
            flying_ring_entry,
        )
        if entry is not None
    ]
    count = 190 + (2 if hunting else 0) + int(tactical_pass) + int(tactical_disarm_entry is not None)
    if ranged_swords_entry is not None:
        from ranged_swords import COUNT

        count = COUNT
    if flying_ring_entry is not None:
        from hunting_ring_items import FLYING

        count = FLYING
    if ranged_knives:
        from ranged_knives import COUNT

        count = COUNT
    if black_dragon:
        from black_dragon_breath_item import ITEM_ID

        count = ITEM_ID
    exhausted_unit = None
    if ranged_knives:
        from exhausted_canto import EXHAUSTED_UNIT

        exhausted_unit = EXHAUSTED_UNIT
    p = behavior(190, exhausted_unit=exhausted_unit)
    code = {int(a, 16): int(v, 16) for a, v in p["code"].items()}
    hooks = {int(a, 16): int(v, 16) for a, v in p["hooks"].items()}
    pre = {int(a, 16): int(v, 16) for a, v in p["preimages"].items()}
    sw, sh, sp = status()
    ew, eh, ptrs = extension(
        allocation_base=ALLOCATION,
        wrapper=WRAPPER,
        initializer=INITIALIZER,
        data=DATA,
        result=RESULT,
        after_init=after_init,
        allocation_count=count,
        extra_initializer=initializers,
    )
    for extra in (sw, ew):
        assert not set(code) & set(extra), "Overlapping independent image components"
        code.update(extra)
    assert not set(hooks) & set(sh)
    hooks.update(sh)
    pre.update(sp)
    if shop:
        from laguz_charm_shop import build as shop_build

        cw, ch, cp = shop_build()
        assert not set(code) & set(cw) and not set(hooks) & set(ch)
        code.update(cw)
        hooks.update(ch)
        pre.update(cp)
    if distribution:
        from laguz_charm_distribution import build as distribution_build

        cw, ch, cp = distribution_build(hunting=hunting, flying_ring=flying_ring_entry is not None)
        assert not set(code) & set(cw) and not set(hooks) & set(ch)
        code.update(cw)
        hooks.update(ch)
        pre.update(cp)
    if hunting:
        from hunting_ring_items import GROUND, PERSONAL, build as ring_items
        from hunting_ring_core import build as ring_core
        from hunting_ring_binding import build as ring_binding

        stage, match = "legacy", None
        if flying_ring_entry is not None:
            from hunting_ring_eligibility import ENTRY as match

            stage = "typed"
        rw, raw, rp = ring_items(0x817E5700, 0x817E5D00, allocation_count=count, stage=stage)
        rw.update({0x817E5D00 + i: int.from_bytes(raw[i : i + 4], "big") for i in range(0, len(raw), 4)})
        from hunting_ring_switch import FLAG

        cw, ch = ring_core(0x817E6000, GROUND, PERSONAL, enabled_flag=FLAG, match_entry=match)
        bw, bh, bp = ring_binding(0x817E5B00)
        assert not set(cw) & set(bw) and not set(ch) & set(bh)
        cw.update(bw)
        ch.update(bh)
        for extra in (rw, cw):
            assert not set(code) & set(extra)
            code.update(extra)
        assert not set(hooks) & set(ch)
        hooks.update(ch)
        pre.update({a: rom.u32(a) for a in ch})
    assert not set(hooks) & set(eh)
    assert all(BASE <= a < END for a in code) and RESULT not in code
    dependencies = half(True, localized=True)
    dependencies.pop(0x80005060)
    if hunting:
        from laguz_action_continuation import build as continuation

        aw, ah, ap = continuation(dependencies)
        assert not set(code) & set(aw) and not set(hooks) & set(ah)
        code.update(aw)
        hooks.update(ah)
        pre.update(ap)
        for a, v in ap.items():
            assert dependencies.pop(a) == v
    assert all(BASE <= a < END for a in code) and RESULT not in code
    assert not set(dependencies) & (set(code) | set(hooks) | set(eh))
    return {
        "code": code,
        "item_hooks": eh,
        "item_preimages": {a: rom.u32(a) for a in eh},
        "behavior_hooks": hooks,
        "behavior_preimages": pre,
        "dependencies": dependencies,
        "result": RESULT,
        "pointers": ptrs,
        "item_id": 190,
        "item_count": count,
        "scope": "build-only; requires initialization success before behavior publication",
    }
