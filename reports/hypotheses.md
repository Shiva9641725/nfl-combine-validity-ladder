# Research Hypothesis Log

*Started 2026-12-16. Template from CLAUDE.md §4. Status values: `proposed` → `pre-registered` →
`testing` → `supported` / `not supported` / `abandoned`.*

**Nothing below has been tested.** Every entry is `proposed`. Variables listed were confirmed to
exist in the data by the local audit (`reports/data_audit.md`) unless marked [Assumption].

**Standard baseline (B0), used by every hypothesis unless stated otherwise:** draft capital
(`draft_overall_pick`, plus a UDFA indicator), draft year, `combine_height`, `combine_weight`,
`forty` and/or `ten_yd_split` (with missing-data handling), and `ngs_athleticism_score`. NGS says
publicly that its athleticism score already uses Combine RFID tracking, so B0 is a demanding
baseline by design.

**Shared definition: Brake–Turn–Go (BTG) decomposition.** A change of direction is detected where
path curvature peaks near a local speed minimum. It is split into a braking phase (signed
tangential acceleration < 0 before the minimum), a turning phase (heading change θ, turn radius,
centripetal acceleration v²/r) and a re-acceleration phase (to 90% of exit speed). Core metrics:
entry speed, minimum speed, **speed retention** = v_min / v_entry, peak deceleration, braking
distance, θ, time to 90% exit speed. All are derived from smoothed x/y, not from the device `a`.

---

## Direction A: The hidden mechanics of route running

### H-A1: Break speed retention predicts WR separation
| Field | Entry |
|---|---|
| Hypothesis ID | H-A1 (primary for Direction A) |
| Research question | Do WRs who keep more speed through Combine route breaks get more separation in NFL games, beyond what draft position and traditional testing already capture? |
| Scientific motivation | Deceleration and re-acceleration are distinct capacities that underlie change of direction (Harper et al. 2022). Stopwatches capture them only indirectly. Separation at the throw depends on beating the defender out of the break. |
| Relevant positions | WR (Combine group WR, n = 107; 62 with ≥100 REG route rows) |
| Required variables | combine_tracking WR route drills (SLANT_ROUTE_LEFT, CURL_ROUTE_RIGHT, COMEBACK_ROUTE_RIGHT, SPEED_OUT(_ROUTE)_LEFT, POST_CORNER_ROUTE_LEFT/RIGHT, DAGGER_ROUTE_LEFT, SLOT_STRIKE/SAIL) and GAUNTLET_DRILL: x, y, s, dir, time. player_play: `separation_at_pass_forward`, `route_ran`, `lined_up_position`, `team_coverage_man_zone`, `cushion`, `pass_length`, `in_motion_at_ball_snap`, `down`, `yards_to_go`. games.csv `season_type`. B0. |
| Proposed methodology | (1) Play-level mixed model on REG route rows: separation ~ route_ran + coverage + alignment + cushion + pass_length + motion + down/distance + (1 \| player) + (1 \| team-season) → empirically Bayes-shrunk player separation over expected (SOE). (2) Player-level regression: SOE ~ B0 + BTG speed retention (mean over route-drill breaks). Primary estimand: the standardized coefficient on speed retention, with a 95% bootstrap CI. |
| Expected relationship | Positive. Effect size unknown. A plausible meaningful effect is about +0.1 to +0.3 yd SOE per SD of retention [Assumption]. |
| Potential confounders | Draft capital (playing time and QB quality), team/QB passing scheme, slot vs outside role, route mix, coverage faced, body size, straight-line speed |
| Validation strategy | Leave-one-draft-class-out ΔR² over B0; grouped CV by player; test–retest of retention across attempts (ICC); sensitivity to smoothing window, speed floor (1 yd/s) and exposure threshold (≥50/100/200 routes) |
| Results | **Measurement gate (2026-12-16), no outcome link computed.** Break detection 92.0% (pass). Cross-drill reliability of the speed-retention composite α = 0.30 [−0.06, 0.51], n = 66 (**fail**, threshold 0.5; robust to smoothing). Separation split-half r = 0.90 raw / 0.76 adjusted (pass). Details: reports/decisions.md. |
| Final conclusion | Status: **blocked at the measurement stage**. A single cross-drill "break speed retention" trait is not reliable enough to test as pre-registered. Direction decision pending. |

