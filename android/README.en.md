# Android 0.2-dev190

[简体中文](README.md) · **English**

Reinstall your chosen profile after updating the app. [Changes](../docs/release-0.2-dev190.en.md)

**[Recommended · 0.2-dev175](https://github.com/12ds95/fe9-rekindled/releases/tag/v0.2-dev175)** · [Preview · 0.2-dev190](https://github.com/12ds95/fe9-rekindled/releases/tag/v0.2-dev190)

[dev175 installation guide](../docs/install-dev175.en.md) · [dev190 installation guide](../INSTALL.en.md#android-preview) · [Build from source](../BUILD.en.md)

Only official Dolphin is supported. If the picker lacks Dolphin Emulator, open Dolphin’s home screen first and look for GameSettings in the upper-left menu. Upgrade 0.1 or dev175 in place to keep the helper’s management records.

1. Back up your in-game saves and stop emulation. Launch official Dolphin once. Install the APK on Android 9 or later. Upgrade 0.1 or dev175 in place to retain ownership records.
2. Choose 原版增强 (Vanilla+) or 完整改版 (Full). Select the unmodified Chinese V1.2 GCZ. In the Android picker open the sidebar and grant access to Dolphin Emulator → GameSettings.
3. Install and wait for the read-back check. Open the same GCZ in Dolphin. Cold boot after switching. Do not load save states across editions or use Full saves containing new classes or items in Vanilla+.
4. Use 恢复安装前的配置 before uninstalling to remove the managed INI. The app leaves unrelated configurations alone.

## dev190 test coverage

**Android tested on a OnePlus 9R** with Android 14, official Dolphin 2609b and an existing shared directory. Upgrading from dev175, installing and verifying both profiles, switching both ways and restoring settings passed. Vanilla+ loaded a save. Full reached preparations on the first Trial Map. Mobile combat, HD generation and Windows remain untested.

The published APK was installed via ADB on a LE2100 (Dolphin build 43134). The helper retained directory access and recognized the configuration after restart. Both profiles matched the release files byte for byte. The player confirmed the Vanilla+ save load. Other devices, fresh private storage, version overrides and power loss were not tested.
