"""Exercise both installer cores locally with privately supplied images and generated recipes."""
import argparse
import struct
import subprocess
import tempfile
import zlib
from pathlib import Path


def run(*cmd):
    subprocess.run(cmd, check=True)


def repack(prefix, target):
    # A small, differently compressed GCZ containing all the recipe's disc offsets.
    size = 16384
    blocks = [zlib.compress(prefix[i:i + size]) for i in range(0, len(prefix), size)]
    offsets, checks, data = bytearray(), bytearray(), bytearray()
    for block in blocks:
        offsets.extend(struct.pack('<Q', len(data)))
        checks.extend(struct.pack('<I', zlib.adler32(block)))
        data.extend(block)
    target.write_bytes(struct.pack('<IIQQII', 0xb10bc001, 0, len(data), len(prefix),
                                   size, len(blocks)) + offsets + checks + data)


def test(root, work, gcz, raw, tmp):
    android = root / 'android' if (root / 'android/Patch.java').exists() else root / 'tools/android_helper'
    windows = root / 'windows' if (root / 'windows/Core.cs').exists() else root / 'tools/windows_helper'
    run('javac', '--release', '8', '-encoding', 'UTF-8', '-d', tmp, android / 'Patch.java', android / 'Check.java')
    run('dotnet', 'build', windows / 'Check.csproj', '--artifacts-path', tmp / 'obj',
        f'-p:Recipes={work / "ops"}', '-c', 'Release')

    def compare(image, warn=False, changed=False):
        outputs = []
        for ed in ('plus', 'full'):
            out = tmp / (ed + '.ini')
            out.unlink(missing_ok=True)
            run('java', '-cp', tmp, 'org.fe9rekindled.installer.Check', image,
                work / 'ops' / (ed + '.gz'), out, ed.upper(), *(['--warn'] if warn else []))
            same = out.read_bytes() == (work / out.name).read_bytes()
            if same == changed:
                raise ValueError(f'Unexpected {ed} configuration for {image.suffix}')
            outputs.append(out)
        run('dotnet', tmp / 'obj/bin/Check/release/Check.dll', image, *outputs,
            '--warn' if warn else '--standard')
        print(f'PASS {image.suffix} warn={warn} changed_guards={changed}', flush=True)

    iso = tmp / 'same.iso'
    iso.symlink_to(raw)
    for image in (gcz, raw, iso):
        compare(image)
    # Keep the entire code area, simulate changed data outside it, and avoid another full copy.
    with raw.open('rb') as f:
        prefix = bytearray(f.read(4 << 20))
    edited = tmp / 'edited.gcm'
    with edited.open('wb') as f:
        f.write(prefix)
        f.truncate(raw.stat().st_size)
    compare(edited, warn=True)
    other = tmp / 'repacked.gcz'
    repack(prefix, other)
    compare(other, warn=True)
    # This word is read by both editions. The managed digest must follow the actual output.
    prefix[2895144] ^= 1
    modified = tmp / 'edited.iso'
    modified.write_bytes(prefix)
    compare(modified, warn=True, changed=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ('work', 'gcz', 'gcm'):
        parser.add_argument(arg, type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        test(Path(__file__).resolve().parents[1], args.work.resolve(), args.gcz.resolve(),
             args.gcm.resolve(), Path(tmp))
