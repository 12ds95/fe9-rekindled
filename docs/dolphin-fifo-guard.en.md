# Path of Radiance dual-core FIFO guard · FIFO3

[简体中文](dolphin-fifo-guard.md) · **English**

For GFEJ01 on Dolphin 2609a. The daily baseline was `a8a6c74`. On local Dolphin branch `codex/fe09-fifo-guard`, `ec76dc9` guards transitions and `7faba99` completes state transfers. This excludes Metal rendering changes from another experimental branch. The game patch remained dev178 with the ROM and OnFrame unchanged.

## Enable and revert

Apply the [source patch](../patches/dolphin/fe09-fifo-guard.patch) at a clean Dolphin source root and build as usual. Merge the [switch snippet](../patches/dolphin/fe09-fifo-guard.ini) into the Core section of GFEJ01.ini while preserving other settings. The daily build enables it in its bundled game preset. To disable it separately, add `FE09FifoGuard = False` under the existing `[Core]` section of the user GFEJ01.ini, stop emulation and restart the game. Remove that line to restore the bundled preset. Register handlers are selected at startup. Do not switch while running.

Synchronization runs inside the emulator. Game OnFrame patches cannot wait on a host GPU worker thread. Only ordinary GFEJ01 dual-core mode enables the guard. Single-core and deterministic GPU paths skip waiting. The consumer checks read enable with acquire ordering and the producer publishes with release ordering. Normal packet processing adds no mutex, host GPU completion wait or per-frame logging.

## Covered interleavings

- The GPU sees 32 bytes remaining, the CPU clears the distance, then the GPU subtracts 32 and gets −32. Stopping reads disables reading, wakes the emulated GPU and waits for one iteration. An idle check alone misses work during timeout polling.
- After a PI reset, wait for queued video buffer cleanup. Live changes to FIFO start, end, read and write pointers and distance guard 10 high/low write entry points, preserving masks, the mirrored read pointer and existing high-half synchronization. The guard covers one register write at a time without combining instructions into a transaction.
- Pausing requests an iteration that has observed the pause. Save-state jobs can run directly on the CPU thread or after resuming. Serialization sets an extra flag excluded from the save. The video thread continues handling state requests but delays packet reads until hardware memory and CPU state are complete too. Scope exit clears the flag while preserving the original pause state.
- Dolphin’s negative-distance assertion, unknown opcode reporting and FIFO pointer bounds checks remain. Historical failures did not capture every simultaneous register write. These interleavings can reproduce the negative value without establishing a shared cause for historical 0x41 and −32 reports.

## Reproducible checks

From this repository’s root run the command below. The verifier reads required files from local Dolphin Git, applies the patch in a temporary directory and compiles the [concurrency test](../tests/fe09_fifo_guard.cpp) with C++20. It leaves the Dolphin working tree untouched and does not start the game.

```sh
python3 tools/verify_dolphin_fifo.py /path/to/dolphin --ref 2609a
```

Both 2609a and daily baseline a8a6c74 passed. Tests use Dolphin’s BlockingLoop and the patched Update and WriteHalf to insert a distance reset after the read condition succeeds. In 10,000 rounds per baseline the unguarded case produced −32 10,000 times and the guarded case 0 times. Other checks covered halfword masks, avoiding wakeups when reads have stopped and pausing while the loop reports completion but is still polling. Counts apply only to this interleaving.

## Isolated run record

- Daily GFEJ01.ini SHA-256 was `7777d735b00c6ae6a851a1e9f5aecb7276ba7da1953c9ac1004894f928d1334b`. We matched 151 group definitions, 78 enabled entries and their order byte for byte. The control added only the disable line.
- An isolated copy of `final-deployment-ena.gci` followed cold boot → title → file menu → in-game slot 1 → final chapter preparations → Start → confirm deployment → press B at the bonus EXP prompt → player phase. Preparations read 42 units, the map 14 and the player-phase script `0x8027f65c`.
- Stock 2609a in isolation used Metal 1× with VSync, AA, forced anisotropy and startup shader waiting off. The in-game save path passed, verifying only the configuration and navigation.
- Same-build comparisons used FIFO3 on Intel macOS, windowed Metal 3×, dual core, SyncGPU, VSync and startup shader waiting on, MSAA 1, SSAA off, MaxAnisotropy 4 and muted Cubeb. Dolphin render timings covered 8 seconds of preparations and 15 seconds on the map. TV output frame rate was not measured.
- A separate Metal 1× save-state check used an old final chapter `player-map.sav` copy. Logs paired starts and ends for two undo-buffer saves and one load. After restoration we sampled player phase twice and checked 14 units. Cold boot remains a separate requirement.

## FIFO3 measurements

| Order | Preparation FPS | Map FPS | Map P95 ms | Longest map frame ms | Map frames over 50 ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| On | 59.12 | 57.73 | 20.09 | 101.48 | 3 |
| Off | 57.74 | 58.33 | 17.53 | 99.24 | 2 |
| On again | 58.37 | 59.07 | 18.81 | 47.56 | 0 |

Three replays used recorded relative intervals to send 79, 53 and 64 A pulses via RPC up to the file menu. Timing began at emulation resume and excluded controller hardware latency. All three replays and three in-game save cold boots accessed opening.thp without negative distances or unknown opcodes. The unguarded control also did not reproduce the error naturally.

Five guarded cold boots each logged 8 read stops and 2 resets. The 50 waits had median 5 microseconds and maximum 32 microseconds. No direct register changes with reading enabled were observed. First access to title.cmp and opening.thp was separated by 4.275–4.939 seconds with the guard and 4.359 seconds without it. This includes game flow and cannot measure GPU waits. No additional FIFO waits were logged in that interval.

Both settings showed long map frames. The short sample cannot establish zero overhead or rule out rare failures. The standalone concurrency test passed one run each under ThreadSanitizer and UndefinedBehaviorSanitizer. Neither covered the whole emulator. See [per-run data](dolphin-fifo-guard.json).

## Installation checks

Daily and isolated builds had different signing identities but the same Mach-O UUID `4812C97B-7DF3-3F9F-900D-7C6EBBA148ED`. All 29 file-backed sections matched individually. The daily build passed strict deep signature verification. The previous application was backed up at `DolphinAppBackups/a8a6c74-before-fifo3/Dolphin.app`. After verifying the original daily instance had no running game, we replaced the application and reopened it idle in the background. The user GFEJ01.ini hash remained unchanged. All gameplay tests ran in isolation.
