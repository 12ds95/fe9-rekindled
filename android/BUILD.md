# 构建 Android 助手 · Building the Android installer

从仓库根目录操作，先按[源码说明](../README.md#生成完整改版配置)准备 Python 3.11 虚拟环境并安装测试依赖。需要 JDK 11、Android SDK Platform 34、Build Tools 34.0.0、POSIX shell、zip、cmp 和自备的汉化 V1.2 GCZ。以下示例使用开发者自己的密钥。已有签名密钥时跳过生成步骤，妥善保存密钥，以便为自己的版本签署升级包。

Run from the repository root with the [Python 3.11 environment and test dependencies](../README.en.md#generate-the-full-profile). Use JDK 11, Android SDK Platform 34, Build Tools 34.0.0, a POSIX shell, zip, cmp and your own unmodified Chinese V1.2 GCZ. The example uses a developer-owned keystore. Skip key generation if you already have one. Keep it outside the repository and retain it for your own updates.

```sh
. .venv/bin/activate
export ANDROID_HOME="/absolute/path/to/android-sdk"
export ROM="/absolute/path/to/GFEJ01.gcz"
export WORK="$(mktemp -d)"
export KEYSTORE="$HOME/fe9-android.jks"
keytool -genkeypair -alias fe9 -keystore "$KEYSTORE" -keyalg RSA -keysize 2048 -validity 10000
sh android/build.sh
```

输出为 `$WORK/FE9-Rekindled-dev175.apk`。脚本先从镜像生成基准配置，通过 Python 测试，编译补丁指令，再用 Java 读取同一镜像还原配置并逐字节比对。编译 APK 时只从临时 assets 目录打包本次生成的 ops.gz。签名工具会提示输入密码。用自己的密钥签名后 APK 摘要会变化，不能直接覆盖不同签名的安装包。请先用原助手恢复，再切换版本。保留密钥和 APK，按需清理 WORK 中的本地中间文件，不要将其提交到 Git。

The output is `$WORK/FE9-Rekindled-dev175.apk`. The script rebuilds the reference, runs the Python tests, compiles the operations and uses Java to reconstruct and byte-compare the profile from the same image. The temporary assets folder includes only the new ops.gz. The signing tool prompts for your password. A different signing key changes the APK checksum and prevents an in-place upgrade over another signer. Restore with the old helper before switching. Keep your key and APK, clean up local intermediates in WORK when finished and keep generated data out of Git.
