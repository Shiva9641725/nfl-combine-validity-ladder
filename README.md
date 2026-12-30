# The Validity Ladder: Can Combine Tracking Predict Future NFL Game Performance?

An analysis for the [NFL Big Data Bowl 2027](https://www.kaggle.com/competitions/nfl-big-data-bowl-2027).

![Project card: The Validity Ladder](results/figures/card_1120x560.png)

**In one sentence:** we built movement metrics from the NFL Combine's 10 Hz player tracking and tested
whether each one is run at full effort, is repeatable, agrees with the stopwatch, and predicts
regular-season NFL play beyond what teams already know.

## The question

The Combine now records player tracking as well as stopwatch times: 6,310 drill attempts for the 510
rookies in this data. Which of those tracking numbers should a scout trust? Each metric has to climb four
rungs:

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
| Follow-up: DL burst in NFL games | A stable trait (split-half r = 0.76) that goes with pressure (ρ = +0.38, 95% CI +0.12 to +0.59, n = 65; exploratory). Combine drill burst showed no detectable link to it (ρ = +0.10, 95% CI −0.11 to +0.30, n = 76). |

**Practical use:** a checklist for judging any new tracking metric, and a rough agility estimate for linemen
who skip the 3-cone and shuttle.

**Limits:** each NFL test has only 51 to 76 players, so we can say that no large, dependable effect
showed up, not that the effect is zero. The test of WR movement in games is inconclusive because its positive control failed. The ladder
framing came after the individual tests, which were pre-registered. The game-burst follow-up was added after
the original results were known. All results are associations, not causal
effects.

Read the full report in [reports/final_writeup.md](reports/final_writeup.md).

## Repository guide

| Path | Contents |
|---|---|
| `src/features/` | Tracking metrics: smoothing, Brake–Turn–Go route breaks, first-step burst, drill pace, linemen's movement in games |
| `src/models/`, `src/viz/`, `src/io.py` | Matched-route tests, figures, data loading |
| `scripts/` | Runnable steps of the analysis |
| `kaggle_notebook/` | Self-contained Kaggle notebook and the script that generates it |
| `results/` | Aggregated results (JSON) and final figures |
| `reports/` | Writeup, methodology with pre-registrations and deviations, hypothesis log, data audit, decisions log |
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
python scripts/make_figures.py
```

Random seeds are fixed. Alternatively, import `kaggle_notebook/combine-tracking-validity-ladder.ipynb` into
Kaggle, attach the competition data and run all cells.

## License

Code: [Apache-2.0](LICENSE). The competition data is licensed separately (CC BY-NC 4.0) and is not included.
This project is not affiliated with or endorsed by the NFL or Kaggle.
