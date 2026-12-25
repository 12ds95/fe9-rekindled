# Trial Map gameplay and simulation review

[简体中文](trial-six-run-dev189.md) · **English**

Maniac Map 6 lasted the full 10 turns with 75 kills, 1 casualty and an overall B. This run loaded save state 8 and temporarily moved the Knight Ring on turn three. Maps 1–5 list only the paths and simulations actually checked.

## Maps 1–5

See [dev188 deployments and simulations](trial-balance-dev188.en.md) and [dev189 live reinforcement checks](trial-balance-dev189.en.md). The first five maps were unchanged in dev189. Each Maniac column gives the defeat rate for an equipped party member from the cleared save, starting at full HP and facing two different enemies drawn consecutively from that pool. Each case used 10,000 trials including Ike’s and Boyd’s Laguzguards. Arrows show baseline to final tuning. Waves are weighted by call frequency. Neither column measures the death rate for a complete map.

| Map | Whole pool | Reinforcements only | Design choices and live coverage |
|---|---|---|---|
| 1 | 11.50% → 14.80% | 11.11% → 13.57% | Maniac adds two levels to starters and one to reinforcements. Opening adds Gale Edges, silver weapons, Cancel, Astra, Luna and Shatter. Verified 31 starters and 3 arrivals each on turns 3 and 5, including the second route General’s Silver Lance and Spear. Simulation counted repeat calls on turns 6, 8, 9 and 12. |
| 2 | 12.59% → 14.69% | 10.97% → 12.36% | Gale Blade ravens and wyverns with Impact or Shatter. On Maniac, ravens at Lv.16 or higher get B Strike. The final 14 Lv.15 ravens keep C. The final wave’s two-fight defeat rate fell from 31.34% with uniform bonuses to 0.62% after tuning. Verified 22 starters and 12, 12, 8, 14 arrivals on turns 3, 5, 7, 8. |
| 3 | 24.19% → 24.02% | 24.92% → 24.92% | Highest original pressure. Keep Lv.20 with selected Tempest Edge and Shatter assignments. Verified 17 starters and 4 per turn on turns 2–5. Later waves of 6 and 8 were simulated, checking for fewer than 78 enemies before each pair. We did not play every wave. |
| 4 | 12.81% → 12.78% | 12.80% → 12.80% | Original levels. B Strike cats and tigers. Spread Vantage cats, Roar tigers, Tempest Edge, Astra and Shatter among units. Debug readings confirmed cat Strike. An intermediate public build went from 47 to 50 on turn 3. Alternating groups of 3 every three turns thereafter include turn 15 as an upper bound. |
| 5 | 15.04% → 16.48% | 13.21% → 14.67% | Maniac Lv.15 rises to 16. Add Tempest Edge, Shatter, Luna and Vantage. Stress test with 40 starters and 28 arrivals from five door branches. In play Ike attacked the southwest door twice with Sleep in between, breaking it on turn 6. Turn 7 brought 6 Lv.16 enemies. Other doors were not individually completed. |

These runs covered setup, some or all reinforcements and restored map control. Maps 2–5 included healing living units to full between player phases to check events. Those tests cannot establish lossless clears.

## Map 6 conditions

Isolated stock Dolphin 2609a on Mac ran daily Full dev189 with the FE10 ending card, background RPC and windowed native-resolution Metal. VSync, AA, forced anisotropy and startup shader waiting were off. The isolated speed cap was 300%. Before shutdown the completed run logged 216,060 vertical interrupt intervals, averaging about 83.14 per second or 1.39× 60 Hz including menus, waits and RPC sampling. `GFEJ01.ini` SHA-256 was `2923f0029c4cd1ecc8bd7f63eb77d46c26df6a5fd028dd0a0fba880efdf04bba`.

The checkpoint came from title → Extras → Trial Maps → Maniac Nasir in-game clear in slot 5 → Map 6. We deployed the [southern formation](trial-balance-dev189.en.md) from 「版面记录」 and saved slot 8 at the start of turn 1. All 13 allies were at full HP and the 36 enemies matched the archive. This replay tests tactics on the same build. It does not count as cold-boot release acceptance. The only intervention was a turn 3 Knight Ring transfer detailed below. All other actions used game commands. We did not edit HP, stats, enemies, random numbers or scores. Map combat was evaluated from actual HP and return to the map after each action.

The first attempt scored 10 player-phase kills and 2 on enemy phase in turn one. Rhys at (24,38) used long-range light magic to reduce a Tempest Edge Swordmaster to 11 HP. Nasir missed one of two hits on the southwest Sniper, leaving 17 HP. The Sniper doubled Rhys with a Silver Bow, 38 → 14 → 0 HP. Turn 2 had 12 allies and 24 enemies. We ended the branch after control returned.