### H-A2: Combine break mechanics transfer to in-game break mechanics (mechanism)
| Field | Entry |
|---|---|
| Hypothesis ID | H-A2 |
| Research question | Does how a WR breaks in an unopposed Combine drill show up in how they break on game routes? |
| Scientific motivation | If the trait is real, the drill → game movement link should hold before any outcome is involved. This is the strongest football evidence and guards against spurious outcome correlations. |
| Relevant positions | WR (TE as exploratory, n ≈ 22) |
| Required variables | Combine BTG metrics (H-A1); game tracking x, y, s, dir, time, `event` (ball_snap, pass_forward) for WR route plays; player_play `route_ran` |
| Proposed methodology | Detect the primary break on in-game routes with a defined break (SLANT, OUT, IN, HITCH, CORNER, POST), between ball_snap and pass_forward. Compute the same BTG metrics. Shrink to player-level means per route family. Correlate Combine vs game metrics (Spearman, with CIs), adjusting for B0. |
| Expected relationship | Positive correlation for speed retention and peak deceleration. Weaker for turn radius (game routes vary in depth and angle). |
| Potential confounders | Route depth and angle differ between drill and game; defender leverage alters break shape; fatigue and game situation |
| Validation strategy | Split-half reliability of in-game metrics; leave-one-class-out; route-family-specific estimates |
| Results | **Run 2026-12-17 as pre-registered (methodology.md §2).** 13,948 REG pass routes (OUT/HITCH/IN/CORNER) → 6,743 detected breaks (OUT 73%, IN 64%, CORNER 37%, HITCH 29%; misses are mostly throws before a ≥30° turn). 66 WRs. **Positive control FAILED:** entry speed matched ρ = 0.01 [−0.15, 0.15], p = 0.43, even though game-side split-half reliability is 0.51–0.71. Primary speed retention: mean matched ρ = −0.05 [−0.20, 0.10], p = 0.78. Secondary peak_decel 0.04 (q = 0.60), speed_lost −0.03 (q = 0.69). Composite, partial (forty, weight) and all sensitivity checks: |ρ| ≤ 0.08. **Exploratory diagnostic (not pre-registered):** Combine route-drill speed is unrelated to the 40 (max speed ρ = −0.11, entry ρ = −0.07, n = 97), while game top speed tracks the 40 (99th-percentile speed ρ = −0.45, p < 0.001, n = 75). Output: results/h_a2_results.json. |
| Final conclusion | **Not supported. By the pre-registered rule the primary is not interpreted, because the positive control failed.** The diagnostic suggests why: WRs run the Combine route drills at their own pace, not at maximum effort, so drill kinematics reflect pacing in an unopposed catching drill rather than athletic capacity or a carried movement style. Together with H-A3 and gate 2: Combine route-drill break mechanics are drill-specific, sub-maximal and do not carry to game movement or separation. |

### H-A3: Route-type-matched transfer is stronger than unmatched
| Field | Entry |
|---|---|
| Hypothesis ID | H-A3 (secondary) |
| Research question | Does a WR's performance on a specific Combine route drill predict separation on the **same** route type in games better than on other route types? |
| Scientific motivation | If route-specific mechanics matter, the matched pairing should dominate. This differentiates our work from generic "braking predicts separation" analyses. |
| Relevant positions | WR |
| Required variables | Per-drill BTG metrics; player_play separation by `route_ran` |
| Proposed methodology | Mapping [Assumption, to be checked by overlaying trajectories]: SLANT drill ↔ SLANT; SPEED_OUT ↔ OUT; CURL/COMEBACK ↔ HITCH; POST_CORNER ↔ CORNER/POST; GO/RED_ZONE_FADE ↔ GO. Compare matched vs unmatched associations in a player × route-family model with an interaction term. |
| Expected relationship | Matched association > unmatched association |
| Potential confounders | Small per-route samples per player; route labels are coarse |
| Validation strategy | Permutation test that shuffles the route mapping; shrinkage of player × route estimates |
| Results | **Run 2026-12-17 as pre-registered (methodology.md §1; mapping updated from shapes: dagger→IN, slot-sail→CORNER; post-corner and go excluded).** 70 WRs, 4 usable route families (SLANT dropped: retention is constant at 1.0). Matched Spearman ρ: OUT −0.05, HITCH −0.07, IN −0.02, CORNER −0.08; mean −0.055 [−0.19, 0.09]. Contrast D = −0.033 [−0.16, 0.09], exact permutation p = 0.63 (true mapping ranks 15/24). Mixed model (227 cells, 68 players): b_matched = 0.000 yd per SD [−0.018, 0.018]; WLS cluster-robust −0.006 [−0.030, 0.017]. Secondary metrics (peak_decel, speed_lost, v_exit): all D within ±0.02, q_BH = 0.58. All sensitivity analyses and each draft class: |D| ≤ 0.04. Output: results/h_a3_results.json. |
| Final conclusion | **Not supported (pre-registered null).** Within this cohort, how much speed a WR keeps through a Combine route break does not predict his separation on the same route in NFL games, matched or unmatched. The CI rules out effects larger than ~0.03 yd per SD (~0.07 yd after correcting for the single-attempt reliability), small next to the ~0.16–0.26 yd true between-player spread in route-level separation. Caveat: player × route separation is itself only moderately reliable (EB weight 0.29–0.52), so power for small effects is limited. |

