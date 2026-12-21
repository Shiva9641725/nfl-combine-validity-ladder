# Competition and Data Assessment: NFL Big Data Bowl 2027

*Phase 1 deliverable. Prepared 2026-12-16. No models have been built and no features engineered.*

**Evidence labels used throughout**

| Label | Meaning |
|---|---|
| **[V-local]** | Verified by our own audit of the downloaded files (`scripts/data_audit.py` → `reports/data_audit_stats.json`) |
| **[V-kaggle]** | Verified from the official Kaggle competition pages, read 2026-12-16 |
| **[V-host]** | Confirmed by the competition host (Tom Bliss, NFL) in a Kaggle forum reply |
| **[Forum]** | Reported by another participant on the Kaggle forum, not yet checked by us |
| **[Ext]** | External publication or article (URL given) |
| **[Assumption]** | Our inference. Not verified. Must be tested before relying on it. |

---

## 1. Competition summary [V-kaggle]

| Item | Detail |
|---|---|
| Task | Build an analytical framework linking **10 Hz Combine sensor tracking** to **future regular-season NFL game performance**. Look beyond conventional scouting wisdom. |
| Format | Featured **hackathon**: judged writeup, no leaderboard, **one submission per team** (max 5 members) |
| Deliverable | Kaggle Writeup (markdown, embedded visuals) plus an attached **public** Kaggle Notebook |
| Limits | ≤ 2,000 words; < 10 tables/figures combined (going over may be penalized) |
| Deadline | **2027-01-06 23:59 UTC** (21 days from today). Judging Jan 7–25; results about Jan 26. |
| Judges | Analytics staff from NFL clubs and tracking vendors |
| Prizes | Open track $45k, University track $45k (undergraduates only), Grand Prize $10k (finalists present at the 2027 Combine) |
| Data license | CC BY-NC 4.0. No redistribution. Non-commercial use only. |
| External data | Allowed if public, free and equally accessible (rules §2.6). The host suggests nflreadr for play context. |

### 1.1 Pass/fail gates
1. The writeup **explicitly links Combine sensor tracking to regular-season NFL performance**.
2. Readable markdown, embedded visuals, attached public notebook.
Writeups that do not use the player tracking data are not scored.

### 1.2 Scoring rubric (each 0–10, weighted)
| Component | Weight | What judges ask |
|---|---:|---|
| Football | 30% | Usable week to week? Accounts for what makes football data complex? Unique ideas? |
| Data Science | 30% | Correct? Claims backed by data? Appropriate models? Innovative applications? |
| Writeup | 20% | Well written, easy to follow, motivation clearly defined |
| Data Visualization | 20% | Accessible, accurate, innovative |

The hosts explicitly encourage focusing on **one aspect of movement, one position group, or one
drill**.

### 1.3 What this means for strategy
- There is no metric to optimize. The product is a **persuasive, rigorous, narrow argument**.
- Football and Data Science together make up 60% of the score. The best direction is one where a
  clear football mechanism and a clean statistical test coincide.
- The research objective is better stated as **"measure athletic movement in a new way, and show
  it carries information teams do not already have"** than as "predict player performance".
  This matches the user's guidance and the rubric's emphasis on novel, actionable signal.

---

## 2. Host clarifications from the forum [V-host]

These answers change how the data must be handled, so they are collected here.

