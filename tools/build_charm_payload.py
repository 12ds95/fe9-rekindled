"""Deterministic reserved-memory payload for a future guarded cold-boot loader.
This emits NO unconditional OnFrame writes and does not install anything.
"""

import hashlib
from pathlib import Path
from laguz_charm_bundle_lab import bundle, BASE, END, rom
from charm_ai import manifest as ai_manifest
from laguz_exhausted_commands_lab import build as commands
from laguz_charm_transfer_lab import build as transfer

ROOT = Path(__file__).resolve().parents[1]


def merge(parts):
    code = {}
    hooks = {}
    pre = {}
    owners = {}
    for name, w, h, p in parts:
        if set(w) & set(h):
            raise ValueError(f"{name}: code/hook overlap")
        if set(h) != set(p):
            raise ValueError(f"{name}: incomplete hook preimages")
        for a, v in {**w, **h}.items():
            if a in owners:
                raise ValueError(f"{name} overlaps {owners[a]} at {a:08x}")
            if a % 4 or not 0 <= v <= 0xFFFFFFFF:
                raise ValueError("Invalid word")
            owners[a] = name
        if any(not BASE <= a < END for a in w):
            raise ValueError("Code outside reserved arena")
        if any(BASE <= a < END for a in h):
            raise ValueError("Hook inside payload arena")
        for a, v in p.items():
            if rom.u32(a) != v:
                raise ValueError(f"Unknown native preimage {a:08x}")
        code.update(w)
        hooks.update(h)
        pre.update(p)
    return code, hooks, pre, owners


def build(item_id=120, *, exhausted_unit=None):
    w, h, p, _ = bundle(item_id)
    ai = ai_manifest(item_id)
    aw = {int(a, 16): int(v, 16) for a, v in ai["code"].items()}
    ah = {int(a, 16): int(v, 16) for a, v in ai["hooks"].items()}
    ap = {int(a, 16): int(v, 16) for a, v in ai["preimages"].items()}
    cw, ch, _ = commands(item_id, exhausted_unit=exhausted_unit)
    tw, th, _ = transfer(item_id)
    parts = [
        ("corelab4", w, h, p),
        ("ai-lab6", aw, ah, ap),
        ("commands-lab1", cw, ch, {a: rom.u32(a) for a in ch}),
        ("transfer-lab1", tw, th, {a: rom.u32(a) for a in th}),
    ]
    code, hooks, pre, owners = merge(parts)
    raw = b"".join(a.to_bytes(4, "big") + v.to_bytes(4, "big") for a, v in sorted(code.items()))
    return {
        "version": "charm-payload-lab0",
        "release_enabled": False,
        "onframe_emitted": False,
        "scope": "Loader input only; never write this unconditionally to an old savestate",
        "reservation": {"start": hex(BASE), "end": hex(END), "arena_hi": hex(BASE), "pool_hi": hex(BASE)},
        "dependencies": [
            "verified cold-boot arena reservation before pool initialization",
            "matching half/Stone Lv10 code and dispatcher",
            (
                "independent item190 allocation and registration"
                if item_id == 190
                else f"native item-init ID{item_id} laboratory module"
            ),
        ],
        "mutable_excluded": ["0x80005060"],
        "item_id": item_id,
        "item_id_is_test_placeholder": True,
        "code": {hex(a): hex(v) for a, v in sorted(code.items())},
        "hooks": {hex(a): hex(v) for a, v in sorted(hooks.items())},
        "preimages": {hex(a): hex(v) for a, v in sorted(pre.items())},
        "owners": {hex(a): n for a, n in sorted(owners.items())},
        "code_pairs_sha256": hashlib.sha256(raw).hexdigest(),
        "install_order": [
            "verify reservation and every dependency/preimage",
            "verify destination ownership",
            "write all payload code",
            "verify payload",
            "activate hooks last",
        ],
        "remaining": [
            "guarded native loader",
            "cold-boot runtime verification",
            "safe module OFF/rollback semantics",
            "ordinary-save regression",
        ],
    }
