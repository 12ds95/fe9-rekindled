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

### dev189-hd1 可选高清补充

构建脚本还会用已验证的 full.ini 和 GCZ 生成 `ops/hd.gz`，内含 66 项改版纹理的映射、颜色参数与程序生成层。构建机无需高清包。用户生成时由本地 PNG 提供底图，助手不分发玩家的材质。变更改版配置需重新核对纹理键、源图与图集布局，再更新工具内的摘要及测试基准。

Run the Java and C# pixel tests with a JDK and .NET 10. The fixture covers absent donors, existing targets, occupied skill cells and 2× through 4× inputs. It does not exercise the OS file pickers or image codecs.

~~~sh
sh tests/hd_installer/check.sh "$WORK/ops/hd.gz"
~~~

### dev189-cn1 原生中文界面

两档最终配置都包含 132 项原生界面纹理汉化与 14 个物品通知片段。使用下方说明中的 plus.ini 或 full.ini。单独运行 verify.py 生成的 base-full.ini 和 vanilla 目录中的配置是中间文件，尚未应用 tools/native_ui.py。安装后冷启动并从普通存档继续，旧即时档会还原旧代码。安装助手仍可识别 dev189 的旧配置。

正常安装无需自定义纹理。已有配套中文高清材质的用户如需使用原始纹理键，开启高清纹理时还需启用 OnFrame 组「FE09 - Original UI keys for HD」，关闭高清时同步取消该组。切换后重新启动游戏。安装包不含高清贴图。

The two final profiles include native Chinese UI labels and item messages. Use the final output of build_installer_recipes.sh and cold boot with an ordinary save. No external textures are required. Enable the “Original UI keys for HD” group only with matching Chinese HD textures.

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

核对两个最终包内的补丁数据。不同签名、编译器和构建路径可能改变文件摘要。This check compares all three embedded resources to the rebuild. It does not compare signatures or require bit-identical executables.

~~~sh
python3 tools/check_installer_packages.py "$WORK/ops" "$WORK"/windows/*.exe "$WORK"/*.apk
~~~

The release builders pin input and output hashes, instruction counts and disc guard counts. For intentional changes update the reference tests, Vanilla+ generator, android/compile_patch.py, android/Patch.java and windows/Core.cs together after validating both editions.
