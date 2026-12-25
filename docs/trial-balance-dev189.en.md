# Focus fire and reinforcements on Trial Map 6

[简体中文](trial-balance-dev189.md) · **English**

Enemy changes affect only Maniac Map 6 in Full. Both profiles shorten 「附加版面记录」 to 「版面记录」 without changing the format. All other enemy setups, difficulties, spawn schedules and victory or defeat conditions follow [the previous version](trial-balance-dev188.en.md).

| Enemies | Native schedule | dev189 Maniac |
|---|---|---|
| 36 starting units | 35 at Lv.15 and 1 Lv.20 Swordmaster | Original levels. Two Tempest Edges and one each of Astra, Shatter and Luna go to five different units. |
| 12 northeast Swordmasters | 4 each on turns 3, 7, 9 | Keep Lv.15. The one heading to (36,21) in each wave gets a Tempest Edge. The rest use Silver Swords. |
| 15 northwest wyvern riders | 5 each on turns 4, 7, 9 | Lv.16, same weapons |
| 12 southwest wyvern riders | 4 each on turns 5, 8, 9 | Lv.16, same weapons |
| 9 northeast Sages | 3 each on turns 6, 8, 9 | Keep Lv.15 and original weapons |

Groups reflect player-phase entry and include repeated calls. Turn 9 adds 16 enemies. Wyverns retain dev188’s one-level bonus on the temporary copy used for each spawn. Some Swordmasters and Sages share spawn tiles. Sword swaps check character, class, start and end tiles, source weapon, non-drop status and the ranged sword switch. No wave stacks levels or adds masteries twice.

## Defending the ship with a Full clear

