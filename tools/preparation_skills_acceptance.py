"""Validate the Sally redraw after leaving Skills in an isolated debug session."""
import argparse
import json
import struct

from preparation_skills import INSERT, OBJECT

FADE_PTR = 0x8036C7A0 - 0x78C0
DRAW, MEASURED = 0x801192DC, 0x8011930C


def check_fade(raw):
    # Native fade process +0x30. Busy clears on *both* dark and light
    # endpoints. Require a completed fade with a transparent final overlay.
    if len(raw) != 20:
        raise ValueError('Missing fade process sample')
    mode, flags, elapsed, duration, target, rgba = struct.unpack('>BxHHH4xfI', raw)
    if mode != 2 or flags != 2 or not duration or elapsed < duration or target != 0 or rgba & 255:
        raise ValueError(f'Obscured menu: mode={mode} flags={flags} alpha={rgba & 255}')
    return mode, elapsed, duration


def validate(trace, count):
    if trace.get('ok') is not True:
        raise ValueError('Failed RPC')
    if count not in (9, 10) or len(trace['hits']) != 2*count + 2:
        raise ValueError('Incomplete preparation menu trace')
    rows = {}
    order = []
    pending = None
    pairs = zip(trace['hits'], trace['memory_samples'], strict=True)
    for i, ((pc, _, row, width, used), samples) in enumerate(pairs):
        if pc != (DRAW, MEASURED)[i % 2]:
            raise ValueError('Missing paired draw or text measurement')
        font, entry, fade = (bytes.fromhex(s['data']) for s in samples)
        check_fade(fade)
        obj = struct.unpack_from('>I', entry, 4)[0]
        if pc == DRAW:
            pending = row, obj, struct.unpack_from('>f', font, 16)[0]
        elif pc == MEASURED and pending:
            if (row, obj) != pending[:2] or not 0 < used <= width:
                raise ValueError('Mismatched menu row or invalid text bounds')
            if pending[2] != (width - used) // 2:
                raise ValueError('Unexpected text position')
            if not obj or not font.split(b'\0', 1)[0]:
                raise ValueError('Missing row or empty text')
            if obj == OBJECT and font.split(b'\0', 1)[0] != bytes.fromhex('93c18b5a919589b5'):
                raise ValueError('Wrong Skills label')
            order.append(obj)
            rows[obj] = used
            pending = None
    expected = [0x803653F0 + 8*i for i in range(9)]
    if count == 9:  # Trial Maps omit Return to Base.
        del expected[4]
    expected.insert(INSERT, OBJECT)
    # A sample may begin partway through the menu. Require a complete
    # cycle in the proper order, followed by the same row one frame later.
    if order[0] not in expected:
        raise ValueError('Unknown first menu command')
    start = expected.index(order[0])
    if order != (expected * 2)[start:start + count + 1]:
        raise ValueError('Missing Skills row or incomplete menu')
    return rows


def capture(read, rpc, count):
    """Call after the editor has closed, with the native menu active."""
    address, = struct.unpack('>I', read(FADE_PTR, 4))
    if not 0x80000000 <= address <= 0x817FFFBC:
        raise ValueError('Invalid fade process')
    try:
        return rpc('profile', sites=[f'{DRAW:x}', f'{MEASURED:x}'],
                   regs=[64, 3, 29, 30, 31], hits=2*count+2, keep_paused=True,
                   memory_samples=[dict(register=3, length=40),
                                   dict(register=29, offset=0x30, length=14),
                                   dict(address=f'{address+0x30:x}', length=20)])
    finally:
        rpc('resume')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('trace', type=argparse.FileType('r'))
    parser.add_argument('--rows', type=int, choices=(9, 10), required=True)
    args = parser.parse_args()
    rows = validate(json.load(args.trace), args.rows)
    print(f'{len(rows)} rows, Skills width {rows[OBJECT]}, fade complete, alpha 0')
