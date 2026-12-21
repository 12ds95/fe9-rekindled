"""Rebuild the portable PowerPC image with ziglang 0.13.0 and pyelftools."""
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib,json,os,subprocess
from elftools.elf.elffile import ELFFile

HERE=Path(__file__).resolve().parent
def build():
    zig=os.environ.get('ZIG','zig')
    def run(*args):
        subprocess.run([zig,*args],check=True,cwd=HERE)
    with TemporaryDirectory() as d:
        obj=Path(d)/'record.o'
        elf=Path(d)/'record.elf'
        run('cc','-target','powerpc-freestanding-none','-mcpu=750','-Oz','-ffreestanding',
            '-fno-builtin','-fno-pic','-fno-stack-protector','-Wall','-Werror',
            '-c','record.c','-o',obj)
        run('ld.lld','-m','elf32ppc','-T','record.ld','-o',elf,obj)
        with elf.open('rb') as f:
            e=ELFFile(f)
            code=e.get_section_by_name('.text')
            zero=e.get_section_by_name('.bss')
            sym={x.name:x['st_value'] for x in e.get_section_by_name('.symtab').iter_symbols()
                 if x.name in ['menu','source','begin','finish','ctx','edition','notice','save_script','load_script']}
            end=zero['sh_addr']+zero['sh_size']
            print(hex(code['sh_addr']),code['sh_size'],hex(end),{k:hex(v) for k,v in sym.items()})
            assert code['sh_addr']==0x817c2800 and end<=0x817c6000
            raw=code.data().hex()
            words={'symbols':sym,'end':end,'code':[raw[i:i+96] for i in range(0,len(raw),96)]}
            words['sources']={k:hashlib.sha256((HERE/k).read_bytes()).hexdigest()
                              for k in ('record.c','record.ld','labels.h','compile.py')}
            (HERE/'image.json').write_text(json.dumps(words,indent=2,sort_keys=True)+'\n')
if __name__=='__main__':build()
