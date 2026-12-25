# FE9 Rekindled

[简体中文](README.md) · **English**

An unofficial mod for *Fire Emblem: Path of Radiance* on Dolphin. It brings widescreen fixes and clearer battle information to the Chinese translation, with an expanded ruleset for players who want to revisit the campaign.

## Downloads for Windows x64 and Android

**[0.2-dev175 prerelease](https://github.com/12ds95/fe9-rekindled/releases/tag/v0.2-dev175) is our recommendation** for a first playthrough or a full campaign. It has broader gameplay test coverage. [dev175 installation guide](https://github.com/12ds95/fe9-rekindled/blob/v0.2-dev175/INSTALL.md)

**[0.2-dev190 prerelease](https://github.com/12ds95/fe9-rekindled/releases/tag/v0.2-dev190)** is for trying new features, including pre-battle skill management, Trial Map saves, more Chinese UI translations and combat changes. [dev190 installation guide](INSTALL.md)

Both releases let you choose Vanilla+ or Full in the installer.

## Changes and test coverage in dev190

**We still recommend dev175 for a full playthrough.** Testing on Mac covered selected cold boots after the campaign clear.

**Android tested on a OnePlus 9R** with Android 14, official Dolphin 2609b and an existing shared directory. Upgrading from dev175, installing and verifying both profiles, switching both ways and restoring settings passed. Vanilla+ loaded a save. Full reached preparations on the first Trial Map. Mobile combat, HD generation and Windows remain untested.

Back up in-game saves, upgrade the helper in place, install your chosen profile again and cold boot the original GCZ. Save states can restore old code.

- **Both editions** add skill management below Items in battle preparations. In Extras → Trial Maps, select 「版面记录」 to save your preparations. Load them with the same cleared save. Inventory, skills and settings carry across maps. Each map keeps its own deployment and positions. The clear file stays intact.
- **Full** caps Astra at three weapon uses. Shatter now temporarily cuts weapon Might by up to 6 instead of draining durability, taking effect in the same round of combat. Hard and Maniac add late-game Laguz elites and rebalance Trial Map enemies. The optional HD tool uses your own PNG pack in `Load/Textures/GFEJ01`. After installing Full, close Dolphin, select 「生成改版高清补充（可选）」 and enable custom textures in Dolphin.
- Both profiles include 132 Chinese interface assets, 14 notification fragments and 56 corrections across 52 messages. Fixes cover Marcia’s blink, black screens, Trial Map records, extra Astra hits, Shatter failing to expire after trades and enemy weapon proficiency. All 174 gallery illustrations are unlocked. [Changes and instructions in Chinese](docs/release-0.2-dev190.md) · [Trial Map save fixes](docs/trial-record-weapons-dev190.md)

Both Chinese-language installers support Vanilla+ and Full. Supply your own original Chinese V1.2 GCZ. [Build the installers](BUILD.md)

- **Windows x64** Download the unsigned, self-contained EXE. Core tests and cross-compilation ran on Mac. Windows is untested. The desktop reference is Dolphin 2609a on Mac. Exit Dolphin, select Dolphin.exe, verify its user directory, select the GCZ and install. Backups are stored alongside managed settings.
- **Android 9+** Download the APK. Open official Dolphin first and reinstall your profile after upgrading the helper. [Instructions and coverage](android/README.en.md)

Other environments at or above these versions remain unverified. An older or unidentified version prompts for an optional override. Back up saves first and cold boot after switching. Avoid cross-edition save states.

## Gameplay videos on Bilibili

Both videos feature Chinese on-screen text.

- [Part 1 · Native 16:9 widescreen and reworked Laguz mechanics](https://www.bilibili.com/video/BV1PDyNzSEjX/) (04:46, final chapter spoilers from 03:47)
- [Part 2 · New skills, revised masteries and the Extras replay menu](https://www.bilibili.com/video/BV1tyCyzAE15/) (03:09)

## Planned editions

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

The checks cover imports, configuration tables, rejection of incorrect input, and agreement between the 87 widescreen edits and their OnFrame equivalents. They use synthetic data. In-game behavior requires separate testing.

## Generate either profile

Supply an **unmodified GCZ of the GFEJ01 Chinese V1.2 translation by 火花天龙剑 and 3DM**, before any widescreen edits. The filename is arbitrary. The original Japanese release, other translations and recompressed images are outside the current input check. The repository contains no game image, translation package, save data or Dolphin binary.

```text
SHA-256  cf0e8f2c9e09d2e8a7f927268baa4975fe664be76efa59ef6e3dcdf11804c816
```

Use the [build instructions](BUILD.md) to reproduce the shipped profiles. The standalone verifier and Vanilla+ generator output intermediate files. Use the final `full.ini` or `plus.ini` generated by `tools/build_installer_recipes.sh`, rename it to `GFEJ01.ini` and place it in the isolated Dolphin user directory under `GameSettings`. Do not combine the profiles. Full uses FE09 portraits for Kurthnaga’s ending card.

## Where to start

| Task | Source |
| --- | --- |
| Check widescreen writes and original instructions | [Widescreen validation](rom/widescreen.py) |
| Adjust parameters | [Base rules](patches/phase1-config.json) · [Pursuit rings](patches/hunting-ring-config.json) |
| Trace skills, commands and loading order | [Tactical composition](tools/build_tactical_bundle.py) · [Skill HUD](tools/combat_skill_hud.py) |
| Explore replays and character assets | [Base replays](tools/base_intel_replay.py) · [Recruitment](tools/black_dragon_recruitment.py) · [Ending card](tools/kurth_card_cv.py) |
| Verify a change | [Verifier](verify.py) · [Reference hashes](tests/reference.py) · [Contributor notes](CONTRIBUTING.md) |

`VERSION` identifies the source baseline. Some modules retain historical `lab` or `probe` filenames. They generate or check patch data. Use the verifier to keep intermediate profiles separate.

## License and credits

Original project code is available under the [MIT License](LICENSE). The game, characters, artwork, text, Chinese translation and third-party software belong to their respective owners. Thanks to the 火花天龙剑 and 3DM translation teams and the Dolphin developers. This project is independent of Nintendo, Intelligent Systems and those teams.
