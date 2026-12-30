# Three kinds of defensive-line pressure: rerun of the original analysis (H-E1)

**Date:** 2026-12-30. **Status: exploratory follow-up, not a preregistered test.** It was requested after the original
results were known and after the writeup was submitted. The definitions were written down before any association was
computed (methodology.md, section 7). The writeup mentions the main result in one sentence (section 4.3).

## Bottom line

- **The original finding holds.** Combine drill pace showed no detectable link to any of the three outcomes, and it did
  not usefully improve predictions for a new draft class.
- **The game-burst link (exploratory) holds best for quick pressure.** It is weaker for time to pressure and not
  detectable for unblocked pressure.
- **Unblocked pressure is a poor outcome in this data.** A typical player has one, and 21 of 65 have none.

## 1. Outcomes and sample

Plays: regular season, not nullified, dropback pass rushes by players listed as DL at the Combine (27,354 rushes).
Players need at least 100 rushes (65 players). The main model needs drill pace, the 40, weight and draft slot (51 players).

| | Original: any pressure | Time to pressure | Quick pressure | Unblocked pressure |
|---|---|---|---|---|
| Definition | `time_to_pressure` is filled in / rushes | Mean `time_to_pressure`, pressures only | `quick_pressure` TRUE / rushes | `unblocked_pressure` TRUE / rushes |
| Unit | rate | seconds | rate | rate |
| Events | 2,703 (9.9%) | 2,703 pressures | 804 (2.9%) | 243 (0.9%) |
| Median events per player | 20 | 20 | 5 | 1 |
| Players with none | 0 | 0 | 5 | 21 |
| Split-half r | 0.74 | 0.34 | 0.72 | 0.58 |
| Split-half sample | 42 players, 200+ rushes | 33 players, 20+ pressures | 42 players, 200+ rushes | 42 players, 200+ rushes |

Split-half values use outcomes before the alignment adjustment, as in the original checks. For unblocked pressure, part of
the 0.58 is therefore just edge players having more of them than interior players (1.4% against 0.2% of rushes).

## 2. Main test: Combine drill pace and each outcome (n = 51)

Per one standard deviation faster pace, controlling for the 40, weight, draft pick, undrafted status and draft class.

| | Original | Time to pressure | Quick rate | Unblocked rate |
|---|---|---|---|---|
| Expected direction | + | − (sooner) | + | + |
| **Estimate** | +0.12 points | −0.015 s | +0.10 points | +0.03 points |
| **95% interval** | −0.53 to +0.76 | −0.076 to +0.046 | −0.20 to +0.40 | −0.08 to +0.15 |
| Standardized estimate | +0.05 | −0.10 | +0.10 | +0.09 |
| One-sided p | 0.36 | 0.31 | 0.25 | 0.28 |
| **Corrected p, three new tests (Holm)** | n/a | 0.76 | 0.76 | 0.76 |
| Corrected p, all five tests (Holm) | 1.00 | 1.00 | 1.00 | 1.00 |
| Test status | Preregistered (its own corrected p = 0.72) | Exploratory | Exploratory | Exploratory |

"Points" are percentage points of pass rushes. The five tests are these three plus the two original ones (DL and OL).

## 3. Model performance and added value

| R² | Original | Time to pressure | Quick rate | Unblocked rate |
|---|---|---|---|---|
| Same data: baseline | 0.220 | 0.234 | 0.189 | 0.595 * |
| Same data: baseline + pace | 0.222 | 0.240 | 0.194 | 0.599 * |
| Held-out draft class: baseline | −0.050 | +0.119 | −0.079 | +0.547 * |
| Held-out draft class: baseline + pace | −0.075 | +0.125 | −0.106 | +0.540 * |
| **Change from adding pace** | **−0.024** | **+0.006** | **−0.026** | **−0.006** |

A negative held-out R² is worse than guessing the average. The +0.006 is far too small to matter, and it disappears
without shrinkage (0.004 to −0.007).

**\* Do not read these as real predictive power.** See section 6.

## 4. By position group (exploratory, small samples)

Edge = at least half of the player's pass rushes came from EDGE. Same model, per one standard deviation of pace.

| | Original | Time to pressure | Quick rate | Unblocked rate |
|---|---|---|---|---|
| **Edge (n = 24)** | +0.42 [−1.11, +1.96] | −0.057 s [−0.161, +0.048] | +0.30 [−0.65, +1.24] | +0.04 [−0.16, +0.23] |
| Held-out change | −0.073 | +0.036 | −0.043 | −0.036 |
| **Interior (n = 27)** | +0.06 [−0.77, +0.89] | −0.004 s [−0.082, +0.075] | +0.08 [−0.25, +0.40] | +0.02 [−0.08, +0.12] |
| Held-out change | −0.026 | −0.010 | −0.128 | −0.257 |

Every interval includes zero. With about 25 players and seven predictors, these models can only detect large effects.

## 5. Burst in games and each outcome (exploratory in the original too, n = 65)

This repeats the Figure 6 result. It uses burst measured **in NFL games**, not at the Combine. Values are Spearman ρ.

