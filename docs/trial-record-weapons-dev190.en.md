# dev190 regression checks for Trial Map saves and enemy weapon changes

[简体中文](trial-record-weapons-dev190.md) · **English**

## Accessory trades blocked saves on Map 1

In Full dev189-cn1, load the Maniac cleared in-game save in slot 4 via Extras → Trial Maps → Map 1 → Items → Trade. Trade the deployed heron’s Knight Ring directly for the reserve Raven King’s equipped Laguz Band (化身腕轮). Exit Items, choose 「版面记录」 and confirm. The game reports 「记录无效」 (invalid record). This reproduced on the first attempt without opening Skills. The old build created no preparation file.

Giving the Knight Ring to Ike and equipping it by itself allowed saving. In separate tests, equipping Nasir with the Demi Band (半化身腕轮) blocked saving. Removing it restored saving. Simply removing the Raven King’s 化身腕轮 also blocked saving.

The native equipment routine changes a Laguz unit’s class and therefore class skill bit 9. The old check treated that bit as a fixed personal skill. On read and write, dev190 compares each unit’s starting form with its band equipment state. It allows a change only for a Laguz with a paired class when form and band status change together and the result matches. A Knight Ring or an unequipped band in inventory cannot justify a transformation on its own. Other skill, scroll refund, item, position and dual-page memory card checks are unchanged.

Restore items first, invoke the native class switch and band flag update as needed, then restore validated skill bits. The format, cleared save and separate filename are unchanged. Cold boot after upgrading and load an in-game cleared save. Old save states contain old code.

## In-game acceptance

Tests used GFEJ01 Chinese V1.2, stock Dolphin 2609a (2609.1), isolated card copies, background RPC, windowed Metal at native resolution and 1× speed. VSync, AA, forced anisotropic filtering and startup shader waiting were off. Each case used the preparation menus, confirmed 「记录完成」 and closed Dolphin. A new process followed the same path to Map 1 with the original cleared save copy and the corresponding separate record, then accepted restoration.

| Profile and in-game slot | Actions before saving | After cold boot |
| --- | --- | --- |
| Full, slot 4 | Repeat the heron and reserve Raven King trade. Save with the same roster, then replace the heron with the Raven King and overwrite. | The second save loaded. The heron held the unequipped band. The Raven King held the Knight Ring and deployed untransformed at (14,15) with gauge 16. |
| Full, slot 4, independent copy | Give the heron’s Knight Ring to Ike and equip it. Replace the heron with Boyd. Equip Nasir’s Demi Band. Remove the Raven King’s band and substitute him for Rolf. | Nasir was a white dragon with gauge 20 and the halfshift flag set. The Raven King was untransformed with gauge 16. Boyd was at (14,15) and the Raven King at (15,14). |
| Vanilla+, slot 5 | Trade the deployed heron’s Knight Ring for a healing item held by reserve Boyd. Equip Nasir’s Demi Band. | Deployment stayed the same. Reserve Boyd held the ring. Nasir was a white dragon with gauge 20 and the halfshift flag set. |

All three cases compared inventories, equipment flags, skills, deployment and positions for 43 units, 200 convoy slots and Laguz classes, gauges and halfshift flags. After deployment we checked the 8 actual units, tile occupancy, model positions, overlay, preparation menu and temporary save state. The cursor moved one tile and back with player control intact. Both Full runs also included a visual check of the window after deployment. Each cleared GCI was byte-identical to its input. This round did not repeat the cross-map or skill scroll gameplay tests. Separate PPC regressions cover duplicate scroll rejection, damaged pages and cross-map overwrites.

## Weapon eligibility

On Maniac Map 1, two lance users at (11,2) and (13,2) and two axe users at (13,6) and (5,0) had equipment flags but proficiency of only 71. Silver Lances and Silver Axes require 181. The old native usability check returned 0 for all four. Trial Maps replaced weapons after native unit creation, missing proficiency initialization. The update raises existing proficiency in the same weapon type only to the new threshold. Restrictions still apply to missing proficiency, type mismatches, drops and disabled options. Higher proficiency and secondary weapon types stay unchanged.

After a Full cold boot all four read 181. Both Gale Edge Swordmasters remained at 71. An offline PPC replay of native function 0x80091900 using the observed unit, character, class and weapon tables accepted all six. Other maps were checked through deployment data and PPC tests without fighting every encounter.

| Trial Map | Hard initial / reinforcements | Maniac initial / reinforcements |
| --- | --- | --- |
| 1 | 3 / 0 | 6 / 3 |
| 2 | 0 / 0 | 0 / 0 |
| 3 | 1 / 0 | 1 / 0 |
| 4 | 1 / 0 | 2 / 0 |
| 5 | 1 / 0 | 1 / 0 |
| 6 | 1 / 0 | 2 / 3 |

Counts include repeat spawns from the same deployment row. Across six maps, 327 enemy rows expand to 420 appearances. Of 14 replacement rules, 5 cross a rank threshold, all on Map 1, including the recurring General. Normal has no swaps. Vanilla+ does not enable these enemy changes.

The campaign scan covered 44 deployment packs, 748 difficulty-specific groups and 3716 enemy records. Another 257 enemy records from 389 shared groups were evaluated on all three difficulties. Tests used real deployment rows and inputs derived from class, weapon type, rank requirement and skills. They executed Full’s distribution hook, native proficiency adjustment and usability check. All 84 ranged swords (17 Wind Edges, 52 Gale Edges, 15 Tempest Edges) and 27 throwing knives (8 iron, 10 steel, 9 silver) were usable. Shared event rows were evaluated repeatedly by difficulty, so totals do not count unique encounters. Campaign ranged swords replace weapons within the original tier before proficiency initialization. Throwing knives check native eligibility. Neither needs extra proficiency. Laguz Strike does not use Beorc sword, lance or axe thresholds.

## Build record

| Profile | SHA-256 |
| --- | --- |
| Daily Full, FE10 ending card | `d79add798a482acf4799e86d37a52a521719f2f1bf47d67f95cf598090e232ad` |
| Isolated Full after test graphics overrides | `fe5357b5faa8a1d7d6b50b84aac1b34ba0b8437ac52104a8bf6eb74ad6fcafc0` |
| Public Full, FE09 ending card | `972794871f02b598afe3a4d1914341c106d2be27aef03ddafec6d3a92978ba23` |
| Vanilla+ | `0e7b272b6ad62acaf749b30f1cf5c2323c1593f87acf07aea89e7c87d50bf053` |

Daily and isolated profiles matched in OnFrame definitions, order and activation order. Loader tables and address ranges were checked for Full with recruitment both off and on, and for Vanilla+. Both public profiles were rebuilt. Host checks generated and verified Windows and Android packages and embedded resources. At this stage there had been no Windows or Android device test or publication.

The development repository passed 145 relevant tests. The independent public rebuild passed 208 tests plus 25 benchmark tests. Both profiles and all three installer resources matched the development repository’s public outputs byte for byte.
