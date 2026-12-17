"""Apply the FE09 patch in a temporary tree and test Dolphin's actual worker loop."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
PATCH = ROOT / "patches/dolphin/fe09-fifo-guard.patch"
TEST = ROOT / "tests/fe09_fifo_guard.cpp"
FILES = (
    "Common/BlockingLoop.h", "Common/Event.h", "Common/Flag.h",
    "Core/HW/ProcessorInterface.cpp", "Core/State.cpp",
    "VideoCommon/CommandProcessor.cpp", "VideoCommon/Fifo.cpp", "VideoCommon/Fifo.h",
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Local Dolphin Git repository")
    parser.add_argument("--ref", default="2609a", help="Unpatched Dolphin baseline")
    args = parser.parse_args()
    git = ["git", "-C", str(args.source.resolve())]
    base = subprocess.check_output(
        git + ["rev-parse", "--verify", "--end-of-options", args.ref + "^{commit}"], text=True
    ).strip()
    print("Dolphin", base, flush=True)
    with tempfile.TemporaryDirectory() as tmp:
        core = Path(tmp) / "Source/Core"
        for name in FILES:
            target = core / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(subprocess.check_output(git + ["show", f"{base}:Source/Core/{name}"]))
        subprocess.run(["git", "apply", "--whitespace=error", str(PATCH)], cwd=tmp, check=True)
        binary = Path(tmp) / "fifo-test"
        cc = [os.environ.get("CXX", "c++"), "-std=c++20", "-pthread", "-O2", "-I", str(core)]
        if sys.platform == "darwin":
            sdk = subprocess.check_output(["xcrun", "--show-sdk-path"], text=True).strip()
            cc += ["-isysroot", sdk, "-isystem", sdk + "/usr/include/c++/v1"]
        subprocess.run(cc + [str(TEST), "-o", str(binary)], check=True)
        subprocess.run([str(binary)], check=True, timeout=30)


if __name__ == "__main__":
    main()
