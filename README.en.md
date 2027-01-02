# FE9 Rekindled

[简体中文](README.md) · **English**

An unofficial mod for *Fire Emblem: Path of Radiance* on Dolphin. It brings widescreen fixes and clearer battle information to the Chinese translation, with an expanded ruleset for players who want to revisit the campaign.

## Downloads for Windows x64 and Android

**For a first playthrough, we recommend [0.2-dev175](https://github.com/12ds95/fe9-rekindled/releases/tag/v0.2-dev175).** It has broader campaign test coverage. [dev175 installation guide](docs/install-dev175.en.md)

**Choose the latest prerelease, [0.2-dev198](https://github.com/12ds95/fe9-rekindled/releases/tag/v0.2-dev198), for GCM or ISO support, faster turns or fixes to issues such as the game stopping after the Chapter 8 defense.** Both releases include Vanilla+ and Full. [Installation](INSTALL.en.md) · [Full notes and upgrade guide](docs/release-0.2-dev198.en.md)

## New in dev198

**Installer dev198 (game dev197).** Both profiles accept Chinese V1.2 GCZ, GCM and ISO images. If the image check fails, the helper asks you to [accept the risk or cancel](INSTALL.en.md). This build has not been tested on Windows or Android devices.

Both profiles now use Enemy Phase for yellow allied and green neutral turns as well. The option name is unchanged and its help text lists all affected sides.

## New features in dev196

Both profiles have separate Player Phase (我方回合) and Enemy Phase (敌方回合) options in Settings (环境设置). None (无, default) follows Game Speed. Normal (正常) forces normal movement. Fast (快速) speeds up movement only. Minimal (极简) accelerates movement and skips attack motions while retaining skill notices, hit effects and HP changes. [Examples](docs/phase-speed-dev196.en.md)

## Fixes in dev196

- **Both profiles**. The chapter bonus EXP preview no longer overwrites startup data.
- **Full**. Fixed an interruption after the Chapter 8 defense with black dragon recruitment enabled. Laguzguard now reduces bonus damage from 逆鳞, 翼之守护 and 疾风之刃. Critical hits at range two with 风切剑, 烈风剑 and 旋风剑 now show the correct impact effect in full animations.

## dev196 test coverage

- **Android** — On a OnePlus 9R running Android 14 and official Dolphin 2609b, we upgraded the installer in place via ADB, installed both profiles, switched in both directions, rechecked the installed files and restored the previous configuration. In Full, we cold-booted the game and opened the Chapter 1 map menu from a copy of an in-game save.
- **Mac** — On Dolphin 2609a, checks from a Chapter 28 in-game save covered settings, movement, enemy combat and control on the next turn in Full. Vanilla+ checks on Mac covered builds and instructions only.
- **Windows** — No device testing yet. We have not replayed the full campaign with the final installers.

## Platforms and requirements

The published dev175 and dev196 releases require an unmodified Chinese V1.2 GCZ. Both installers have Chinese interfaces.

- **Windows x64** Download the unsigned, self-contained EXE. Core tests and cross-compilation ran on Mac. Windows is untested. The desktop reference is Dolphin 2609a on Mac. Exit Dolphin, select Dolphin.exe, verify its user directory, select the image and install. Backups are stored alongside managed settings.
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
- [Trial Map saves](docs/trial-preparation-record.en.md) · [Enemy deployments](docs/trial-balance-dev188.en.md) · [Map 6 tuning](docs/trial-balance-dev189.en.md) · [Ten-turn run](docs/trial-six-run-dev189.en.md)

These records describe earlier builds. For checks since the [dev196 release](docs/release-0.2-dev196.en.md), see [dev196 test coverage](#dev196-test-coverage).

## License and credits

Original project code is available under the [MIT License](LICENSE). The game, characters, artwork, text, Chinese translation and third-party software belong to their respective owners. Thanks to the 火花天龙剑 and 3DM translation teams and the Dolphin developers. This project is independent of Nintendo, Intelligent Systems and those teams.
