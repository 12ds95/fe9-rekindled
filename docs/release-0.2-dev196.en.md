# FE9 Rekindled 0.2-dev196 · Phase speed and fixes

[简体中文](release-0.2-dev196.md) · **English**

**We still recommend [dev175](https://github.com/12ds95/fe9-rekindled/releases/tag/v0.2-dev175) for a first playthrough or a full campaign.** If you encounter the issues below, use dev196. You can upgrade directly from the previous installer.

## New features

Both profiles now have Player Phase (我方回合) and Enemy Phase (敌方回合) below Game Speed (游戏速度) in Settings (环境设置). Counters and follow-ups use the initiating side’s setting.

| Option | Effect |
| --- | --- |
| None (无, default) | Use Game Speed for movement and Battle Animations (战斗动画) for combat. |
| Normal (正常) | Force normal movement speed and keep your battle animations. |
| Fast (快速) | Speed up only movement and keep your battle animations. |
| Minimal (极简) | Speed up movement and skip attack motions on the map. Skill notices, hits, dodges and HP changes remain visible. |

To keep your own animations and shorten enemy turns, use None for Player Phase and Minimal for Enemy Phase. [Phase settings](https://github.com/12ds95/fe9-rekindled/blob/main/docs/phase-speed-dev196.en.md)

## Fixes

- **Chapter 8 defense** (Full). Fixed an interruption that could occur during the transition after the defense with black dragon recruitment enabled.
- **Laguzguard** (Full). Bonus damage from 逆鳞, 翼之守护 and 疾风之刃 now counts toward the protection. Each hit’s total damage is halved and rounded down.
- **Ranged sword criticals** (Full). At range two, 风切剑, 烈风剑 and 旋风剑 now show the critical hit effect on the target in full battle animations. Damage and durability costs are unchanged.
- **Startup data** (both profiles). The chapter bonus EXP preview no longer overwrites startup parameters. Some post-battle errors still have no confirmed cause.

## Other changes since dev175

- **Both profiles**. Manage skills below Organize Items (物品整理) during preparations. Trial Map Save (版面记录) shares items and skills across maps and saves deployment and positions per map without changing the cleared save. All 174 gallery illustrations are unlocked.
- **Chinese localization and display**. Added 132 interface translations and 14 notification fragments. Corrected 56 remaining Japanese passages across 52 entries. Fixed bonus EXP, remaining deployment slots and Marcia’s blinking portraits.
- **Full**. Astra requires at least 2 uses and spends durability only on hits 1, 3 and 5. On a hit, Corrosion can temporarily reduce weapon might by up to 6, weakening the very next counterattack. It also affects natural weapons. Hard and Maniac strengthen some late-game laguz and Trial Map enemies. Players with a PNG HD texture pack can generate supplemental textures in the installer.

## Download and upgrade

Supply the unmodified GFEJ01 V1.2 Chinese GCZ by 火花天龙剑 and 3DM and official Dolphin. Back up in-game saves and stop emulation. Choose your installer under Assets and check it against SHA256SUMS.txt. If GitHub fails to load, refresh a few times.

- **Android 9 or later**. Download the APK. Upgrade in place without uninstalling. On first use, open official Dolphin’s home screen, then grant access to Dolphin Emulator → GameSettings in the system picker.
- **Windows x64**. Download the EXE. Start Dolphin once and exit fully. Check Dolphin.exe and the user directory in the installer. The self-contained executable is unsigned.
- **Reinstall your profile after updating the installer**. Choose your GCZ and existing profile, wait for verification, cold boot the same GCZ and load an in-game save. Avoid cross-version save states. Keep using Full for saves with added characters, classes or items.

[Installation, switching and restoration](https://github.com/12ds95/fe9-rekindled/blob/main/INSTALL.en.md) · [Trial Map saves](https://github.com/12ds95/fe9-rekindled/blob/main/docs/trial-preparation-record.en.md#player-instructions)

## Test coverage

Both profiles were built from public source on Mac. Checks covered installer core logic and the embedded resources on both platforms. In-game checks for dev196 used the development Full profile on Dolphin 2609a for Mac. A cold boot into Chapter 28 from an in-game save covered phase settings, movement, enemy combat and control on the following turn. We did not replay the campaign using the final installers. Vanilla+ game checks were limited to builds and instruction tests this round. **Neither the Windows nor the Android package has been tested on a device for this release.**
