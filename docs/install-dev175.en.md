# FE9 Rekindled installer 0.2-dev175

[简体中文 · original at v0.2-dev175](https://github.com/12ds95/fe9-rekindled/blob/v0.2-dev175/INSTALL.md) · **English**

[Download dev175](https://github.com/12ds95/fe9-rekindled/releases/tag/v0.2-dev175) · [dev190 installation guide](https://github.com/12ds95/fe9-rekindled/blob/main/INSTALL.en.md)

Both the Windows x64 and Android installers default to Full. Both require an unmodified GCZ of the V1.2 Chinese translation by 火花天龙剑 and 3DM. You can use the installer without Python or changes to Dolphin’s dual-core or graphics settings.

- **原版增强 (Vanilla+)** keeps the original cast and growths. It adds widescreen support, interface fixes, replays and skill scroll refunds.
- **完整改版 (Full)** adds skills, classes, a black dragon, stronger bosses and other changes.

Back up your in-game saves, save your progress and stop emulation. Games with the same game ID share one configuration. Cold boot after switching. Never load a save state across versions. Keep using Full for saves containing its new classes or items. Restoring the configuration cannot undo changes written to a save.

## Windows x64 preview

1. Launch official Dolphin at least once, then exit completely. Double-click the EXE. The installer bundles the .NET runtime and is unsigned.
2. Check Dolphin.exe and the user directory. The helper recognizes a portable `User` folder, a custom registry path, Documents and Roaming. If you use `-u`, manually select the folder containing `Config` and `GameSettings`.
3. Select the GCZ and profile. Click 「安装 / 切换」 (Install / Switch). Confirm the first time the helper finds a custom configuration. It saves `GFEJ01.ini.fe9.bak` in the same directory. Keep the helper’s `.fe9.json` record.
4. Start the game after verification. Run the helper again to switch profiles or restore the previous settings. If it detects outside changes, it stops and leaves the files in place.

Windows remains untested. The desktop reference is Dolphin 2609a tested on Mac. The original guide expected that version or newer to work, without Windows verification. If the version is older or unknown, you may skip the version check for this run. Verify the source of Dolphin.exe yourself.

## Android preview

1. On Android 9 or later, open official Dolphin’s home screen first. Install the APK or upgrade in place with the same signature. Uninstalling the old helper first would erase its management records.
2. Select the GCZ. In the system picker, open the upper-left menu, choose Dolphin Emulator → GameSettings and grant folder access. Existing permissions can carry over after an upgrade.
3. Select a profile, install it and wait for verification. Open official Dolphin and launch the same GCZ. If another tool owns the configuration, the helper stops without taking it over.
4. To remove the configuration, restore it through the helper before uninstalling. If switching was interrupted, reopen the helper to check the files.

If prompted to open Dolphin, return to its home screen, then reopen the helper to check the directory. Upgrades and switching were tested on a OnePlus 9R with Android 14 and official Dolphin 2609b (43134). The original guide expected the same or newer versions to work on other devices. Those devices remain unverified. Official Dolphin must expose a writable and readable folder. On older versions you can skip the version check once. The official package name, signature, document provider and folder permission remain mandatory. No ADB, root or all-files permission is required.