| Topic | Host answer | Implication |
|---|---|---|
| `a` (acceleration) | A magnitude, never negative. Measured by the device, not derived from speed, so it can be 0 while speed changes. | Deceleration must be **derived** (signed tangential acceleration from smoothed x/y or Δs). This is a core technical step for any braking metric. |
| WR/TE game rows | "We are only including plays for WR/TE where they ran a route." | Receiver denominators are routes, not snaps. Blocking value cannot be studied. |
| Players without game rows | 13 players "did not ever make it to the field". | A natural "never played" group. Selection is informative. |
| Tracking keys missing from player_play | Plays killed by a pre-snap penalty. | Drop them for outcome analysis. |
| player_play rows missing from tracking | A WR/TE who did not run a route on that play. | Fine to drop for movement analysis. |
| BALL frames in combine tracking | `nfl_id` on BALL rows is the athlete in that event. | Ball frames exist only in some WR/TE drills (see §4). |
| `lined_up_position == "NA"` | Plays killed by a pre-snap penalty. | Treat as a valid category to drop, not as missing data. |
| Row counts on the data page | That information was removed. "Assume the CSVs contain the full dataset." | Trust the files, not the old description. |
| Pass-rush fields | `blitzing == TRUE` means the player rushed the passer (all rushers). Missing pressure time on a rush means no pressure. Dropbacks: `pass_result != ""`. | A clean denominator for DL pressure rates. |
| `player_get_off` | Measured over the full play, at the moment the player crosses the line of scrimmage. NA if the player never crosses (rare). | A usable DL outcome. |
| PASS_RUSH_DRILL | Layout published: bags at (45, 23.75)/(49, 24.25) when starting on the right (swim technique), (45, 30.25)/(49, 29.75) when starting on the left (rip technique). Finish through y = 39 or y = 15. First and last frames are the start and end of the drill. No rip/swim label in the data. | Side (and so technique) can be **inferred from the start position**. Drill phases can be defined geometrically. |
| More data | "No more data is planned to be released." | The sample is fixed. |
| Data correctness | "You can assume all data in any of the datasets is correct." | Document anomalies, but do not "correct" them. |

---

## 3. Local data inventory and structure [V-local]

Full detail: `reports/data_audit.md`. The project folder contained no data. The official zip was
found in the user's Downloads folder and audited in place, without extraction.

| File | Rows | What it gives us |
|---|---:|---|
| players.csv | 510 | Position, college, draft year/round/pick (127 UDFAs) |
| combine_results.csv | 510 | Measurements, stopwatch tests, NGS athleticism/production/final scores |
| combine_tracking.csv | 463,189 | 10 Hz tracking of **6,310 drill attempts**, all 510 players, 56 drill names |
| player_career_successes.csv | 510 | Career snaps, games active/started, All-Pro, Pro Bowl |
| games.csv | 1,002 | 816 REG, 147 PRE, 39 POST games, 2023–2025 |
| player_play.csv | 314,197 | Per-play NGS outcomes for 497 players (REG rows: 249,269) |
| game_tracking_2023/24/25.csv | 22.65 M | 10 Hz in-game tracking, **cohort players only** |

**Identifiers and joins.** `nfl_id` links every table and is complete and unique where expected.
(`game_id`, `play_id`, `nfl_id`) links player_play to game tracking: 312,447 matched, 1,750 unmatched
for reasons the host explained. `game_id` → games.csv for season and season type. Combine tracking
links by `nfl_id` (plus `event_id` per attempt).

**Temporal structure.** Both tracking sources are 10 Hz (0.1 s spacing verified). Combine attempts
are 1–21 s long (median 6.3 s). Games are tagged with `event` frames (ball_snap, pass_forward, and
others) for aligning plays.

**Coordinates and units.** x/y are yards; x/y steps agree with `s` (yd/s) at 10 Hz in both sources.
Combine y spans −11 to 66, so drills are not confined to the field rectangle. Normalize each attempt.
`dir` and `o` are degrees. `o` exists only in games.

## 4. Data quality issues and limitations

