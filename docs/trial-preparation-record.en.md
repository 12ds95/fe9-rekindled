# Trial Map preparation saves

[简体中文](trial-preparation-record.md) · **English**

dev190 fixes a false 「记录无效」 (invalid record) warning when trading, equipping or removing a band changes a unit’s class. Deployed and reserve units can trade. Existing records still work. [Map 1 reproduction and cold-boot restore](trial-record-weapons-dev190.en.md)

dev189 shortens dev188’s 「附加版面记录」 to 「版面记录」. Filenames, format and read/write rules are unchanged.

Since dev187, both profiles can save Trial Map preparations. The option shares a switch with pre-battle skill management. Campaign, base and suspend saves still use the original system. Stop and restart the game and enter from an in-game cleared save.

## Player instructions

1. From the title screen choose 「特典 → 附加版面」 (Extras → Trial Maps), then a cleared save and a map. The first visit uses the original party.
2. Adjust items, skills, deployment, positions or settings. Select 「版面记录」 in preparations and confirm. Wait for 「记录完成」 (save complete) before closing the game. The overwrite prompt defaults to 「否」 (No).
3. When entering Trial Maps again with the same cleared slot, choose 「是」 (Yes) at 「使用上次的战前准备？」 (Use the previous preparations?). Inventory, convoy, skills and settings carry across maps. Each map keeps its own deployed units and positions. Maps without a saved formation use their original lineup and starting tiles.
4. Choosing No starts from the cleared state and keeps the existing record. Saving and confirming again replaces the shared preparations and the current map’s deployment. Other maps keep their formations.

Exiting, deploying, fighting and viewing results never update this record automatically. Until you save again, changes apply to the current session only. Battle consumption, levels gained, deaths, transformation gauges, bonus EXP and battle records are excluded.

## dev189 per-map restore retest

Full cold-booted from cleared slot 5. We adjusted units and starting positions in both preparation menus, saved and deployed on Map 4 and then Map 1. We made two copies of the same separate file produced by the second save and cold-booted each map independently.

| Map | Roster change | Nasir | Elincia |
|---|---|---|---|
| 4 | Rhys replaced Mist at (24,9) | (22,9) → (23,8) | (23,8) → (22,9) |
| 1 | Boyd replaced Rolf at (15,14) | (12,15) → (12,13) | (12,13) → (12,15) |

We compared inventory, skills, deployment and positions for 43 units plus the convoy before and after saving. Neither formation overwrote the other. At player control after all four deployments we checked eight deployed units, occupancy IDs and model centers, moved the cursor one tile and back, and verified the overlay was transparent and the preparation menu and temporary save state had cleared. Visual checks covered the four characters 「版面记录」 and the snowy map after restoring and deploying on Map 4. We did not repeat every earlier equipment combination. The cleared file matched its original copy byte for byte.

## Storage and compatibility

Each cleared slot and profile that uses the feature takes two blocks on Memory Card A. For slot 5 the files are `FE9TRIAL-R5` (Full) and `FE9TRIAL-V5` (Vanilla+). When moving devices, keep both the original cleared save and its preparation file. The separate file never invokes normal save writes or formatting. The game offers no command to delete the cleared save here.

- 「记录不同」 (different record) means the cleared slot contents, initial party, version or rules differ. Play starts from the cleared state. Replacing the old record requires explicit confirmation.
- 「记录无效」 (invalid record) means file verification or data validation failed. Check that the profile matches the cleared save. Full can contain extra items Vanilla+ cannot recognize. Keep backups and keep the profiles’ saves separate.
- 「保存失败」 (save failed) means a card operation did not finish. Check Card A and free space. Each write is read back. Success requires matching contents and a successful close. One damaged block can fall back to the other valid block. If both fail, the file is neither deleted nor overwritten automatically.

## Implementation and validation scope

