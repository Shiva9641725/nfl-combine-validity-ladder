# The Validity Ladder: Which Combine Tracking Signals Carry to the NFL?

*A four-rung validity ladder for 10 Hz Combine tracking, tested on three drill families and 510 rookies*

<!-- Every number comes from results/*.json or reports/methodology.md. -->

## 1. The scouting question

The Combine now records 10 Hz player tracking, not just stopwatch times: 6,310 drill attempts for the 510
rookies in this cohort. That includes the 56% (287) who skipped both the 3-cone and the shuttle. It is
tempting to mine those traces for "hidden" athletic traits. But which of them should a scout trust?

**What we built:** movement metrics from Combine tracking for three drill families (wide receiver route
breaks, defensive line first-step burst, and lineman drill pace), and a four-question checklist that
each metric must pass before it earns a place on a draft board:

1. **Full effort?** Is the drill run hard enough that faster athletes are faster in it?
2. **Repeatable?** Does the same player get the same number twice?
3. **Valid?** Does it agree with an established test of the same trait?
4. **Transfers?** Does it predict regular-season NFL play *beyond* what teams already know (the
   stopwatch, body weight and draft slot)?

We call this the **validity ladder**. Figure 1 shows where each drill family stops.

![Validity ladder: a 3-by-4 grid of drill families against the four rungs. WR route drills fail rungs 1 and 2, rung 3 was not reached, and they fail rung 4. DL burst passes rungs 1 to 3 and fails rung 4. Big-man drill pace passes rungs 1 and 3, is partial on rung 2 (DL only) and fails rung 4. Each cell shows the deciding statistic.](../results/figures/fig01_validity_ladder.png)

*Figure 1. No Combine tracking signal climbed all four rungs. Each cell's text gives the statistic that
decided it; the icon and label, not only the color, give the verdict.*

**The short answer:** lineman drills hold up as measurement. Faster linemen are faster in them, and drill
pace agrees with the agility stopwatch. WR route-drill tracking fails at the first rung. And no tracking
metric we tested added detectable NFL signal beyond what teams already know.

## 2. Data and metric definitions

We used Combine tracking (`x`, `y` at 10 Hz) and regular-season games only (`season_type == 'REG'`).
Game tracking and `player_play.csv` supplied the outcomes. Every Combine attempt was smoothed with a
Savitzky–Golay filter (0.5 s window, quadratic). Speed and acceleration were differentiated from the
smoothed path. Derived speed matched the provider's `s` to within 1%.

The core quantity is **along-path acceleration**, the part of acceleration that speeds a player up
or slows them down:

$$a_{\parallel}(t) = \frac{\mathbf{v}(t)\cdot\mathbf{a}(t)}{\lVert \mathbf{v}(t) \rVert}$$

Negative values are braking. From it we built three scout-readable metrics:

- **Brake–Turn–Go (WR):** each route break is split into braking, turning and re-acceleration
  (Figure 2). **Speed retention** is the slowest speed in the break divided by entry speed: "how much
  speed the receiver keeps through the cut."
- **First-step burst (DL):** speed 1.0 s after the player first reaches 1 yd/s. Combine recordings
  start with the player already moving, so this onset anchor replaces a stance-to-move time.
- **Drill pace (DL/OL and others):** path length divided by active time, averaged over a player's
  position drills and standardized within drill × year × position. It means "how fast the player
  gets through the drills."

![Two panels for one curl-route rep. Left: the path, colored from vermillion (braking) through grey to blue (accelerating), with entry, slowest and exit points marked. Right: speed over time with the braking phase shaded vermillion and re-acceleration shaded blue. Entry 7.0 yd/s, slowest 1.9 yd/s, retention 0.27.](../results/figures/fig02_brake_turn_go_anatomy.png)

*Figure 2. Brake–Turn–Go on one curl rep (a median-retention attempt). The break is found from the
turn first, then from the speed minimum around it. Detection succeeded on 92% of WR attempts.*

## 3. Linking Combine tracking to the NFL

We wrote down each Combine-to-NFL test (model, sample rules, expected direction) before computing its
result. The design handles three football problems:

- **Position.** Every test stays inside one position group.
- **Opportunity.** We set minimum-exposure thresholds, and shrink each player's outcome toward the group
  average when they have few plays (empirical Bayes).
- **What teams already know.** The lineman models control for draft slot, weight and the relevant
  stopwatch time, and are checked out of sample: fit on two draft classes, predict the third. The WR
  separation test instead compares each receiver with themselves across routes, which cancels draft
  slot, quarterback and overall talent.

| Family | NFL outcome (regular season) | Players | Controls | Design |
|---|---|---|---|---|
| WR route breaks | Separation at the throw on the *same* route type (out, curl/comeback, in, corner) | 70 | Each player is their own control | Matched-vs-mismatched route contrast; exact permutation test |
| WR route breaks | Speed retention on 6,743 game breaks | 66 | Positive control: entry speed | Matched route correlation |
| DL burst | Get-off over expected (alignment- and dropback-adjusted) | 65 | 10-yd split, weight, draft pick, class, EDGE share | OLS, HC3 |
| DL / OL pace | Pressure rate over expected / pressure allowed over expected | 51 / 53 | 40, weight, draft pick, class | OLS, HC3; Holm across the two groups |

*Table 1. The pre-registered NFL-link tests. Outcome split-half correlations (odd vs even plays):
separation 0.90, get-off 0.93, DL pressure 0.74, OL pressure allowed 0.61. Slants were
planned but dropped: receivers do not slow down in that drill, so the metric has no variance.*

## 4. Results

### 4.1 Rung 1: linemen's drill speed tracks their 40; receivers' does not

Among WRs, top speed in route drills barely tracks the 40 (ρ = −0.09, n = 97). Yet receivers' top speed in
NFL games does (ρ = −0.45, n = 75). The likely explanation is that route drills are run at a controlled,
self-chosen pace. Defensive linemen are the opposite: pass-rush-drill top speed tracks the 40 at
ρ = −0.72 (n = 94; Figure 3).

![Dot-and-interval chart of the Spearman correlation between drill speed and 40-yard time for eight measures. DL and OL measures are between −0.39 and −0.72 with intervals clear of zero. DB, WR and TE drill measures are near −0.1 with intervals crossing zero. WR top speed in NFL games is −0.45.](../results/figures/fig03_full_effort_by_position.png)

*Figure 3. Exploratory check of drill effort: drill speed against the 40, with 95% bootstrap CIs.
Big-man drills reflect sprint speed; skill-position drills do not.*

**A trait measured below full speed may describe how a receiver runs a drill, not how they run a route
against coverage.** The WR tests fit that reading:

- **Repeatability:** break speed retention is not consistent across a receiver's five route drills
  (Cronbach's α = 0.30 [−0.08, 0.51]). Repeat attempts of the same drill agree only moderately
  (r = 0.45, n = 39).
- **Same-route separation:** drill retention on a route is no more related to NFL separation on that
  route than on other routes. Matched ρ = −0.06 [−0.19, 0.08]; contrast p = 0.63.
- **Game movement:** drill retention showed no link to speed retention in game breaks (ρ = −0.05,
  p = 0.78). However, our positive control also failed: drill entry speed did not match game entry speed
  (ρ = 0.01 [−0.14, 0.16]). By our own rule, this test is therefore inconclusive. Break detection in
  games was also patchy, from 73% on outs to 29% on curls and comebacks.

### 4.2 Rungs 2–3: lineman drill tracking measures real athletic ability

**DL first-step burst** is repeatable. Two-attempt reliability is 0.61 in the pass-rush drill and 0.83
in the 40. It agrees with the stopwatch 10-yard split (ρ = −0.34 and −0.49).

**Drill pace** agrees with the 3-cone and shuttle: ρ = −0.35 [−0.47, −0.22] across 223 testers. The
agreement is strongest for linemen: DL ρ = −0.66, OL ρ = −0.36 (Figure 4). Some of it remains after
controlling for the 40 and weight (partial ρ = −0.16, corrected q = 0.016), but it does not improve
out-of-sample prediction of agility times when both are known (ΔR² = 0.000).

![Five scatter panels of drill pace (SD) against 3-cone/shuttle time (SD, quicker upward), one per position. DL (n = 51) shows a strong positive trend, ρ = −0.66; OL (n = 73) a moderate one, ρ = −0.36; DB, WR and TE show weak trends with intervals crossing zero.](../results/figures/fig04_drill_pace_vs_agility_tests.png)

*Figure 4. Position-drill pace against the agility stopwatch, by position. Quicker agility times are
plotted upward, so an upward slope means agreement.*

**Opt-outs move like testers.** The 287 players who skipped both agility tests do not differ in drill pace
(standardized difference +0.05 [−0.13, 0.23]). So for linemen, drill pace is a reasonable **rough agility
estimate when the stopwatch is missing.** It is most useful for the 18 DL and 21 OL who skipped the
agility tests and also have no 40.

### 4.3 Rung 4: no detectable NFL signal beyond what teams already know

Figure 5 puts all seven pre-registered NFL-link estimates, including the positive control, on one scale.
Positive means "better Combine movement, better NFL result."

![Forest plot of seven standardized Combine-to-NFL effects with 95% intervals, all crossing zero (point estimates between −0.12 and +0.05). A separate reference row shows the Combine-only agreement between drill pace and agility times, +0.35 [+0.22, +0.47], clear of zero.](../results/figures/fig05_combine_to_nfl_effects.png)

*Figure 5. Every Combine → NFL interval spans zero. The only clear effect is the Combine-only validity
check (drill pace with agility times), shown for scale.*

- **DL burst → get-off:** +8 ms per SD [−23, +39], where a negative value would mean a faster get-off;
  p = 0.69, n = 65. Adding burst made out-of-sample prediction worse
  (ΔR² = −0.14).
- **Drill pace → pressure:** DL +0.12 percentage points of pressure rate per SD
  [−0.53, +0.76], Holm p = 0.72, n = 51. OL +0.13 pp of pressure allowed [−0.25, +0.51], the wrong
  direction, Holm p = 0.75, n = 53.
- **The baseline does no better.** For pressure, the baseline (40, weight, draft slot) has no
  out-of-sample skill (R² ≤ 0). The stopwatch agility time, added in an exploratory model, was also
  null.

These nulls have limits. With 50–70 players per test, we can say that no large, dependable effect showed
up, not that the effect is zero.

## 5. How teams can use this

1. **A trust checklist for any new tracking metric.** Before a "change-of-direction score" enters a draft
   model, ask the four ladder questions. The first takes minutes: does drill speed track the 40? It
   would have flagged every WR route-drill metric we built.
2. **A rough agility estimate for linemen who skip testing.** 67 DL and 48 OL here had no 3-cone or
   shuttle. Drill pace can rank them against tested peers. Trust it more for DL (ρ = −0.66) than for OL,
   where the metric is noisy (reliability 0.32).
3. **Do not overweight WR route-drill tracking.** Treat it as a look at technique at a controlled pace,
   not as evidence of game speed or separation.
4. **Keep lineman quickness in proportion.** Over one to three NFL seasons, neither tracking nor
   stopwatch quickness showed a detectable link to pressure once draft slot was known.
5. **Change the drill, not just the model.** Asking for one full-speed rep per route would make WR
   route-break tracking worth testing again.

## 6. Limitations

- **Sample.** With 50–70 players per NFL test, only standardized effects of roughly 0.25–0.3 or larger are
  detectable. Players with too few NFL snaps are not in these tests.
- **Game tracking covers the 510 cohort players only.** Separation and pressure therefore come from the
  provided per-play fields, not from reconstructed matchups.
- **Combine recordings start mid-motion.** First-step metrics are anchored at 1 yd/s, so true
  stance-to-move quickness is not observed.
- **The ladder framing came after the tests.** It organizes the results; the individual NFL tests were
  pre-registered. Figure 3 is exploratory, and "full effort" is inferred from speed, not observed.
- **Observational data.** All results are associations, not causal effects.

**What we would do next:** replicate the ladder on the 2026 Combine class, and test full-speed route
reps if a future Combine records them.

## Appendix

- Public Kaggle notebook: [The Validity Ladder: Combine Tracking to NFL](https://www.kaggle.com/code/shivamohajerani/the-validity-ladder-combine-tracking-to-nfl). It rebuilds every figure and result from the competition data.
