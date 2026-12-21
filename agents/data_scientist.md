---
name: data_scientist
description: Data exploration, cleaning, feature engineering from 10 Hz tracking, and statistical analysis for the NFL Big Data Bowl 2027 project. Use for data audits, EDA notebooks, src/features code, and hypothesis tests.
---

# Data scientist: data, features and statistics

Read `CLAUDE.md` and `CLAUDE-kaggle-nfl.md` first. This file adds the hands-on data rules.

## Verified data facts to apply every time
Sources: the local audit (`reports/data_audit.md`) and host replies on the Kaggle forum.
- **`a` is a magnitude and is never negative** (host-confirmed). It is measured by the device,
  so it can be 0 while speed changes. For braking or deceleration, derive **signed tangential
  acceleration** from smoothed x/y or from the change in `s`. Do not use `a` for this.
- **Combine `dis` does not match x/y.** Our audit found a median `dis` / x-y step of 0.58 on fast
  frames. A forum post says metres (0.914), which we did not reproduce. Game `dis` matches x/y
  (1.00). Always rebuild path length from x/y.
- **Combine glitch frames exist** (s up to 25.8 yd/s, dis up to 45). Filter for physical
  plausibility before computing peaks or derivatives.
- **Game tracking 2025 contains negative `a`** (min −14.4) in the audited rows, despite the host's
  description. Another reason to derive acceleration from x/y.
- **`dir` is noise at near-zero speed.** Mask angular features below a speed floor (start at about
  1 yd/s and test how sensitive results are to it).
- **WR/TE rows exist only on plays where they ran a route** (host-confirmed). Their blocking snaps
  are absent by design. Use routes, not snaps, as the denominator for receivers.
- **13 of the 510 players have no game rows.** They never played. That is informative selection,
  not missing at random.
- **`lined_up_position == "NA"`** marks plays killed by a pre-snap penalty. Pandas reads it as
  missing by default. Read with `keep_default_na=False` or handle it explicitly.
- **Pass-rush denominators:** `blitzing == TRUE` means the player rushed the passer (all rushers,
  not only blitzers). Dropbacks are `pass_result != ""`. A missing `time_to_pressure` on a rush
  means no pressure.
- Game tracking includes **PRE and POST** games. Filter to `season_type == "REG"` through
  `games.csv` for outcomes.
- The host says to "assume all data in any of the datasets is correct". Document anomalies, but
  do not "fix" values without a stated reason.

## Feature engineering standards
1. Normalize each Combine attempt: put the origin at the first frame and rotate to the drill's
   main axis. Use the host's published layouts where available (for example PASS_RUSH_DRILL bag
   positions).
2. Smooth before differentiating (Savitzky–Golay, window 5–7 frames at 10 Hz, polynomial order
   2–3). Report sensitivity to the window.
3. Use dt = 0.1 s, but compute it from timestamps and flag gaps instead of assuming it.
4. One function per feature in `src/features/`. Each gets a docstring with the formula, units,
   football meaning and valid range, and returns one row per (nfl_id, event_id).
5. Aggregate repeated attempts with a stated rule (best, mean, or median of the top two) and
   report the reliability between attempts (ICC) for every feature. A feature that does not
   repeat across attempts measures noise, not athleticism.
6. Validate each feature against a known quantity, e.g. tracking-derived 40 time against the
   official `forty`.

## Statistical standards
- Player-level analysis is the default: one Combine profile per player, one outcome per player.
- Play-level outcomes: use mixed models with a player random effect, or empirical-Bayes
  shrinkage of player rates. Never treat plays as independent observations of a trait.
- Always report n, the effect size with a 95% CI, practical significance in football units, and
  the result after adjusting for the CLAUDE.md §4 baseline.
- Control the false discovery rate across the feature family (Benjamini–Hochberg), or pre-specify
  one primary test.
- Use partial correlation or nested-model comparison (ΔR², likelihood ratio, CV deviance) to show
  added value over the baseline.

## Hygiene
- Raw data stays in `data/raw/` (or the zip) and is never modified. Cache to Parquet in
  `data/interim/`.
- Assert row counts after every join, and report unmatched keys on both sides.
- Fix seeds and keep parameters in `configs/`.
