# FE9 Rekindled

[简体中文](README.md) · **English**

An unofficial mod for *Fire Emblem: Path of Radiance* on Dolphin. It brings widescreen fixes and clearer battle information to the Chinese translation, with an expanded ruleset for players who want to revisit the campaign.

## Downloads for Windows x64 and Android

**[0.2-dev175 prerelease](https://github.com/12ds95/fe9-rekindled/releases/tag/v0.2-dev175) is our recommendation** for a first playthrough or a full campaign. It has broader gameplay test coverage. [dev175 installation guide](docs/install-dev175.en.md)

**[0.2-dev190 prerelease](https://github.com/12ds95/fe9-rekindled/releases/tag/v0.2-dev190)** is for trying new features, including pre-battle skill management, Trial Map saves, more Chinese UI translations and combat changes. [dev190 installation guide](INSTALL.en.md)

The release determines which updates you get. Both installers let you choose 原版增强 (Vanilla+) or 完整改版 (Full) in either release.

## Changes and test coverage in dev190

**We still recommend dev175 for a full playthrough.** Mac testing of dev190 covered selected cold boots from in-game saves after the campaign clear. We did not repeat the full campaign.

**Android tested on a OnePlus 9R** with Android 14, official Dolphin 2609b and an existing shared directory. Upgrading from dev175, installing and verifying both profiles, switching both ways and restoring settings passed. Vanilla+ loaded a save. Full reached preparations on the first Trial Map. Mobile combat, HD generation and Windows remain untested.

Back up in-game saves, upgrade the helper in place, install your chosen profile again and cold boot the same GCZ to load your in-game save. Save states can restore old code.

[Changes and instructions](docs/release-0.2-dev190.en.md) · [Installation, HD textures and restoration](INSTALL.en.md) · [Build from source](BUILD.en.md)

- **Both editions** add 「特技装卸」 (Manage Skills) below 「物品整理」 (Items) in battle preparations. In Extras → Trial Maps, select 「版面记录」 to save your preparations. Load them with the same cleared save. Inventory, convoy, skills and settings carry across maps. Each map keeps its own deployment and positions. The clear file stays intact. [Saving and restoring](docs/trial-preparation-record.en.md#player-instructions)
- **Full** limits Astra’s five strikes to three durability points in total. Shatter now temporarily cuts weapon Might by up to 6 instead of draining extra durability, taking effect in the same round of combat. Hard and Maniac strengthen late-game enemy Laguz, add elites and rebalance Trial Map enemies. [Map 6 adjustments](docs/trial-balance-dev189.en.md) The optional HD tool uses your own PNG pack in `Load/Textures/GFEJ01`. After installing Full, close Dolphin, select 「生成改版高清补充（可选）」 and enable custom textures in Dolphin.
- **Chinese localization and fixes.** Both profiles include 132 Chinese interface assets, 14 notification fragments and 56 corrections across 52 messages. No HD pack is required. Bonus EXP and remaining deployment slots now display correctly. Marcia’s portraits no longer show blue irises when she blinks. All 174 gallery illustrations are unlocked.

## Platforms and requirements

Both releases require an unmodified Chinese V1.2 GCZ. Both installers have Chinese interfaces.

- **Windows x64** Download the unsigned, self-contained EXE. Core tests and cross-compilation ran on Mac. Windows is untested. The desktop reference is Dolphin 2609a on Mac. Exit Dolphin, select Dolphin.exe, verify its user directory, select the GCZ and install. Backups are stored alongside managed settings.
- **Android 9+** Download the APK. Upgrade in place. Open official Dolphin first and reinstall your profile after upgrading the helper. [Instructions and coverage](android/README.en.md)

Other environments at or above these versions remain unverified. An older or unidentified version prompts for an optional override. Back up saves first and cold boot after switching. Avoid cross-edition save states.

## Gameplay videos on Bilibili

Both videos feature Chinese on-screen text.

- [Part 1 · Native 16:9 widescreen and reworked Laguz mechanics](https://www.bilibili.com/video/BV1PDyNzSEjX/) (04:46, final chapter spoilers from 03:47)
- [Part 2 · New skills, revised masteries and the Extras replay menu](https://www.bilibili.com/video/BV1tyCyzAE15/) (03:09)

## Choosing a profile

| Edition | Who it is for | Highlights |
| --- | --- | --- |
| Vanilla+ | Players following the original campaign guides | 16:9 presentation, [dialogue snowfall](tools/dialogue_snow.py) and HUD fixes, more combat information, skill scroll refunds, base and support replays, and all six trial maps. Keeps the original growths and combat rules. |
| Full | Players looking for new tactical choices | The presentation improvements plus manual and partial transformations, weaker counters in human form, two-range dragon breath, pursuit, Pull, Pass, Disarm, revised masteries and bosses, and a recruitment storyline for Kurthnaga. |

Both editions use Dolphin OnFrame patches. **Keep your original in-game saves.** New items, classes and characters can persist in saves after patches are disabled. Avoid carrying emulator save states across versions.

## Check the source

Run this from the repository root with Python 3.11. It requires no game image or third-party dependencies.

```sh
python3 -IB tests/test_source.py
```

The checks cover imports, configuration tables, rejection of incorrect input, memory mapping and OnFrame values for all 87 widescreen edits. They use synthetic data. In-game behavior requires separate testing.

## Generate either profile

Supply an **unmodified GCZ of the GFEJ01 Chinese V1.2 translation by 火花天龙剑 and 3DM**, before any widescreen edits. The filename is arbitrary. The original Japanese release, other translations and recompressed images are outside the current input check. The repository contains no game image, translation package, save data or Dolphin binary.

```text
SHA-256  cf0e8f2c9e09d2e8a7f927268baa4975fe664be76efa59ef6e3dcdf11804c816
```

Use the [build instructions](BUILD.en.md) to reproduce the shipped profiles. The standalone verifier and Vanilla+ generator output intermediate files. Use the final `full.ini` or `plus.ini` generated by `tools/build_installer_recipes.sh`, rename it to `GFEJ01.ini` and place it in the isolated Dolphin user directory under `GameSettings`. Do not combine the profiles. Full uses FE09 portraits for Kurthnaga’s ending card. Cold boot the same GCZ and load a copy of an in-game save. Generated files contain data from your image. Keep them out of Git.

## Where to start

| Task | Source |
| --- | --- |
| Check widescreen writes and original instructions | [Widescreen validation](rom/widescreen.py) |
| Adjust parameters | [Base rules](patches/phase1-config.json) · [Pursuit rings](patches/hunting-ring-config.json) |
| Trace skills, commands and loading order | [Tactical composition](tools/build_tactical_bundle.py) · [Skill HUD](tools/combat_skill_hud.py) |
| Explore replays and character assets | [Base replays](tools/base_intel_replay.py) · [Recruitment](tools/black_dragon_recruitment.py) · [Ending card](tools/kurth_card_cv.py) |
| Verify a change | [Verifier](verify.py) · [Reference hashes](tests/reference.py) · [Contributor notes](CONTRIBUTING.en.md) |

`VERSION` identifies the source baseline. Some modules retain historical `lab` or `probe` filenames. They generate or check patch data. Use the verifier to keep intermediate profiles separate.

## Technical notes and test records

- [Native write checks](docs/native-layout.en.md) · [Dolphin FIFO guard](docs/dolphin-fifo-guard.en.md) · [macOS settings](docs/fe09-settings-macos.en.md)
- [Trial Map saves](docs/trial-preparation-record.en.md) · [Enemy deployments](docs/trial-balance-dev188.en.md) · [Map 6 tuning](docs/trial-balance-dev189.en.md) · [Ten-turn run](docs/trial-six-run-dev189.en.md) · [Save and weapon regressions](docs/trial-record-weapons-dev190.en.md)

These records describe the builds tested at the time. See [dev190 coverage](docs/release-0.2-dev190.en.md) for current device results.

## License and credits

Original project code is available under the [MIT License](LICENSE). The game, characters, artwork, text, Chinese translation and third-party software belong to their respective owners. Thanks to the 火花天龙剑 and 3DM translation teams and the Dolphin developers. This project is independent of Nintendo, Intelligent Systems and those teams.
