"""Guarded FIFO marker at GFEJ01's native full-battle dispatch."""

from hashlib import sha256
import json

from guest_battle_effect_guard import TAG
from laguz_human_counter import DEFENDER, USES, WEAPON
from laguz_transform_lab import branch, rom
from patch_ppc import PPC

SITE, ENTRY, END = 0x800279EC, 0x817CDD00, 0x817CDD40
PREIMAGE = 0x90050CAC  # stw r0,0xcac(r5)
GROUP = "FE09 - Full battle transition pipeline marker (lab0)"
THORON_GROUP = "FE09 - Full Thoron transition pipeline marker (lab1)"
AURA_GROUP = "FE09 - Full Aura transition pipeline marker (lab0)"
FIMBULVETR_GROUP = "FE09 - Full Fimbulvetr transition pipeline marker (lab0)"
WEAPON_PAIR_GROUP = "FE09 - Full battle weapon pipeline signal (lab0)"
RESULT_GROUP = "FE09 - Full battle resolved pipeline signal (lab0)"
COLD_GROUP = "FE09 - Full battle compositor prewarm (lab0)"
COLD_FLAG = 0x800055E0
BP_PACKET = 0x6A465700
WEAPON_PAIR_PACKET = 0x6A610000
RESULT_PACKET = 0x6A620000
RESULT_QUEUE, RESULT_QUEUE_SIZE = 0x8A4, 0x200
ASTRA_EVENT, LUNA_EVENT = 0x37, 0x3F
THORON_ID, AURA_ID, FIMBULVETR_ID, ITEM_ID = 92, 98, 88, 14
EQ, NE, LT, LE, GT = 0x41820000, 0x40820000, 0x41800000, 0x40810000, 0x41810000


def pack_active_weapons(code, battle_register, *, resolved=False):
    """Add two active battle-slot IDs to the FIFO packet already in r10."""
    for side, skip in ((0, "counter"), (DEFENDER, "emit")):
        code.lbz(11, battle_register, side + USES)
        code.x(954, 11, 11, 0, True)  # extsb. r11,r11
        # The resolved exchange can already have spent the last use.
        code.j(LT if resolved else LE, skip)
        code.lwz(11, battle_register, side + WEAPON)
        code.cmp(11, 0)
        code.j(EQ, skip)
        code.lhz(11, 11, ITEM_ID)
        code.cmp(11, 255)
        code.j(GT, skip)
        if side == 0:
            code.slwi(11, 11, 8)
        code.add(10, 10, 11)
        code.label(skip)


def emit_mastery_result(code):
    """Report supported native events from the already resolved combat queue."""
    code.stw(8, 1, 20)
    code.stw(9, 1, 24)
    code.addi(8, 5, RESULT_QUEUE)
    code.addi(9, 8, RESULT_QUEUE_SIZE)
    code.load_address(10, RESULT_PACKET)
    code.label("event")
    code.lbz(11, 8, 0)
    code.cmp(11, 0)
    code.j(EQ, "emit_result")
    code.cmp(11, ASTRA_EVENT)
    code.j(NE, "check_luna")
    code.d(24, 10, 10, 1)  # ori r10,r10,1
    code.label("check_luna")
    code.cmp(11, LUNA_EVENT)
    code.j(NE, "next_event")
    code.d(24, 10, 10, 2)
    code.label("next_event")
    code.addi(8, 8, 4)
    code.cmpw(8, 9)
    code.j(NE, "event")
    code.label("emit_result")
    code.load_address(12, 0xCC008000)
    code.li(11, 0x61)
    code.stb(11, 12, 0)
    code.stw(10, 12, 0)
    code.lwz(8, 1, 20)
    code.lwz(9, 1, 24)


def payload(*, thoron_only=False, cold=False, weapon_id=None, weapon_pair=False, resolved=False):
    """Preserve the native full-mode flag and the following battle-launch hook."""
    if thoron_only:
        assert weapon_id is None
        weapon_id = THORON_ID
    scoped = weapon_id is not None
    assert sum((cold, scoped, weapon_pair, resolved)) <= 1
    weapon_pair = weapon_pair or resolved
    assert not scoped or 0 < weapon_id <= 255
    guarded = cold or scoped or weapon_pair
    stack = 32 if weapon_pair else 16
    limit = ENTRY + (0x140 if resolved else 0x100)
    code = PPC(ENTRY, limit if guarded else END)
    code.e(PREIMAGE)
    code.d(37, 1, 1, -stack)  # stwu r1,-stack(r1)
    code.stw(11, 1, 8)
    code.stw(12, 1, 12)
    if guarded:
        code.e(0x7D800026)  # mfcr r12
        code.stw(12, 1, 4)
    if weapon_pair:
        code.stw(10, 1, 16)
        if resolved:
            emit_mastery_result(code)
        code.load_address(10, WEAPON_PAIR_PACKET)
        pack_active_weapons(code, 5, resolved=resolved)
    if cold:
        code.load_address(11, COLD_FLAG)
        code.lwz(11, 11, 0)
        code.cmp(11, 1)
        code.j(NE, "restore_cr")
    if scoped:
        # Match the real attack/counter slots. The display snapshot can still
        # hold an item when the active weapon has been removed from the round.
        for side, fallback in ((0, "defender"), (DEFENDER, "restore_cr")):
            code.lbz(11, 5, side + USES)
            code.x(954, 11, 11, 0, True)  # extsb. r11,r11
            code.j(LE, fallback)
            code.lwz(11, 5, side + WEAPON)
            code.cmp(11, 0)
            code.j(EQ, fallback)
            code.lhz(11, 11, ITEM_ID)
            code.cmp(11, weapon_id)
            if side == 0:
                code.j(EQ, "emit")
                code.label(fallback)
            else:
                code.j(NE, fallback)
        code.label("emit")
    code.load_address(12, 0xCC008000)
    code.li(11, 0x61)
    code.stb(11, 12, 0)
    if weapon_pair:
        code.stw(10, 12, 0)
        code.lwz(10, 1, 16)
    else:
        code.load_address(11, BP_PACKET)
        code.stw(11, 12, 0)
    if guarded:
        code.label("restore_cr")
        code.lwz(12, 1, 4)
        code.e(0x7D880120)  # mtcrf 0x80,r12
    code.lwz(11, 1, 8)
    code.lwz(12, 1, 12)
    code.addi(1, 1, stack)
    code.tail(SITE + 4)
    return code.finish()


