"""Rebuild the development reference in disposable storage, without installing it."""

import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent


def verify(path, output=None):
    if not __debug__:
        raise RuntimeError("Use regular Python, without -O or -OO")
    path = path.expanduser().resolve(strict=True)
    if output is not None:
        output = output.expanduser()
        if output.exists():
            raise FileExistsError(f"Output already exists: {output}")
    with tempfile.TemporaryDirectory(prefix="fe9 rekindled ") as folder:
        scratch = Path(folder)
        for directory in ("tools", "patches", "rom", "tests", "docs"):
            target = scratch / directory
            target.mkdir()
            for source in (ROOT / directory).iterdir():
                if source.name == "chinese_dialogue.tsv" or (source.suffix in (".py", ".json") and source.name != "manifest.json"):
                    shutil.copyfile(source, target / source.name)
        trial = scratch / "tools" / "trial_record"
        trial.mkdir()
        for name in ("__init__.py", "record.c", "labels.h", "record.ld", "compile.py", "image.json"):
            shutil.copyfile(ROOT / "tools" / "trial_record" / name, trial / name)
        shutil.copyfile(ROOT / "VERSION", scratch / "VERSION")
        env = {**os.environ, "FE9_ROM": str(path)}
        subprocess.run(
            [sys.executable, "-IB", "-X", "utf8", "tests/reference.py"],
            cwd=scratch,
            env=env,
            check=True,
        )
        if output is not None:
            data = (scratch / "GFEJ01.ini").read_bytes()
            with output.open("xb") as dest:
                dest.write(data)
            print(f"Wrote {output}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rom", type=Path, required=True, help="Unmodified GFEJ01 Chinese V1.2 GCZ")
    parser.add_argument("--output", type=Path, help="Write the full OnFrame profile to a new file")
    args = parser.parse_args()
    try:
        verify(args.rom, args.output)
    except (OSError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"Verification failed: {error}\n")
