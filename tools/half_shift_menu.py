"""Compose the manual half-shift menu and modifiers."""

import json, struct
import laguz_half_lab as half
import laguz_transform_lab as active
from laguz_menu_preview import CONTAINER, LIST


def flat(blocks):
    return {
        a + i: int.from_bytes(v[i : i + 4], "big") for a, v in blocks.items() for i in range(0, len(v), 4)
    }


def ranges(words):
    groups = []
    for a, w in sorted(words.items()):
        if not groups or a != groups[-1][0] + len(groups[-1][1]):
            groups.append([a, bytearray()])
        groups[-1][1].extend(struct.pack(">I", w))
    return groups


def candidate(stone=False, localized=False):
    inv = json.loads((half.ROOT / "docs/laguz-menu-layout.json").read_text())
    words, hooks, preimages, labels = half.build()
    new, newlabels = active.build(inv, half_commit=labels["commit_state"], localized=localized)
    assert not set(flat(new)) & set(words), "Active menu overlaps half correction code"
    desired = {
        **flat(new),
        **words,
        **hooks,
        **active.laguz_manual.hooks(),
        active.SITE: active.branch(active.SITE, newlabels["dispatch"], True),
        CONTAINER: LIST,
    }
    if stone:
        import laguz_stone_lab

        sw, sh, _, _ = laguz_stone_lab.build()
        assert not set(sw) & set(desired) and not set(sh) & set(desired)
        desired.update(sw)
        desired.update(sh)
    return desired
