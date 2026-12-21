# Data Audit: NFL Big Data Bowl 2027

*Phase 2 deliverable (first pass). Prepared 2026-12-16.*

**Source:** `nfl-big-data-bowl-2027.zip` in the user's Downloads folder (513 MB compressed, 9 CSVs,
2.06 GB uncompressed). It was read in place by `scripts/data_audit.py`, which uses only the Python
standard library; nothing was extracted. Full aggregate output: `reports/data_audit_stats.json`.
It contains no raw rows. Reproduce with:

```powershell
python -I scripts/data_audit.py "$env:USERPROFILE\Downloads\nfl-big-data-bowl-2027.zip" reports/data_audit_stats.json
```

All numbers below are **[V-local]** unless labeled otherwise. Game tracking files were read
completely for keys and linkage. Their column profile, frame-interval and unit checks use the
**first 2,000,000 rows of each file** (marked *[profiled]*).

---

## 1. Files

| File | Rows | Grain | Key(s) | Malformed rows |
|---|---:|---|---|---:|
| players.csv | 510 | player | `nfl_id` (unique) | 0 |
| combine_results.csv | 510 | player | `nfl_id` (unique, one row each) | 0 |
| combine_tracking.csv | 463,189 | 10 Hz frame | `event_id` (6,310 attempts) × `entity_type` × `time` | 0 |
| player_career_successes.csv | 510 | player | `nfl_id` | 0 |
| games.csv | 1,002 | game | `game_id` | 0 |
| player_play.csv | 314,197 | player × play | (`game_id`, `play_id`, `nfl_id`), no duplicates | 0 |
| game_tracking_2023.csv | 3,665,443 | 10 Hz frame | (`game_id`, `play_id`, `nfl_id`, `time`) | 0 |
| game_tracking_2024.csv | 7,827,944 | 10 Hz frame | same | 0 |
| game_tracking_2025.csv | 11,160,903 | 10 Hz frame | same | 0 |

Row counts match the host's statement that the CSVs are the full dataset. The old data-page row
counts were wrong and were removed by the host [V-host].

## 2. Cohort and linkage

- **510 players**: 160 drafted in 2023, 177 in 2024, 173 in 2025. **127 UDFAs** (draft
  fields `NA`, 24.9%).
- NFL positions: WR 106, CB 60, G 51, T 50, DT 47, TE 42, DE 36, OLB 30, SS 28, FS 25, C 20, NT 5,
  DB 5, ILB 2, RB 1, MLB 1, FB 1.
- Combine position groups: DB 122, OL 121, DL 118, WR 107, TE 42. **No LB, RB or QB groups.**
  The 30 OLBs ran DL drills.
- **Every player has combine results and combine tracking (510/510).**
- **497 players have game data**, in both player_play and game tracking. 13 never played [V-host].
- player_play ↔ tracking: 312,447 player-play rows have tracking. 1,750 do not (pre-snap penalty
  plays [V-host]). Tracking keys without a player_play row: 449 / 857 / 1,191 for 2023/24/25
  (WR/TE non-route plays [V-host]).
- All game_ids in player_play and tracking exist in games.csv. games.csv has **816 REG, 147 PRE,
  39 POST** games. player_play rows: **REG 249,269**, PRE 51,759, POST 13,169. Analyses must
  filter to REG.
- Game tracking contains **only cohort players** (156 / 318 / 448 distinct players per season).
  Opponents, teammates and the ball are **not** tracked in games, and there is no `entity_type`
  column there.

### 2.1 Players with combine tracking, by position and regular-season exposure
Counts of player-play rows in REG games. For WR/TE, rows exist only on route plays.

| Position | Players | ≥1 play | ≥100 | ≥300 | ≥1000 |
|---|---:|---:|---:|---:|---:|
| WR | 106 | 82 | **62** | 38 | 8 |
| TE | 42 | 33 | 22 | 11 | 0 |
| CB | 60 | 50 | 40 | 36 | 13 |
| SS / FS | 28 / 25 | 24 / 19 | 19 / 12 | 17 / 10 | 8 / 5 |
| DE / DT / NT / OLB | 36 / 47 / 5 / 30 | 30 / 37 / 5 / 26 | 27 / 27 / 5 / 18 | 18 / 18 / 2 / 11 | 7 / 3 / 1 / 6 |
| T / G / C | 50 / 51 / 20 | 37 / 39 / 15 | 29 / 31 / 9 | 29 / 26 / 8 | 17 / 16 / 5 |

**Effective sample per position group with ≥100 REG plays: WR ≈ 62, DB ≈ 71, DL/EDGE ≈ 77,
OL ≈ 69, TE ≈ 22.** Per draft class this is roughly 20–25 players. That is enough for focused
player-level analyses, not for high-dimensional models.

