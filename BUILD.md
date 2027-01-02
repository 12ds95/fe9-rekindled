# 从源码打包

**简体中文** · [English](BUILD.en.md)

在仓库根目录使用 POSIX shell。下面的命令在 macOS 上使用 Python 3.11、.NET SDK 10.0.405、JDK 11、Android SDK 34 和 Build Tools 34.0.0 验证。只构建一个平台时只需安装该平台工具和 Python 依赖。

请使用全新的输出目录、绝对路径和自备的未修改汉化 V1.2 GCZ。脚本使用当前 Python 解释器。Android 还需要 zip 和自行管理的签名密钥库。请勿将密钥和生成的资源提交到 Git。

~~~sh
python3.11 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-test.txt
export ROM="/absolute/path/GFEJ01.gcz"
export WORK="$PWD/build/installers"
sh tools/build_installer_recipes.sh
~~~

## 助手 dev198 镜像校验

构建游戏 dev197 的补丁指令仍需原始 GCZ。安装时两档均识别该 GCZ 及其解压后的 GCM 或 ISO（1459978240 字节，SHA-256 `2e11f13d2739eaecab0b2cf88802ee27831695f565ea8ef6c8bd03de53ae052d`）。镜像不匹配时需明确接受风险。助手始终核对解压后的指令流摘要，并按实际生成的配置回读校验。更新指令流时请同步两端的指令流和配置摘要。

生成补丁指令后，用 JDK 和 .NET 10 对比两端核心。测试给自备的 GCM 临时添加 ISO 别名，再检查修改样本、重压缩样本、取消和还原。仅覆盖主机端核心逻辑。

~~~sh
python -IB tools/check_installer_images.py "$WORK" "$ROM" /absolute/path/GFEJ01.gcm
~~~

## dev189-hd1 可选高清补充

构建脚本还会用已验证的 full.ini 和 GCZ 生成 `ops/hd.gz`，内含 66 项改版纹理的映射、颜色参数与程序生成层。构建机无需高清包。用户生成时由本地 PNG 提供底图，助手不分发玩家的材质。变更改版配置需重新核对纹理键、源图与图集布局，再更新工具内的摘要及测试基准。

使用 JDK 和 .NET 10 运行 Java 和 C# 像素测试。用例覆盖缺失底图、已有目标、技能图集格子被占用及 2× 至 4× 输入，不涉及系统文件选择器和图像编解码器。

~~~sh
sh tests/hd_installer/check.sh "$WORK/ops/hd.gz"
~~~

## dev189-cn1 原生中文界面

两档最终配置都包含 132 项原生界面纹理汉化与 14 个物品通知片段。使用下方说明中的 plus.ini 或 full.ini。单独运行 verify.py 生成的 base-full.ini 和 vanilla 目录中的配置是中间文件，尚未应用 tools/native_ui.py。安装后冷启动并从普通存档继续，旧即时档会还原旧代码。安装助手仍可识别 dev175、dev189 和 dev190 的旧配置。

正常安装无需自定义纹理。已有配套中文高清材质的用户如需使用原始纹理键，开启高清纹理时还需启用 OnFrame 组「FE09 - Original UI keys for HD」，关闭高清时同步取消该组。切换后重新启动游戏。安装包不含高清贴图。

只需配置时直接使用生成的 plus.ini 或 full.ini，选一个重命名为 GFEJ01.ini。两份配置各自包含基础宽屏。不要合并两个文件。

## Windows x64

使用 .NET 10 SDK 运行核心检查并发布自带运行库的单文件程序，输出位于 `$WORK/windows`。交叉构建成功不能验证 Windows 界面或 Dolphin 行为。

~~~sh
sh windows/build.sh
~~~

## Android

将 ANDROID_HOME 指向 Android SDK，KEYSTORE 指向私有签名密钥库。apksigner 会提示输入密码。无人值守构建可让 KEY_PASS_FILE 指向本机密码文件。使用不同密钥签名的 APK 无法覆盖升级已发布的安装包。

~~~sh
export ANDROID_HOME="/absolute/path/android-sdk"
export KEYSTORE="/absolute/path/your-signing-key.jks"
RECIPES="$WORK/ops" sh android/build.sh
~~~

## 安装包核对

核对两个最终包内的补丁数据。不同签名、编译器和构建路径可能改变文件摘要。检查会将三份内嵌资源与重建结果逐一比较，不比较签名，也不要求可执行文件逐字节一致。

~~~sh
python3 tools/check_installer_packages.py "$WORK/ops" "$WORK"/windows/*.exe "$WORK"/*.apk
~~~

发布构建会核对输入输出摘要、指令数量和镜像保护检查数量。若有计划内调整，请验证两档后同步更新基准测试、原版增强生成器、android/compile_patch.py、android/Patch.java 和 windows/Core.cs。
