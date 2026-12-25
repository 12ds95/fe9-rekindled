# Trial Map enemies and reinforcements

[简体中文](trial-balance-dev188.md) · **English**

Both dev188 profiles renamed 「记录准备」 to 「附加版面记录」 and kept the existing separate file. [Saving and restoring](trial-preparation-record.en.md)

Only Full changes enemies. Normal keeps the dev187 configuration. Hard and Maniac follow the cleared save’s difficulty. Headcounts, objectives, AI scripts and turn limits are unchanged. Only designated starting enemies get new skills. No unit receives both a ranged sword and a new mastery.

## Native difficulty differences

Each of the six maps has one shared deployment table. The game adjusts levels by chapter and difficulty first. Trial Map chapter bonuses are zero on all three difficulties. Eligible promoted generic enemies also receive 10, 13 or 16 levels of growth using their unpromoted class rates, without changing the displayed level. This adjustment cannot be applied directly to Laguz. Individual growths vary.

In isolated Dolphin without OnFrame, we varied only the difficulty and checksum on copies of the same vanilla-compatible clear. Entering Map 2 from the title three times produced 12 Wyvern Lords and 10 ravens each time. Classes, coordinates, levels, skills and equipment matched unit by unit. These starting totals come from one run per difficulty. Individual stats vary randomly.

| Clear difficulty | Wyvern Lord HP | Raven HP | Total HP | Strength | Speed |
|---|---:|---:|---:|---:|---:|
| Normal | 577 | 411 | 988 | 442 | 423 |
| Hard | 601 | 414 | 1015 | 460 | 439 |
| Maniac | 628 | 414 | 1042 | 479 | 451 |

Checks included GFEJ01’s `ChapterData`, `GameData`, chapter bonuses at `0x80163680`, growth calculation at `0x8003C9B4` and difficulty index at `0x801EE2A4`. The shared deployment table alone misses this layer.

## Configuration

Maniac adds to the Hard column. Bonuses apply to the original spawn level. Native growth routines calculate stats. Ranged sword replacements reach 1–2 tiles and keep the original inventory slot and drop rules.

| Map | Hard | Additional changes on Maniac |
|---|---|---|
| 1 | Starting enemies +1 level. Add one Gale Edge, Silver Lance and Silver Axe each. Boss gains Cancel. | Starting enemies +2 levels total, reinforcements +1. Add another of each weapon at the start, plus one Astra, Luna and Shatter each. The second reinforcement group’s General uses a Silver Lance. |
| 2 | One raven with Gale Blade and one Wyvern Lord with Impact | Another Gale Blade raven and a Shatter Wyvern Lord. Ravens at Lv.16 or higher have B Strike (+3 Might). |
| 3 | One Swordmaster switches to a Tempest Edge | One Warrior gains Shatter. All units stay at Lv.20. |
| 4 | One Tempest Edge and one Vantage cat. Cats and tigers have B Strike. | One more Tempest Edge, a Roar tiger, an Astra Swordmaster and a Shatter Warrior |
| 5 | One Tempest Edge and one Shatter user | Lv.15 units rise to Lv.16. Add a Luna General and a Vantage Swordmaster. |
| 6 | One Tempest Edge and one Astra Swordmaster | Lv.15 units rise to Lv.16. Add a second Tempest Edge, a Shatter Warrior and a Luna General. |

Each specific change checks character, class and both original coordinate pairs. Map 1’s second group repeats on turns 5, 8 and 12. Only the temporary decoded row changes each time. Source deployment data stays intact. Map 2’s last 14 Lv.15 ravens get no Strike bonus. Map 4 has no blanket level increase. Map 6’s final four simultaneous groups get no extra skills. Laguz Strike is read-only by faction and never writes player proficiency. Ranged swords, Laguz elites and enemy Strike retain independent switches.

## Reinforcement pressure simulation

We read 327 enemy rows and six native event scripts and counted every actual call. One row can spawn repeatedly. Total deployments do not represent simultaneous occupancy.