## 3. Combine results (stopwatch and measurements)

Overall completion: forty 83.1%, 10-yd split 83.3%, vertical 85.9%, broad 82.9%, **3-cone 35.3%,
short shuttle 39.4%**, bench 37.6%. Measurements and `ngs_athleticism_score` are 100% complete.
NGS college production and final scores are missing for one player.

| Combine group | n | 40 / 10-yd split | 3-cone | Shuttle |
|---|---:|---:|---:|---:|
| DB | 122 | 85% | **21%** | 27% |
| DL | 118 | 80% | 36% | 39% |
| OL | 121 | 79% | 50% | 53% |
| TE | 42 | 81% | 43% | 48% |
| WR | 107 | 91% | **31%** | 36% |

**This matters.** Most prospects skip the traditional agility tests. Any agility baseline from
3-cone or shuttle covers only a minority, which is biased toward players who chose to test.

## 4. Combine tracking

- 6,310 attempts (`event_id`). Each has exactly one `nfl_id`. **`nfl_id` is never null.**
- **Frame interval: 0.1 s on 100% of consecutive same-attempt frames → 10 Hz confirmed.**
- PLAYER frames per attempt: min 10, p10 44, median 63, p90 99, max 209.
- BALL frames: 32,095 rows in 551 attempts, WR/TE drills only. The ball's `nfl_id` is the
  athlete in that attempt [V-host].
- `attempt` ranges 1–17. Numbering does not restart per drill in every year (values above 3 are
  common), so it should not be treated as a repetition count without checking.
- `event_id` format differs by year (2023 uses hex-like strings; 2024/25 are numeric strings).
  Read as a string.

### 4.1 Drill coverage (players with at least one tracked attempt)
| Drill group | Main drills (players) |
|---|---|
| Forty | FORTY_YARD_DASH **418** |
| Agility | THREE_CONE_DRILL **160**, SHORT_SHUTTLE **170** |
| WR (107) | GAUNTLET 107, SLANT_LEFT 107, DAGGER_LEFT 107, CURL_RIGHT 103, SLOT_STRIKE_LEFT 101, OVER_SHOULDER_ADJUST 100, COMEBACK_RIGHT 98, GO_RIGHT 98, RED_ZONE_FADE_RIGHT 98, SLOT_SAIL_RIGHT 98, POST_CORNER_RIGHT 96 / LEFT 70, SPEED_OUT(_ROUTE)_LEFT 76+31, CIRCUS_LEFT 37 |
| TE (42) | GAUNTLET 41, FLAT_LEFT 42, HOOK_RIGHT 41, IN_LEFT 40, WHEEL_LEFT 40, BLOCK_EXPLOSION 39, CORNER 30, OVER(_THE)_SHOULDER_ADJUST 30+12, END_ZONE_FADE 28 |
| DB (122) | BACK_PEDAL_AND_90_DEGREE_BREAK_TO_BALL 122, BACK_PEDAL_AND_TRANSITION_45_DEGREE_REACTION 122, BOX_DRILL 122, W_DRILL 121, GAUNTLET 119, TERYL_AUSTIN_1 101 / 2 111, LINE(_DRILL) 33+85 |
| DL (incl. OLB) | PASS_RUSH_DRILL 114, FOUR_BAG_AGILITY 112, FRONT_START_WAVE_AND_LATERAL_REACTION 112, RUN_AND_CLUB 112, BODY_CONTROL 111, RUN_THE_HOOP 109, BACK_PEDAL_AND_REACT 55, SHORT_ZONE_BREAK* 18–36 |
| OL (121) | FIVE_YARD_WAVE_SLIDE_AND_SHUFFLE 120, PASS_RUSH_DROP 120, FOLD_BLOCK_RIGHT 119, SCREEN 119, DEEP_SHORT_PULL_LEFT 98, LONG_PULL_RIGHT 93, PASS_PRO(-/_)MIRROR 84+37 |
| LB | 4 players only (not usable) |

**Drill names vary between years.** For example `PASS_PRO-MIRROR_DRILL` and
`PASS_PRO_MIRROR_DRILL`, `LINE` and `LINE_DRILL`, `SPEED_OUT_LEFT` and `SPEED_OUT_ROUTE_LEFT`,
`OVER_SHOULDER_ADJUST` and `OVER_THE_SHOULDER_ADJUST`. They need a harmonization map after
checking that the drill geometry really matches.

### 4.2 Value ranges and anomalies
| Column | Observed range | Comment |
|---|---|---|
| x | 1.3 – 103.9 | Drills are run at fixed field locations |
| y | **−11.5 – 66.3** | Outside the 0–53.3 field width. Drills run beyond the field frame, or glitches. Normalize per attempt. |
| s | 0 – **25.8 yd/s** | Physically impossible: elite sprinters top out around 12–13 yd/s. Glitch frames need filtering. |
| a | 0 – 44.6 | Magnitude only [V-host]. Implausible spikes. |
| dis | 0 – 45.3 | Spikes (position "teleports") |
| dir | 0 – 360 | Noise at near-zero speed [Forum] |

