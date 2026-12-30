# Android 0.2-dev196

[简体中文](README.md) · **English**

Reinstall your chosen profile after updating the app. [Changes](../docs/release-0.2-dev196.en.md)

**[Recommended · 0.2-dev175](https://github.com/12ds95/fe9-rekindled/releases/tag/v0.2-dev175)** · [Fixes · 0.2-dev196](https://github.com/12ds95/fe9-rekindled/releases/tag/v0.2-dev196)

[dev175 installation guide](../docs/install-dev175.en.md) · [dev196 installation guide](../INSTALL.en.md#android-preview) · [Build from source](../BUILD.en.md)

Only official Dolphin is supported. If the picker lacks Dolphin Emulator, open Dolphin’s home screen first and look for GameSettings in the upper-left menu. Upgrade the installed app in place to keep the helper’s management records.

1. Back up your in-game saves and stop emulation. Launch official Dolphin once. Install the APK on Android 9 or later. Upgrade the installed app in place to retain ownership records.
2. Choose 原版增强 (Vanilla+) or 完整改版 (Full). Select the unmodified Chinese V1.2 GCZ. In the Android picker open the sidebar and grant access to Dolphin Emulator → GameSettings.
3. Install and wait for the read-back check. Open the same GCZ in Dolphin. Cold boot after switching. Do not load save states across editions or use Full saves containing new classes or items in Vanilla+.
4. Use 恢复安装前的配置 before uninstalling to remove the managed INI. The app leaves unrelated configurations alone.

## dev196 test coverage

Both dev196 packages were built on Mac. Core logic and embedded resources were checked. **Neither Android nor Windows has been tested on a device for this release.**