| # | Issue | Evidence | Impact | Handling |
|---|---|---|---|---|
| 1 | `a` is an unsigned magnitude | [V-host] | Cannot see braking directly | Derive signed tangential and centripetal acceleration from smoothed x/y |
| 2 | Combine `dis` inconsistent with x/y (median ratio 0.58) | [V-local]; the forum says metres (0.914), not reproduced | Wrong path lengths | Rebuild from x/y |
| 3 | Combine glitch frames (s up to 25.8 yd/s, dis up to 45) | [V-local] | Corrupts peak and derivative features | Physical-plausibility filter plus robust peaks (e.g. 95th percentile) |
| 4 | Negative / large `a` in 2025 game tracking | [V-local, profiled rows] | Contradicts the host's description | Derive from x/y. Check the full file. |
| 5 | Drill names change between years | [V-local] | Split samples, false comparisons | Harmonization map checked by geometry |
| 6 | Stopwatch agility tests mostly skipped (3-cone 35%, shuttle 39%) | [V-local] | Traditional agility baseline is biased and small | Opportunity (see RQ2). Handle missing data explicitly. |
| 7 | Opponents, teammates and ball untracked in games | [V-local], [V-host] | No separation-allowed for DBs; no OL–DL matchups | Use provided NGS outcome columns |
| 8 | WR/TE rows only on route plays | [V-host] | Blocking is invisible | Denominator = routes |
| 9 | Unequal exposure (2025 class: one season) | [V-local] | Totals are biased by class | Rates, shrinkage, class-stratified validation |
| 10 | Outcomes driven by draft capital | Structural | Confounding | Baseline includes pick/UDFA |
| 11 | 13 players never played; low-snap players are noisy | [V-local], [V-host] | Selection bias | Explicit exposure model, sensitivity analyses |
| 12 | Small n per position (about 60–80 players with ≥100 plays) | [V-local] | Low power, overfitting risk | Pre-registered primary tests, simple models |
| 13 | No rip/swim label for PASS_RUSH_DRILL | [V-host] | Technique unknown | Infer side from start position (host-published layout) |
| 14 | No drill phase markers (cone touches, bag contact) | [V-host] | Phases must be inferred | Geometric/kinematic segmentation (speed minima, turning peaks) |
| 15 | PRE/POST games mixed in | [V-local] | The target is the regular season | Filter `season_type == "REG"` |

## 5. Prior knowledge and competitive landscape

