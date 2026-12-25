# macOS desktop game settings v1

[简体中文](fe09-settings-macos.md) · **English**

Run the command below from the repository root. The desktop script then runs independently with the system /usr/bin/python3. It manages only GameSettings/GFEJ01.ini in the daily Dolphin user directory.

~~~sh
install -m 755 tools/fe09_settings.py "$HOME/Desktop/苍炎之轨迹-游戏配置.command"
~~~

Double-click to view game-specific settings. Unset values show 「跟随全局」 (follow global settings). Press Return or enter 0 to quit. The menu shows the updated configuration after every choice and allows further changes. Restart the game for changes to take effect.

| Choice | Action |
| --- | --- |
| 1 / 2 | Metal / OpenGL |
| 3 / 4 | Single core with GPU synchronization off / dual core with GPU synchronization on |
| 5 / 6 | Enable / disable HD textures. Changes only HiresTextures and preserves prefetch preferences, internal resolution and texture files. |
| 7 | Enter 7 again to confirm disabling all OnFrame groups. This disables widescreen and gameplay patches. Avoid saves depending on modded units or items while disabled. |
| 8 | Restore the OnFrame switches saved before disabling everything. Changed definitions block restoration to prevent cross-version use. |

Before each actual change the tool keeps the previous configuration in the same folder. Disabling all groups uses GFEJ01.OnFrame关闭前.bak. Other actions share GFEJ01.切换配置前.bak. Repeated disable requests preserve the initial backup. If the new record is missing on first restore, the tool looks for the earlier desktop utility’s local record. It restores only switches and retains graphics and CPU changes made while disabled.

## Verification

On 2026-12-18, tests with macOS system Python 3.9.6 covered viewing, cancellation, change scope, formatting, repeated disabling, old records, incompatible versions, malformed configuration and concurrent changes.

~~~sh
/usr/bin/python3 tests/test_fe09_settings.py
~~~

With an isolated HOME and a dev179 profile copy, options 1 through 8 were exercised. Disabling all, changing HD settings and restoring took the enabled count from 78 to 0 and back to 78 while preserving the updated HD setting. Reverting all settings matched the original byte for byte. The desktop entry was opened read-only and exited with the daily checksum unchanged. This tested the configuration utility only. Dolphin was never launched.