**Unit check for `dis`** (frames with s > 3 yd/s): median `dis` / (x-y step) = **0.58**, and median
`dis` / (s × 0.1 s) = **0.58**. So x/y steps agree with `s` at 10 Hz, but **combine `dis` does
not**. A forum post reports `dis` is in metres (expected ratio 0.914). Our per-frame median does
not reproduce that, so the cause is **unresolved**. Decision: do not use combine `dis`. Rebuild
path length from x/y.

## 5. Game tracking *[profiled]*

- Frame interval 0.1 s on effectively all consecutive frames (3 gaps out of about 5.9 M) → 10 Hz.
- `dis` / x-y step = **1.00** and `dis` / (s × 0.1) = 1.01 in all three seasons → yards,
  consistent.
- `o` (orientation) is present in games and absent in combine data.
- `event` is non-null on about 6.6% of frames (41–44 distinct tags, e.g. ball_snap, pass_forward).
- **`a` in 2025 has negative values (min −14.4) and a max of 33.8** in the profiled rows. In 2023
  and 2024 it is non-negative with a max of about 13.5. This contradicts the host statement
  that `a` is never negative. Flag it, and derive acceleration from x/y instead.
- x ranges about −6 to 126 and y about −8 to 64 (slightly beyond the field, as usual for tracking).

## 6. player_play: what outcomes exist for whom

Non-null rates by `lined_up_position` (all season types):

| Lined up | Rows | Key available outcomes (non-null %) |
|---|---:|---|
| WR / SLOT_WR | 28,077 / 18,755 | **separation_at_pass_forward 88% / 87%**, route_ran 100%, cushion 99% / 88%, YAC about 11% (catches) |
| TE | 6,803 | separation 79%, route_ran 89% |
| T / G / C | 42,851 / 48,507 / 14,959 | pressure_allowed about 56% (pass blocks), peak_pressure_probability_allowed about 54% |
| EDGE / INTERIOR_LINE | 38,398 / 30,301 | **player_get_off 68% / 57%**, blitzing (= rushing) 55%, time_to_pressure 6% / 4% (pressures only) |
| CB / SLOT_CB | 35,017 / 14,537 | cushion 93% / 86%, coverage_assignment 49% / 59%, tackle 7.5% / 9.5%. **No separation-allowed field.** |
| HIGH_SAFETY | 25,608 | coverage_assignment 50%, tackle 9% |

Other facts:
- `lined_up_position == "NA"`: 1,383 rows (pre-snap penalties [V-host]).
- `pass_result` is an **empty string** (not `NA`) on 103,636 non-dropback rows.
- `in_motion_at_ball_snap` is 50% missing. `team_coverage_man_zone` is 12% missing.
- Rare outcomes: `pressure_allowed` TRUE 4,974 / FALSE 55,829 (8.2%). DL pressures about 3,700
  rows. Sacks a few hundred.
- Column typo: `visitor_team_win_probility_added`.

## 7. Career outcomes
- All-Pro first team: 6 players. Second team: 2. Pro Bowl: 11 players. **Too rare to model.**
- Games active 0–51 (mean 21.7). Games started 0–50 (mean 7.9). Snap counts include playoffs and
  mainly reflect draft capital and depth chart (see confounding notes in
  `reports/competition_analysis.md`).

## 8. Open data questions (to resolve in Phase 4)
1. Combine `dis` scaling (0.58 ratio): check by year and drill. Is it a different sampling basis?
2. Combine glitch frames: define a filter (e.g. s > 13 yd/s, or step > 1.5 yd per frame) and count
   how many attempts it affects.
3. ~~Negative `a` in 2025 game tracking.~~ **Resolved 2026-12-16 (full files):** 82 negative frames,
   all in **one 2025 game, involving 4 players**. 2023 and 2024 have none. Max `a`: 18.3 / 22.0 / 33.8
   by season (only 5–7 frames per season above 15 yd/s²). Max game `s`: 12.7 / 13.9 / 16.9 yd/s.
   Decision: treat these as a localized glitch and filter physically implausible frames. Acceleration
   is derived from x/y anyway.
4. Drill-name harmonization map, verified by overlaying normalized trajectories.
5. Whether `attempt` numbering is meaningful within a drill, and how many repeat attempts exist
   per player per drill (needed for reliability analysis).
6. Coordinate frames of each drill (start positions, direction), using the host-published
   PASS_RUSH_DRILL layout as the template.
