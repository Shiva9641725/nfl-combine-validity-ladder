# NFL Big Data Bowl 2027: Project Guide for Claude

Competition: https://www.kaggle.com/competitions/nfl-big-data-bowl-2027
Theme: **Combine to NFL performance.** Find non-obvious, actionable links between 10 Hz NFL
Scouting Combine sensor tracking and later regular-season NFL game performance.

This is an **analytics hackathon**, not a leaderboard competition. There is no metric to
optimize. NFL team analytics staff judge a written report. Every piece of work here should
make that report better.

---

## 1. Key facts (checked against the competition pages on 2026-12-16)

| Item | Value |
|---|---|
| Final submission deadline | **January 6, 2027, 11:59 PM UTC** |
| Judging | Jan 7 – Jan 25, 2027; results expected Jan 26, 2027 |
| Deliverable | A Kaggle **Writeup** (markdown, embedded visuals) **plus an attached public Kaggle Notebook** |
| Submissions | **One per team** (hackathon rule). Teams can have at most 5 members. |
| Length limits | **≤ 2,000 words** and **< 10 tables/figures** (going over can be penalized) |
| Tracks | Open ($45k) and University ($45k, undergraduates only). Finalists present at the 2027 Combine for a $10k grand prize. |
| Data license | CC BY-NC 4.0. **Do not redistribute the data** (see §3). |
| Winner license | Open source (OSI-approved, allows commercial use) |

### Pass/fail gates (a writeup that fails either one is not scored)
1. The writeup **explicitly links Combine sensor tracking** to **regular-season NFL game performance**.
   Combine stopwatch results alone are not enough: the tracking data must be used.
2. The writeup has readable markdown, embedded visuals, and an attached **public** Kaggle Notebook.

### Scoring rubric (each 0–10, weighted)
- **Football (30%)**: Could teams use it week to week? Does it handle what makes football
  data complex (position, scheme, role, opportunity)? Are the ideas new?
- **Data Science (30%)**: Is it correct? Is every claim backed by data? Are the models suitable
  for the data? Is the approach innovative?
- **Writeup (20%)**: Is it well written and easy to follow? Is the motivation clearly defined?
- **Data Visualization (20%)**: Are the charts accessible, accurate and innovative?

The hosts recommend going narrow: **one drill, one position group, or one movement trait**
done well, not a survey of every prospect in every drill.

---

## 2. Data (9 CSVs, about 2.3 GB, 510 rookies drafted or signed 2023–2025)

| File | Grain | Notes |
|---|---|---|
| `players.csv` | 1 row per player | `nfl_id` (primary key), position, college, draft round/pick (null = UDFA) |
| `combine_results.csv` | player × draft_year | Measurements, 40/10-yd split, vertical, broad, 3-cone, shuttle, bench, NGS scores. Opt-outs are null. |
| `combine_tracking.csv` | 10 Hz frame | 6,310 drill attempts. Keys: `event_id`, `nfl_id`, `drill_type`, `drill_name`, `attempt`. Columns x, y, s, a, dis, dir. **No `o` (orientation).** Has `entity_type` PLAYER/BALL. |
| `player_career_successes.csv` | 1 row per player | Career snaps (off/def/ST), games active/started, All-Pro, Pro Bowl |
| `player_play.csv` | player × play (316k rows) | NGS and play-by-play outcomes: separation, pressure, get-off, YAC, EPA, coverage, and more |
| `games.csv` | 1 row per game | 1,002 games. `season_type` is REG or POST. |
| `game_tracking_{2023,2024,2025}.csv` | 10 Hz frame | **Rookie-cohort players only**, with `o`, `dir` and `event` tags (ball_snap, pass_forward, and so on) |

### Data gotchas to check before relying on them
- **Game tracking has only the 510 cohort players, not all 22 on the field.** You cannot
  compute defender distance or matchups from it directly. Use the per-play NGS fields in
  `player_play.csv` (`separation_at_pass_forward`, `pressure_allowed`, `player_get_off`, and so on).
