# Contributing

[简体中文](CONTRIBUTING.md) · **English**

## Changes and verification

1. Start with the disc-free checks in the [English guide](README.en.md). Follow each parameter through the [tactical composition](tools/build_tactical_bundle.py). Some legacy values exist only for disabled groups or to recognize older data.
2. Add a reproducible test under `tests/`. For PowerPC changes, check original instructions, registers, return branches and disabled paths. For shared hooks, check executable regions, static tables and writable buffers across affected combinations.
3. Run `verify.py` with your own image. It copies source and parameters to temporary storage and reconstructs the base, transformation, tactical, recruitment and rendering layers in order. The reference contains 158 definitions, 81 enabled groups and 295,045 active writes. The export prepends 87 widescreen writes for 159 definitions, 82 enabled groups and 295,132 active writes.
4. Intentional changes can trigger a digest mismatch. Review the differences and group order before updating the tests, notes and [reference hashes](tests/reference.py) together. Avoid blindly refreshing expected hashes.
5. Distinguish source checks, instruction tests and live gameplay. For a game test, record the Dolphin version, platform, input revision, options, in-game save entry point and observed endpoint. Missing samples and skipped cases do not count as passes.

Keep contributions limited to source, required parameters and tests. Exclude game files, generated INIs, extracted art, personal settings, saves, dumps and logs with local paths. Only contribute code you have the right to license under [MIT](LICENSE).

## Trial Map simulations and regression tests

Follow [the build guide](BUILD.en.md) to prepare Python and set `ROM`. Run both commands from the repository root. The first rebuilds profiles in temporary storage and tests Vanilla+, Full and the black dragon recruitment switch. The second runs offline checks for deployment and reinforcements on six maps and the tactics model for Map 6.

~~~sh
python3 -IB verify.py --rom "$ROM"
FE9_ROM="$ROM" PYTHONPATH="tools:rom:patches" python3 -B -m unittest discover -s benchmarks
~~~

The widescreen profiles from `verify.py` are intermediate files. After the installer build applies native Chinese localization, dev190 Full has 161 definitions, 83 enabled groups and 405,495 active writes. Vanilla+ has 26, 25 and 147,084 respectively. Full uses the FE09 ending card.

Verifying the [ten-turn Map 6 run](docs/trial-six-run-dev189.en.md) requires unit snapshots taken at the start of each player phase. With the same environment variables, pass the files in turn order to `benchmarks/trial_wave_acceptance.py`. The tactical model also needs local party, terrain and loadout data. Only test code and aggregate results are published. Keep saves and raw snapshots local.