The [runtime](../tools/trial_record/record.c) uses the native preparation process, menus and memory card interfaces. Loading checks the header, length, logical slot and CRC. The game changes the in-memory copy to the selected Trial Map number and type. Preparation entry also checks the Trial Map flag, map range, feature switch and load source. The code borrows the native save row’s 21-entry function table, replacing its label, availability and confirmation callbacks. Leaving preparations restores the original table and clears the valid-load flag.

Each 8192-byte page holds up to 64 units sorted by PID, with 8 item slots and 16 bytes of skill bits each, plus 200 convoy slots, 6 deployment tables, settings and individual animation flags. The runtime uses fixed-size snapshots. The early sparse-difference prototype serves only as a design comparison. Checks cover source, baseline party, rules, sequence number, CRC, item IDs, forge index bounds, fixed skills, deployment count, duplicate units, occupancy and mandatory deployment. With scroll refunds enabled, each skill and its scroll count toward one combined total. Restoration applies the complete final state without running refund or learning routines. Native menus enforce learning eligibility. Loading does not repeat every learning, equipment and forge rule. A settings allowlist preserves flow flags such as Trial Map mode.

Same-map restoration uses native position writes at `0x8003745C`, model synchronization at `0x8004FF4C` and occupancy reconstruction at `0x80021D74`. Checking only coordinates and occupancy can miss a model left on its original tile. A different map without saved deployment keeps native units and coordinates. Writes target only the older page by sequence, preserving the existing valid page. Frozen emulator save states are outside this restore path.

Both profiles use the same [PowerPC image](../tools/trial_record/image.json). The build sets only the profile byte. After changing C, the linker script or font strings, use ziglang 0.13.0 and pyelftools to run `ZIG=/path/to/zig python3 -B tools/trial_record/compile.py`. Routine INI generation needs no compiler. Run `python3 -B tests/test_trial_record.py` to exercise the compiled result with PowerPC emulation and a mock card. Cases include repeated entry, cross-map writes, cancellation, non-Trial Maps, profiles, mismatched sources, duplicate scrolls and damaged pages. The mock does not verify rendering or physical media.

## Native restrictions and entry points

The original GFEJ01 preparation Save command has ID `0x87` and object `0x80365428`. Both paths can be checked in the original program.

| Location | Behavior |
| --- | --- |
| Availability at `0x80119364` | Reads the internal chapter number at `0x8032E798`. Above `0x1F`, returns status 2 (disabled) at `0x80119384`. Card availability uses another branch. |
| Confirmation at `0x801193D4` | Compares the number again. Above `0x1F`, branches to `0x80119498`, displays `MH_SAL_TRIAL_SAVE_NG` and returns 0. Card errors use `MH_MC_CERTITY_NG`. |

Native Items checks for the preparation process at `0x80172FF4`. Preparations use the six commands in table `0x8028F0E8` at `0x80173308` (Trade, List, Convoy, Give All, Equip and Unequip). The base’s nine-entry table `0x8028F104` also offers Use, Discard and Shop. Preparations lack stat boosters, promotion, shopping and forging, so money, growth and new forge data need no storage. The pre-battle skills page excludes bonus EXP. Future command additions must update both the format and compatibility checks.

## Offline prototype

The [model](../tools/trial_preparation_model.py) handles two pages of bytes in memory without card I/O. Inputs are normalized character rows, convoy, per-map deployments and preference changes. Sorted PID indices compress changed units to 49 bytes each, changed convoy slots to 5 bytes each and deployed units to 3 bytes each. Changing all 64 units, 200 slots, 64 units per map across six maps and 96 options would take 5587 bytes including reserves and checks. The 64-unit capacity was a prototype assumption. Verify the maximum unlocked roster for release. Reject overflow without truncating.

Run `python3 -B tests/test_trial_preparation_model.py`. Tests cover repeat restores, reverting differences, map separation, preferences, size limits, corruption fallback, source mismatches and invalid indices. The prototype does not validate actual item or skill eligibility or perform native writes, map reconstruction or interface refreshes.