The [original scoring table](https://serenesforest.net/path-of-radiance/miscellaneous/trial-maps/) lists 13 deployed units, 10 turns of defense, zero losses for Survival A and at least 70 kills for Combat A. A [Japanese guide](https://eikyuhozon.com/game/switch2/game-cube/fire-emblem-souen/trial-map6.html) suggests eliminating Bishops and Sages early and intercepting western wyverns. Wave timing comes from the project disc’s events. We did not import vanilla player or enemy stats.

### Selecting units from the cleared save

We checked skill bits, items and forge slots for the 13 deployed units out of 43 in cleared slot 5. Soren replaced the heron. We swapped Boyd with Soren, Mist with Oscar and Rhys with Elincia. Two mounted ranged healers remained available, with light magic and dragon breath paired in the south. This is one approach with existing gear. The heron and black dragon were available alternatives. Some high-level reserves had empty inventories, so the model did not assume top weapons for everyone.

| Unit | Key resources in this save | Assignment |
|---|---|---|
| Ike Lv.20 | Ragnell, Wrath, Resolve, Vantage, Laguzguard | Hold center. Sleep followed by ranged focus fire is the danger. |
| Janaff Lv.20 | Flying Pursuit Ring, Beorcguard, Wing Guard, Provoke | Northwest Bishop then Sage. Watch for Silver Bows. |
| Lethe Lv.20 | Personal Pursuit Ring, Beorcguard, Roar | Kill the southern Sleep Bishop, then pursue the Warrior without moving. |
| Nasir Lv.20 | Pursuit Ring, Form Charm, Boon, Counter | Halfshift in the southwest and prioritize wounded targets. |
| Boyd Lv.20 | Forged Hand Axe, Wrath, Resolve, Provoke | Cover northwest and take melee attacks. |
| Nephenee Lv.20 | Ranged lance, forged Javelin, Luna, Cancel | Attack the northeast Bishop and intercept Swordmasters. |
| Jill Lv.20 | Forged Javelin, flying shield, Vantage, Adept, Cancel | Attack the eastern Bishop and use Canto. |
| Oscar Lv.20 | Forged Javelin, Brave Lance, cavalry shield, Sol, Adept | Finish southern targets, then support the west. |
| Rolf Lv.17 | Killer Bow, Silver Bow, Deadeye, Gamble | Prioritize distant Sages. The model uses ordinary shots. |
| Soren Lv.20 | Fire, wind, long-range ice magic, Adept | Clear western archers and preserve range against wyverns. |
| Rhys Lv.14 | Draining and long-range light magic, Shatter, Shade | Soften enemies for dragon breath and avoid overlapping bow ranges. |
| Mist Lv.11 | 8 uses of group healing, 13 of ranged healing, Miracle | Withdraw from overlapping ranges before healing. |
| Elincia Lv.7 | 8 ranged heals, Shade, Miracle, Renewal | Support northeast, prioritizing low HP. |

Janaff, Lethe and Nasir started with gauges 20, 20 and 10 and Strike progress 135, 135 and 107. Janaff and Lethe fully transformed. Nasir manually halfshifted without a band. Their transformed base attacks were 38, 41 and 40. Each Beorcguard grants 1 movement. The first leg uses the pre-transformation budget. Each combat costs 1 gauge point. At player-phase start a full form loses 2 and a half form loses 0. Pursuit requires a matching ring, a kill and remaining gauge. Legs share the remaining movement budget. At zero movement an in-range target can still be attacked in place. Exhaustion blocks initiation. The Form Charm protects for a limited number of engagements and counters deal half damage.

Weapons use the save’s forge slots. Boyd’s first Hand Axe and Oscar’s and Jill’s Javelins each have +5 forged Might. With targets and weapon triangle accounted for, 11 opening attacks plus 2 on a separate Janaff route matched the live attack forecast 13/13. Five ordinary hit chances differed by 5 percentage points. Equipped skill bits never guaranteed activation.

### Comparing ten-turn strategies

In addition to the three swaps, switch Rolf and Oscar. Oscar supports Jill in the east with a Javelin. From (33,38), Rolf uses Deadeye’s extended range against the Warrior at (32,36). Lethe transforms at (31,36), kills the Sleep Bishop at (31,35) and pursues. In the southwest Rhys opens with long-range light magic and Nasir finishes. Soren tries to remove archers from the rear with siege magic. Planned attacks require a surviving target, legal range and a landing tile. A dead enemy costs no second action. The three-swap alternative leaves Rolf east and Oscar finishing in the south.

The offline comparison used the same 300 seeds per group, 4,500 runs total. The native-enemy control restored enemy loadouts only, retaining modded allies and skills. Inputs included measured terrain, paths, class movement, occupancy on both sides, 36 original enemies and 48 scripted arrivals. Each turn allies initiated, healed or withdrew and enemies attacked, used status staves or approached. Ike held center and his death stopped the run. Losses and kills are means per run. Pursuits count actual additional engagements. The final column uses holding the objective with at most two losses, separate from native grading.

| Variant | Turn 1 player-initiated kills | Turn 1 extra pursuits | Turn 1 losses | Ten-turn losses | Ten-turn kills | Held with ≤2 losses |
|---|---:|---:|---:|---:|---:|---:|
| Native enemies, three swaps | 13.25 | 6.36 | 2.28 | 4.17 | 73.73 | 12.3% |
| dev188, three swaps | 12.70 | 6.09 | 2.31 | 4.99 | 72.77 | 7.3% |
| dev189, opening changes only | 13.25 | 6.36 | 2.00 | 3.78 | 73.52 | 17.7% |
| Also add reinforcement Tempest Edges | 13.25 | 6.36 | 2.00 | 3.74 | 73.62 | 21.0% |
| Wyvern levels and opening changes only | 13.25 | 6.36 | 2.00 | 3.98 | 73.59 | 17.3% |
| dev189, three swaps | 13.25 | 6.36 | 2.00 | 4.02 | 73.16 | 18.7% |
| Three swaps, Pursuit Rings off | 8.32 | 0.00 | 2.29 | 5.10 | 72.55 | 4.7% |
| Three swaps, no southwest teamwork | 10.94 | 4.21 | 2.18 | 4.29 | 73.16 | 16.0% |
| Three swaps, ignore forges | 13.12 | 6.35 | 1.98 | 4.00 | 72.53 | 20.7% |
| Three swaps, free targeting | 13.27 | 6.46 | 1.45 | 4.72 | 70.09 | 13.0% |
| dev189, original positions | 11.27 | 4.32 | 2.19 | 4.10 | 73.98 | 18.3% |
| Native enemies, southern teamwork | 12.90 | 5.80 | 1.51 | 3.07 | 74.80 | 36.7% |
| dev188, southern teamwork | 12.22 | 5.54 | 1.59 | 3.75 | 74.09 | 24.3% |
| dev189, southern teamwork | 12.90 | 5.82 | 1.23 | 2.79 | 74.91 | 48.0% |
| Southern teamwork, Pursuit Rings off | 8.35 | 0.00 | 1.75 | 3.96 | 73.53 | 19.3% |

**Interpretation.** Roster and positioning mattered greatly for this save. Southern teamwork reduced Rolf’s simulated death rate from 84% to 19% and mean party losses from 4.02 to 2.79. Removing Pursuit Rings from the same formation cost about 4.55 player-initiated kills on turn one. Counting only defeated Bishops misses the value of pursuing a second threat. Southern teamwork had median losses of 3 and a 90th percentile of 5. Of 300 runs, 10 achieved zero losses and at least 70 kills. Rhys still fell in 67% of simulations and needs an escape route after attacking at range.

dev188’s broad level increase pressured both the opening and later defenses. With three swaps, dev189 raised mean additional losses from turn three onward from 1.52 for opening changes alone to 1.76, mainly from western wyverns. Three northeast Tempest Edges let melee Swordmasters attack at two tiles. In both formations dev189 had fewer mean losses than native enemies, insufficient evidence of higher overall difficulty. We kept localized threats without raising initial or Sage levels further. All three configurations can cause multiple first-turn losses.

**Model limits.** Attack preference, distance and threat ranges approximate AI. The opening prioritizes Sleep Bishops and Sages. Free targeting removes scripted targets, that priority and preset southwest teamwork. Original positioning also prevents the same southwest sequence. The model handles some masteries, criticals, Vantage, Adept, Cancel, Wrath, Resolve, draining, temporary defenses, status staves, healing, durability and Canto. It does not fully reproduce supports, biorhythm, enemy targeting, restrictions on attacks across ships, individual Shatter weapon instances, transformation stones, form cycles after the charm expires, Rescue or heron refreshes. Identically named and forged spares are merged. Some skill entries remain unimplemented. Hits, skill activations and decisions change subsequent random draws. Losses compare pressure without predicting survival or best scores. [Scenarios and per-unit losses](trial-tactics-dev189.csv)

## Why the opening level bonus was withdrawn

On dev188 Maniac Map 6, Ike defended the starting tile alone. After repeated Sleep staves, seven attacks showed 100% hit in the combat timeline and Ike could not counter. Two long-range light spells, a lance, three bows and a long-range thunder spell took 12, 13, 7, 5, 5, 5 and 13 HP in order, clipping the final hit to remaining HP. Ike fell. This failed run was logged separately without reviving him or continuing acceptance from it.

The original two-fight random simulation rarely sampled such concentrated attacks. A separate calculation used the live sequence and weapons against Ike with Ragnell, 60 HP, 26 Defense and 21 Resistance. It fixed seven ordinary hits without counters or healing. Each attacker’s offensive stat was enumerated independently using class growth, difficulty and equally weighted growth factors 90–109. Damage distributions were combined hit by hit. Mean damage was uncapped by remaining HP. The last column adds only 3 Resistance.

| Maniac Map 6 | Mean damage over seven hits | Defeat rate | Defeat rate with +3 Resistance |
|---|---:|---:|---:|
| Original baseline | 59.45 | 49.37% | 0.004% |
| dev188 | 62.90 | 91.68% | 0.96% |
| dev189 | 59.45 | 49.37% | 0.004% |

These results assume all seven hits occur. They exclude Sleep accuracy, AI choices after splitting forces and rescue opportunities. They cannot predict player deaths. Many ranged attacks already cover the defense tile, so we kept local skill threats and removed the general increase. [Hit-by-hit results](trial-focus-dev189.csv)

## Additional control and limits of random two-fight samples

This historical comparison lacks active Pursuit and the save’s forge bonuses. It does not estimate party losses. We reused dev188’s clear, 10 armed Beorc and paired seeds for 10,000 trials per scenario. The measure is defeat from full HP after attacks by two different enemies. Reinforcements are weighted by actual event calls. Turn 9’s four simultaneous groups total 16, about 44% of the starting force.

| Maniac Map 6 | Count | Original baseline | dev188 | dev189 |
|---|---:|---:|---:|---:|
| Opening | 36 | 14.23% | 15.59% | 13.95% |
| All reinforcements | 48 | 18.32% | 20.15% | 18.33% |
| Turn 9 reinforcements | 16 | 17.68% | 19.72% | 17.90% |
| Weighted whole map | 84 | 16.58% | 18.08% | 16.57% |

The whole-map result is close to baseline. A difference of 0.01 percentage points cannot establish that the map is easier. Native difficulty growth remains active. Tempest Edges change reach. The table excludes counter pressure during player attacks. [All difficulties and controls](trial-cohorts-dev189.csv)

## In-game checks

Isolated stock Dolphin 2609a on Mac used background RPC through title → Extras → Trial Maps → in-game cleared slot 5 → map selection → preparations. The copy followed the Maniac Nasir route. No save states were loaded on this entry path. Tests used windowed Metal. Early command-line options requested native resolution with VSync, AA, forced anisotropy and startup shader waiting off. Game-specific settings can override these, so no visual or speed conclusions relied on the request. Both later speed profiles also set the isolated INI accordingly. For Maps 2–5 we healed living allies between player turns to check events and control, excluding those turns from survival estimates.

We compared each arrival and departure using enemy lists at player-phase start, checking character, class, level, inventory and unintended skills. Counters and reinforcements can change headcounts simultaneously. Combat logs excluded AI forecasts with no resolved hit or miss.

- dev188 Map 3 started with 17. Turns 2–5 added 4 each, leaving 18, 16, 13 and 11. Both the Tempest Edge Swordmaster and Shatter Warrior fought. The run never reached the 78-unit limit. Offline tests accepted the last pair at 77 and stopped at 78.
- On dev188 Map 5 Ike moved from (8,11) to (8,13) and struck the southwest door at (8,14) with Ragnell, reducing its HP from 60 to 16. Sleep blocked selection, so we ended turns until it cleared on turn 6. We selected Ike and broke the remaining 16 points using the door command. On turn 7 the southwest branch added 6 Lv.16 enemies, raising 40 to 46. Other doors were not individually tested.
- dev188 Map 2 reached turn 8. Turns 3, 5, 7 and 8 added 12, 12, 8 and 14. Before the last wave 26 remained, 12 left and 14 entered, leaving 28.
- An intermediate public dev189 build checked turn 3 on Map 4, from 47 to 50 with 3 arrivals. The final build left those enemies unchanged and independently retested selection, swaps, saving, loading and deployment.

### Map 6 gameplay

Daily and public Full cold-booted separately. Both opening snapshots contained 36 enemies, 35 at Lv.15 and a Lv.20 Swordmaster at (34,29). We checked classes, tiles, inventories, three added skills and two Tempest Edges. Public Full also killed a Sleep Bishop and returned to the map. The following tactics tests used the complete daily profile, healed living allies before deployment and left HP, enemies, skills and random numbers unchanged after deployment.

1. Three swaps, normal speed. All allies acted. Janaff killed a Sage. Boyd, Nephenee, Jill and Lethe killed four Sleep Bishops. Lethe pursued a Warrior from 57 HP to 11. Pursuit stopped without a kill and Oscar finished. Nasir halfshifted at gauge 10, reduced a lance user from 49 to 9 HP and Rhys finished. A total of 11 initiated combats took enemies from 36 to 27. Enemy phase had 19 engagements with resolved hits, criticals or misses. Silver Bow and Tempest Edge focus fire killed Rhys. Two Snipers and a Sage killed Rolf. Turn two began with 11 allies and 24 enemies. Janaff had 7 HP. Elincia healed Nephenee from 46 to 56 HP, moved again and waited. The cursor moved and returned.
2. Northwest. Janaff moved from (27,22) to (28,21), transformed fully, killed the 38 HP Sleep Bishop at (29,21), moved to (28,22) and killed the 38 HP Sage at (29,22). Movement remaining went 5→4 and gauge 20→18. He retreated to (27,22), waited and returned control.
3. South. After changing units and positions we manually saved 「版面记录」 and used isolated slot 8 after deployment. Rolf at (33,38) shot a Warrior from three tiles with a Killer Bow, taking 54 HP to 20. Lethe moved from (34,37) to (31,36), fully transformed and killed the adjacent 37 HP Sleep Bishop. We saved isolated slot 9 during Pursuit. Loading slot 8 first confirmed 13 allies, 36 enemies and map control. Slot 9 restored the pursuer, position, gauge 19 and 4 movement left. Lethe killed the 20 HP Warrior in place, retaining 59 HP, gauge 18 and 4 movement. Waiting returned control. The cursor moved and returned, the overlay cleared and 34 enemies remained.
4. After closing Dolphin we cold-booted a fresh isolated profile at normal speed with only the same cleared save and separate preparation record. Accepting restoration matched 43 units’ inventories, skills and starting positions and 200 convoy slots. We checked occupancy and model centers for all 13 deployed allies and positions, classes, levels, items and skills for 36 enemies. The overlay cleared and the cursor moved one tile and back. Neither save file changed.

These were early checks. A [subsequent run from slot 8 through turn 10 results](trial-six-run-dev189.en.md) verified all 48 reinforcements including the 16 on turn 9. A temporary turn-three edit moved the benched heron’s Knight Ring to Soren. Final results were 75 kills, 1 loss and a recalculated overall B from native data.

### Background speed and checkpoint reuse

The isolated speed test set a 300% cap and wrote native resolution with VSync, AA, forced anisotropy and startup shader waiting disabled into dedicated copies. The daily INI retained normal speed. The launcher checked the entire OnFrame section against the original, including enabled groups and order. Both trials used the same mod and initial positions for Lethe to kill a Bishop and pursue a Warrior in place. Dolphin vertical interrupts were measured from confirming the second fight to returning to the map.

| Isolated setup | Vertical interrupts | Elapsed | VPS | Approx. NTSC speed | Outcome |
|---|---:|---:|---:|---:|---|
| Forced video memory readback | 619 | 10.00 s | 61.88 | 1.03× | Warrior 56→0, Pursuit continued |
| Default video memory copies | 594 | 7.65 s | 77.63 | 1.30× | Warrior 55→5, Pursuit ended |

Enemy stats, hits and results differed, so elapsed time alone cannot isolate the setting’s effect. Both runs waited and resumed map control. Save states branched only with identical code. In-game restoration was tested separately. Original user slots were untouched. In-game saves, preparation files, save states and raw memory snapshots remain local.

## Acceptance environment and limits

Full also covered [separate roster and position saves](trial-preparation-record.en.md) on Maps 1 and 4. Vanilla+ used a compatible clear copy, saved and deployed on Map 1 and verified 8 units and control. All isolated instances and bridges closed. Original clear copies were unchanged.

| Input | SHA-256 |
|---|---|
| Full in-game clear | `14b221fc9f7a8f8d7351a787e610db534e4f746ce2a0643559ff2bb533cc61d0` |
| Vanilla+ in-game clear | `0d3242489209ec9ee65f612de5c858149b274a8ca5e991684bfb37838cf27b46` |
| dev188 daily Full | `62d5ba6782bb79c83ff48263ed4e5b7319af1da84ee51b0f49f4bd456d54c638` |
| Intermediate public Map 4 build | `fb58c15feae4fc8f2a87d8aa589d1aa5243dfc6cecd1f0430aa78a0227a6618a` |
| dev189 daily Full, FE10 ending card | `009986309289d2c63b1b774fa74d987cffaf3cfb79c8b313ed9780e1164ed3f4` |
| dev189 public Full, FE09 ending card | `b1f1a7b57426696ec2b1fb36430dda97f7d09bc2e7c14c6e1d1b3af7fa2a989c` |
| dev189 Vanilla+ | `0168df17627a5b1a05d7f52df5852fb4fcb9a6993fa64c6bb29bfc942500fab0` |
| Initial northwest Pursuit test, speed cap only | `e6e0efdb8a8e717ca9e21b77c440a16c976cb68238d5ae023df09cf85e880817` |
| Native-resolution speed test | `2923f0029c4cd1ecc8bd7f63eb77d46c26df6a5fd028dd0a0fba880efdf04bba` |
| Native-resolution normal-speed cold load | `2b5ba1839d092800ffaa909c97d9b216c955aef9692a533599ee1caee609f628` |

Full added no write region or format change. Preparation data uses `0x817C2800..0x817C4FFF`, enemy code and read-only tables `0x817C5000..0x817C5FFF`. Recruitment off/on activation tables end at `0x816DFF54` and `0x816EBF70`. All OnFrame definitions, enabled groups and order were compared before and after installation. The daily configuration matched the candidate byte for byte.

The development repository passed 117 targeted tests and the public repository passed 142. Both public profiles rebuilt byte-identically to their development counterparts. Java and .NET installer cores generated and verified both profiles. This build was not installed, launched or tested on Windows or Android devices. The GitHub prerelease at the time was v0.2-dev175.
