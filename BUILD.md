# 从源码打包 / Building the installers

在仓库根目录使用 POSIX shell。下面的命令在 macOS 上使用 Python 3.11、.NET SDK 10.0.405、JDK 11、Android SDK 34 和 Build Tools 34.0.0 验证。只构建一个平台时只需安装该平台工具和 Python 依赖。

Run from the repository root. Use a fresh output path, absolute paths and your own unmodified Chinese V1.2 GCZ. The scripts use the active Python interpreter. Android also needs zip and a signing keystore that you control. Keep keys and generated assets out of Git.

~~~sh
python3.11 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-test.txt
export ROM="/absolute/path/GFEJ01.gcz"
export WORK="$PWD/build/installers"
sh tools/build_installer_recipes.sh
~~~

只需配置时直接使用生成的 plus.ini 或 full.ini，选一个重命名为 GFEJ01.ini。两份配置各自包含基础宽屏。不要合并两个文件。

For the Windows x64 self-contained executable, run the core checks and publish with the .NET 10 SDK. The output goes to $WORK/windows. A successful cross-build does not validate Windows UI or Dolphin behavior.

~~~sh
sh windows/build.sh
~~~

For Android, point ANDROID_HOME to your SDK and KEYSTORE to a private signing keystore. apksigner prompts for a password. For unattended builds KEY_PASS_FILE may point to a local password file. A different signing key cannot upgrade the distributed APK in place.

~~~sh
export ANDROID_HOME="/absolute/path/android-sdk"
export KEYSTORE="/absolute/path/your-signing-key.jks"
RECIPES="$WORK/ops" sh android/build.sh
~~~

核对两个最终包内的补丁数据。不同签名、编译器和构建路径可能改变文件摘要。This check compares both embedded recipes to the rebuild. It does not compare signatures or require bit-identical executables.

~~~sh
python3 tools/check_installer_packages.py "$WORK/ops" "$WORK"/windows/*.exe "$WORK"/*.apk
~~~

The release builders pin input and output hashes, instruction counts and disc guard counts. For intentional changes update the reference tests, Vanilla+ generator, android/compile_patch.py, android/Patch.java and windows/Core.cs together after validating both editions.