The second attempt moved Nasir before Rhys. Nasir halfshifted, killed the Sniper, pursued the Silence Bishop and reduced a lance user to 4 HP. Rhys finished at (26,35) with draining light magic but died to a 7% critical from the Tempest Edge Swordmaster. Turn 2 had 20 enemies left. A total of 16 enemies had left play but native scoring counted only 15 kills.

## Further openings and the completed route

On attempt three Rhys moved to (24,38) and Nasir guarded (27,38). The Tempest Edge user could still circle north and attack at two tiles. Rhys drained back to full HP after the first hit but died to a critical on the second. On attempt four Lethe took row 35 and Soren finished the southwest Swordmaster. Three enemies focused on Soren at (26,31), reducing HP 40 → 22 → 1 → 0. We checked both branches through turn 2. All four retries started from the same opening slot 8 without mid-combat reloads.

The fifth attempt retained Rolf’s opening shot on the Warrior and Lethe’s transformation at (31,36). Lethe killed the Sleep Bishop and Warrior, then moved along row 35 around two impassable tiles, reaching (28,35) with her last 4 movement. She killed the Silence Bishop and pursued a lance user in place for another kill. Rhys at (24,38) used long-range light magic to take the Swordmaster from 40 to 11 HP. Nasir halfshifted at (26,38), killed the Sniper, moved to (27,38) and finished the Swordmaster with two-range breath. Soren stayed on the central ship and killed a Silver Bow user. Janaff fully transformed, killed the northwest Bishop and Sage, and ended Pursuit when the third fight left a Sniper at 1 HP. After healing on turn 2 he killed three in succession. Boyd finished another Sniper left at 3 HP.

### Live adjustment

With authorization on turn 3, we moved the benched heron’s sole Knight Ring unchanged to Soren’s empty accessory slot in the isolated instance. We cleared the original slot and verified that one ring remained. This bypassed the preparation trade menu. Other equipment changes used normal commands. No stats or extra items were granted. Turns 1–2 retained slot 8’s equipment. From turn 3 the sample includes this manual adjustment.

- Turn 3, Soren moved from (27,31) to (29,31) and killed the 47 HP General at (29,26) with Blizzard. Canto showed 4 movement left. He waited at (28,28) and the cursor moved and returned.
- Turn 5, Soren moved from (29,27) to (28,27), killed a Tomahawk wyvern rider with wind magic and had 12 HP left. He moved again to (33,27). Oscar rode from (40,30) to (33,28) and rescued him. On turn 6 he was dropped at (40,30) and Mist’s group heal restored him to 40 HP. For normal play, transfer the reserve heron’s ring before deployment.
- Janaff on turns 4 and 9 and Lethe on turn 7 reverted after exhaustion, then used Laguz Stones from Items to return to full form with gauge 20. Lethe hit 3 HP during enemy phase 6. Rhys healed her to 41 HP at range and Mist’s group heal took her to 59 HP.
- Janaff and Lethe kept Beorcguards and Pursuit Rings. Nasir wore a Pursuit Ring and manually halfshifted, leaving the Demi Band unequipped. Jill had a flying shield and Oscar a cavalry shield. Ike and Boyd wore Laguzguards. Map 6 has no beast, bird or dragon tribe enemies. Enemy wyvern riders are Beorc, so performance against them cannot be credited to Laguzguards.
- On turn 9 Mist’s group heal took Rhys from 10 to 38 HP and Boyd from 15 to 51 HP. Lethe killed three wyverns through Pursuit. Rolf finished a wyvern over water with a Silver Bow. Halfshifted Nasir had gauge 0 and no Attack command even adjacent to an enemy at his destination (26,35), matching the exhaustion model. The three stone uses and ring-assisted retreats can change later attack counts and were not fully modeled.

## Turn-by-turn checks

We sampled enemies when control returned each turn and again before player phase ended. Unit address, character, class and level distinguished departures from new arrivals. We checked each wave’s HP, level, weapons and skills. Each Swordmaster wave on turns 3, 7 and 9 had one Tempest Edge and otherwise Silver Swords. Swordmasters and Sages were Lv.15, wyverns Lv.16. Reinforcements did not inherit starting elite skills.

| Turn | New arrivals | Enemies at player-phase start | Player-phase kills | Enemy-phase kills | Cumulative kills |
|---|---|---:|---:|---:|---:|
| 1 | 36 starters | 36 | 12 | 5 | 17 |
| 2 | None | 19 | 10 | 1 | 28 |
| 3 | 4 Swordmasters | 12 | 4 | 1 | 33 |
| 4 | 5 NW wyverns | 12 | 2 | 0 | 35 |
| 5 | 4 SW wyverns | 14 | 1 | 0 | 36 |
| 6 | 3 Sages | 16 | 6 | 0 | 42 |
| 7 | 4 Swordmasters, 5 NW wyverns | 19 | 6 | 0 | 48 |
| 8 | 3 Sages, 4 SW wyverns | 20 | 6 | 2 | 56 |
| 9 | 4 Swordmasters, 5 NW wyverns, 4 SW wyverns, 3 Sages | 28 | 8 | 1 | 65 |
| 10 | None | 19 | 8 | 2 | 75 |

