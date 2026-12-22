#!/bin/sh
# Generate both profiles with this checkout.
set -eu
: "${ROM:?V1.2 GCZ}" "${WORK:?New absolute output directory}"
for path in "$ROM" "$WORK"; do
    case "$path" in /*) ;; *) echo 'Absolute paths required' >&2; exit 1;; esac
done
cd "$(dirname "$0")"
SOURCE=$(cd .. && pwd)
mkdir -p "$(dirname "$WORK")"
mkdir "$WORK"
mkdir "$WORK/ops"
python3 -IB "$SOURCE/verify.py" --rom "$ROM" --output "$WORK/base-full.ini"
python3 -IB build_vanilla_plus.py --rom "$ROM" --out "$WORK/vanilla"
FE9_ROM="$ROM" python3 -IB native_ui.py "$WORK/base-full.ini" "$WORK/full.ini"
FE9_ROM="$ROM" python3 -IB native_ui.py "$WORK/vanilla/GFEJ01.ini" "$WORK/plus.ini"
for ed in plus full; do
    python3 -IB ../android/compile_patch.py "$SOURCE" "$WORK/$ed.ini" "$ROM" "$WORK/ops/$ed.gz"
done
FE9_ROM="$ROM" python3 -IB cn_hd/installer_hd.py "$WORK/full.ini" "$WORK/ops/hd.gz"
