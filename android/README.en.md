# Android 0.2-dev196

[简体中文](README.md) · **English**

Reinstall your chosen profile after updating the app. [Changes](../docs/release-0.2-dev196.en.md)

**For a first playthrough, we recommend [0.2-dev175](https://github.com/12ds95/fe9-rekindled/releases/tag/v0.2-dev175).** **Choose the latest prerelease, [0.2-dev196](https://github.com/12ds95/fe9-rekindled/releases/tag/v0.2-dev196), for faster turns or fixes to issues such as the game stopping after the Chapter 8 defense.**

[dev175 installation guide](../docs/install-dev175.en.md) · [dev196 installation guide](../INSTALL.en.md#android-preview) · [Build from source](../BUILD.en.md)

Only official Dolphin is supported. If the picker lacks Dolphin Emulator, open Dolphin’s home screen first and look for GameSettings in the upper-left menu. Upgrade the installed app in place to keep the helper’s management records.

1. Back up your in-game saves and stop emulation. Launch official Dolphin once. Install the APK on Android 9 or later. Upgrade the installed app in place to retain ownership records.
2. Choose 原版增强 (Vanilla+) or 完整改版 (Full). Select the unmodified Chinese V1.2 GCZ. In the Android picker open the sidebar and grant access to Dolphin Emulator → GameSettings.
3. Install and wait for the read-back check. Open the same GCZ in Dolphin. Cold boot after switching. Do not load save states across editions or use Full saves containing new classes or items in Vanilla+.
4. Use 恢复安装前的配置 before uninstalling to remove the managed INI. The app leaves unrelated configurations alone.

## dev196 test coverage

On a OnePlus 9R running Android 14 and official Dolphin 2609b, we upgraded the installer in place via ADB, installed both profiles, switched in both directions, rechecked the installed files and restored the previous configuration. In Full, we cold-booted the game and opened the Chapter 1 map menu from a copy of an in-game save.

We used an existing shared Dolphin directory. The installer rejected an incorrect folder and a non-GCZ file. After we interrupted a profile switch and reopened the installer, the original profile was intact. This check excluded HD textures. We built both packages on Mac and checked core logic and embedded resources. Windows remains untested on hardware.