### H-A4: Efficiency beyond explosiveness
| Field | Entry |
|---|---|
| Hypothesis ID | H-A4 (secondary; the user's "explosiveness vs efficiency" idea) |
| Research question | Among WRs with similar peak acceleration, does movement efficiency (speed retention, path efficiency, jerk-based smoothness) explain separation? |
| Scientific motivation | Two players can reach the same peak acceleration but waste motion differently. Efficiency may be the trainable, scoutable part. |
| Relevant positions | WR |
| Required variables | BTG metrics; peak acceleration from smoothed x/y; path efficiency (net displacement / x-y path length, **not** `dis`) |
| Proposed methodology | Residualize efficiency on peak acceleration, then add the residual to the H-A1 model |
| Expected relationship | Positive, smaller than H-A1 |
| Potential confounders | Drill-specific path constraints; smoothing choices strongly affect jerk |
| Validation strategy | Same as H-A1, plus sensitivity to the smoothing window |
| Results | — |
| Final conclusion | — |

---

## Direction B: First step to pressure (fallback)

### H-B1: Combine burst transfers to in-game get-off
| Field | Entry |
|---|---|
| Hypothesis ID | H-B1 |
| Research question | Does first-step burst measured in Combine tracking predict how quickly a rusher gets off the ball in games, beyond the 10-yd split? |
| Scientific motivation | Get-off is a valued pass-rush trait. Tracking captures the full early acceleration curve, not only one split time. |
| Relevant positions | DE, DT, NT, OLB (Combine group DL; ≈77 with ≥100 REG plays) |
| Required variables | combine_tracking FORTY_YARD_DASH, FRONT_START_WAVE_DRILL_AND_LATERAL_REACTION, PASS_RUSH_DRILL (first frames); player_play `player_get_off`, `blitzing`, `lined_up_position` (EDGE, INTERIOR_LINE); B0 with `ten_yd_split` |
| Proposed methodology | Motion-onset detection; displacement and velocity at 0.5 s and 1.0 s after onset; mixed model of play-level get-off with a player random effect → shrunk player get-off; regression on burst + B0 |
| Expected relationship | Faster burst → lower (faster) get-off time |
| Potential confounders | Alignment (wide vs tight), snap anticipation, body mass, role (EDGE vs interior) |
| Validation strategy | Leave-one-class-out; reliability across the two PASS_RUSH_DRILL attempts; stratification by EDGE vs interior |
| Results | **Run 2026-12-17 as pre-registered (methodology.md §3), all gates passed first.** 82 DL with ≥ 50 REG get-off plays; 65 in the primary model (10-yd split missing for opt-outs). Primary, pass-rush-drill v_1s: +8.1 ms of get-off per SD [−23.2, +39.3], one-sided p = 0.69 (wrong direction). Leave-one-class-out R²: B0 0.08 → B0 + burst −0.05 (Δ −0.14). Secondary: 40 v_1s −1.4 ms/SD [−26, +23] (q = 0.68); d_1s, a_peak_1s q ≥ 0.68. Bivariate: pass-rush v_1s ρ = −0.08 (n = 81), 40 v_1s ρ = −0.21 (p = 0.09, n = 64). All sensitivity checks (no split control, ≥ 100 plays, raw GOE, EDGE-only n = 30, interior-only n = 35) null. **Exploratory context:** the 10-yd split alone tracks get-off (ρ = 0.34, p = 0.006, n = 66), but not after weight, draft pick and role (+13.8 ms/SD [−19, +47]); heavier, later-drafted players get off more slowly. SD of player GOE = 69 ms. Output: results/h_b1_results.json. |
| Final conclusion | **Not supported (pre-registered null).** Combine tracking burst, from the pass-rush drill or the 40, does not predict in-game get-off beyond body weight, draft capital and role, and neither does the stopwatch 10-yd split. A plausible reason (hypothesis, untested): Combine recordings begin after first movement (no stationary frames), so the reaction and first-step portion that get-off measures is not in the tracking data. |

### H-B2: Burst and bend jointly predict pressure (mediation)
| Field | Entry |
|---|---|
| Hypothesis ID | H-B2 |
| Research question | Do Combine burst and bend predict pressure rate per rush, partly through in-game get-off? |
| Scientific motivation | Pressure requires both winning off the snap and turning the corner. Bend is visible in PASS_RUSH_DRILL geometry. |
| Relevant positions | EDGE (DE + OLB; ≈45 with ≥100 plays). Interior as a secondary analysis. |
| Required variables | PASS_RUSH_DRILL tracking with the host-published bag layout (side inferred from start position); player_play pressure on rushes (`blitzing == TRUE` and `pass_result != ""`; pressure = non-null `time_to_pressure`), `dropback_duration`; H-B1 get-off |
| Proposed methodology | BTG at the second bag (speed retention, centripetal acceleration); logistic mixed model of pressure per rush with a player random effect, controlling for dropback duration; mediation analysis with bootstrap CIs |
| Expected relationship | Higher burst and better bend → higher pressure rate; partial mediation via get-off |
| Potential confounders | Offensive line quality, QB time to throw, scheme (stunts), technique side (rip vs swim) |
| Validation strategy | Leave-one-class-out; sensitivity to the pressure definition; comparison against B0 |
| Results | — |
| Final conclusion | — |

---

## Direction C: Beyond the 40 (supporting validation for A)

### H-C1: Position-drill agility agrees with the stopwatch (convergent validity)
| Field | Entry |
|---|---|
| Hypothesis ID | H-C1 |
| Research question | Do BTG metrics from position drills agree with 3-cone and shuttle times for players who ran both? |
| Scientific motivation | If yes, position drills can provide an agility measure for the 61–65% who skipped the agility tests. |
| Relevant positions | All Combine groups with position drills (WR, TE, DB, DL, OL) |
| Required variables | BTG metrics from position drills; `three_cone` (n = 180), `short_shuttle` (n = 201); tracked 3-cone (160) and shuttle (170) |
| Proposed methodology | Correlations within position group with CIs; also compare BTG from the tracked 3-cone itself with its stopwatch time (a sanity check on the decomposition) |
| Expected relationship | Moderate correlation (better retention → faster times) |
| Potential confounders | Body mass (heavier players are slower in both), drill-specific technique |
| Validation strategy | Consistency across years; Bland–Altman-style agreement where units allow |
| Results | **Run 2026-12-17 as pre-registered (methodology.md §4).** Primary composite: pace through position drills. Tracking is validated against the stopwatch on the tests themselves (active time vs official: 40 ρ = 0.86, 3-cone 0.79, shuttle 0.40). **Primary:** pace vs agility time ρ = −0.35 [−0.47, −0.22], n = 223, p < 10⁻⁷. Per position: DL −0.66 [−0.79, −0.46] (q < 0.001), OL −0.36 [−0.57, −0.12] (q = 0.002), TE −0.25, WR −0.17, DB −0.14 (all q ≥ 0.15). Beyond forty + weight: partial ρ = −0.17 (q = 0.016), but no leave-one-class-out gain (R² 0.163 → 0.163). active_time −0.30 and cod_decel −0.16 composites also agree (q ≤ 0.016). Composite reliability is low (0.04–0.59), which caps these numbers. **Exploratory (DL):** pace alone predicts out-of-sample agility R² = 0.31; forty + weight 0.52; adding pace gives no gain (0.47). Output: results/direction_c_results.json. |
| Final conclusion | **Supported (convergent validity), with limits.** Position-drill pace measures the same thing as the 3-cone/shuttle, strongly for DL and OL, weakly for skill positions (whose drills are self-paced, see H-A2). It does **not** add predictive value beyond the 40 and body weight. It is most useful as an agility proxy for players with no agility test and no 40 (18 DL and 21 OL opt-outs lack both). |

### H-C2: Opt-outs are not a random subset
| Field | Entry |
|---|---|
| Hypothesis ID | H-C2 (exploratory) |
| Research question | Do players who skipped the 3-cone/shuttle differ in position-drill BTG metrics or draft capital from those who tested? |
| Scientific motivation | If opt-outs are selected (e.g. high picks skip testing), stopwatch-based analyses are biased, and tracking removes that bias. |
| Relevant positions | All |
| Required variables | Opt-out indicator from `three_cone`/`short_shuttle` nulls; BTG metrics; draft pick |
| Proposed methodology | Compare distributions (standardized mean differences, CIs) |
| Expected relationship | Unknown; possibly higher picks skip testing more often [Assumption] |
| Potential confounders | Injury-related opt-outs (no injury data available) |
| Validation strategy | Year-by-year replication |
| Results | **Run 2026-12-17 (exploratory, methodology.md §4.4).** 223 testers vs 287 opt-outs (56% skipped both agility tests). Standardized mean differences, tested minus opt-out: drill pace +0.05 [−0.13, 0.23], forty +0.14 [−0.05, 0.34], weight −0.09 [−0.26, 0.08], log pick +0.12 [−0.05, 0.30]. No position shows a clear pace difference (DB +0.21, DL +0.09, OL −0.14, all CIs span 0). Logistic model of testing: pace b = 0.15 [−0.27, 0.58]; log pick b = 0.23 [0.00, 0.46], p = 0.048 (later picks slightly more likely to test). Year-by-year replication not run (n too small). |
| Final conclusion | **Opt-outs move like testers.** No detectable difference in drill pace, speed or size. There is a weak sign that higher picks skip testing (borderline). Missing agility times therefore look close to random with respect to movement, so a drill-based proxy can fill the gap without obvious bias. |

### H-C3: Drill agility predicts NFL pressure (big men)
| Field | Entry |
|---|---|
| Hypothesis ID | H-C3 (added 2026-12-17; pre-registered in methodology.md §5) |
| Research question | Does pace through position drills predict DL pressure generated or OL pressure allowed, beyond the 40, weight and draft capital? |
| Scientific motivation | H-C1 showed big-man drill pace measures real agility (DL ρ −0.66 with agility times). This closes the NFL link for Direction C. |
| Relevant positions | DL (pressure per dropback rush), OL (pressure allowed per pass-block snap) |
| Required variables | §4 pace composite; player_play `time_to_pressure`, `blitzing`, `pass_result`, `pressure_allowed`, `lined_up_position`; forty, weight, draft pick |
| Proposed methodology | Beta-binomial EB-shrunk pressure over expected (by alignment); OLS with HC3; Holm across DL and OL; leave-one-class-out ΔR² |
| Expected relationship | DL: faster → more pressure. OL: faster → less pressure allowed. |
| Potential confounders | Scheme, teammates, opponents, snap share by down |
| Validation strategy | Outcome split-half (DL 0.85, OL 0.75 at ≥ 200 snaps); sensitivity at ≥ 200 snaps, without forty, raw, cod_decel |
| Results | **Run 2026-12-17 as registered.** DL (n = 51): +0.12 pp per SD [−0.53, +0.76], Holm p = 0.72. OL (n = 53): +0.13 pp [−0.25, +0.51], Holm p = 0.75. Leave-one-class-out ΔR² −0.02 (DL), −0.19 (OL). All sensitivity checks null. Exploratory: stopwatch agility time is also null for both (n = 26 / 37). Output: results/h_c3_results.json. |
| Final conclusion | **Not supported.** Drill agility, though a valid agility measure, does not predict NFL pressure in this rookie cohort. Neither does any baseline Combine measure, so pressure rate in years 1–3 looks driven by factors the Combine does not capture. The CIs rule out more than about 0.8 pp per SD for DL (about 8% of the 9.9% base rate) and more than 0.25 pp per SD of protection benefit for OL. |

### H-E1: Drill pace and three kinds of DL pressure (exploratory follow-up to H-C3)
| Field | Entry |
|---|---|
| Hypothesis ID | H-E1 (2026-12-30; specified in methodology.md section 7 after H-C3 and H-D1 were known; not preregistered) |
| Research question | Does the H-C3 null change for time to pressure, quick-pressure rate or unblocked-pressure rate? |
| Method | Same model, controls, threshold and held-out check as H-C3; Holm across the three |
| Results | Null for all three (Holm p = 0.76 each, n = 51). Exploratory: game burst goes with quick pressure (rho +0.34 with controls, n = 65). |
| Limits | Unblocked pressures are too rare (median 1 per player); time to pressure exists only for pressures |
| Final conclusion | **Not supported.** The H-C3 conclusion holds for every pressure definition. See pressure_outcomes_followup.md. |

### H-F1: Receiver burst and P98 acceleration vs yards after the catch (exploratory follow-up)
| Field | Entry |
|---|---|
| Hypothesis ID | H-F1 (2026-12-30; specified in methodology.md section 8 after all earlier results were known; not preregistered) |
| Research question | Do receivers with more burst or P98 acceleration in the tracked 40 gain more yards after the catch? |
| Relevant positions | WR |
| Results | YAC per catch: burst +0.01 yd per SD [-0.42, +0.44], P98 +0.14 [-0.25, +0.54], n = 38, Holm p = 0.71 each. One of four tests (P98 vs YAC over expected) had Holm p = 0.039, but that outcome is unreliable (split-half r = 0.05) and the result vanished within Combine year. |
| Limits | Small sample; both predictors repeat poorly for receivers (ICC about 0.2) |
| Final conclusion | **Not supported.** 40-yard burst and P98 acceleration are not usable predictors of YAC in this cohort. |

### H-G1: Whole speed curves and movement signatures, DL (exploratory follow-up)
| Field | Entry |
|---|---|
| Hypothesis ID | H-G1 (2026-12-30; specified in methodology.md section 9 before any curve score was computed; not preregistered) |
| Research question | Does the whole start-up speed curve hold more than burst, and does a player's Combine curve look like their game curve? |
| Relevant positions | DL |
| Results | 40 curve matched the player's own game curve better than chance (59.9th percentile [52.7, 67.0], Holm p = 0.009, n = 59); 54.4 after known factors. Pass-rush drill 50.4 (n = 76). The "fast start vs late build" signature was stable in games but unrelated to pressure. |
| Final conclusion | **Partly supported:** some movement carries over from the 40, but it adds nothing clear beyond what teams know. |

### H-H1: Stepwise regression and tier segmentation (exploratory comparison, notebook only)
| Field | Entry |
|---|---|
| Hypothesis ID | H-H1 (2026-12-30; run after all other results; not preregistered) |
| Research question | Would stepwise regression or tiers (thirds) change the main answer? |
| Results | No tracking metric picked for pressure, pressure allowed, separation or YAC. Drill braking was picked for DL game burst (new-class R2 0.21; weight alone 0.20, weight and braking 0.26) and was the only one of 24 Combine tier comparisons to pass Holm (0.006). With weight, role, draft slot and the 40 removed: +0.17 [-0.10, +0.42], n = 61. |
| Final conclusion | **Main answer unchanged.** Drill braking is a lead for a new class, not a finding. |

---

## Direction D: Lineman movement in games (follow-up, added 2026-12-30)

### H-D1: Lineman Combine movement transfers to in-game movement
- **Question:** do linemen who move faster in Combine drills move faster in NFL games?
- **Motivation:** lineman game tracking had not been used in any earlier test.
- **Positions:** DL, OL. **Method, confounders and validation:** methodology.md section 6, written before its results.
- **Expected:** positive rank correlations.
- **Result:** not supported. DL drill burst vs game burst rho = +0.10 [-0.11, +0.30], Holm p = 0.59, n = 76. The two
  drill-pace tests are not interpreted because their positive control failed.
- **Exploratory:** DL game burst relates to pressure (rho +0.38, n = 65; +0.47 with weight, role and draft slot controlled).
- **Conclusion:** game burst goes with pressure, but the Combine pass-rush drill does not identify who has it.
## Parked ideas (lower priority; see competition_analysis.md §7)
- **H-P1 (RQ6):** OL lateral mirror/recovery mechanics → `peak_pressure_probability_allowed`. Feasible; noisier outcome.
- **H-P2 (RQ7):** DB backpedal-to-drive transition → in-game acceleration after `pass_forward`. Outcome is weak (no separation-allowed field; ball untracked).
- **H-P3 (RQ8):** Rep-to-rep consistency as a motor-control signal. Too few repeat attempts per drill to test reliably [Assumption, to be checked].
