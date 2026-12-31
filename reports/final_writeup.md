# From Combine Drills to NFL Performance: What Player-Tracking Metrics Tell Us

*Defensive line burst in games correlated with quarterback pressure; Combine tracking did not detectably improve NFL predictions.*

<!-- Every number comes from results/*.json or reports/methodology.md. -->

**Bottom line:** Do not raise or lower a player's draft, trade or roster value based on the Combine tracking metrics we
tested. None detectably improved predictions of NFL performance beyond known factors such as draft slot, weight and
stopwatch times. One limited use holds up: a rough agility estimate for linemen who skip testing.

## 1. The scouting question

The Combine now records player tracking ten times per second, not just stopwatch times. This cohort has 6,310 drill
attempts from 510 rookies, and 287 of them (56%) skipped both the 3-cone and the shuttle. Which of those traces should
a scout trust?

We built tracking metrics for three drill families: wide receiver route breaks, defensive line first-step burst, and
lineman drill pace. Each metric then had to pass four questions:

1. **Full effort?** Are faster athletes faster in the drill?
2. **Repeatable?** Does the same player get the same number twice?
3. **Valid?** Does it agree with an established test of the same trait?
4. **Transfers?** Does it predict regular-season NFL play *beyond* the stopwatch, weight and draft slot?

We call this the **validity ladder**. Figure 1 shows where each drill family stops.

![Validity ladder: a 3-by-4 grid of drill families against the four rungs. WR route drills fail rungs 1 and 2, rung 3 was not reached, and they fail rung 4. DL burst passes rungs 1 to 3 and fails rung 4. Big-man drill pace passes rungs 1 and 3, is partial on rung 2 (DL only) and fails rung 4. Each cell shows the deciding statistic.](../results/figures/fig01_validity_ladder.png)

*Figure 1. Where each drill family stops. None passed the last check: improving predictions of future
regular-season NFL game performance. Burst measured in games was more promising (Figure 6).*

## 2. What we measured

We smoothed each player's 10 Hz `x`, `y` path (Savitzky–Golay filter, 0.5 s window, quadratic), then calculated speed
and acceleration from it. Our speeds matched the provider's `s` to within 1%.

The key quantity is **along-path acceleration**, which shows a player speeding up or, when negative, braking:

$$a_{\parallel}(t) = \frac{\mathbf{v}(t)\cdot\mathbf{a}(t)}{\lVert \mathbf{v}(t) \rVert}$$

We used three metrics a scout can read:

- **Brake–Turn–Go (WR):** splits each route break into braking, turning and re-acceleration (Figure 2). **Speed
  retention** is the slowest speed in the break divided by entry speed: how much speed the receiver keeps through the cut.
- **First-step burst (DL):** speed 1.0 s after the player first reaches 1 yd/s. Recordings start with the player already
  moving, so we could not time the move out of the stance.
- **Drill pace (all positions):** path length divided by active time, averaged over a player's position drills and
  compared within the same drill, year and position.

![Two panels for one curl-route rep. Left: the path, colored from vermillion (braking) through grey to blue (accelerating), with entry, slowest and exit points marked. Right: speed over time with the braking phase shaded vermillion and re-acceleration shaded blue. Entry 7.0 yd/s, slowest 1.9 yd/s, retention 0.27.](../results/figures/fig02_brake_turn_go_anatomy.png)

*Figure 2. Brake–Turn–Go on one typical curl rep. Breaks were detected on 92% of WR attempts.*

## 3. How we linked the Combine to the NFL

We wrote down each Combine-to-NFL test before computing its result: the model, the sample rules and the expected
direction. NFL outcomes came from regular-season games only (`season_type == 'REG'`), using game tracking and
`player_play.csv`. The design handles three football problems:

- **Position.** Every test stays inside one position group.
- **Opportunity.** We set minimum play counts, and pulled small-sample results toward the group average (empirical Bayes).
- **What teams already know.** Lineman models control for draft slot, weight and the relevant stopwatch time. We
  checked them by fitting two draft classes and predicting the third. The WR separation test compares each receiver with
  themselves across routes, which cancels out draft slot, quarterback and overall talent.

| Family | NFL outcome (regular season) | Players | Controls | Design |
|---|---|---|---|---|
| WR route breaks | Separation at the throw on the *same* route type (out, curl/comeback, in, corner) | 70 | Each player is their own control | Matched-vs-mismatched route contrast; exact permutation test |
| WR route breaks | Speed retention on 6,743 game breaks | 66 | Positive control: entry speed | Matched route correlation |
| DL burst | Get-off over expected (alignment- and dropback-adjusted) | 65 | 10-yd split, weight, draft pick, class, EDGE share | OLS, HC3 |
| DL / OL pace | Pressure rate over expected / pressure allowed over expected | 51 / 53 | 40, weight, draft pick, class | OLS, HC3; Holm across the two groups |

*Table 1. The seven original pre-registered estimates, including the positive control. The NFL outcomes were stable
between odd and even plays: separation 0.90, get-off 0.93, DL pressure 0.74, OL pressure allowed 0.61. We dropped slants because
receivers do not slow down in that drill.*

## 4. Results

### 4.1 Receivers do not show their speed in route drills; linemen do

Receivers' top speed in route drills barely tracked the 40 (ρ = −0.09, n = 97), but their top speed in NFL games did
(ρ = −0.45, n = 75). Defensive linemen were the opposite: their
pass-rush-drill speed closely tracked the 40 (ρ = −0.72, n = 94).

![Dot-and-interval chart of the Spearman correlation between drill speed and 40-yard time for eight measures. DL and OL measures are between −0.39 and −0.72 with intervals clear of zero. DB, WR and TE drill measures are near −0.1 with intervals crossing zero. WR top speed in NFL games is −0.45.](../results/figures/fig03_full_effort_by_position.png)

*Figure 3. Exploratory check: drill speed against the 40, with 95% intervals (used throughout).*

**A trait measured below full speed may describe how a receiver runs a drill, not how they run a route against
coverage.** The WR tests fit that reading:

- **Not consistent:** Speed kept through breaks varied across a receiver's five route drills (Cronbach's α = 0.30,
  interval −0.08 to 0.51).
- **No detectable link to separation:** Drill breaks were no more related to NFL separation on the matching
  route (ρ = −0.06, interval −0.19 to 0.08) than on other routes (p = 0.63).
- **Game movement was inconclusive:** Drill and game speed retention showed no link (ρ = −0.05, p = 0.78), but our
  check also failed: drill entry speed did not track game entry speed (ρ = 0.01, interval −0.14 to 0.16). Break detection in games
  was also patchy, from 73% on outs to 29% on curls and comebacks.

### 4.2 Lineman drills measure real athletic ability

**DL burst** was repeatable (0.61 in the pass-rush drill, 0.83 in the 40) and agreed with the 10-yard split
(ρ = −0.34 and −0.49).

**Drill pace** went with quicker 3-cone and shuttle times (ρ = −0.35, interval −0.47 to −0.22, 223 testers). The link
was strongest for DL (ρ = −0.66), then OL (ρ = −0.36). Across positions, pace did not improve predictions of agility
times once the 40 and weight were known (ΔR² = 0.000).

![Five scatter panels of drill pace (SD) against 3-cone/shuttle time (SD, quicker upward), one per position. DL (n = 51) shows a strong positive trend, ρ = −0.66; OL (n = 73) a moderate one, ρ = −0.36; DB, WR and TE show weak trends with intervals crossing zero.](../results/figures/fig04_drill_pace_vs_agility_tests.png)

*Figure 4. Drill pace against agility times, by position. Quicker times are plotted upward.*

**Players who skipped agility testing moved like those who tested** (standardized difference +0.05, interval −0.13 to
0.23). Among those who skipped, 18 DL and 21 OL also have no 40.

### 4.3 No Combine metric improved predictions of future regular-season NFL game performance

![Forest plot of seven standardized Combine-to-NFL effects with 95% intervals, all crossing zero (point estimates between −0.12 and +0.05). Reference row: drill pace with agility times, +0.35 [+0.22, +0.47].](../results/figures/fig05_combine_to_nfl_effects.png)

*Figure 5. The seven estimates from Table 1. Positive means better Combine movement went with a better NFL result.
Every NFL interval includes zero.*

Effects are for one standard deviation more of the Combine metric.

- **DL burst and get-off:** No detectable link (get-off 8 ms slower, interval 23 ms faster to 39 ms slower, n = 65). Adding burst made
  predictions for a new class worse (ΔR² = −0.14).
- **Drill pace and pressure:** No detectable link for DL (+0.12 points of pressure rate, interval −0.53 to
  +0.76, n = 51) or OL (+0.13 points of pressure allowed, interval −0.25 to +0.51, n = 53).
- **Other kinds of pressure:** DL drill pace gave the same result for time to pressure, quick pressure and unblocked
  pressure (exploratory, n = 51).
- **Yards after the catch:** Receivers' burst and peak acceleration in the 40 showed no reliable link
  (exploratory, n = 38). One of four tests passed, but its outcome was too noisy to trust.
- **Known factors did no better:** The 40, weight and draft slot did not predict pressure in a new class either (R² ≤ 0).

### 4.4 Follow-up: burst in games goes with pressure

After seeing these results, we added one analysis of 132,819 regular-season lineman plays, again writing the method
down first. **Game burst** uses the drill definition on NFL pass rushes, compared with players in the same alignment. It
was a stable trait (split-half r = 0.76).

![Two scatter panels of defensive linemen. Left: Combine drill burst against NFL game burst, nearly flat, ρ = +0.10. Right: NFL game burst against pressure over expected, rising, ρ = +0.38.](../results/figures/fig06_dl_game_burst_and_pressure.png)

*Figure 6. Drill burst did not show who had game burst (left), but game burst went with pressure (right, exploratory). Each
dot is one defensive lineman.*

- **Drill burst and game burst:** No detectable link (ρ = +0.10, interval −0.11 to +0.30, corrected p = 0.59,
  n = 76).
- **Game burst and pressure:** A link (ρ = +0.38, interval +0.12 to +0.59, n = 65). It held after controlling for weight,
  edge or interior role, and draft slot (+0.47). With burst and pressure taken from different games, one check was clear
  (+0.46) and the other uncertain (+0.23, interval −0.05 to +0.48).
- **Drill pace and game top speed:** Inconclusive for DL and OL, because the 40 did not track game top speed either.

### 4.5 Follow-up: does the whole speed curve say more?

We then compared whole speed curves over the first 1.5 s: each lineman's Combine reps against their own NFL pass rushes
(exploratory).

![Speed curves for the fastest and slowest thirds in the 40: 7.9 against 6.9 yd/s at 1.5 s, but 3.2 against 3.1 in games. Match to own game curve: 40, 60%; after known factors, 54%; drill, 50%.](../results/figures/fig07_dl_speed_curves.png)

*Figure 7. Linemen faster in the 40 stayed only slightly faster in games (left, middle). The two curves
matched only modestly (right).*

- **Movement signatures:** Two patterns covered 98% of the differences between players. Most (85%) was being
  faster throughout, which burst already captures. The other, fast start against late build, was stable in games but
  showed no detectable link to pressure.
- **Combine against games:** On average, the 40 curve was closer to a player's own game curve than to 60% of other players'
  (chance 50%, corrected p = 0.009, n = 59). The pass-rush drill curve was at chance (50%, n = 76).
- **Beyond what teams know:** Without stopwatch times, weight, role and draft slot, the match fell
  to 54% (interval 47% to 62%).

## 5. Practical applications

When a lineman has no 3-cone or shuttle time, teams can use Combine drill pace as a rough estimate of agility relative to
tested peers. It is more reliable for defensive linemen than for offensive linemen.

Do not treat wide receiver route-drill tracking as evidence of game speed or separation. Drill speed barely tracked sprint
speed, likely because receivers run the drills at a controlled pace. Speed kept through breaks showed no detectable link to
NFL separation on matching routes.

None of the Combine metrics we tested detectably improved predictions of NFL game performance beyond draft slot, weight and
stopwatch times. They are not a validated basis for player valuation or trades. Our samples are small, so modest effects are
still possible.

### Coach's manual

Our [seven-page manual](https://github.com/Shiva9641725/nfl-combine-validity-ladder/blob/main/reports/coach_manual.pdf)
shows coaches how to test, train and track burst. With four 40s before and after training, trust a lineman's change only
at about 0.4 yd/s or more. Whether the training adds pressure is untested.

### Evidence that supports action

- **Linemen missing agility times:** 67 DL and 48 OL here skipped both tests. When stopwatch times exist, rely on those.
- **New metrics:** Require all four checks before one enters a player-value model.

### Evidence that supports caution

- **Defensive line game burst:** Treat its link with pressure (section 4.4) as a lead to test, not a basis for pricing a
  trade.

## 6. Limitations and what they mean for decisions

- **Small samples:** NFL tests had 38–76 players and could miss modest effects (standardized effects below roughly
  0.25–0.35). Players with few snaps were excluded, so do not extend the results to them.
- **Observational data:** These are associations. They do not show that training a drill trait would improve play. We did not study trades directly.
- **Inconclusive receiver test:** The comparison of drill and game movement failed its own validity check, so it supports
  no conclusion either way.
- **Timing of analyses:** The original NFL tests were pre-registered. The ladder, the game-burst analysis and the extra pressure, receiver and speed-curve tests came after those results.
- **What the data cannot show:** Recordings began mid-motion, missing true stance-to-move quickness. Full effort is
  inferred from speed, not observed.

**Next steps:** Repeat the checks and the game-burst analysis on the 2026 class, and test one full-speed rep per receiver
route if a future Combine records them.

## Appendix

- Public Kaggle notebook: [The Validity Ladder: Combine Tracking to NFL](https://www.kaggle.com/code/shivamohajerani/the-validity-ladder-combine-tracking-to-nfl).