**External evidence [Ext].**
- Studies of the predictive validity of traditional Combine drills find weak, position-dependent
  links. For example, 3-cone and shuttle were associated with roster longevity for some defensive
  positions in a 2021 *Sports Medicine International Open* study
  ([PMC8354768](https://pmc.ncbi.nlm.nih.gov/articles/PMC8354768)). Popular summaries conclude the
  Combine's predictive power is limited
  ([AIP Inside Science](https://www.aip.org/inside-science/how-much-does-the-combine-reveal-about-future-nfl-players)).
  *Conclusion: stopwatch times leave room for better movement measurement.*
- Sports-science research treats **horizontal deceleration** as a distinct neuromuscular capacity
  underlying change of direction. It notes that timing gates measure deceleration only indirectly
  (Harper et al., *Sports Medicine* 2022,
  [link](https://link.springer.com/article/10.1007/s40279-022-01693-0);
  [PMC9474351](https://pmc.ncbi.nlm.nih.gov/articles/PMC9474351);
  [PMC12913331](https://pmc.ncbi.nlm.nih.gov/articles/PMC12913331/)).
  *Conclusion: a tracking-based braking measure has a solid biomechanical rationale, and
  stopwatches cannot measure it.*
- NFL Next Gen Stats' **athleticism score already uses Combine RFID tracking** in a model of
  athletic testing (2025 "Combine IQ" coverage,
  [AP via Washington Times](https://www.washingtontimes.com/news/2025/feb/27/new-tool-revealed-nfl-nextgen-stats-team-assist-fans-combine-results/)).
  The exact method is not public. *Conclusion: `ngs_athleticism_score` must be in the baseline.
  "New information" means beating it.*

**Kaggle competition landscape [Forum].** Public notebooks and posts already explore:
WR braking vs DB recovery (a "mass-adjusted braking" metric; discussion 753180), general "what
transfers from the Combine" analyses (a public notebook by papajams), and pre-draft external data
(college production, RAS, mock drafts). *Implication: a generic "braking predicts separation"
claim will not be unique. Our edge must come from (a) a principled decomposition of change of
direction, (b) **route-type-matched** transfer, (c) showing the **in-game movement mechanism**,
and (d) beating the NGS baseline with honest validation.*

## 6. Candidate research questions

Each question was checked against the verified data (§3–4). Below, "n" means players with
combine tracking for the relevant drill and ≥100 REG plays.

| ID | Research question | Combine input | NFL outcome / mechanism | n |
|---|---|---|---|---:|
| **RQ1** | Do WR **brake-turn-reaccelerate** mechanics in Combine route drills predict in-game separation, beyond draft slot, the 40 and the NGS athleticism score, especially on the **same route type**? | WR route drills (slant, curl, comeback, speed-out, post-corner, dagger), gauntlet | `separation_at_pass_forward` per route (about 87% of routes), by `route_ran`; in-game break mechanics from game tracking | ≈62 WR |
| **RQ2** | Can position drills (near-universal participation) provide a **standardized multidirectional athleticism measure** that fills the 3-cone/shuttle opt-out gap and explains NFL outcomes beyond straight-line speed? | COD segments in position drills, 3-cone/shuttle where available | Position-specific outcomes (separation, pressure allowed, get-off/pressure) | ≈270 across groups |
| **RQ3** | Among players with **similar peak acceleration**, does **movement efficiency** (speed retained through turns, path efficiency, smoothness) separate NFL performers? | Any COD drill; peak accel vs efficiency residual | Position-specific outcomes | depends on group |
| **RQ4** | Does Combine **first-step burst** (first 0.5–1.0 s of the 40, wave drill, PASS_RUSH_DRILL start) transfer to in-game **get-off**, and through it to **pressure**? | 40 tracking, DL drills | `player_get_off` (EDGE 68%, interior 57% of rows), pressure on rushes | ≈77 DL/EDGE |
| **RQ5** | Does **bend** (speed kept while turning around the bags: centripetal acceleration capacity) in PASS_RUSH_DRILL predict pressure rate and time to pressure for edge rushers? | PASS_RUSH_DRILL with host-published layout; side inferred | Pressure per rush, `time_to_pressure` | ≈45 EDGE (DE+OLB) |
| **RQ6** | Do OL **lateral mirror and recovery** mechanics (reaction, left/right symmetry) predict pass protection? | PASS_PRO_MIRROR, FIVE_YARD_WAVE slide/shuffle, PASS_RUSH_DROP | `peak_pressure_probability_allowed`, pressure allowed per pass block | ≈69 OL |
| **RQ7** | Does DB **backpedal-to-drive transition** speed predict in-game closing after the throw? | BACK_PEDAL_AND_90/45 drills | Acceleration after the `pass_forward` event in game tracking. No separation-allowed field. | ≈71 DB |
| **RQ8** | Does **rep-to-rep movement consistency** across attempts carry information beyond best performance? | Repeated attempts | Any | limited by repeats |

## 7. Evaluation of research questions

Scores 1–5 (5 = best; for Risk, 5 = lowest risk). Rationale in brief.

| ID | Novelty | Football relevance | Data availability | Statistical feasibility | Interpretability | Impact | Risk | **Total /35** |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| RQ1 WR break mechanics | 4 (route matching and mechanism are new; generic braking is crowded) | 5 | 5 (separation on most routes, 11 route drills) | 4 (≈62 players, many routes each) | 5 | 5 | 3 (separation depends on scheme and QB) | **31** |
| RQ4 DL first step → get-off → pressure | 3 (get-off is a known NGS concept) | 5 | 5 | 4 (≈77; clean mediator) | 5 | 4 | 4 | **30** |
| RQ2 Multidirectional athleticism from position drills | 5 (fills an opt-out gap nobody has framed) | 4 | 4 (comparability across drills is hard) | 3 (heterogeneous drills and outcomes) | 4 | 5 | 3 | **28** |
| RQ5 Pass-rush bend | 4 | 5 | 4 (layout known; technique inferred) | 3 (≈45 EDGE; pressure is rare) | 4 | 4 | 3 | **27** |
| RQ3 Explosiveness vs efficiency | 4 | 4 | 4 | 3 (residual metrics are noisy) | 3 | 4 | 3 | **25** |
| RQ6 OL lateral mirror | 4 | 4 | 4 | 3 (pressure allowed is noisy; QB and scheme effects) | 4 | 3 | 3 | **25** |
| RQ7 DB transition | 4 | 4 | 2 (no separation allowed; ball untracked) | 2 | 4 | 3 | 2 | **21** |
| RQ8 Consistency | 4 | 2 | 3 | 2 (few repeats) | 3 | 2 | 2 | **18** |

## 8. Recommended research directions

**Unifying idea (following the user's guidance).** The biggest opportunity is **a new way to
quantify athletic movement**, not another performance-prediction model. We propose one measurement
framework, the **Brake–Turn–Go (BTG) decomposition**. Every change of direction in a drill or a
game is segmented into a *braking phase* (signed tangential deceleration), a *turning phase*
(heading change, turn radius, centripetal acceleration, speed retained) and a *re-acceleration
phase* (time and acceleration back to speed). The same math applies to a WR's route break, a
DB's transition and a rusher's bend around a bag. Each direction below applies BTG to a
different question.

### Direction A (recommended lead): "The hidden mechanics of route running" (RQ1 + RQ3)

| Element | Plan |
|---|---|
| Research objective | Measure how WRs break (brake, turn, re-accelerate) in Combine route drills, and test whether those mechanics transfer to in-game route breaks and separation, beyond what teams already know |
| Scientific hypothesis | **H-A1:** WRs who keep more speed through Combine breaks (less speed lost per degree of heading change at equal turn angle) gain more separation at the throw on the matching route types, after controlling for draft capital, 40/10-yd split and `ngs_athleticism_score`. **H-A2 (mechanism):** Combine BTG metrics correlate with the same metrics measured on in-game route breaks. |
| Required variables | combine_tracking (WR route drills, gauntlet: x, y, s, dir, time); combine_results (forty, ten_yd_split, three_cone where present, ngs_athleticism_score, height/weight); players (draft pick, UDFA, year); player_play (`separation_at_pass_forward`, `route_ran`, `lined_up_position` WR/SLOT_WR, `team_coverage_man_zone`, `cushion`, `in_motion_at_ball_snap`, `pass_length`, down/distance); game tracking (in-game route paths, `ball_snap`/`pass_forward` events); games (REG filter) |
| Proposed feature engineering | Per-attempt normalization; Savitzky–Golay smoothing; signed tangential acceleration and centripetal acceleration from x/y; break detection (curvature peak plus speed minimum); per break: entry speed, minimum speed, **speed retention ratio**, peak deceleration, braking distance, heading change, turn radius, time to 90% of exit speed; reliability across attempts (ICC); route-drill → game-route mapping (slant↔SLANT, curl/comeback↔HITCH, speed-out↔OUT, post-corner↔CORNER/POST, go/fade↔GO); the same break features on in-game routes |
| Statistical methodology | Player-level outcome: empirically Bayes-shrunk separation over expectation, from a play-level mixed model `separation ~ route_ran + coverage + alignment + cushion + pass_length + motion + (1 | player) + (1 | team)`. Primary test: partial association of the BTG metric with the player random effect, adjusting for the baseline. Route-matched analysis: Combine slant metric vs game slant separation (and similar). Mechanism: correlation of Combine and in-game BTG metrics. Bootstrap CIs; Benjamini–Hochberg across the BTG metric family. |
| Potential ML approaches | Regularized regression (ridge/elastic net) over a small BTG feature set vs the baseline; a GAM for nonlinearity (e.g. diminishing returns of braking); optional gradient boosting only if it beats linear out of sample; clustering of break "styles" (sharp-cut vs round) as an interpretable add-on |
| Validation strategy | Leave-one-draft-class-out; grouped CV by player; the out-of-sample increase in R² over the baseline with a bootstrap CI; stability of the metric across attempts and across drills (does slant-drill retention agree with gauntlet retention?); sensitivity to smoothing window, speed floor and exposure threshold |
| Expected football application | A scouting metric ("Break Speed Retention") on a percentile scale by route family; identifies WRs whose stopwatch numbers undersell their route running (and the reverse); a development target (braking and exit acceleration) measurable in practice tracking; week-to-week, the in-game version can monitor route crispness |
| Potential limitations | Separation also depends on QB timing, scheme and defender quality (opponents untracked); ≈62 WRs is small; Combine route drills are unopposed; the crowded-topic risk on the forum; selection (low-exposure WRs dropped); route mapping is approximate |

**Advantages:** the richest outcome (separation on about 87% of routes, so many observations per
player); route-type matching is possible only with tracking; a clear "drill → game movement →
outcome" chain; an intuitive hero visual. **Disadvantages:** a crowded theme, so differentiation
is essential; separation is a noisy, context-heavy outcome; WR only (TE n ≈ 22).

### Direction B: "First step to pressure" (RQ4 + RQ5)

| Element | Plan |
|---|---|
| Research objective | Measure pass-rusher burst and bend from Combine tracking. Test their transfer to in-game get-off and to pressure generation. |
| Scientific hypothesis | **H-B1:** Combine first-step burst (displacement or velocity at 0.5 s and 1.0 s from motion onset in the 40 and DL drills) predicts in-game `player_get_off` beyond the 10-yd split, weight and NGS score. **H-B2:** get-off and PASS_RUSH_DRILL bend (speed retained through the second bag) jointly predict pressure rate per rush. |
| Required variables | combine_tracking (FORTY_YARD_DASH, PASS_RUSH_DRILL, FRONT_START_WAVE, FOUR_BAG); combine_results (ten_yd_split, forty, weight, NGS); player_play (`blitzing` as the rush flag, `pass_result != ""`, `player_get_off`, `time_to_pressure`, `quick_pressure`, `sack`, `lined_up_position` EDGE/INTERIOR_LINE, `dropback_duration`); games (REG) |
| Proposed feature engineering | Motion-onset detection; burst curve (velocity at fixed times); BTG turn features at the bags using the host-published layout (side inferred from start position; rip vs swim as a covariate); mass-normalized variants |
| Statistical methodology | Mixed model of play-level get-off with a player random effect; player-level shrunk get-off and pressure rates; mediation (Combine burst → get-off → pressure) with bootstrap CIs; models stratified by EDGE vs interior |
| Potential ML approaches | Logistic mixed model for pressure; regularized regression; GAM for the burst effect |
| Validation strategy | Leave-one-class-out; grouped CV; test–retest of drill metrics (two PASS_RUSH_DRILL sides); sensitivity to how dropback duration is handled |
| Expected football application | An "EDGE Burst & Bend" profile for draft boards; a pass-rush development protocol (get-off and bend targets); in-game get-off monitoring week to week |
| Potential limitations | Get-off is already an NGS staple (less novel); pressure is rare and depends on OL and QB; technique labels are missing; interior and edge roles differ |

**Advantages:** the cleanest mechanistic chain (drill → game movement → outcome) using provided,
high-quality columns; good n (≈77). **Disadvantages:** less novel; the strongest signal may simply
reproduce the 10-yd split, which is a real risk of a null "adds nothing" result.

### Direction C: "Beyond the 40: agility for everyone" (RQ2)

| Element | Plan |
|---|---|
| Research objective | Build a standardized, tracking-based multidirectional athleticism score from position drills, which almost every prospect runs. Test whether it (1) agrees with 3-cone/shuttle where both exist and (2) explains NFL outcomes beyond straight-line speed, **including for the 61–65% who skipped the agility tests**. |
| Scientific hypothesis | **H-C1:** BTG metrics from position drills predict 3-cone/shuttle times (convergent validity). **H-C2:** the position-drill agility score adds explanatory power for position-specific NFL outcomes beyond 40/10-yd split and the NGS score, and is not weaker among agility-test opt-outs. |
| Required variables | All COD-containing drills; combine_results (three_cone, short_shuttle, forty, NGS); position-specific outcomes (WR separation, OL pressure allowed, DL get-off/pressure, DB coverage outcomes where usable) |
| Proposed feature engineering | BTG applied to every detected direction change; per-player summaries standardized within drill and position; latent-factor model (PCA or factor analysis) of agility across drills |
| Statistical methodology | Convergent validity (correlation with 3-cone/shuttle, with CIs); multilevel models per position group; a test of whether test-takers and opt-outs differ (selection); hierarchical modeling that pools across positions |
| Potential ML approaches | Factor analysis / PCA, hierarchical Bayesian regression, regularized regression |
| Validation strategy | Leave-one-class-out; agreement with the stopwatch for those who did both drills; consistency of factor structure across years |
| Expected football application | An agility grade for every prospect, including those who skip testing; immediate draft-board value; a common language across positions |
| Potential limitations | Drills differ in length, cues and reactive components, so cross-drill comparability is hard; outcomes differ by position (a diffuse story); harder to keep within 2,000 words |

**Advantages:** high novelty and a strong, verified motivation (the opt-out gap); broad
applicability. **Disadvantages:** diffuse. The hosts explicitly favor narrow scope. Best used as
a **secondary validation section** of Direction A (BTG agrees with 3-cone/shuttle) rather than as
the headline.

### Recommendation
> **Decided 2026-12-16 (user-approved): Direction A is the lead.** See `reports/decisions.md`.

**Lead with Direction A, built on the BTG measurement framework.** Use Direction C's convergent
validity check (BTG vs 3-cone/shuttle, and coverage of opt-outs) as one supporting figure. Keep
Direction B as the **fallback** if Phase 4 shows WR break metrics are unreliable across attempts
or that separation is too noisy.

Decision gate after exploratory analysis (proposed for about Dec 19): proceed with A if
(1) break detection works on ≥90% of WR route-drill attempts, (2) the test–retest ICC of the main
BTG metric is ≥0.5, and (3) shrunk player-level separation has adequate reliability (split-half
r ≥ 0.4 among WRs with ≥100 routes). Otherwise switch to B.

## 9. Proposed next steps (21 days to the deadline)

| Dates | Phase | Work | Output |
|---|---|---|---|
| Dec 16–17 | Setup | Python environment (pandas/polars, numpy, scipy, statsmodels, scikit-learn, matplotlib); convert CSVs to Parquet, preferably **outside OneDrive**; `src/io.py` loader | `data/interim/*.parquet`, environment file |
| Dec 17–19 | Phase 4 EDA | WR route-drill trajectories; drill coordinate frames; glitch filter; drill-name map; signed acceleration; break detection prototype; attempt reliability; separation reliability | `notebooks/02_exploratory_analysis.ipynb`, decision gate |
| Dec 20–23 | Phase 5 features | BTG functions in `src/features/`; validation against forty/3-cone; in-game break detection on WR routes | Feature tables, feature definitions |
| Dec 24–28 | Phases 6–7 | Mixed models, baseline comparisons, route-matched analysis, mediation, leave-one-class-out | `reports/methodology.md`, `reports/model_results.md` |
| Dec 29–Jan 2 | Phases 8–9 | Football interpretation, ≤9 figures, writeup draft (≤2,000 words) | `results/figures/`, `reports/final_writeup.md` |
| Jan 3–5 | Final | Public Kaggle notebook runs end to end; proofreading; rubric self-review | Kaggle notebook |
| **Jan 6** | Submit | **The user submits** (one submission only) before 23:59 UTC | — |