## dev186 in-game investigation

These observations describe pre-existing behavior. The Mac setup used stock Dolphin 2609a (2609.1), isolated windows, background RPC and Metal at 1× internal resolution with VSync, AA, forced anisotropy and startup shader waiting off. Daily Full used the FE10 ending card, with 160 groups defined and 83 enabled. All six instances matched the then-current daily INI byte for byte. Only HD textures were disabled relative to the original dev186 acceptance profile.

- INI SHA-256 was `a43ad56db21b2ba57c7fd56f9cf1c38669005b404cc6b1098fc68fd9bc210af4`.
- Cleared in-game copy `clear-native-nasir-slot5.gci` had SHA-256 `14b221fc9f7a8f8d7351a787e610db534e4f746ce2a0643559ff2bb533cc61d0`. Each map cold-booted separately via title → Extras → Trial Maps → cleared slot 5 → map selection → native confirmation → preparations. No save states were used.
- Pressing A on Save on all six maps kept the same row selected without opening the regular slot list. Four consecutive breakpoints on Map 4 followed `0x801193D4 → 0x80119498 → 0x801194B0 → 0x80119510`. The chapter number stayed at `0x5E`, the message key pointer was `0x8026E2EC` and the return value was 0.
- Matching by PID gave identical 43-unit rosters, 8 slots and 16 skill bytes per unit, and 200 convoy slots on all six maps. The Map 4 baseline followed roster and position changes but preceded equipment and skill changes. Deployment counts were 8, 11, 6, 7, 10 and 13. Map 4 started with 8. We removed Mist, swapped Nasir and Elincia at (22,9) and (23,8), and checked positions and roster again after deployment.
- On Map 4, Kurthnaga held a Seraph Robe and had only six item commands. Unequipping Ike’s Laguzguard left item 116 in place and changed its equipment flag from `0x80` to 0. Removing skill 16 reduced used capacity from 35 to 25 and added one copy of item 157 to convoy slot 5. On exit we captured 9 rendered rows and a transparent overlay. We checked Ike’s equipment and skills again after deployment.
- On Map 6, changing combat animations from simple to full in Settings changed row 0 from 1 to 0. On exit the settings byte changed from `0x58` to `0x18` and the Trial Map flag remained `0x08`. Other options and individual animations still needed tests.
- All six maps passed the native deployment confirmation, entered player phase `0x8027F65C`, cleared the overlay and allowed moving the cursor right and back left. All six instances and RPC bridges closed. Each isolated card’s native file matched its input byte for byte.

Offline verification encoded the actual Map 4 changes against the initial setup, one unit and one convoy slot. Each of the six parties served as a baseline for three reads checking scroll counts, skill bits, equipment flags and map-specific positions. The prototype data was never written back into the game. Vanilla+, the public build, other cleared saves and installers were outside this round.

## dev187 in-game verification

Tests used isolated stock Dolphin 2609a (2609.1) on Mac, background RPC, windowed Metal at native 1×, VSync off, MSAA 1, SSAA off, forced anisotropy off and no startup shader wait. Key frames came directly from 608×448 XFB with texture-only XFB and deferred EFB copies off. No save states were loaded. After closing each process, we copied the card to a fresh isolated directory and entered via title → Extras → Trial Maps → slot 5 → map selection. Each run compared the complete configuration, OnFrame definitions, activation order and native GCI.

| Test profile | INI SHA-256 |
| --- | --- |
| Daily Full, FE10 ending card | `6b49b13033d45dd5a5ef95f4454a48ee005a1704dcd073ff75a49e09e16adfc7` |
| Public Full, FE09 ending card | `fde0aedf59ff0470d0fd3e7381efe47a1dd2522a22f8ed5264c33efaae67acf5` |
| Vanilla+ | `16ca365e8e336ecf152de3eb0c602269434ad5acbe8ec2bb8fdf1d6e7b1d63fb` |

