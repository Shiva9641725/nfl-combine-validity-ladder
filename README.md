# From Combine Drills to NFL Performance: What Player-Tracking Metrics Tell Us

*Defensive line burst in games correlated with quarterback pressure; Combine tracking did not detectably improve NFL
predictions.*

An analysis for the [NFL Big Data Bowl 2027](https://www.kaggle.com/competitions/nfl-big-data-bowl-2027).

![Project cover: burst in NFL games went with pressure (+0.38, exploratory); burst in the Combine drill did not detectably show game burst (+0.10)](results/figures/cover.png)

**In one sentence:** we built movement metrics from the NFL Combine's 10 Hz player tracking and tested
whether each one is run at full effort, is repeatable, agrees with the stopwatch, and predicts
regular-season NFL play beyond what teams already know.

## The question

The Combine now records player tracking as well as stopwatch times: 6,310 drill attempts for the 510
rookies in this data. Which of those tracking numbers should a scout trust? Each metric has to climb four
rungs, which we call the **validity ladder**:

1. **Full effort?** Are faster athletes faster in the drill?
2. **Repeatable?** Does the same player get the same number twice?
3. **Valid?** Does it agree with an established test of the same trait?
4. **Transfers?** Does it predict regular-season play beyond the stopwatch, body weight and draft slot?

## What we found

![Validity ladder: three drill families against four rungs. No family passes all four.](results/figures/fig01_validity_ladder.png)

| Drill family | Main result |
|---|---|
| WR route breaks | Drill speed barely tracks the 40 (ρ = −0.09, n = 97), so the drills look self-paced. Tracking showed no link to NFL separation on the same route (ρ = −0.06, 95% CI −0.19 to 0.08, n = 70). |
| DL first-step burst | Repeatable (0.61 in the pass-rush drill, 0.83 in the 40) and agrees with the 10-yard split. No detectable link to NFL get-off (+8 ms per SD, 95% CI −23 to +39, n = 65). |
| DL/OL drill pace | Agrees with the 3-cone and shuttle (DL ρ = −0.66, OL ρ = −0.36). No detectable link to NFL pressure (DL n = 51, OL n = 53). |
| Follow-up: three kinds of pressure | DL drill pace also showed no detectable link to time to pressure, quick pressure or unblocked pressure (corrected p = 0.76 for each, n = 51; exploratory). |
| Follow-up: whole speed curves (DL) | The 40 speed curve matched a player's own NFL pass-rush curve better than chance (60th percentile, chance 50, corrected p = 0.009, n = 59), but not clearly once stopwatch times, weight, role and draft slot were removed (54th). The pass-rush drill curve did not (50th, n = 76). Exploratory. |
| Follow-up: receivers after the catch | Burst and peak (P98) acceleration in the 40 showed no reliable link to yards after the catch (burst +0.01 yd per SD, 95% CI −0.42 to +0.44, n = 38; exploratory). One of four tests passed, but its outcome was too noisy to trust. |
| Follow-up: DL burst in NFL games | A stable trait (split-half r = 0.76) that goes with pressure (ρ = +0.38, 95% CI +0.12 to +0.59, n = 65; exploratory). Combine drill burst showed no detectable link to it (ρ = +0.10, 95% CI −0.11 to +0.30, n = 76). |

**Limits:** each NFL test has only 38 to 76 players, so we can say that no large, dependable effect
showed up, not that the effect is zero. The test of WR movement in games is inconclusive because its positive control failed. The ladder
framing came after the individual tests, which were pre-registered. The game-burst, three-pressure, receiver and speed-curve follow-ups were added after
the original results were known. All results are associations, not causal
effects.

## Practical applications

When a lineman has no 3-cone or shuttle time, teams can use Combine drill pace as a rough estimate of agility relative to
tested peers. It is more reliable for defensive linemen than for offensive linemen.

Do not treat wide receiver route-drill tracking as evidence of game speed or separation. Drill speed barely tracked sprint
speed, likely because receivers run the drills at a controlled pace. Speed kept through breaks showed no detectable link to
NFL separation on matching routes.

None of the Combine metrics we tested detectably improved predictions of NFL game performance beyond draft slot, weight and
stopwatch times. They are not a validated basis for player valuation or trades. Our samples are small, so modest effects are
still possible.

### Coach's manual

[**Burst: A Coach's Manual (PDF, 7 pages)**](reports/coach_manual.pdf) shows how to test, train and track burst for defensive
linemen, with a page for wide receivers and a blank player record. The main rule for linemen: run four 40s before training
and four after, and trust a change only if it is about 0.4 yd/s or more. Whether the training adds pressure is untested.

Read the full report in [reports/final_writeup.md](reports/final_writeup.md).

## Repository guide

| Path | Contents |
|---|---|
| `src/features/` | Tracking metrics: smoothing, Brake–Turn–Go route breaks, first-step burst, drill pace, linemen's movement in games |
| `src/models/`, `src/viz/`, `src/io.py` | Matched-route tests, figures, data loading |
| `scripts/` | Runnable steps of the analysis |
| `kaggle_notebook/` | Self-contained Kaggle notebook and the script that generates it |
| `results/` | Aggregated results (JSON) and final figures |
| `reports/` | Writeup, methodology with pre-registrations and deviations, hypothesis log, data audit, decisions log, coach's manual |
| `agents/`, `CLAUDE.md`, `CLAUDE-kaggle-nfl.md` | Working instructions for the AI assistant used on this project |

## Reproduce it

You need Python and the competition data. **The data is not in this repository** because its license does not
allow redistribution. Download it from the
[competition page](https://www.kaggle.com/competitions/nfl-big-data-bowl-2027/data) after accepting the rules,
and put the CSVs in `data/raw/`, or set `NFL_DATA_DIR` to their folder.

```
pip install -r requirements.txt
python scripts/build_parquet.py
python scripts/build_features.py
python scripts/run_measurement_checks.py
python scripts/run_h_a3.py
python scripts/run_h_a2.py
python scripts/run_h_b1.py
python scripts/run_direction_c.py
python scripts/run_h_c3.py
python scripts/build_lineman_game.py
python scripts/run_h_d1.py
python scripts/run_h_d1_diagnostics.py
python scripts/run_h_e1.py
python scripts/run_h_e1_diagnostics.py
python scripts/run_h_f1.py
python scripts/run_h_f1_diagnostics.py
python scripts/run_h_g1.py
python scripts/run_h_g1_diagnostics.py
python scripts/run_coach_benchmarks.py
python scripts/build_coach_manual.py
python scripts/make_figures.py
```

Random seeds are fixed. Alternatively, import `kaggle_notebook/combine-tracking-validity-ladder.ipynb` into
Kaggle, attach the competition data and run all cells.

## License

Code: [Apache-2.0](LICENSE). The competition data is licensed separately (CC BY-NC 4.0) and is not included.
This project is not affiliated with or endorsed by the NFL or Kaggle.
