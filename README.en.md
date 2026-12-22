# FE9 Rekindled

[简体中文](README.md) · **English**

An unofficial mod for *Fire Emblem: Path of Radiance* on Dolphin. It brings widescreen fixes and clearer battle information to the Chinese translation, with an expanded ruleset for players who want to revisit the campaign.

**[Download the Windows x64 and Android preview 0.2-dev175](https://github.com/12ds95/fe9-rekindled/releases/tag/v0.2-dev175)**

**Source build dev190** fixes Trial Map saves after trading or changing transformation bands in both editions. In Full, enemies now have the proficiency needed for upgraded Trial Map weapons. Restart the game and load a regular cleared save. [Regression report in Chinese](docs/trial-record-weapons-dev190.md)

**Source build dev189** shortens the save command to 「版面记录」 in both editions. On Maniac in Full, Trial Map 6 keeps its opening skills and ranged swords. Opening units and reinforcements of Sages return to native levels. Western wyvern reinforcements gain one level. One Swordmaster in each wave carries a Tempest Blade. [Balance tests in Chinese](docs/trial-balance-dev189.md)

**Source build dev188** renames the save command to 「附加版面记录」 in both editions. Existing records still work. Full uses the clear file’s difficulty for Trial Maps. Normal keeps its previous enemies. Hard and Maniac adjust equipment, levels, skills, masteries and Strike ranks to account for reinforcement waves. [Balance and tests in Chinese](docs/trial-balance-dev188.md)

**Source build dev187** adds preparation saves to Trial Maps in both editions. Items, skills and settings carry across maps for one clear file. Each map keeps its own deployment and positions. Loading is optional. Each record uses a separate two-block file on Memory Card A. The original clear file stays intact.

**Source build dev186** fixes Astra in the full edition. Two remaining weapon uses allow at most three strikes. The combo ends as soon as the target falls. Full animations now show ordinary or critical impacts for each strike, with the same timing, damage and durability costs. Restart the game and load a regular save after updating.

**Source build dev185** fixes Shatter in the full edition. Traded weapons recover on time, and the forecast applies the penalty only to the affected weapon, even when two weapons share a name. Restart the game and load a regular save after updating.

**Source build dev184** fixes the black screen when leaving Skills in battle preparations. This applies to both editions in campaign chapters and Trial Maps. Restart the game and load a regular save after updating.

**Source build dev183** updates Corrosion in Full. On hit, it has a Skill% chance to reduce the equipped weapon’s Might by half, rounded down, up to 6 points. This affects counters immediately and lasts through the target’s next action. It works on natural weapons. Hard and Maniac add enemy Strike tiers from Chapter 23 and a few elite skills in Chapter 28 and the finale. On Maniac, only the central B-rank red dragon gets Ire. Cold boot and load a regular save from before enemy deployment.

**Source build dev182** updates Astra and its in-game description in Full. Astra requires at least two weapon uses. Only strikes 1, 3 and 5 spend a use. With one use left, the unit attacks normally. The activation rate, damage and separate critical rolls are unchanged.

**Source build dev181** adds Skills below Items in battle preparations for both Vanilla+ and Full. Equip or remove skills in campaign chapters and Trial Maps. Bonus EXP stays at the base. Cold boot and load a regular save after updating.

This build also corrects Chinese prompts and 52 messages, fixes Marcia’s blink and opens all 174 gallery illustrations in both Vanilla+ and Full. No custom textures are required. The linked dev175 installers predate these changes.

Both Chinese-language installers support Vanilla+ and Full. Supply your own original Chinese V1.2 GCZ. [Build the installers](BUILD.md)

- **Windows x64** Download the unsigned, self-contained EXE. Core tests and cross-compilation ran on Mac. Windows is untested. The desktop reference is Dolphin 2609a on Mac. Exit Dolphin, select Dolphin.exe, verify its user directory, select the GCZ and install. Backups are stored alongside managed settings.
- **Android 9+** Download the APK. In-place upgrade and switching were tested on a OnePlus 9R, Android 14, official Dolphin 2609b (43134). [Instructions and coverage](android/README.en.md)

Other environments at or above these versions are expected to work. An older or unidentified version prompts for an optional override. Back up saves first and cold boot after switching. Avoid cross-edition save states.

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

On macOS or Linux, replace the path in the last command with your own.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-test.txt
# Vanilla+ / 原版增强
.venv/bin/python -IB tools/build_vanilla_plus.py --rom "/path/to/GFEJ01.gcz" --out build/plus
# Full / 完整改版
.venv/bin/python verify.py --rom "/path/to/GFEJ01.gcz" --output GFEJ01.ini
```

For PowerShell, create the environment with `py -3.11 -m venv .venv` and use `.venv\Scripts\python.exe` for the next two commands. The verified environment is macOS with Python 3.11.

The Full verifier reads the image, recreates the dev190 reference in temporary storage and builds Kurthnaga’s ending card from FE09 portrait layers. It writes a new `GFEJ01.ini` only after all checks pass and refuses to overwrite an existing file. Omit `--output GFEJ01.ini` to verify only.

Place the file in `GameSettings` in a separate Dolphin user directory. Cold boot the same unmodified GCZ and load a copy of an in-game save. The first OnFrame group applies all 87 base widescreen edits at runtime. The disc image stays unchanged. Keep other images with the same game ID in separate profiles. Generated files contain data from your game and should stay out of Git.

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