| | Original | Time to pressure | Quick rate | Unblocked rate |
|---|---|---|---|---|
| All players | +0.38 [+0.12, +0.59] | −0.24 [−0.46, 0.00] | +0.24 [−0.01, +0.46] | −0.29 [−0.53, −0.04] * |
| Corrected one-sided p (three new, Benjamini-Hochberg) | n/a | 0.039 | 0.039 | 0.99 |
| **With weight, edge share and draft slot controlled** | **+0.47 [+0.25, +0.65]** | **−0.23 [−0.47, 0.00]** | **+0.34 [+0.10, +0.55]** | **+0.14 [−0.12, +0.35]** |
| Edge (n = 33) | +0.52 [+0.19, +0.75] | −0.22 [−0.58, +0.18] | +0.54 [+0.23, +0.75] | +0.18 [−0.19, +0.50] |
| Interior (n = 32) | +0.47 [+0.13, +0.73] | −0.23 [−0.54, +0.13] | +0.07 [−0.28, +0.42] | −0.16 [−0.51, +0.22] |
| Burst from odd games, outcome from even (n = 60) | +0.46 [+0.24, +0.65] | −0.28 [−0.52, −0.01] | +0.35 [+0.11, +0.56] | +0.05 [−0.22, +0.32] |
| The reverse (n = 60) | +0.23 [−0.05, +0.48] | −0.26 [−0.50, 0.00] | +0.29 [+0.02, +0.52] | −0.10 [−0.35, +0.16] |

**Reading:** players with more burst in games also had more quick pressures. This held after the controls and in both
different-games checks. It appears mainly among edge players, but the two groups were not formally compared. For time to
pressure the link points the expected way (more burst, sooner pressure), but the intervals reach zero.
This is an association. It does not show that improving burst would create pressure.

## 6. A problem found: the unblocked score mostly shows alignment

The original method pulls each player's rate toward the average for **all** defensive linemen, then subtracts the rate
expected at his alignment. When events are rare, little of the player's own rate survives, and what is left is mostly his
alignment. For unblocked pressure the score correlates −0.80 with edge share. That explains the starred values above.

I checked this after seeing the results, using two alternatives: no shrinkage, and shrinking (rate minus expected) instead.

| Unblocked rate | As run | No shrinkage | Alignment-safe shrinkage |
|---|---|---|---|
| Correlation with edge share | −0.80 | +0.05 | +0.05 |
| Held-out baseline R² | +0.547 | −0.028 | −0.040 |
| Drill pace, points per SD | +0.03 [−0.08, +0.15] | +0.11 [−0.08, +0.30] | +0.04 [−0.01, +0.09] |
| Game burst ρ | −0.29 [−0.53, −0.04] | +0.18 [−0.08, +0.42] | +0.15 [−0.11, +0.38] |

The apparent accuracy and the negative burst link both vanish. **The original pressure result is not affected by this**: its
correlation with edge share is only −0.16. With alignment-safe shrinkage, pace stays undetected (+0.13 [−0.48, +0.74]) and
game burst stays linked (+0.47 [+0.24, +0.65]). Quick pressure also keeps its conclusions (pace +0.11 [−0.17, +0.39]; game
burst +0.38 [+0.15, +0.56]).

## 7. What had to change, and what did not

**Unchanged:** plays, the 100-rush minimum, predictor, covariates, regression with robust (HC3) errors, one-sided tests,
alignment adjustment, held-out-class check, sensitivity checks and seed. The code reuses the original functions. It first
reproduced 14 saved original values, to within rounding.

**Changed because the outcome required it:**
1. **Time to pressure** is an average in seconds, so the rate shrinkage cannot be used. It uses the project's existing
   normal shrinkage from the get-off analysis, weighted by number of pressures.
2. **Nine pressures have no quick flag.** All have times of 2.6 s or more, so they count as not quick.
3. **Twenty-three rushes have no unblocked flag.** None had a pressure, so they count as no unblocked pressure.
4. **Multiple testing** covers the three new tests, and separately all five.

**Added:** the position-group models, same-data R² and section 6. A guard was added to the interval calculation: with a
200-rush minimum only one undrafted player is left, the model fits that player perfectly, and the robust interval becomes
unstable. The errors are now computed without that player. The estimate does not change, and the saved original interval matches.

**Sensitivity checks:** all pace results stayed undetected without the 40 (n = 65), at 200+ rushes (n = 31), without
shrinkage, with a braking measure instead of pace, with stopwatch agility (n = 26), and for time to pressure with 10+
pressures (n = 39).

## 8. Limits

- **Time to pressure exists only when there was a pressure.** It shows how fast the successes came and ignores the 90% of
  rushes without one. It is also noisy (split-half r = 0.34).
- **Quick means under 2.5 seconds** in the data. It depends on how long the quarterback holds the ball, which we did not model.
- **"Unblocked" may not mean the same thing to everyone.** The data page describes it through "this lineman's gap", but it
  is filled in on pass rushers' rows. We read it as "this rusher was not blocked". It likely reflects play design and
  missed assignments as well as the rusher.
- **The outcomes overlap.** Quick and any pressure correlate 0.79, so these are not independent confirmations.
- **Small sample.** No detectable link is not proof of no link.
- **Missing Combine data:** 14 of the 65 players lack a 40 time and are left out of the main model.
- **Association only.** Scheme, teammates and opponents are not controlled.

**Data that would answer this better:** tracking for all 22 players (to see who was blocked, by whom and how soon), the
assigned blocker and protection call, stunt and blitz labels, and more seasons for unblocked pressures.

## 9. Files

- `scripts/run_h_e1.py` and `results/h_e1_results.json`: main rerun
- `scripts/run_h_e1_diagnostics.py` and `results/h_e1_diagnostics.json`: the alignment check (section 6)
- `reports/methodology.md`, section 7: definitions written before the results