| Map | Initial | Reinforcements | Sample pool |
|---|---:|---|---:|
| 1 | 31 | 3 each on turns 3, 6, 9 and another route with 3 each on 5, 8, 12 | 49 |
| 2 | 22 | 12, 12, 8 and 14 on turns 3, 5, 7 and 8 respectively | 68 |
| 3 | 17 | 4 per turn on 2–5, 6 on 6–9, 8 on 10–13. Each pair checks for fewer than 78 enemies before entering. | 89 |
| 4 | 47 | Two alternating groups of 3 on turns 3, 6, 9, 12 and 15. Include turn 15 as an upper bound. Exclude scripted turns 18 and 21 beyond the limit. | 62 |
| 5 | 40 | Conditional on doors opening. Five branches total 28. A second scenario uses only the three branches with explicit flags. | 68 |
| 6 | 36 | 4, 5, 4, 3 on turns 3–6 and 9, 7, 16 on turns 7–9 | 84 |

Map 3’s pool of 89 assumes the player keeps clearing enemies to make room. A separate no-kill case caps the cumulative count at 79. Map 5’s pressure case counts each branch once without assuming every door opens in play. Map 6’s final wave exceeds 40% of the initial force, so the level increase is modest.

### Method

We read 43 units from one cleared save and sampled 10 armed Beorc equally. Ike, Elincia, Mist, Oscar, Rolf, Rhys, Boyd, Jill, Nephenee and Soren retained measured stats, equipment and accessories. Ike and Boyd wore Laguzguards. A separate sensitivity check removed them. Enemy estimates used classes, characters, deployment adjustments and native average growth. Cross-checking 193 starting enemies on six maps gave about 0.62 points mean absolute error across eight stats, with a maximum of 3.

Each scenario ran 10,000 trials with matching opponents and seeds across variants. A full-HP unit faced three distinct enemy samples in succession. Enemies preferred two tiles when possible. Counters and counter-kills were allowed. The model included accuracy, criticals, weight, follow-ups, brave weapons, Vantage, independent Astra criticals, Luna and approximations for some skills, without active healing between fights. Baseline was dev187. Uniform strengthening added 2 levels on Hard or 3 on Maniac to the candidate loadouts, capped at 20, and gave all Laguz A Strike. The tuned version used the map-specific table above.

This is a local combat pressure comparison with matched units and samples. It omits full movement, supports, terrain, biorhythm, door order, tile congestion, target selection, staff control, complete skill interactions and player-initiated finishing blows. Defeat rates exclude Impact’s immobilization and enemy Vantage during player attacks. Small differences may be noise. This roster represents one clear.

### Results

Cumulative defeat rate after two combats. Whole-map pools weight waves by headcount. Only the final two columns sample reinforcements alone.

| Map | Hard baseline → tuned | Maniac baseline | Maniac uniform | Maniac tuned | Maniac reinforcements baseline | Maniac reinforcements tuned |
|---|---:|---:|---:|---:|---:|---:|
| 1 | 7.95% → 9.22% | 11.50% | 16.12% | 14.80% | 11.11% | 13.57% |
| 2 | 11.15% → 11.13% | 12.59% | 27.98% | 14.69% | 10.97% | 12.36% |
| 3 | 20.09% → 19.94% | 24.19% | 24.02% | 24.02% | 24.92% | 24.92% |
| 4 | 8.66% → 8.83% | 12.81% | 16.99% | 12.78% | 12.80% | 12.80% |
| 5 | 9.93% → 9.90% | 15.04% | 18.93% | 16.48% | 13.21% | 14.67% |
| 6 | 9.54% → 9.43% | 16.58% | 20.94% | 18.08% | 18.32% | 20.15% |

For Map 2 turn 8 alone, uniform strengthening produced a 31.34% two-fight defeat rate. Keeping original levels and Strike for that wave brought it back to 0.62%. Map 6 turn 9 rose from 17.68% to 19.72%, below the uniform 22.77%. Removing both Laguzguards in tuned Maniac Map 2 raised team-average HP loss per fight from 8.62 to 8.73. The mean includes the other eight units and non-Laguz opponents.

