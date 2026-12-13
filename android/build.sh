#!/bin/sh
# Build from a verified profile, then sign with a developer-owned key.
set -eu
: "${ANDROID_HOME:?Set ANDROID_HOME to the Android SDK}" "${WORK:?Set WORK to an empty absolute build directory}"
: "${KEYSTORE:?Set KEYSTORE to your signing keystore}" "${ROM:?Set ROM to your unmodified V1.2 GCZ}"
for path in "$WORK" "$KEYSTORE" "$ROM" "$ANDROID_HOME"; do
    case "$path" in /*) ;; *) echo "Absolute paths required" >&2; exit 1 ;; esac
done
B="$ANDROID_HOME/build-tools/34.0.0"
J="$ANDROID_HOME/platforms/android-34/android.jar"
cd "$(dirname "$0")"
SOURCE=$(cd .. && pwd)
APK="$WORK/FE9-Rekindled-dev175.apk"
test -f "$KEYSTORE" && test -f "$J" && test -f "$ROM" || { echo "Missing key, SDK or image" >&2; exit 1; }
test ! -e "$APK" || { echo "Choose a new WORK directory" >&2; exit 1; }
mkdir -p "$WORK"
tmp=$(mktemp -d "$WORK/build.XXXXXX")
mkdir "$tmp/classes" "$tmp/assets" "$tmp/check"
python3 "$SOURCE/verify.py" --rom "$ROM" --output "$tmp/ref.ini"
python3 -IB compile_patch.py "$SOURCE" "$tmp/ref.ini" "$ROM" "$tmp/assets/ops.gz"
javac --release 8 -d "$tmp/check" Patch.java Check.java
java -cp "$tmp/check" org.fe9rekindled.installer.Check "$ROM" "$tmp/assets/ops.gz" "$tmp/check.ini"
cmp "$tmp/ref.ini" "$tmp/check.ini"
"$B/aapt2" compile --dir res -o "$tmp/res.zip"
"$B/aapt2" link -I "$J" --manifest AndroidManifest.xml -A "$tmp/assets" -o "$tmp/app.apk" "$tmp/res.zip"
javac --release 8 -encoding UTF-8 -cp "$J" -d "$tmp/classes" Main.java Store.java Patch.java
"$B/d8" --lib "$J" --min-api 28 --output "$tmp" "$tmp"/classes/org/fe9rekindled/installer/*.class
zip -qj "$tmp/app.apk" "$tmp/classes.dex"
"$B/zipalign" -f 4 "$tmp/app.apk" "$tmp/aligned.apk"
"$B/apksigner" sign --ks "$KEYSTORE" --out "$APK" "$tmp/aligned.apk"
"$B/apksigner" verify --print-certs "$APK"
"$B/aapt2" dump permissions "$APK"
