# FE9 Rekindled · Android installer beta

[简体中文](README.md) · **English** · [Download APK](https://github.com/12ds95/fe9-rekindled/releases/download/android-v0.1-dev175/FE9-Rekindled-dev175.apk) · [Release and checksums](https://github.com/12ds95/fe9-rekindled/releases/tag/android-v0.1-dev175)

Installer `0.1-dev175` provides the **Full** edition. Both the installer and the game text are in Chinese. Installation runs offline without a PC, ADB, root, third-party emulators or all-files access. There is no device model restriction. Only one OnePlus 9R has been tested.

## Before installing

- Android 9 or later on a device capable of running [official Dolphin](https://dolphin-emu.org/download/). The installer requires the official website build **[2609b for Android](https://dl.dolphin-emu.org/releases/2609b/dolphin-2609b.apk)**. It checks the package name, version code `43134` and signing certificate. Other versions, including newer builds, are blocked. Avoid forced downgrades or uninstalling an existing emulator for this test.
- Store your original GFEJ01 Chinese V1.2 GCZ by 火花天龙剑 and 3DM locally. Renaming is fine. Recompression, previous widescreen edits or other releases fail the [input hash check](../README.en.md#generate-the-full-profile).
- Back up your in-game saves. Stop emulation and open the official Dolphin home screen once. Images sharing a game ID also share patches. A pre-existing `GameSettings/GFEJ01.ini` blocks a first install to preserve your settings.
- Your system file picker must show Dolphin's own document provider and grant persistent read/write access to its GameSettings folder.

## Install and start

1. Download **FE9-Rekindled-dev175.apk**, check its digest below and install it from your phone. Launch 苍炎再燃助手. GitHub's Source code archives are for developers.
2. Tap **选择游戏 GCZ** and select your GCZ. Wait for 汉化 V1.2 校验通过.
3. Tap **连接 Dolphin**. The picker may still show your game folder. Open the top-left menu, choose **Dolphin Emulator → GameSettings → Use this folder → Allow**. Avoid similarly named folders belonging to other emulators.
4. Tap **一键安装**. The message **配置已核对** confirms the generated configuration was written and verified.
5. Tap **打开官方 Dolphin**. Launch the same GCZ from your library or use the top-right menu → **Open File**. Cold boot and use a copy of an in-game save. Avoid old emulator save states.

If Dolphin Emulator is missing from the picker, open Dolphin's home screen and try again. If it remains unavailable, stop here. No manual access to Android/data is required. If a file conflict or access error occurs, preserve your files and report the device, OS, Dolphin build, steps and exact message. Omit game and save files.

## Restore and settings

Stop emulation, tap **恢复安装前的配置**, then **确认恢复**. The installer removes only an unchanged file it created. **Restore before uninstalling the helper** if you want to roll back. Uninstalling drops its grants and ownership record while leaving Dolphin's configuration in place. Restoration cannot reverse changes to classes, items or characters already saved in a game.

The installer reads the GCZ and writes only this game's `GameSettings/GFEJ01.ini`, containing OnFrame patches and a 16:9 aspect ratio suggestion. It leaves global preferences, Dual Core, graphics backend, resolution, controls, memory cards and save states alone. The APK includes precompiled dev175 patch data with changes derived from a supplied game image. It contains no disc image, emulator or saves. The phone verifies the whole GCZ and reads 321 original values from it to reconstruct the profile.

## Test coverage

| Area | Observations |
|---|---|
| Device | OnePlus 9R LE2100, Android 14, ColorOS 14, ARM64 |
| Emulator | Official 5.0-12247 updated in place to 2609b using the same signing identity. This retained the legacy shared directory. A third-party build was present. Only the official provider was used. |
| Deployment | ADB deployed the APK and drove the system UI during testing. The file manager's package installation flow was not separately verified. |
| Installer | Rejected an incorrect file, verified the correct GCZ, obtained folder access, installed, rechecked after an app restart, restored, reinstalled and restored again. Both installs matched the desktop Full digest. |
| Game startup | Open File launched GFEJ01 with JITARM64 DC, OpenGL ES and HLE. Observed configuration reads, advancing frame timestamps and an unchanged file digest after exit. |
| Untested | Other devices and OS versions, fresh Dolphin installs with app-specific storage, phone reboot, existing custom profiles, low storage and power loss. Visuals, combat, performance and save compatibility have not been validated on Android. |

## Checksums

| File | SHA-256 |
|---|---|
| FE9-Rekindled-dev175.apk (1,847,843 bytes) | `00a902263cddca6e1a503d05a49fae3581d3395783ca67bb7166e6055b1f93ff` |
| APK signing certificate | `f5c5ee1e0e63cb47f06777d27777b6da084a61ee1dccc14fd5386a384b2b1057` |
| Generated GFEJ01.ini (11,491,727 bytes) | `158e60176f097c2beca2fafa42463629871a243e55535e4fee7016295af4c8a8` |

[Build the installer](BUILD.md) · [Project home](../README.en.md)
