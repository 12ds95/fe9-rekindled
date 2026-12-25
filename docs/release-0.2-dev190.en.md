# FE9 Rekindled 0.2-dev190 · Windows x64 and Android preview

[简体中文](release-0.2-dev190.md) · **English**

**[Recommended · 0.2-dev175 prerelease](https://github.com/12ds95/fe9-rekindled/releases/tag/v0.2-dev175)** · [Preview · 0.2-dev190 prerelease](https://github.com/12ds95/fe9-rekindled/releases/tag/v0.2-dev190)

For a first playthrough, we recommend [dev175 and its installation guide](https://github.com/12ds95/fe9-rekindled/blob/main/docs/install-dev175.en.md). Choose dev190 to try pre-battle skill management, Trial Map saves and additional Chinese translations.

> **Gameplay testing covered selected cold boots and was narrower than the earlier full playthrough.** The campaign had already been cleared. We did not replay it from the prologue to the final chapter. During development we tested selected paths in stages on Dolphin for Mac, using copies of in-game saves. These included the Chapter 19 base and preparation menus, Astra in the final chapter, and restoring preparations and deploying on Trial Map 1. We did not retest every chapter or play every revised line of dialogue.
>
> **Tested on OnePlus 9R** with Android 14, official Dolphin 2609b and an existing shared directory. The upgrade from dev175, installation of both profiles, switching in both directions, rechecking and restoring the configuration all passed. Vanilla+ loaded an in-game save. Full reached the preparation menu on Trial Map 1. Combat and HD generation were not tested on the phone. The Windows installer has not been tested on Windows.

## Download and upgrade

Supply official Dolphin and an unmodified **GFEJ01 GCZ of the V1.2 Chinese translation by 火花天龙剑 and 3DM**. Back up your in-game saves and stop emulation. If GitHub is unstable, try refreshing the page a few times. Expand **Assets** on the release page and download one installer for your platform. The Source code archives contain the source.

- **Android 9 or later** — Download the APK. Upgrade in place without uninstalling the old helper. For a first install, open official Dolphin’s home screen, then select the GCZ in the helper. In the system picker, open the upper-left menu and grant access to Dolphin Emulator → GameSettings.
- **Windows x64** — Download the EXE. Run Dolphin once and exit completely. Check Dolphin.exe, the user directory and the GCZ in the helper. The unsigned single-file EXE includes the runtime. Use SHA256SUMS.txt to check the downloads.
- **Reinstall your profile after updating the helper.** Select 原版增强 (Vanilla+) or 完整改版 (Full), install or switch, and wait for the read-back check. Cold boot the same GCZ in Dolphin and load an in-game save. Old save states can restore old code. Keep using Full for saves with added characters, classes or items.

## Chinese localization and fixes to the original game (both profiles)

- **132 Chinese interface assets** cover chapter names on the save and load screens, chapter titles, the base, unit status, combat forecasts and tutorial menus. No HD pack is required.
- **14 notification fragments** cover items, gold and weapon ranks, including messages for acquiring an item, a broken weapon, sending an item to the convoy and gaining a weapon rank. The base shows the actual bonus EXP being allocated. Unit selection shows the remaining deployment slots.
- Corrected **56 instances of Japanese text in 52 messages** across story dialogue, supports, tutorials and narration, including the names 伊娜 and 卡利亚. Also corrected promotion requirements, accessory descriptions, place names and kana indexing.
- Fixed the blue irises that remained visible when Marcia closed her eyes in both large and small portraits.

## Changes since dev175 and how to use them

**Both profiles**

- **Manage skills before battle.** In campaign or Trial Map preparations, select 「特技装卸」 below 「物品整理」 (Items). Choose a unit, remove or equip skills and press B to return. Allocate bonus EXP at the base as before.
- **Save Trial Map preparations.** From the title screen, choose 「特典 → 附加版面」 (Extras → Trial Maps), a cleared save and a map. Adjust items, skills, deployment and positions. Select 「版面记录」, confirm and wait for 「记录完成」. Next time, use the same cleared slot and choose 「是」 (Yes) to restore. Inventory, convoy, skills and settings carry across maps. Each map keeps its own roster and positions. Preparations use a separate file on Memory Card A. The cleared save stays intact. Deployment and combat do not automatically save preparations.
- **Gallery.** Open 「特典 → 图鉴」 (Extras → Gallery) to see all 174 illustrations across four categories.

**Full only**

- **Astra (流星)** can activate with at least 2 uses left. Only strikes 1, 3 and 5 consume durability. With 1 use left, the unit attacks normally.
- **Shatter (武器破坏)** now temporarily reduces weapon Might by up to 6 instead of draining extra durability. It takes effect in the same round of combat.
- **Enemies.** On Hard and Maniac, some enemy Laguz gain stronger Strike weapons from Chapter 23 onward. Chapter 28 and the final chapter add a few elites. Trial Maps adjust starting enemies and reinforcements to the cleared save’s difficulty. Normal retains the original setup. Check enemy weapons and skills before deploying.
- **Optional HD supplement.** If you have a PNG texture pack, extract it to `Load/Textures/GFEJ01` under Dolphin’s user directory. Install Full, stop emulation and select 「生成改版高清补充（可选）」 in the helper. On Android, also select that texture folder. Enable custom textures in Dolphin and cold boot. Skip this step if you do not use an HD pack. The installers do not include one.

[Installation, HD and restoration](https://github.com/12ds95/fe9-rekindled/blob/main/INSTALL.en.md) · [Trial Map saves](https://github.com/12ds95/fe9-rekindled/blob/main/docs/trial-preparation-record.en.md#player-instructions) · [Build from source](https://github.com/12ds95/fe9-rekindled/blob/main/BUILD.en.md) · [Previous release · dev175](https://github.com/12ds95/fe9-rekindled/releases/tag/v0.2-dev175)