- Daily Full used the slot 5 Nasir clear above. On Map 4, Rhys replaced Mist, Nasir moved from (22,9) to (23,8) and Elincia moved to (22,9). We unequipped Ike’s Laguzguard, removed Resolve, relearned it and removed it again. We switched animations from simple to on, confirmed 「记录准备」, read back the first record and closed Dolphin.
- We reentered Map 4 and chose Yes. All 344 inventory slots across 43 units, skill bits, 200 convoy slots and positions matched the save. Items and Skills confirmed the unequipped guard, no Resolve and 25/35 capacity used. Exactly one Resolve scroll remained on exit. Deployment reached turn one. A separate No test restored the party as cleared and kept the preparation record byte-identical.
- Map 1 inherited the party, items, convoy, skills and animations. Its roster and positions matched native Map 1. The next confirmation defaulted to No. We changed it to Yes and saved. After closing and returning to Map 4, the original 8 units and positions remained. All three restores left one Resolve scroll. We compared logical coordinates, occupancy and model centers for each unit and verified exit from preparations, a transparent overlay and turn-one cursor movement and return. Public Full also loaded and deployed on Map 4.
- On Map 4, Items → Rhys → Give All sent 4 weapons and 1 Elixir to the convoy. After a third save and restart, Map 1 matched all 43 units’ inventories and skills and all 200 convoy slots. The 5 item IDs, uses and forge indices matched. Rhys’s inventory was empty.
- Vanilla+ Map 1 covered creation, shutdown, loading and deployment on an isolated copy. All available clears included extended items. We removed only 15 out-of-table items from slot 5 and recalculated the checksum. File SHA-256 was `0d3242489209ec9ee65f612de5c858149b274a8ca5e991684bfb37838cf27b46`. This regression fixture does not establish a full Vanilla+ playthrough.
- Daily Full used a Chapter 19 in-game base save copy (SHA-256 `26e21b5e61dccc36f241066e8b5e179ea4978f2175f28ab0d40309a14ea3453f`) to open Save in preparations. The native five-slot screen opened. Cancel returned to the same selected row, Deploy was reachable and no preparation file appeared. Native GCI files matched their inputs throughout.
- The Android Java and Windows .NET cores rebuilt both INIs on Mac, matching the public baselines byte for byte. Neither platform had a device test of this feature at that point. Damaged pages, mismatched sources, card write failures and duplicate item rejection were simulated. Physical cards, full convoys, every forge combination, every setting and the full results sequence lacked in-game acceptance.

## Extended release regression checklist

1. Cold boot each complete enabled profile with isolated cleared saves. Confirm regular chapters still use native saves and no new entry appears outside Trial Maps. Compare disabled patches, Vanilla+ and Full. Record actual builds, graphics settings, configuration hashes and nonempty samples.
2. Use native menus to trade same-name weapons with different durability and forged weapons, deposit and withdraw items, remove and equip guards and Demi Bands, and teach a refunded skill to another unit. Change roster, positions and settings. Include reserves, full convoy, rejected actions and canceled saves.
3. Save, return to title and close Dolphin. Cold boot the same isolated card containing the separate record, then choose the same cleared slot and map. Check every unit, capacity, equipment effects, convoy, scrolls and occupancy. Repeated loads must never duplicate scrolls. Verify shared settings and independent positions on another map, then return. Declining a load must preserve the record.
4. Check that prompts disappear, the overlay is transparent, commands are visible and controls work. Deploy to player phase, verify roster, coordinates and forecast. Reenter after combat to ensure consumption was not saved. Reject empty traces, cursor-only checks and success messages without further verification.
5. Use card copies to test insufficient space, interrupted writes, corruption, different profiles, reclearing a slot and changes in unlocked rosters. Verify native files byte for byte. Regress regular saves, suspend and settings on returning to the campaign separately. Require in-game cold-boot reads and writes on Windows and Android individually before claiming support there.
