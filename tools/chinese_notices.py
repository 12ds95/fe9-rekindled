"""Local GFEJ01 notification overlay. Only edit existing DOL literals in place."""

from pathlib import Path
import re

from build_playtest_bundle import groups

NAME = '$FE09 - Chinese item notices v1'
# Verified in system.gcf of the V1.2 translation, not Unicode -> SJIS.
CODES = dict(zip('获得已送入输队被偷走夺丢弃损坏将武器等级上升接收未能取到',
                 (0x8A6C, 0x93BE, 0xE5EB, 0x9197, 0x93FC, 0x9741, 0x91E0,
                  0x94ED, 0x95DE, 0x9196, 0x9244, 0x969A, 0x8AFC,
                  0x91B9, 0x97AB, 0x8FAB, 0x9590, 0x8AED, 0x9399, 0x8B89, 0x8FE3,
                  0x8FA1, 0x90DA, 0x9643, 0x96A2, 0x945C, 0x8EE6, 0x939E), strict=True))
# Offsets in the executable view, independent of recruitment and common.m.
# The overflow menu and weapon-level popup concatenate separate fragments.
TEXT = {
    0x80262F42: ('#P%03X%sが壊れてしまった', '#P%03X%s已损坏'),
    0x80265FB2: ('#P%03X%sは', '#P%03X%s将'),
    0x80265FBD: ('輸送隊に送られます', '送入输送队'),
    0x80265FD0: ('捨てられます', '被丢弃'),
    0x80266C57: ('武器レベル', '武器等级'),
    0x80266C69: ('が上がった', '上升'),
    0x80266CDC: ('#P%03X%sを受け取った', '收到#P%03X%s'),
    0x80266CF1: ('%dGを手に入れた', '获得%dG'),
    0x80266D01: ('#P%03X%sを受け取れなかった', '未能接收#P%03X%s'),
    0x80266D2E: ('#P%03X%sは輸送隊に送られます', '#P%03X%s将送入输送队'),
    0x80266D4B: ('#P%03X%sを盗まれた', '#P%03X%s被偷走'),
    0x80266D5E: ('#P%03X%sを盗んだ', '偷取#P%03X%s'),
    0x80266D6F: ('#P%03X%sを奪われた', '#P%03X%s被夺走'),
    0x80266D82: ('#P%03X%sを手に入れた', '获得#P%03X%s'),
}


def encode(text):
    return b''.join(c.encode('ascii') if c.isascii() else CODES[c].to_bytes(2, 'big') for c in text)


def words(rom):
    # Adjacent, unaligned strings can share a word. Merge their byte changes
    # before emitting one compare-before-write operation per aligned address.
    original, updated = {}, {}
    occupied = set()
    for addr, (jp, zh) in TEXT.items():
        before = jp.encode('cp932') + b'\0'
        after = encode(zh) + b'\0'
        pos = rom.fo(addr)
        if rom.D[pos-1:pos+len(before)] != b'\0' + before:
            raise ValueError(f'Unexpected literal at {addr:#x}')
        if len(after) > len(before) or re.findall(r'#P%03X%s|%dG', jp) != re.findall(r'#P%03X%s|%dG', zh):
            raise ValueError(f'Invalid substitution at {addr:#x}')
        for i, new in enumerate(after.ljust(len(before), b'\0')):
            byte = addr + i
            if byte in occupied:
                raise ValueError(f'Overlapping literals at {byte:#x}')
            occupied.add(byte)
            word, shift = byte & ~3, 8 * (3 - byte % 4)
            if word not in original:
                updated[word] = original[word] = rom.u32(word)
            updated[word] = (updated[word] & ~(255 << shift)) | (new << shift)
    return [(a, original[a], v) for a, v in updated.items() if v != original[a]]


def rows(rom):
    return [f'0x{a:08X}:dword:0x{v:08X}:0x{old:08X}' for a, old, v in words(rom)]


def fragment(rom):
    return '\n'.join(['[OnFrame]', NAME, *rows(rom), '[OnFrame_Enabled]', NAME, ''])


def attach(text, rom, enabled=True):
    from native_layout import check_text
    check_text(text)
    definitions, selected = groups(text)
    changes = rows(rom)
    if NAME in definitions:
        if definitions[NAME] == changes and (NAME in selected) == enabled:
            return text
        raise ValueError('Existing notification group differs')
    if text.count('[OnFrame_Enabled]\n') != 1 or text.count('[OnFrame]\n') != 1:
        raise ValueError('Expected a complete game profile')
    if enabled and (not selected or '[OnFrame_Disabled]' in text and
                    NAME in text.split('[OnFrame_Disabled]', 1)[1].split('\n[', 1)[0].splitlines()):
        raise ValueError('Cannot enable notices on a disabled profile')
    if text.split('[OnFrame]\n', 1)[1].split('\n[', 1)[-1].split('\n', 1)[0] != 'OnFrame_Enabled]':
        raise ValueError('Expected adjacent patch sections')
    result = text.replace('[OnFrame_Enabled]\n', '\n'.join(
        [NAME, *changes, '[OnFrame_Enabled]', *([NAME] if enabled else []), '']))
    check_text(result)
    return result


if __name__ == '__main__':
    import argparse
    import sys
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'rom'))
    import rom
    result = attach(args.source.read_text(), rom)
    with args.output.open('x', encoding='utf-8', newline='\n') as stream:
        stream.write(result)