In the [252 results](trial-balance-dev188.csv), `difficulty` is 0, 1 or 2. Variants are `base`, `uniform` and `tuned`. Pools cover the whole map, largest wave, opening, all reinforcements and controls for population limits, doors and removing guards. `damage` measures first-fight HP loss. `counter` is the proportion with player counter range, `double` the proportion with enemy follow-up speed, and `death1` through `death3` cumulative defeat percentages.

## Validation limits

- Screenshots of both profiles showed the full six-character label centered. Debug readings gave text width 106, box width 144 and x position 19. Saving displayed 「记录完成」. After closing Dolphin, cold booting and accepting 「使用上次的战前准备？」 we checked 43 units, convoy, deployment occupancy and models. After deployment the black overlay’s alpha was zero and the cursor moved and returned.
- Full cold-booted all six maps from a Maniac clear. Initial and post-deployment counts were 31, 22, 17, 47, 40 and 36 enemies. We compared class, coordinates, level, equipment and skills per unit. New skills numbered 4, 4, 1, 4, 3 and 3. Map 1 had additional Normal and Hard controls. Vanilla+ injects no enemy adjustments.
- Live skill bits, equipment and levels establish distribution only. We did not trigger every mastery or clear all six maps. Scripts and simulations cannot validate every live wave.
- In another Map 1 run we removed seven units and deployed Ike alone. After ending each turn we waited through enemy actions and checked arrivals at player control. Turn 3 brought a Sniper and two lance users at Lv.14. Turn 5 brought a General, Sage and Sniper at Lv.14. The General held a Silver Lance 25/25 in slot one and a Spear 15/15 in slot two. After closing status we moved the cursor and returned to the same tile.
- A separate debug instance checked a cat’s Strike on Map 4. Status page 2 yielded no samples and did not pass. Page 1 hit the Strike return point six times, all matching character 326, class 91, Map 4, Maniac and the B-rank data address. Player control resumed after exit. PowerPC tests covered other thresholds.

## Reproduction record

Isolated stock Dolphin 2609a ran windowed with background RPC, Metal at native resolution, VSync, AA, forced anisotropy and startup shader waiting off. Every path used title → Extras → Trial Maps → cleared in-game slot 5. Tests used copies only. Living player units started at full HP. Map 1’s multi-turn arrival check healed between turns, so it yields no survival estimate. Each instance closed and the original clear remained byte-identical.

| Input | SHA-256 |
|---|---|
| In-game clear, Maniac | `14b221fc9f7a8f8d7351a787e610db534e4f746ce2a0643559ff2bb533cc61d0` |
| Vanilla-compatible test copy, Maniac | `0d3242489209ec9ee65f612de5c858149b274a8ca5e991684bfb37838cf27b46` |
| Daily Full, FE10 ending card | `62d5ba6782bb79c83ff48263ed4e5b7319af1da84ee51b0f49f4bd456d54c638` |
| Public Full, FE09 portraits | `4c2bd52a19efebd5bbfa231e8e199f67a0270411d46930f80c4e3e447a786833` |
| Vanilla+ | `a030b6d406db46a530d1835d3fc5e9a991480fdba70ceff5f98a5524e5b2b05b` |

The clear followed Nasir’s route. The vanilla-compatible copy removed extended items. Normal and Hard controls changed difficulty and checksums on the corresponding Maniac copies. Primary Full acceptance used the daily build. Public Full also cold-booted Map 4 and Vanilla+ Map 1. We compared OnFrame definitions, enabled groups and order before and after installation. Preparation saves in both profiles stay in `0x817C2800..0x817C4FFF`. Full enemy code and read-only tables use `0x817C5000..0x817C5FFF`. No persistent fields were added. The original instruction at `0x80104F5C` was `0x4BF38E65`. Activation table endpoints with black dragon recruitment disabled and enabled were `0x816DFF54` and `0x816EBF70`.

The development tree passed 94 targeted tests and the public tree passed 141. Both rebuilt profiles matched byte for byte. Java and .NET installer cores generated and read back the results. This round did not install or run on Android or Windows devices.
