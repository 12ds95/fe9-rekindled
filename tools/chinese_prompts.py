"""Guarded, cold-boot OnFrame corrections for the Chinese GFEJ01 message bank."""

NAME = "$FE09 - Chinese prompts v1"
# Keys are offsets in common.m, including the 32-byte header. Values use
# verified glyph indices from this translation, not Unicode-to-Shift-JIS.
# Native common.m addresses read through MESS_EDU_EXP_BONUS_CONFIRM.
# Vanilla+ omits the expanded Tactical data before the message bank.
BASE = 0x809628C0
NO_RECRUIT_BASE = 0x80962880
PLUS_BASE = 0x80962520
CONFIRM = 0x8610
EDITS = {
    CONFIRM: (
        "404024307d5092c789c18c768e5a984a81480000",
        "408e679770407b307d508c6f95c0984a81480000",
    ),  # 使用@{0}P经验吗？
    0x9AC0: ("4995662040243020", "49956620407b307d"),  # 还可以选择 @{0}人
    0x5310: (
        "838c8378838b8250824f88c88fe38e6797708d400a89c288c894f89045000000",
        "93998b898250824f88c88fe38e6797708d400a89c288c894f890450000000000",
    ),  # 等级１０以上使用后可以转职
    0x2E2C: ("c88b7983" + "418ffc95", "c88b7991" + "958ffc95"),  # 装饰品
    0x10F98: ("82cc9058", "94569058"),  # 塞利诺斯之森
}
for i, (kana, initial) in enumerate(zip("あかさたなはまやら", "ＡＫＳＴＮＨＭＹＲ")):
    EDITS[0x11350 + 8 * i] = (
        (kana + "行").encode("cp932").hex(),
        (initial + "行").encode("cp932").hex(),
    )


def words(bank=None, *, base=BASE):
    for off, (old, new) in sorted(EDITS.items()):
        raw, dst = bytes.fromhex(old), bytes.fromhex(new)
        assert off % 4 == 0 and len(raw) == len(dst) and len(raw) % 4 == 0
        if bank is not None and bank[off : off + len(raw)] != raw:
            raise ValueError(hex(off))
        for j in range(0, len(raw), 4):
            a, b = [int.from_bytes(v[j : j + 4], "big") for v in [raw, dst]]
            if a != b:
                assert a
                yield base + off + j, a, b


def fragment(bank=None):
    lines = [
        f"0x{addr:08X}:dword:0x{new:08X}:0x{old:08X}" for addr, old, new in words(bank)
    ]
    return "\n".join(["[OnFrame]", NAME, *lines, "[OnFrame_Enabled]", NAME, ""])


def merge(src, bank=None):
    frag = fragment(bank)
    if NAME in src:
        if (
            all(line in src.splitlines() for line in frag.splitlines())
            and src.count(NAME) == 2
        ):
            return src
        raise ValueError("conflicting prompt group")
    assert src.count("[OnFrame]") == src.count("[OnFrame_Enabled]") == 1
    return src.replace("[OnFrame_Enabled]", frag.split("\n", 1)[1].rstrip())


def guarded(base=BASE):
    from chinese_dialogue import raw_bank
    return list(words(raw_bank("Mess/common.m"), base=base))


def rows(base):
    return [
        f"0x{addr:08X}:dword:0x{new:08X}:0x{old:08X}" for addr, old, new in guarded(base)
    ]


def full_rows():
    # Enabling recruitment moves common.m by 64 bytes. Validate *both* banks,
    # including the shared address for the first/last kana index, before using
    # a single switch. No guard may match the other layout, even after a frame.
    from chinese_dialogue import raw_bank
    lines = rows(BASE) + rows(NO_RECRUIT_BASE)
    for base in (BASE, NO_RECRUIT_BASE):
        data = raw_bank("Mess/common.m")
        expected = bytearray(data)
        for a, _, v in guarded(base):
            expected[a-base:a-base+4] = v.to_bytes(4, "big")
        actual = bytearray(data)
        for count in (25, 0):
            changed = 0
            for line in lines:
                addr, _, new, old = line.split(":")
                offset = int(addr, 16) - base
                if actual[offset:offset+4] == bytes.fromhex(old[2:]):
                    actual[offset:offset+4] = bytes.fromhex(new[2:])
                    changed += 1
            assert actual == expected and changed == count
    return lines


def add(definitions, enabled=None, *, base=BASE):
    if NAME in definitions:
        raise ValueError("Duplicate Chinese text group")
    definitions[NAME] = rows(base)
    if enabled is not None:
        enabled.append(NAME)


def metadata(base=BASE):
    import chinese_dialogue as dialogue
    edits = list(dialogue.changes())
    return dict(group=NAME, common=hex(base), guarded_words=len(guarded(base)), messages=len({r[0] for r in edits}),
                corrections=len(edits), sites=list(map(hex, dialogue.SITES)),
                arena=[hex(dialogue.START), hex(dialogue.END)], requires_hires=False)