def tactical_extension():
    """Publish the switchable full-battle hook after Tactical initialization."""
    assert rom.u32(SITE) == PREIMAGE and rom.u32(COLD_FLAG) == 0
    return payload(cold=True), {SITE: branch(SITE, ENTRY)}, {SITE: PREIMAGE}


def rows(tactical_words, *, thoron_only=False, weapon_id=None, weapon_pair=False, resolved=False):
    assert SITE not in tactical_words
    assert rom.u32(SITE) == PREIMAGE
    patch = {
        address: (word, address ^ TAG)
        for address, word in payload(
            thoron_only=thoron_only, weapon_id=weapon_id, weapon_pair=weapon_pair, resolved=resolved
        ).items()
    }
    assert all(tactical_words.get(address) == before for address, (_, before) in patch.items())
    patch[SITE] = (branch(SITE, ENTRY), PREIMAGE)
    return patch


def ini(patch, *, enabled=False, thoron_only=False, group=None):
    body = "".join(
        f"0x{address:08X}:dword:0x{word:08X}:0x{before:08X}\n" for address, (word, before) in patch.items()
    )
    group = group or (THORON_GROUP if thoron_only else GROUP)
    section = "OnFrame_Enabled" if enabled else "OnFrame_Disabled"
    return f"[OnFrame]\n${group}\n{body}[{section}]\n${group}\n"


def build(
    output, *, thoron_only=False, aura_only=False, fimbulvetr_only=False, weapon_pair=False, resolved=False
):
    from tactical_disarm_image import candidate

    assert sum((thoron_only, aura_only, fimbulvetr_only, weapon_pair, resolved)) <= 1
    images = [
        candidate(
            swords=True,
            knives=True,
            recruitment=recruitment,
            recruitment_full=recruitment,
            battle_redraw=True,
        )[1]
        for recruitment in (False, True)
    ]
    weapon_id, group = None, None
    if aura_only:
        weapon_id, group = AURA_ID, AURA_GROUP
    elif fimbulvetr_only:
        weapon_id, group = FIMBULVETR_ID, FIMBULVETR_GROUP
    elif weapon_pair:
        group = WEAPON_PAIR_GROUP
    elif resolved:
        group = RESULT_GROUP
    options = dict(thoron_only=thoron_only, weapon_id=weapon_id, weapon_pair=weapon_pair, resolved=resolved)
    patch = rows(images[0], **options)
    assert rows(images[1], **options) == patch
    text = "# Validated Tactical fixture only. Requires the matching Dolphin experiment.\n"
    text += ini(patch, thoron_only=thoron_only, group=group)
    output.write_text(text, encoding="utf-8")
    manifest = {
        "game_id": "GFEJ01",
        "version": "lab1" if thoron_only else "lab0",
        "default_enabled": False,
        "hook": hex(SITE),
        "entry": hex(ENTRY),
        "words": len(patch),
        "ini_sha256": sha256(text.encode()).hexdigest(),
    }
    if thoron_only:
        manifest["weapon"] = {"name": "IID_THORON", "id": THORON_ID}
    if aura_only:
        manifest["weapon"] = {"name": "IID_AURA", "id": AURA_ID}
    if fimbulvetr_only:
        manifest["weapon"] = {"name": "IID_FIMBULVETR", "id": FIMBULVETR_ID}
    if weapon_pair:
        manifest["fifo_prefix"] = hex(WEAPON_PAIR_PACKET)
    if resolved:
        manifest["fifo_prefixes"] = [hex(RESULT_PACKET), hex(WEAPON_PAIR_PACKET)]
        manifest["mastery_events"] = {"astra": hex(ASTRA_EVENT), "luna": hex(LUNA_EVENT)}
    output.with_suffix(".json").write_text(json.dumps(manifest, indent=2) + "\n")
