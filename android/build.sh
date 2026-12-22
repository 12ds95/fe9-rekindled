#!/bin/sh
set -eu
: "${ANDROID_HOME:?Android SDK required}" "${WORK:?absolute output directory}" "${KEYSTORE:?private signing keystore}" "${ROM:?Chinese V1.2 GCZ}" "${RECIPES:?verified recipe directory}"
B="$ANDROID_HOME/build-tools/34.0.0"
J="$ANDROID_HOME/platforms/android-34/android.jar"
cd "$(dirname "$0")"
mkdir -p "$WORK"
APK="$WORK/FE9-Rekindled-0.2-dev189-hd1.apk"
test ! -e "$APK"
tmp=$(mktemp -d "$WORK/build.XXXXXX")
mkdir "$tmp/classes" "$tmp/assets" "$tmp/check"
javac --release 8 -encoding UTF-8 -d "$tmp/check" Patch.java Check.java
for ed in plus full; do
    cp "$RECIPES/$ed.gz" "$tmp/assets/"
    java -cp "$tmp/check" org.fe9rekindled.installer.Check "$ROM" "$tmp/assets/$ed.gz" "$tmp/$ed.ini" "$(echo "$ed"|tr a-z A-Z)"
done
cp "$RECIPES/hd.gz" "$tmp/assets/"
"$B/aapt2" compile --dir res -o "$tmp/res.zip"
"$B/aapt2" link -I "$J" --manifest AndroidManifest.xml -A "$tmp/assets" -o "$tmp/app.apk" "$tmp/res.zip"
javac --release 8 -encoding UTF-8 -cp "$J" -d "$tmp/classes" Main.java Store.java Patch.java Hd.java HdFolder.java
"$B/d8" --lib "$J" --min-api 28 --output "$tmp" "$tmp"/classes/org/fe9rekindled/installer/*.class
zip -qj "$tmp/app.apk" "$tmp/classes.dex"
"$B/zipalign" -f 4 "$tmp/app.apk" "$tmp/aligned.apk"
if [ -n "${KEY_PASS_FILE:-}" ]; then set -- --ks-pass "file:$KEY_PASS_FILE"; else set --; fi
"$B/apksigner" sign --ks "$KEYSTORE" "$@" --out "$APK" "$tmp/aligned.apk"
"$B/apksigner" verify --print-certs "$APK"
"$B/aapt2" dump permissions "$APK"
