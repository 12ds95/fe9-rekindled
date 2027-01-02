# Building the installers

[简体中文](BUILD.md) · **English**

Run these commands from the repository root in a POSIX shell. They were verified on macOS with Python 3.11, .NET SDK 10.0.405, JDK 11, Android SDK 34 and Build Tools 34.0.0. For one platform, install only its toolchain and the Python dependencies.

Use a fresh output path, absolute paths and your own unmodified Chinese V1.2 GCZ. The scripts use the active Python interpreter. Android also needs zip and a signing keystore that you control. Keep keys and generated assets out of Git.

~~~sh
python3.11 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-test.txt
export ROM="/absolute/path/GFEJ01.gcz"
export WORK="$PWD/build/installers"
sh tools/build_installer_recipes.sh
~~~

## Installer dev198 image checks

Building game dev197 recipes still requires the original GCZ. At install time, both profiles recognize that GCZ and its uncompressed GCM or ISO equivalent (1459978240 bytes, SHA-256 `2e11f13d2739eaecab0b2cf88802ee27831695f565ea8ef6c8bd03de53ae052d`). A mismatch requires explicit approval. The helper always checks the decompressed recipe hash and verifies the written configuration against the actual output. When updating recipes, update both cores’ recipe and configuration hashes.

After creating the recipes, use a JDK and .NET 10 to compare both cores. The test uses a temporary ISO alias of your GCM, then checks modified and recompressed samples, cancellation and restoration. These are host tests only.

~~~sh
python -IB tools/check_installer_images.py "$WORK" "$ROM" /absolute/path/GFEJ01.gcm
~~~

## dev189-hd1 optional HD supplement

The script also uses the verified full.ini and GCZ to build `ops/hd.gz`, with mappings, color parameters and procedural layers for 66 mod textures. The build machine needs no HD pack. The player’s local PNGs supply the source images during generation. The helper does not redistribute them. After a profile change, recheck texture keys, source images and atlas layout before updating tool hashes and test baselines.

Run the Java and C# pixel tests with a JDK and .NET 10. The fixture covers absent donors, existing targets, occupied skill cells and 2× through 4× inputs. It does not exercise the OS file pickers or image codecs.

~~~sh
sh tests/hd_installer/check.sh "$WORK/ops/hd.gz"
~~~

## dev189-cn1 native Chinese interface

Both final profiles include 132 translated native interface textures and 14 item notification fragments. Use plus.ini or full.ini as described below. Running verify.py alone yields base-full.ini and the profiles under vanilla, intermediate files without tools/native_ui.py. Cold boot after installation and load an in-game save. Old save states can restore old code. The helper still recognizes configurations from dev175, dev189 and dev190.

Normal installation requires no custom textures. If a matching Chinese HD pack needs original texture keys, enable the OnFrame group “FE09 - Original UI keys for HD” when enabling HD textures and disable both together. Restart the game after switching. Installers do not include an HD pack.

For configuration only, rename either plus.ini or full.ini to GFEJ01.ini. Both contain the base widescreen patch. Never combine them.

## Windows x64

For the Windows x64 self-contained executable, run the core checks and publish with the .NET 10 SDK. The output goes to $WORK/windows. A successful cross-build does not validate Windows UI or Dolphin behavior.

~~~sh
sh windows/build.sh
~~~

## Android

For Android, point ANDROID_HOME to your SDK and KEYSTORE to a private signing keystore. apksigner prompts for a password. For unattended builds KEY_PASS_FILE may point to a local password file. A different signing key cannot upgrade the distributed APK in place.

~~~sh
export ANDROID_HOME="/absolute/path/android-sdk"
export KEYSTORE="/absolute/path/your-signing-key.jks"
RECIPES="$WORK/ops" sh android/build.sh
~~~

## Package checks

Check the patch data inside both packages. Signatures, compilers and build paths can affect file hashes. The check compares all three embedded resources against the rebuild without comparing signatures or requiring byte-identical executables.

~~~sh
python3 tools/check_installer_packages.py "$WORK/ops" "$WORK"/windows/*.exe "$WORK"/*.apk
~~~

The release builders pin input and output hashes, instruction counts and disc guard counts. For intentional changes update the reference tests, Vanilla+ generator, android/compile_patch.py, android/Patch.java and windows/Core.cs together after validating both editions.
