# Methodology

## 1. Pre-registration: H-A3, route-matched transfer (frozen 2026-12-17, before any Combine-to-NFL association was computed)

### 1.1 Why this design
The decision gate (reports/decisions.md, 2026-12-16) showed that Combine break mechanics do not form one
general trait (cross-drill α = 0.30). H-A3 does not need a general trait: it asks whether a WR's
mechanics **on a given Combine route** predict his separation **on the same route in NFL games** more
than they predict separation on other routes.

The matched-minus-unmatched contrast is a **within-player comparison**. Anything that makes a player
good on every route (draft capital, QB quality, straight-line speed, general athleticism, playing
time) raises matched and unmatched associations equally and cancels out of the contrast.

### 1.2 Drill-to-route mapping (from path shape only; verified before outcomes)
Evidence: break depth, turn angle, whether the exit comes back toward the line of scrimmage, and
whether the break goes toward the QB (Combine: the ball's first position; games: field centre).
Game shapes from 250 sampled REG routes per label; Combine shapes from all detected attempts.

| Combine drill | Combine shape | Game `route_ran` | Game shape |
|---|---|---|---|
| SLANT_ROUTE_LEFT | 4.1 yd, 38°, toward QB | SLANT | 4.1 yd, 49°, 95% inside |
| SPEED_OUT_ROUTE_LEFT | 11.5 yd, 60°, away from QB | OUT | 5.7 yd, 53°, 5% inside |
| CURL_ROUTE_RIGHT | 11.6 yd, 120°, back to QB, toward QB | HITCH | 9.3 yd, 106°, 61% come back |
| COMEBACK_ROUTE_RIGHT | 17.6 yd, 103°, back, away from QB | HITCH (no comeback label exists) | as above |
| DAGGER_ROUTE_LEFT | 17.7 yd, 52°, toward QB | IN | 9.8 yd, 60°, 93% inside |
| SLOT_SAIL_ROUTE_RIGHT | 13.8 yd, 57°, away from QB | CORNER | 11.2 yd, 42°, 6% inside |

Excluded: SLOT_STRIKE (146° return route, no game label), POST_CORNER (double break, missing in 2025),
GO/FADE/CIRCUS/GAUNTLET (no designated break). Game routes POST, CROSS, GO, FLAT, SCREEN are not
matched to any drill.

That leaves **5 route families**: SLANT, OUT, HITCH, IN, CORNER. HITCH uses the mean of the curl and
comeback z-scores (whichever are available).

### 1.3 Variables
- **Combine predictor (primary):** break `speed_retention` = v_min / v_entry from `src/features/btg.py`
  (`detect_turn_break`, two-pass designed-depth search, 0.5 s Savitzky–Golay), z-scored within drill × draft year.
- **Secondary predictors (exploratory, BH-corrected):** `peak_decel`, `speed_lost`, `v_exit`.
- **NFL outcome:** separation over expected (SOE) at pass forward. Play-level SOE = separation − the cohort
  mean for the same `route_ran` × `team_coverage_man_zone` × `lined_up_position` cell. Plays: REG
  season (games.season_type), not nullified by penalty, separation not null.
- **Player × route SOE:** empirical-Bayes shrunk mean per player × route family:
  n/(n + σ²_w/τ²) × raw mean, with σ²_w and τ² estimated per route (method of moments).
- **Inclusion:** player × route cells with ≥ 10 routes (sensitivity: ≥ 20). Players must have a detected
  break in the matched drill.

### 1.4 Primary test
For each route family r, ρ_matched(r) = Spearman correlation across players between the matched drill z
and SOE on r. ρ_unmatched(r) = mean of the correlations between SOE on r and each of the other 4 drill
families' z. **Statistic:** D = mean over r of [ρ_matched(r) − ρ_unmatched(r)].

- **Null distribution:** all 5! = 120 drill-to-route bijections (exact permutation test of the mapping;
  one-sided p = share of bijections with D ≥ observed). Expected direction: D > 0.
- **Uncertainty:** 2,000 player-level bootstrap resamples → 95% CI for D and for the mean ρ_matched.

### 1.5 Supporting model
A linear mixed model on the player × route cells:
SOE_ir ~ route + z_matched,ir + z_other_mean,i + (1 | player), weighted by n_ir.
The coefficient on z_matched is the within-player transfer effect (per 1 SD of Combine retention, yd of
separation). It is reported with a 95% CI.

### 1.6 Sensitivity analyses (reported whatever they show)
≥ 20 routes per cell; raw (unshrunk) SOE; Pearson instead of Spearman; dropping the comeback drill
from HITCH; results by draft class (2023, 2024, 2025).

### 1.7 Known limitations, stated in advance
- **Single-attempt Combine metric.** Within-drill retest r ≈ 0.45 limits any observable correlation:
  the attenuation ceiling is about √(0.45 × 0.76) ≈ 0.58.
- **Low power.** About 40–60 players per route family. The test can detect a contrast of roughly
  |D| ≥ 0.15–0.2 only. A null result is not evidence of no effect.
- **Mapping is approximate.** In-game OUT routes are shallower than the speed-out drill, and the HITCH
  label mixes curls and comebacks.
- **Observational association, not causation.**

### 1.8 Deviations from the pre-registration (made after running, reported in full)
1. **SLANT dropped from the speed-retention test.** Retention in the slant drill is exactly 1.0 in 94/95
   attempts: receivers do not slow down for a ~40° slant, so the metric has no variance and its z-score is
   undefined. The test therefore ran over 4 families and 4! = 24 bijections instead of 5 and 120. (v_exit,
   which does vary on the slant, kept all 5.)
2. **Bug fix.** Undefined z-scores first propagated as NaN into each player's "other drills" mean and emptied
   the mixed model (27 players). After treating them as missing, the model uses 68 players and 227 cells.
3. **Mixed model unweighted.** statsmodels MixedLM takes no case weights. The weighted version is reported
   as WLS with player-clustered SEs. Both are shown.
4. **By-class sensitivity** used ≥ 8 players per route (instead of 20), because single classes are small.
5. **Attenuation ceiling corrected.** §1.7 used the whole-career separation reliability (0.76). The
   player × route reliability is lower (mean EB weight 0.29–0.52), so the realistic ceiling is about
   √(0.45 × 0.4) ≈ 0.42.

### 1.9 Result
Null on every pre-registered statistic. See reports/hypotheses.md (H-A3) and results/h_a3_results.json.

## 2. Pre-registration: H-A2, movement transfer (frozen 2026-12-17, before any in-game break metric was extracted)

### 2.1 Question
Does how a WR breaks in a Combine route drill show up in how he breaks on the same route in NFL games?
This is a movement-to-movement test, with no outcome involved.

### 2.2 Data
- **Game routes:** REG season, not nullified, `route_ran` in OUT, HITCH, IN, CORNER, with a pass thrown
  (separation not null; same play set as H-A3).
- **Route window:** ball_snap to pass_forward + 0.3 s. Coordinates standardized to +x
  (`src/features/game_routes.py`).
- **SLANT excluded:** Combine slant retention and deceleration have no variance (§1.8).
- **Game break:** `detect_turn_break`, sharpest turn ≥ 30° after 0.8 s, entry speed ≥ 3 yd/s. Plays
  without a qualifying break are dropped; the detection rate is reported per route.
- **Combine side:** the same drill-family z-scores as H-A3 (curl and comeback averaged for HITCH).

### 2.3 Metrics
- **Primary:** `speed_retention`.
- **Secondary (BH-corrected):** `peak_decel`, `speed_lost`.
- **Positive control:** `v_entry`. Speed should transfer. If it does not, the pipeline is suspect and the
  primary result is not interpreted.

### 2.4 Game-side player metric
1. Within each route family, residualize the play-level metric on linear turn angle and break depth
   (game routes vary in shape; the drill is fixed).
2. Per player × route: mean residual, empirical-Bayes shrunk (method of moments, as in §1.3).
3. Cells need ≥ 5 detected breaks.

### 2.5 Primary test
- **Statistic:** mean over the 4 routes of matched Spearman ρ (Combine family z vs game metric on the
  same route).
- **Inference:** one-sided permutation test that shuffles player IDs on the game side within each route
  (5,000 permutations, seed 2027), plus a 2,000-sample player bootstrap 95% CI.
- **Expected direction:** ρ > 0.

### 2.6 Secondary analyses (reported whatever they show)
- **(a) Matched minus unmatched D**, with the exact bijection test as in §1.4. Is the transfer
  route-specific or general?
- **(b) Composite transfer:** player mean Combine z (all 4 families) vs player mean game metric (all routes).
- **(c) Partial Spearman** controlling for forty time and weight (players with both).
- **(d) Game-side split-half reliability** per route (odd/even plays, Spearman–Brown), reported to judge power.
- **(e) Sensitivity:** ≥ 10 breaks per cell; no residualization.

### 2.7 Interpretation rules, fixed in advance
- **H-A2 supported:** primary p < 0.05 AND positive control passes.
- **If supported while H-A3 is null:** the story is "drill break mechanics persist into games but are not
  what creates separation".
- **If not supported:** Combine break mechanics are a drill-specific behaviour, not a carried trait.

### 2.8 Result (run as registered; no deviations)
- **Positive control failed:** v_entry matched ρ = 0.01, p = 0.43. The primary (speed retention ρ = −0.05,
  p = 0.78) is therefore not interpreted.
- **Exploratory diagnostic** (after the fact, labelled as such): Combine route-drill speed does not track
  the 40 (ρ −0.07 to −0.11); game top speed does (ρ = −0.45).
- **Reading:** the route drills are sub-maximal and self-paced, so they carry little athletic-capacity
  signal. Full numbers: reports/hypotheses.md H-A2 and results/h_a2_results.json.

## 3. Pre-registration: H-B1, Combine burst → in-game get-off (frozen 2026-12-17, before any burst–get-off association was computed)

### 3.1 Question
Does first-step burst measured by Combine tracking predict how fast a defensive lineman gets off the
ball in NFL games, **beyond the 10-yd split, body weight and draft capital**?

### 3.2 Sample
- **Players:** `combine_position == "DL"` (EDGE and interior; the game role comes from
  `lined_up_position`).
- **Plays:** REG season (games.season_type), not nullified, `player_get_off` not null (99.9% of these
  are rushes).

### 3.3 Variables
- **Primary predictor:** pass-rush-drill `v_1s` (speed 1.0 s after first reaching 1 yd/s; `src/features/burst.py`),
  mean over the player's detected attempts. Two-attempt reliability 0.61.
- **Key secondary predictor:** 40-yd-dash `v_1s` (reliability 0.83).
- **Exploratory predictors (BH with the key secondary):** pass-rush-drill `d_1s` and `a_peak_1s`.
- **Outcome, get-off over expected (GOE):** play get-off minus the mean of its `lined_up_position` ×
  dropback (`pass_result != ""`) cell; player mean, empirical-Bayes shrunk. Lower = faster. Primary
  exposure ≥ 50 plays (sensitivity ≥ 100).
- **Baseline B0:** `ten_yd_split`, `combine_weight`, log(draft_overall_pick) with UDFA = pick 260 plus a
  UDFA indicator, draft-year fixed effects, and EDGE share of the player's plays.

### 3.4 Primary test
- **Model:** OLS on players, with HC3 standard errors and predictors standardized:
  GOE ~ z(burst) + B0.
- **H-B1 supported** if the burst coefficient is < 0 with one-sided p < 0.05.
- **Sample:** complete cases, since the 10-yd split is missing for opt-outs (reported).

### 3.5 Prediction check (out-of-sample)
Leave-one-draft-class-out: fit on two classes, predict the third. Report the out-of-sample R² of B0 vs
B0 + burst and the gain (ΔR²), pooled over the three folds.

### 3.6 Secondary analyses and sensitivity (reported whatever they show)
- Bivariate Spearman of burst vs GOE.
- The same model without the 10-yd split control (larger n).
- ≥ 100 plays.
- Raw (unshrunk) GOE.
- Separate EDGE-majority and interior-majority fits (exploratory, small n).

### 3.7 Limitations stated in advance
- The pass-rush-drill burst is a single-drill measure with reliability 0.61.
- n ≈ 70–90 players, so the study can detect a standardized β of roughly ≥ 0.25.
- Get-off also depends on snap anticipation and assignment (e.g. stunts), which are not observed.
- This is an observational association.

### 3.8 Result (run as registered; no deviations)
Null. Primary β = +8.1 ms per SD [−23, +39], one-sided p = 0.69; leave-one-class-out ΔR² = −0.14. All
secondary and sensitivity analyses are null. Details: reports/hypotheses.md H-B1 and
results/h_b1_results.json.

## 4. Pre-registration: Direction C, H-C1 and H-C2 (frozen 2026-12-17, before any drill metric was compared with 3-cone/shuttle times or test status)

### 4.1 Measurement facts established beforehand (no agility-test data used)
Code `src/features/drill_agility.py`; cache `interim/drill_agility.parquet`.

**Validation against the stopwatch on the tests themselves.** Tracked active time vs official time:

| Test | ρ | n |
|---|---|---|
| 40 | 0.86 | 418 |
| 3-cone | 0.79 | 149 |
| Shuttle | 0.40 | 159 |

**Drills included:** position drills with ≥ 30 attempts in the position and a median of ≥ 1 change of
direction (heading change ≥ 45°). The 40, shuttle and 3-cone are excluded as predictors. That gives
DB 7, DL 8, OL 7, TE 5 and WR 9 drills.

**Cross-drill composite reliability (Spearman–Brown over k drills):**

| Composite | DB | DL | OL | TE | WR |
|---|---|---|---|---|---|
| pace | 0.42 | 0.59 | 0.32 | 0.04 | 0.42 |
| active_time | 0.35 | 0.39 | 0.30 | 0.17 | −0.09 |
| cod_vmin | ≤ 0.27 | ≤ 0.27 | ≤ 0.27 | ≤ 0.27 | ≤ 0.27 |
| cod_decel | 0.20 | 0.22 | 0.39 | 0.17 | 0.32 |

The **pace** composite is primary because it is the most reliable. This choice uses measurement properties only.

### 4.2 Variables
- **Drill pace composite:** per attempt, path length / active time (yd/s); z within drill × draft year ×
  position; averaged within drill, then across the player's included drills. Higher = faster through drills.
- **Agility time:** mean of the available z(three_cone) and z(short_shuttle), each z-scored within
  position. Lower = more agile.
- **Controls:** forty z and combine_weight z (within position).
- **Testers:** players with a 3-cone or shuttle time. **Opt-outs:** players with neither.

### 4.3 H-C1 convergent validity
- **Primary:** pooled Spearman ρ (pace composite vs agility time) over all testers, with a 2,000-sample
  bootstrap CI. Supported if ρ < 0 with one-sided p < 0.05.
- **Secondary (BH-corrected):**
  - per-position ρ;
  - partial Spearman controlling for forty and weight (does drill pace say anything beyond straight-line
    speed and size?);
  - the active_time and cod_decel composites.
- **Prediction check:** leave-one-draft-class-out out-of-sample R² for predicting agility time from
  weight + forty vs weight + forty + pace.

### 4.4 H-C2 selection (exploratory, as registered in hypotheses.md)
- **Comparisons:** testers vs opt-outs on the pace composite, forty z (players with a 40), weight z and
  log draft pick (UDFA = 260). Each as a standardized mean difference with a bootstrap CI, pooled and
  per position.
- **Model:** logistic regression of tested ~ pace + log pick + weight + position.

### 4.5 Known limits
- Composite reliability (0.3–0.6) caps the observable correlation with agility times at about
  √(0.45 × ~0.8) ≈ 0.6.
- The TE group is too small and too unreliable for its own estimate.
- **Direction C does not by itself link to NFL performance** (the competition's pass/fail gate). It is a
  measurement-validity study.

### 4.6 Result (run as registered; no deviations)
- **H-C1 supported:** ρ = −0.35 [−0.47, −0.22] (n = 223); DL −0.66, OL −0.36. No out-of-sample gain over
  forty + weight.
- **H-C2:** opt-outs do not differ in drill pace (SMD +0.05 [−0.13, 0.23]).
- Exploratory DL/OL out-of-sample checks are labelled as such in hypotheses.md.

## 5. Pre-registration: H-C3, drill agility → NFL pressure (frozen 2026-12-17, before any pace–pressure association was computed)

### 5.1 Question
Does a big man's pace through his position drills (the §4 composite) predict NFL pass-rush or
pass-protection results beyond the 40, body weight and draft capital?

### 5.2 Outcomes (REG season, not nullified)
- **DL pressure rate:** dropback rushes (`blitzing == TRUE`, `pass_result != ""`). Pressure =
  `time_to_pressure` not null (base rate 9.9%).
- **OL pressure-allowed rate:** snaps with `pressure_allowed` not null (base rate 8.4%).
- **Pressure over expected (POE):** for each player, (observed pressures − expected) / snaps. The
  expected rate is the cohort rate for each `lined_up_position` (EDGE 11.8%, interior 7.4%; T 9.7%,
  G 7.9%, C 6.0%; other alignments pooled).
- **Shrinkage:** empirical-Bayes beta-binomial (method of moments) on the player rate, then minus the
  player's expected rate.
- **Exposure:** ≥ 100 snaps (primary), ≥ 200 (sensitivity). Outcome split-half reliability at ≥ 200
  snaps: DL 0.85 (n = 42), OL 0.75 (n = 60).

### 5.3 Model (one per group, two co-primary tests, Holm-corrected)
- **Model:** POE ~ z(pace) + forty_z + weight_z + log(pick; UDFA = 260) + UDFA + draft-year fixed
  effects. OLS with HC3 standard errors; complete cases.
- **Expected direction:** DL faster pace → more pressure (β > 0); OL faster pace → less pressure
  allowed (β < 0).
- **Supported** for a group if the Holm-adjusted one-sided p < 0.05.

### 5.4 Secondary and sensitivity (reported whatever they show)
- **Prediction check:** leave-one-draft-class-out ΔR² (baseline vs baseline + pace).
- **Without forty in the model** (larger n).
- **≥ 200 snaps.**
- **Raw (unshrunk) POE.**
- **cod_decel composite instead of pace.**
- **Exploratory comparison:** the stopwatch agility time (3-cone/shuttle z) in the same model, testers only.

### 5.5 Limits
- n ≈ 50–65 per group, so the study can detect a standardized β of roughly ≥ 0.3.
- Pressure depends on scheme, teammates and opponent (not modelled).
- This is an observational association.

### 5.6 Result (run as registered; no deviations)
Null for both groups.
- **DL:** +0.12 pp of pressure rate per SD of pace [−0.53, +0.76], Holm p = 0.72, n = 51.
- **OL:** +0.13 pp [−0.25, +0.51] (wrong direction), Holm p = 0.75, n = 53.
- **Prediction check:** leave-one-class-out ΔR² is negative for both. The baseline alone (40, weight,
  pick) also has R² ≤ 0 out of sample.
- **All sensitivity checks are null**, including the stopwatch agility time (exploratory).

Output: results/h_c3_results.json.

## 6. Pre-specification: H-D1, lineman movement transfer (written 2026-12-30, before any lineman game-tracking measure was extracted or compared with Combine data)

**Timing, stated openly.** This test was added after H-A1 to H-C3 were known, at the user's request, because
lineman game tracking had not been used. It is specified before its own results but is not independent of
what we had already learned. Any writeup must say it was a follow-up.

### 6.1 Question
Do linemen who move faster in Combine drills also move faster in NFL games? If so, does the drill add
anything beyond the 40, weight and draft slot?

### 6.2 Game measures (REG season, not nullified, `lined_up_position` not null)
- **Processing:** x/y smoothed exactly as for the Combine (`compute_kinematics`), from 0.5 s before
  `ball_snap` to the first play-ending event, at most 8 s after the snap.
- **Game burst (DL):** pass rushes only (`blitzing`, `pass_result` not null). Speed 1.0 s after first
  reaching 1 yd/s, the Combine definition. Onset must fall within 1.5 s of the snap.
- **Game top speed (DL and OL):** peak smoothed speed on each play. Plays with a peak above 12 yd/s are
  dropped as errors and counted.
- **Role adjustment:** play value minus the mean of its `lined_up_position` × dropback cell.
- **Player value:** burst = mean of adjusted plays (≥ 50 rushes). Top speed = 90th percentile of adjusted
  plays (≥ 100 plays), because a maximum would grow with playing time.

### 6.3 Gates, checked before the primary tests
1. Odd/even split-half r ≥ 0.4 for each game measure.
2. **Positive control:** game top speed must correlate with the 40 (ρ < 0, one-sided p < 0.05) in each group.
   If it fails, that group's top-speed test is not interpreted.

### 6.4 Three co-primary tests (Spearman ρ, one-sided, ρ > 0, Holm-corrected; 2,000-sample bootstrap CI)
1. DL: pass-rush-drill `v_1s` vs game burst.
2. DL: drill pace vs game top speed.
3. OL: drill pace vs game top speed.

### 6.5 Does it add to what teams know? (for every primary, whatever its result)
- OLS with HC3 errors: game measure ~ z(Combine metric) + stopwatch + weight + log(pick) + UDFA + class.
  Stopwatch = 10-yd split for burst, 40 for top speed.
- Leave-one-draft-class-out ΔR² against the same baseline.

### 6.6 Secondary and exploratory (reported whatever they show)
- 40-yd-dash `v_1s` vs game burst; game speed 0.5 s after onset (before most contact); partial ρ controlling
  for weight; ≥ 200 plays; EDGE-majority and interior-majority DL.
- Exploratory: does game burst or game top speed itself relate to pressure over expected?

### 6.7 Interpretation rules, fixed in advance
- **Transfers:** Holm p < 0.05 with gates passed. **Adds signal:** also a positive coefficient with one-sided
  p < 0.05 in 6.5 AND ΔR² > 0.
- Transfer without added signal means "the drill shows real game movement, but the stopwatch already has it".
- Movement transfer is not performance. It is not evidence of better play by itself.

### 6.8 Limits stated in advance
- Linemen are engaged by blockers within about a second, so game burst is partly contested.
- Players below the snap thresholds are excluded. About 50–90 players per test: ρ below about 0.3 may be missed.


### 6.9 Result (2026-12-30; primary tests run as specified)
- **Data:** 132,819 lineman plays; burst measured on 25,169 of 27,349 DL pass rushes (92%).
- **Gate 1 passed:** split-half r = 0.76 (DL game burst), 0.53 (DL top speed), 0.88 (OL top speed).
- **Gate 2 failed in both groups:** the 40 does not track game top speed (DL rho -0.08, OL -0.01). The two
  drill-pace tests are therefore not interpreted.
- **Primary, DL drill burst vs game burst: null.** rho = +0.10 [-0.11, +0.30], Holm p = 0.59, n = 76. It adds
  nothing beyond the split, weight, pick and class (OOS R2 change -0.024).
- **Not interpreted:** DL pace rho = +0.05 (n = 76); OL pace rho = +0.09 (n = 69).
- **Exploratory:** DL game burst relates to pressure over expected, rho = +0.38 [+0.12, +0.59], n = 65,
  q = 0.006.

### 6.10 Exploratory checks chosen after seeing 6.9 (scripts/run_h_d1_diagnostics.py)
- Game burst vs pressure, controlling for weight, EDGE share and draft slot: rho = +0.47 [+0.25, +0.65].
- Different games on each side: +0.46 (burst odd, pressure even) and +0.23 [-0.05, +0.48] (the reverse).
- Speed 0.5 s after onset, before most contact: +0.39 raw, +0.47 with controls.
- The 10-yd split (rho -0.40) and 40-yd burst (+0.30) relate to game burst, but not after controlling for
  weight and EDGE share (-0.05 and +0.09).
- **Reading:** get-up-and-go in games goes with pressure, but the Combine pass-rush drill does not identify who
  has it. The first half is exploratory and is an association, not a cause.

Output: results/h_d1_results.json and results/h_d1_diagnostics.json.

## 7. Follow-up specification: H-E1, three kinds of DL pressure (written 2026-12-30, before any association with these outcomes was computed)

**Status: exploratory follow-up, not a preregistered test.** It was requested after H-C3 and H-D1 were known and after
the writeup was submitted. Only outcome-only facts (counts, missing values, alignment averages) had been seen.

### 7.1 Question
Does the H-C3 result (drill pace vs DL pressure) change if pressure is measured as (1) time to pressure,
(2) quick-pressure rate or (3) unblocked-pressure rate?

### 7.2 Outcomes (same plays as H-C3: DL, REG, not nullified, `blitzing`, dropback; players with >= 100 rushes)
| Outcome | Definition | Expected sign for faster pace |
|---|---|---|
| Original | `time_to_pressure` not null / rushes | + |
| Time to pressure | mean `time_to_pressure` (s) over the player's pressures only | - (sooner) |
| Quick rate | `quick_pressure` TRUE / rushes (host: within 2.50 s) | + |
| Unblocked rate | `unblocked_pressure` TRUE / rushes | + (kept for parity; no strong football reason) |

### 7.3 Unchanged
Predictor (pace composite), covariates, OLS with HC3, one-sided tests, >= 100 rushes, alignment adjustment, beta-binomial
shrinkage for rates, leave-one-draft-class-out check, all five sensitivity checks, seed.

### 7.4 Changes forced by the outcomes
1. **Time to pressure is an average in seconds, not a rate.** The beta-binomial does not apply, so it uses the project's
   existing normal shrinkage (`eb_shrink`, H-B1) on time minus the alignment mean, weighted by number of pressures.
2. **Missing quick flags:** 9 pressures have no flag; all have times of 2.6 s or more, so they are counted as not quick.
3. **Missing unblocked flags:** 23 rushes, none with a pressure, are counted as no unblocked pressure.
4. **Multiple testing:** Holm across the three new tests, and also across all five (these three plus the two H-C3 tests).

### 7.5 Added for this request
- EDGE-majority and interior-majority players (share of pass rushes from EDGE, cut at 0.5), as in H-B1 and H-D1.
- In-sample R2 beside the leave-one-class-out R2; split-half reliability and shrinkage weight for each outcome.
- The H-D1 exploratory link (game burst vs pressure), rerun for each outcome, BH-corrected across the three.
- Sensitivity for time to pressure: players with >= 10 pressures.

### 7.6 Checks and limits stated in advance
- The code must first reproduce the saved H-C3 DL and H-D1 results exactly.
- Time to pressure exists only when there was a pressure: it says how fast successes were, not how often they came.
- Unblocked pressures are rare (243 in 27,354 rushes; 21 of 65 players have none).
- `unblocked_pressure` is described by the host in terms of a lineman's gap, but is filled in on rushers' rows. We read it
  as "this rusher was unblocked".
- The three outcomes overlap with each other and with the original, so they are not independent evidence.

### 7.7 Result (2026-12-30)
- **Drill pace: null for all three.** Time -0.015 s per SD [-0.076, +0.046]; quick +0.10 pp [-0.20, +0.40]; unblocked
  +0.03 pp [-0.08, +0.15]; n = 51, Holm p = 0.76 for each. Held-out R2 change +0.006, -0.026, -0.006.
- **Game burst (exploratory, controls included):** quick rho +0.34 [+0.10, +0.55]; time -0.23 [-0.47, 0.00];
  unblocked +0.14 [-0.12, +0.35]; n = 65.
- **Post-hoc finding:** as shrunk, the unblocked score mostly encodes alignment (rho -0.80 with EDGE share), so its held-out
  baseline R2 of 0.55 is an artefact (-0.03 unshrunk). Original and quick conclusions do not depend on this.
- **Deviation:** HC3 intervals are computed without a leverage-1 player where one exists (200+ rushes only).

Full report: reports/pressure_outcomes_followup.md.

## 8. Follow-up specification: H-F1, receiver burst and yards after the catch (written 2026-12-30, before any association with YAC was computed)

**Status: exploratory follow-up, requested by the user after all earlier results were known.** Only outcome-only facts had been
seen: 4,098 regular-season catches by the WR cohort, mean YAC 4.6 yd (SD 6.5, median 2), and catch counts per player.

### 8.1 Question
Do receivers with more burst or higher P98 acceleration in the tracked 40 gain more yards after the catch in NFL games?

### 8.2 Predictors (Combine 10 Hz tracking, 40-yard dash, mean over a player's reps)
- **Burst:** speed 1.0 s after first reaching 1 yd/s (same definition as DL).
- **P98 acceleration:** 98th percentile over the rep's frames of along-path acceleration (yd/s^2) from smoothed x/y. A 40 has
  about 50 frames, so P98 sits between the highest and second-highest frame; it is a steadier version of the peak.
- The 40 is primary because receivers do not run route drills at full speed (section 4.1 of the writeup).

### 8.3 Outcomes (REG, not nullified, `yards_after_catch` not null; players with >= 20 catches)
- **YAC per catch**, and **YAC over expected** (`yards_after_catch` - `expected_yards_after_catch`, catches with both).
- Both use the project's normal shrinkage (`eb_shrink`).

### 8.4 Primary tests
Two predictors x two outcomes = four one-sided tests (expected sign +), Holm across the four. OLS with HC3 and the lineman controls
(40 time, weight, draft pick, undrafted, class); leave-one-draft-class-out R2 change. Spearman rho without controls is shown beside them.

### 8.5 Measurement checks
Same-player repeatability of both predictors (ICC, two reps); agreement with the 10-yd split; odd/even-catch reliability of each
outcome. **If an outcome's split-half r is below 0.4, a null is read as "too noisy to tell", not as "no link".**

### 8.6 Secondary
- Game versions on route plays, from the snap to the throw only (so they cannot include the run after the catch): burst and P98
  acceleration, players not in motion at the snap, adjusted for alignment x route, >= 100 routes.
- Combine to game: 40 burst vs game burst; 40 P98 vs game P98 (Holm across two).
- Game burst and game P98 vs both outcomes (BH across four; exploratory).
- Sensitivity: >= 10 and >= 30 catches; no 40-time control; unshrunk outcome; YAC capped at 20 yd; device `a` instead of ours;
  P98 from route drills and gauntlet (z within drill and year).

### 8.7 Limits stated in advance
Few players (about 41 with every control), YAC is noisy and depends on scheme, throw and blocking, and receivers with few catches are left out.

### 8.8 Result (2026-12-30)
- **YAC per catch: null.** Burst +0.01 yd per SD [-0.42, +0.44]; P98 +0.14 [-0.25, +0.54]; n = 38, Holm p = 0.71 for both. Held-out R2
  change -0.09 and -0.03. The outcome is reasonably repeatable (split-half r = 0.54), so its noise does not explain the null.
- **YAC over expected: not interpretable.** Split-half r = 0.05, below the 0.4 gate. Burst: Holm p = 0.71. **P98 passed the registered test
  (Holm p = 0.039), but this is not credible:** shrinkage removed all between-player spread (SD about 0), rho = -0.05, and held-out R2 fell by 0.13.
- **The predictors are weak for receivers:** same-day ICC 0.18 (burst) and 0.22 (P98), against 0.72-0.83 for DL burst in the 40 (first two valid
  reps by either rule); no clear agreement with the 10-yd split (rho -0.15, -0.11).
- **Combine to game: null.** Burst rho +0.12 [-0.15, +0.39]; P98 +0.07 [-0.22, +0.35]; n = 53.
- **Game measures are stable** (split-half 0.81 and 0.96) but none is clearly linked to YAC (all q >= 0.14).
- **Deviation:** reps with no valid burst were also dropped for P98, so those tests have n = 38 rather than 41. 8.9 uses all 41.

### 8.9 Checks chosen after seeing 8.8 (scripts/run_h_f1_diagnostics.py)
- Within Combine year and with all 41 players, unshrunk P98 vs YAC over expected is -0.03 yd [-0.35, +0.29]: the "pass" disappears.
- Slow tracking drift before the start triggers the 1 yd/s clock early in some WR reps. Later start rules (2, 3 yd/s) do not rescue
  repeatability (ICC <= 0.26 within year) or the YAC link (-0.27 and -0.16 yd, intervals include zero).
- **Average scores differ by Combine year** (DL 40 burst 5.96 in 2023, 5.45 in 2025). The cause is unknown. H-D1 is unchanged within year:
  drill burst vs game burst rho +0.05 [-0.18, +0.26]; game burst vs pressure +0.34 [+0.07, +0.56] within class.
- An independent recomputation from the raw CSVs matched the unshrunk estimates.

Output: results/h_f1_results.json and results/h_f1_diagnostics.json.

## 9. Follow-up specification: H-G1, whole speed curves for defensive linemen (written 2026-12-30, before any curve score was computed)

**Status: exploratory follow-up, requested by the user after all earlier results were known.** Known beforehand: single-number burst
results (drill burst vs game burst rho +0.10; 40 burst vs game burst +0.30, about +0.09 with controls; game burst vs pressure +0.38). Only
coverage had been checked for curves: 99.98% of the 25,169 scored rushes last at least 1.5 s after onset.

### 9.1 Questions
1. **Movement signatures:** does the whole start-up curve hold information that burst at 1.0 s misses, such as fast start vs late build?
2. **Combine vs game:** does a player's Combine speed curve look like their own game speed curve?

### 9.2 Curves
- Smoothed speed (`compute_kinematics`) at 0.1, 0.2, ..., 1.5 s after first reaching 1 yd/s, for the 40, the pass-rush drill and NFL pass
  rushes (same plays and onset rule as game burst; peak above 12 yd/s dropped).
- Combine reps: minus the mean curve of the same drill and year, then averaged per player. Game rushes: minus the mean curve of the same
  `lined_up_position`, then averaged per player (>= 50 rushes).

### 9.3 Signatures (functional principal components)
- One shared basis from the three sets of player curves, each scaled to equal total variance. The first two components are scored.
- Sign: component 1 positive = faster overall. Component 2 positive = faster early (0.1-0.7 s) relative to late. Names are given only after
  looking at the shapes, and variance explained is reported.
- **Gate:** a score is interpreted only if its reliability is >= 0.4 (Combine: two reps, Spearman-Brown; game: odd/even rushes). Below that
  a null is read as "too noisy to tell".

### 9.4 Primary tests: Combine to game (one-sided, positive, Holm across all six)
For each drill (40, pass-rush): component 1 vs game component 1; component 2 vs game component 2 (Spearman, bootstrap interval); and
**whole-curve match**: curves divided by the between-player SD at each time point, then the percentile rank of a player's own game curve among all
players' game curves by distance to their Combine curve. Chance is 50%; tested with 10,000 random re-pairings.

### 9.5 Combine signatures and pressure (two-sided, Holm across four)
Two components x two drills with the H-C3 model, controls and leave-one-class-out check (>= 100 rushes).

### 9.6 Secondary
- Combine to game beyond the 10-yd split, weight, draft pick and class. Whole-curve match after removing weight and EDGE share from both sides.
- Game components vs pressure, controls included (BH across two); component 2 also controlling for component 1; different games on each side.
- Sensitivity: 1.0 s window; >= 200 rushes; EDGE-majority and interior-majority players.

### 9.7 Limits stated in advance
Game curves include contact with a blocker. Combine recordings start with the player already moving. About 60-75 players per transfer test and
about 50 per pressure test, so rho below about 0.3 may be missed. Curves share data with burst, so they are not independent evidence.

### 9.8 Result (2026-12-30)
- **Two components explain 98% of the differences between player curves** (84.7% and 13.3%). Component 1 is "faster throughout" and is nearly the
  same as burst (rho 0.96 to 1.00). Component 2 is "fast start vs late build".
- **Gates passed:** reliability 0.80 / 0.72 in the 40, 0.51 / 0.47 in the pass-rush drill (two reps, Spearman-Brown), 0.76 / 0.76 in games (odd/even r).
- **Primary, Holm across six. 40:** component 1 rho +0.32 [+0.04, +0.56], p = 0.036; component 2 0.00 [-0.26, +0.24], p = 0.88;
  **whole-curve match 59.9th percentile [52.7, 67.0], p = 0.009**, n = 59. **Pass-rush drill:** +0.09, +0.17 and 50.4 (all p >= 0.28), n = 76.
- **Beyond the split, weight, pick and class:** no component adds clearly (p >= 0.07; held-out R2 change -0.038 to +0.044).
- **Combine components and pressure:** null for all four (Holm p = 1.00; n = 49-50).
- **Game components and pressure, controls included:** component 1 +0.50 [+0.28, +0.67] (this is the known burst link); component 2 -0.12 [-0.36, +0.16].
- One of twelve subgroup estimates excluded zero (drill component 2, >= 200 rushes, +0.39, n = 37). It is not corrected and is not claimed.

### 9.9 Checks chosen after seeing 9.8 (scripts/run_h_g1_diagnostics.py)
- 40 match after removing 40 time, split, weight, draft pick and EDGE share from both sides: 54.4 [46.8, 61.6], p = 0.09. Weight alone: 55.7.
- Leaving out any one draft class: 58.3 to 61.3 (p <= 0.04). Game curves within class: 59.0 (p = 0.006).
- An independent recomputation from the raw CSVs (own smoothing, components and matching) gave 59.91 and 50.42.
- **Reading:** the 40 shows a little real game movement, mostly through what teams already know. The curve adds no clear information.

Output: results/h_g1_results.json and results/h_g1_diagnostics.json.