- **"Regular season" is the target.** Filter with `games.season_type == 'REG'`. Also check whether
  the tracking files include preseason game_ids that are missing from `games.csv`
  (the data page's example id `2024080952` has an August date), and drop those.
- `player_career_successes` snap counts **include playoffs**. Rebuild regular-season exposure
  from `player_play` if you need it.
- `play_direction` is left or right. **Standardize game coordinates** so offense always moves
  the same way before computing any directional feature.
- Combine coordinates are on a 0–120 × 0–53.3 frame, but drill layouts vary. Normalize each
  attempt (origin at the start position, rotate to the drill's main axis) before comparing attempts.
- `combine_position` and `nfl_position` and `lined_up_position` can disagree. Choose one
  deliberately and say which one in the writeup.
- Known column typo: `visitor_team_win_probility_added`.
- Many skill drills are position-specific, so not every player appears in every drill.
  Report the n for every analysis.

---

## 3. Hard rules for working in this repo

- **Never upload, publish or commit competition data.** Keep raw CSVs out of git (`data/` is
  gitignored) and out of artifacts, gists and any public place. Aggregated results and charts
  are fine. Raw rows are not. The rules prohibit redistribution.
- **No private code sharing outside the team.** Code may only be shared publicly on Kaggle.
- External data is allowed if it is public, free and equally accessible to everyone. Record
  the source of any external data in `reports/external_data.md`.
- Use only open-source dependencies with OSI licenses that allow commercial use (the winner
  license requires it).
- The final notebook must **run end to end on Kaggle** with the competition dataset attached,
  using input paths under `/kaggle/input/nfl-big-data-bowl-2027/`.
- Do not submit on Kaggle on the user's behalf. **There is only one submission**, so the user
  submits it.

---

## 4. Analytical standards (this is where Data Science points are won or lost)

The cohort is small (510 players, split across ~15 positions and 3 draft classes). Treat every
finding with care:

1. **Control for draft capital and opportunity.** Higher picks get more snaps. A combine trait
   that predicts snaps may just be predicting where the player was drafted. Always show that a
   tracking metric adds signal **beyond** `draft_overall_pick` (or round) and **beyond**
   traditional drill times. "Adds context to the stopwatch" is the central story.
2. **Handle survivorship and selection.** Players with few or no snaps have no performance
   data. Model exposure explicitly (rate stats with minimum-snap thresholds, empirical-Bayes
   shrinkage, or hurdle models). Never silently drop low-snap players without saying so.
3. **Compare within position.** Never pool OL and WR movement without normalizing.
4. **Avoid overfitting and the garden of forking paths.** With many features and a small n:
   hold out a draft class (e.g. fit on 2023–24, check on 2025) or use grouped cross-validation
   by player. Correct for multiple comparisons, or say clearly which tests were exploratory.
5. **Report uncertainty.** Give confidence or credible intervals and effect sizes, not just
   p-values. Prefer simple, interpretable models (mixed effects, regularized regression, GAMs)
   over black boxes, unless a black box is clearly better and is explained.
6. **Make it football-actionable.** Every metric needs a plain-English definition a scout
   would understand (for example "yards of speed lost entering the break"). Give
   player examples a coach would recognize.
7. **Check physics before trusting a feature.** At 10 Hz, derived jerk and curvature are noisy.
   Smooth first (e.g. a Savitzky–Golay filter) and sanity-check against `s` and `a` from the
   source data.

---

## 5. Project layout (create these as needed)

```
data/raw/            # Kaggle CSVs (gitignored, never published, never overwritten)
data/interim/        # Parquet caches and cleaned/engineered data (gitignored)
src/                 # Reusable code: io.py, features/, models/, viz/
configs/             # Parameter and seed configuration files
notebooks/           # Numbered notebooks: 01_data_audit.ipynb, 02_exploratory_analysis.ipynb ...
results/figures/     # Final figures (PNG/SVG), descriptive lowercase filenames
reports/             # competition_analysis.md, data_audit.md, hypotheses.md, methodology.md,
                     # model_results.md, decisions.md, external_data.md, final_writeup.md
kaggle_notebook/     # Self-contained notebook to publish on Kaggle
```

Store the data under `data/raw/` from the Kaggle CLI:

```powershell
kaggle competitions download -c nfl-big-data-bowl-2027 -p data/raw
```

(Needs `~/.kaggle/kaggle.json` and the competition rules accepted on the website by the user.)

> This folder is inside **OneDrive**. 2.3 GB of CSV plus Parquet caches will sync to the cloud.
> Prefer marking `data/` as "always keep on this device", or keeping data outside OneDrive and
> pointing `NFL_DATA_DIR` at it.

---

## 6. Code conventions

- Python 3.11+. Use **polars** (or pandas with pyarrow) for the large tracking files. Convert
  CSVs to **Parquet** once in `data/interim/` and read from there afterwards.
- Paths come from one place (`src/io.py`). Read `NFL_DATA_DIR` if set, else
  `/kaggle/input/nfl-big-data-bowl-2027/` when running on Kaggle, else `data/raw/`.
  The same code must run locally and on Kaggle.
- Always join on `nfl_id` (and `game_id`, `play_id` for plays). Assert on row counts after
  every join to catch silent fan-out.
- Fix random seeds. Keep feature functions pure (DataFrame in, DataFrame out) so they are easy to test.
- Shell is **Windows PowerShell 5.1**. Use `;` rather than `&&`, and write paths that work
  on both Windows and Linux (`pathlib`).
- Keep exploratory notebooks messy if needed. Move code into `src/` as soon as it is reused.

---

## 7. Visualization conventions (worth 20%)

- At most **9 figures and tables in total** in the writeup. Choose each one to carry an argument.
- Accessible by default: colorblind-safe palettes (e.g. Okabe–Ito), direct labels instead of
  legends where possible, readable font sizes, alt text for every image in the writeup.
- Every chart has a title that states the finding ("Faster deceleration into breaks → +0.4 yd
  separation"), labeled axes with units, and the sample size.
- One innovative visual (for example an animated or small-multiple drill path colored by
  deceleration, linked to that player's game separation) is worth more than many standard plots.
- Export figures at 2× resolution to `results/figures/`.

---

## 8. Writeup structure (≤ 2,000 words)

1. **Hook and motivation** (about 150 words): the scouting question and why stopwatch times miss it.
2. **Data and metric definition**: what is measured from combine tracking, in plain English plus one equation.
3. **Linking to the NFL** (the pass/fail gate): the regular-season outcome, the controls, the model.
4. **Results**: effect sizes with uncertainty, out-of-sample check, player examples.
5. **How teams use it**: draft board, a development program for each position, week-to-week use.
6. **Limitations and next steps.**
7. **Appendix**: link to the public notebook. Keep code out of the main text.

Keep a running word count. Check it with `scripts/wordcount.py reports/final_writeup.md`
(create the script if it does not exist; exclude code blocks and the appendix as appropriate).

---

## 9. How Claude should work here

- **Deadline-aware.** As of 2026-12-16 there are about 3 weeks left. Prefer finishing one strong,
  narrow analysis over starting new directions. Raise scope concerns early.
- Keep a short **decisions log** in `reports/decisions.md` (date, decision, why) for choices such as
  the position group, the target metric and the controls.
- Before claiming a result, re-run it from cached data and state the n, the effect size and the
  interval. Do not describe a correlation as "predictive" without an out-of-sample check.
- When proposing ideas, rate each one against the four rubric components and the two pass/fail gates.
- When editing the writeup, report the new word count and figure count after every change.
- Suggested milestones:
  1. Data loaded, cached and cleaned. EDA of drills × positions with coverage counts.
  2. Pick the focus (position group + drill + NFL outcome). Record it in the decisions log.
  3. Build the combine tracking metric and validate it against stopwatch times.
  4. Link it to regular-season outcomes with controls and an out-of-sample check.
  5. Final figures, writeup draft, public Kaggle notebook.
  6. Final review against the rubric, then the user submits **before Jan 6, 2027, 23:59 UTC**.