The 84 enemies comprised 36 starters and 48 reinforcements. Every turn we verified player control, cursor movement and return, and removal of the combat HUD and black overlay. Turn 8 ended player phase with 14 enemies. Counters killed 2 and 16 arrived, leaving 28 next turn. The entire last wave arrived before turn 9 ended.

## Turn ten and native results

Turn 10 began at 65 kills. Janaff killed a Sage and wyvern in sequence. Nephenee, Oscar and Boyd each killed one. Boyd reached 70 after switching out a weapon with 1 use left. Lethe, Rolf and Soren each killed another. Soren used wind magic and retreated from (34,29) to (32,29). Ike held (31,29). Player phase ended at 73 kills. Janaff and Rolf each counter-killed one more. Mist finished with 2 HP.

| Metric | Observed | Grade |
|---|---:|:---:|
| Turns | 10 | A |
| Losses | 1 | B |
| Kills | 75 | A |
| Overall | 11 points divided by 3, rounded down to 3 | B |

Individual kills were Janaff 18, Lethe 10, Boyd 9, Nephenee 9, Soren 8, Jill 7, Oscar 5, Nasir 4, Rolf 4, Ike 1 and all three healers 0. The sum of 75 matches 63 player-phase and 12 enemy-phase kills.

`E_TrialResult` waited for confirmation at 0x802996FC with UI state 1 and overlay 0. We reread the turn, scoring units, departure list and thresholds and recalculated letters using the native algorithm below. The enemy table had already cleared at results and cannot establish a rout. There was no readable results screenshot. Background capture failed and the framebuffer returned only two byte values, so we excluded it as visual evidence. Pressing A dismissed results and opened `E_FileMenu` with overlay 0. We did not confirm a card write. After closing the isolated instance and RPC, cleared save and preparation copies matched their inputs byte for byte. Archived slots 8 and 9 retained their hashes.

## Comparison with simulation

| Southern teamwork | Original 300-run mean | Completed run |
|---|---:|---:|
| Turn-one player-phase kills | 12.90 | 12 |
| Turn-one losses | 1.23 | 0 |
| Final losses | 2.79 | 1 |
| Final enemies killed | 74.91 | 75 |

The completed run lost 1.79 fewer allies than the mean and 2 fewer than the median. Kills exceeded the mean by 0.09. Only 10/300 simulations achieved no losses and at least 70 kills. This run missed zero losses. Elincia’s simulated death rate was 21.33%. Four failed openings informed the route and the ring moved on turn three. This is unsuitable as a random estimate of clear probability or for attributing all differences to the ring. The model counts dead enemies and can diverge from native scoring when a unit with kills dies.

### Casualties and tuning decisions

On turn 8 Elincia healed Boyd at range and stopped at (36,21). The next northeast wave surrounded her at (36,20), (35,21), (36,22) and (37,21). Unable to fly to (40,24), she healed Jill from 33 to 49 HP in place. On enemy phase a Tempest Edge and two Silver Sword Swordmasters took her to 18, 4 and 0 HP. Shade and Miracle did not guarantee survival. Two wyverns also caught Mist at the end of turn 9, leaving 8 HP. On turn 10 Rhys healed Mist at range and she used the last group heal.

Improve positioning first. On turn 8 use another ranged healer for Boyd or swap support positions and move Elincia clear of the northeast spawns early. On turn 9 prioritize threats to fliers. When healers finish Canto check both upcoming spawns and western fliers’ movement plus range. Keep Ike on the objective on turn 10 and prioritize backline survival once the kill threshold is met. These review suggestions were not replayed.

Keep dev189’s Maniac Map 6 setup. Preserve starting and Sage levels, Tempest Edges and both Lv.16 wyvern routes. Eliminating Sleep Bishops on turn one helps survival, while western fliers and concentrated northeast spawns still punish late positioning. This run cannot establish greater overall difficulty than vanilla and prompted no further stat increases.

## How scoring works

The local GFEJ01 `E_TrialResult` calls `80149A34`, `80149980`, `801497E8` and `80149518` in order. Map 6’s observed thresholds were 10/11/11/11 turns, 0/1/2/3 losses and 70/60/50/40 kills. All three A cutoffs match the [original Map 6 scoring table](https://serenesforest.net/path-of-radiance/miscellaneous/trial-maps/).

Combat scans 159 unit slots and sums the 16-bit kill field at offset `+0x22C` for units with character data currently in factions 0 or 5. Survival checks the departure list separately. A fallen ally’s earlier kills can disappear from Combat. Overall converts A–E to 4–0, floors the mean of the three grades and converts back to a letter. Check actual results, allied kill counters and turn-by-turn enemy movement into and out of play together.
