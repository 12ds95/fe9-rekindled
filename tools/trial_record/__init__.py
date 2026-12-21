"""Activation table for the two GFEJ01 Trial Map editions."""
import hashlib
import json
from pathlib import Path

from patch_ppc import branch

ROOT = Path(__file__).resolve().parent
START, END = 0x817C2800, 0x817C5000
HOOKS = {
    0x801E0174: (0x4BF97DB5, 'source'),
    0x8028A3E0: (0x80117E3C, 'begin'),
    0x8028A394: (0x8011794C, 'finish'),
    0x80117E28: (0x4BF0B969, 'menu'),
}


def build(plus=False):
    from laguz_transform_lab import rom
    image = json.loads((ROOT / 'image.json').read_text())
    for path, digest in image['sources'].items():
        if hashlib.sha256((ROOT / path).read_bytes()).hexdigest() != digest:
            raise ValueError('Rebuild trial_record/image.json with compile.py')
    symbols = image['symbols']
    raw = bytearray.fromhex(''.join(image['code']))
    assert START + len(raw) <= symbols['ctx'] < image['end'] <= END
    assert raw[symbols['edition'] - START] == 2
    raw[symbols['edition'] - START] = 1 if plus else 2
    raw.extend(bytes(image['end'] - START - len(raw)))
    words = {START + i: int.from_bytes(raw[i:i+4], 'big') for i in range(0, len(raw), 4)}
    sites, old = {}, {}
    for address, (expected, name) in HOOKS.items():
        assert rom.u32(address) == expected
        target = symbols[name]
        sites[address] = target if address >= 0x80280000 else branch(address, target, True)
        old[address] = expected
    return words, sites, old
