# FE9 Rekindled installer 0.2-dev196

[简体中文](INSTALL.md) · **English**

> Both dev196 packages were built on Mac. Core logic and embedded resources were checked. **Neither Android nor Windows has been tested on a device for this release.**

**[Recommended · 0.2-dev175](https://github.com/12ds95/fe9-rekindled/releases/tag/v0.2-dev175)** · [Fixes · 0.2-dev196](https://github.com/12ds95/fe9-rekindled/releases/tag/v0.2-dev196)

[dev175 installation guide](docs/install-dev175.en.md) · [Upgrading from dev175 and using the new features](docs/release-0.2-dev196.en.md)

**Source build · installer dev198 (game dev197).** Windows and Android can read Chinese V1.2 GCZ, GCM and ISO images for either profile. The published dev175 and dev196 installers still require the original GCZ. The dev198 cores and packages were checked on Mac. The device interfaces and gameplay remain untested for this build.

If the image check fails, continuing can cause missing changes, glitches or crashes. Back up in-game saves first. You will need to troubleshoot any issues yourself. **取消 (Cancel)** closes the warning and leaves the helper open. Later actions only reopen the warning. Choose **接受风险 (Accept risk)** to unlock them, then click the action again. You can also select another image or exit. Approval applies only to the current selection and session. Unreadable data, damaged patches or externally modified managed files still stop installation.

**Updating the installer does not update the game automatically.** Upgrade in place, reselect the image and your existing profile, install or switch, and wait for the read-back check to pass before starting the game.

Both the Windows x64 and Android installers default to Full. The released versions require an unmodified GCZ of the V1.2 Chinese translation by 火花天龙剑 and 3DM. You can use the installer without Python or changes to Dolphin’s dual-core or graphics settings.

- **原版增强 (Vanilla+)** keeps the original cast and growths. It adds widescreen support, interface fixes, replays and skill scroll refunds.
- **完整改版 (Full)** adds skills, classes, a black dragon, stronger bosses and other changes.

Back up your in-game saves, save your progress and stop emulation. Games with the same game ID share one configuration. Cold boot after switching. Never load a save state across versions. Keep using Full for saves containing its new classes or items. Restoring the configuration cannot undo changes written to a save.

## Windows x64 preview

1. Launch official Dolphin at least once, then exit completely. Double-click the EXE. The installer bundles the .NET runtime and is unsigned.
2. Check Dolphin.exe and the user directory. The helper recognizes a portable `User` folder, a custom registry path, Documents and Roaming. If you use `-u`, manually select the folder containing `Config` and `GameSettings`.
3. Select the image and profile. Click 「安装 / 切换」 (Install / Switch). Confirm the first time the helper finds a custom configuration. It saves `GFEJ01.ini.fe9.bak` in the same directory. Keep the helper’s `.fe9.json` record.
4. Start the game after verification. Run the helper again to switch profiles or restore the previous settings. If it detects outside changes, it stops and leaves the files in place.

Windows remains untested. The desktop reference is Dolphin 2609a tested on Mac. Windows builds at or above that version still need verification. If the version is older or unknown, you may skip the version check for this run. Verify the source of Dolphin.exe yourself.

## Android preview

1. On Android 9 or later, open official Dolphin’s home screen first. Install the APK or upgrade in place with the same signature. Uninstalling the old helper first would erase its management records.
2. Select the image. In the system picker, open the upper-left menu, choose Dolphin Emulator → GameSettings and grant folder access. Existing permissions can carry over after an upgrade.
3. Select a profile, install it and wait for verification. Open official Dolphin and launch the same image. If another tool owns the configuration, the helper stops without taking it over.
4. To remove the configuration, restore it through the helper before uninstalling. If switching was interrupted, reopen the helper to check the files.

If prompted to open Dolphin, return to its home screen, then reopen the helper to check the directory. Other devices with the same or newer versions still need testing. Official Dolphin must expose a writable and readable folder. On older versions you can skip the version check once. The official package name, signature, document provider and folder permission remain mandatory. No ADB, root or all-files permission is required.

## Optional HD textures for Full

Only Full supports this feature. Skip it if you do not use an HD pack.

1. Install 「完整改版」 with this helper. Extract your PNG pack to `Load/Textures/GFEJ01` under the Dolphin user directory. Subfolders are fine. Stop emulation and, on Windows, exit Dolphin completely.
2. Select 「生成改版高清补充（可选）」 (Generate optional HD textures for Full). Windows uses the user directory you confirmed. On Android, also select `Load/Textures/GFEJ01` under the official Dolphin Emulator provider.
3. Check the counts for new, existing and unmatched files. Enable Load Custom Textures in Dolphin, cold boot and continue from an in-game save. This supplement alone does not require the original UI keys.
4. You manage the generated `FE9-Rekindled-HD` folder separately. Before disabling the supplement, changing the source pack or regenerating it, move that folder outside the entire `Textures` tree. Do the same after an interrupted Android write. Switching profiles or restoring settings leaves the folder in place.

The helper can generate up to 66 assets, including new skill icons, effects such as Fear, Strike labels, the black dragon model textures and breath effects. It excludes 2D character illustrations and ending cards. It matches only 2×, 3× or 4× PNGs with the expected texture keys under GFEJ01. Extract archives first. DDS files cannot serve as source images. The helper skips existing targets and uncertain matches. It adds procedural swirls, solid-color layers and labels only after generating at least one matched texture. Results depend on the source pack. This workflow has not been tested on Windows or Android devices.

Both profiles include a Chinese interface. Enable the OnFrame group “FE09 - Original UI keys for HD” alongside custom textures only if a separate matching Chinese HD interface pack requires the original keys. When disabling that pack, disable the group too and cold boot.
