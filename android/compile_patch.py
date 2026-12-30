"""Compile verified dev196 OnFrame operations for both offline installers.
Keep generated files local. They include changes derived from the supplied game.
"""
from pathlib import Path
import sys, hashlib, struct, gzip, collections

if not __debug__:
    raise RuntimeError('Use Python without -O or -OO for input validation')

ROM = 'cf0e8f2c9e09d2e8a7f927268baa4975fe664be76efa59ef6e3dcdf11804c816'
FULL = 'd2a2e0d792d2b3b1da863bce7d1136f9d0801325784f839014656a1789ec7a5b'

PLUS = '390e60a63c357d7a241fbac9efc43b4a94f1b0787bbc5ef1e9a10fc604e9d455'

def compile_ops(source, profile, rom, output):
    sys.path.insert(0, str(source / 'tools'))
    from rom_patch import Gcz
    with rom.open('rb') as f:
        assert hashlib.file_digest(f, 'sha256').hexdigest() == ROM
    data = profile.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    assert digest in (FULL, PLUS)
    g = Gcz(rom)
    sections = [(a, a+s, g.dol_offset+o, g.read(g.dol_offset+o,s)) for a,s,o in g.sections]
    g.f.close()
    def original(a, v):
        for lo, hi, pos, section in sections:
            if lo <= a <= hi-4 and struct.unpack_from('>I',section,a-lo)[0]==v:
                return pos + a-lo
    codes = bytearray(b'FE9A')
    prev = 0
    types = collections.Counter()
    for row in data.decode('utf8').splitlines():
        if not row.startswith('0x'):
            s = (row+'\n').encode()
            codes += struct.pack('>BH', 0, len(s)) + s
            continue
        a, kind, v, *guard = row.split(':')
        assert kind == 'dword'
        a,v = int(a,16),int(v,16)
        op = 1
        arg = b''
        if guard:
            val = int(guard[0],16)
            offset = original(a,val)
            if offset is not None:
                op, arg = 3, struct.pack('>I',offset)
            else:
                op, arg = 2, struct.pack('>I',val)
        types[op] += 1
        codes += struct.pack('>BII',op,(a-prev)&0xffffffff,v) + arg
        prev = a
    assert sum(types.values()) == (410129 if digest == FULL else 147521) and types[3] == (409 if digest == FULL else 1061)
    with output.open('xb') as out:
        out.write(gzip.compress(codes+b'\xff',mtime=0))
    print('direct / guarded / guards from GCZ:', types,output.stat().st_size)

if __name__=='__main__':
    compile_ops(*(Path(x) for x in sys.argv[1:]))
