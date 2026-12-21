"""Compile verified dev188 OnFrame operations for both offline installers.
Keep generated files local. They include changes derived from the supplied game.
"""
from pathlib import Path
import sys, hashlib, struct, gzip, collections

if not __debug__:
    raise RuntimeError('Use Python without -O or -OO for input validation')

ROM = 'cf0e8f2c9e09d2e8a7f927268baa4975fe664be76efa59ef6e3dcdf11804c816'
FULL = '4c2bd52a19efebd5bbfa231e8e199f67a0270411d46930f80c4e3e447a786833'

PLUS = 'a030b6d406db46a530d1835d3fc5e9a991480fdba70ceff5f98a5524e5b2b05b'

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
    assert sum(types.values()) == (299223 if digest == FULL else 36735) and types[3] == (350 if digest == FULL else 1002)
    with output.open('xb') as out:
        out.write(gzip.compress(codes+b'\xff',mtime=0))
    print('direct / guarded / guards from GCZ:', types,output.stat().st_size)

if __name__=='__main__':
    compile_ops(*(Path(x) for x in sys.argv[1:]))
