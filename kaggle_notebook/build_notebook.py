"""Assemble the public Kaggle notebook from the repository code.

Usage: python kaggle_notebook/build_notebook.py
Output: kaggle_notebook/combine-tracking-validity-ladder.ipynb (no outputs; run it on Kaggle).

The notebook is self-contained. It writes the repository's src/ and scripts/ files verbatim with
%%writefile, so the published code is exactly the code that produced the writeup, then runs the
pipeline end to end on /kaggle/input/nfl-big-data-bowl-2027/.
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "kaggle_notebook" / "combine-tracking-validity-ladder.ipynb"

MODULES = ["src/io.py", "src/features/kinematics.py", "src/features/btg.py", "src/features/combine_btg.py",
           "src/features/game_routes.py", "src/features/burst.py", "src/features/drill_agility.py", "src/features/lineman_game.py",
           "src/features/receiver_burst.py", "src/features/speed_curves.py",
           "src/models/route_transfer.py", "src/viz/figures.py"]
SCRIPTS = ["scripts/build_parquet.py", "scripts/build_features.py", "scripts/run_measurement_checks.py",
           "scripts/run_h_a3.py", "scripts/run_h_a2.py", "scripts/run_h_b1.py", "scripts/run_direction_c.py",
           "scripts/run_h_c3.py", "scripts/build_lineman_game.py", "scripts/run_h_d1.py",
           "scripts/run_h_d1_diagnostics.py", "scripts/run_h_e1.py", "scripts/run_h_e1_diagnostics.py",
           "scripts/run_coach_benchmarks.py", "scripts/run_h_f1.py", "scripts/run_h_f1_diagnostics.py",
           "scripts/run_h_g1.py", "scripts/run_h_g1_diagnostics.py", "scripts/run_h_h1.py",
           "scripts/build_coach_manual.py", "scripts/make_figures.py"]

cells: list[dict] = []


def md(text: str) -> None:
    cells.append({"cell_type": "markdown", "metadata": {}, "source": text.strip("\n").splitlines(keepends=True)})


def code(text: str, hide: bool = False) -> None:
    meta = {"_kg_hide-input": True, "jupyter": {"source_hidden": True}} if hide else {}
    cells.append({"cell_type": "code", "metadata": meta, "execution_count": None, "outputs": [],
                  "source": text.strip("\n").splitlines(keepends=True)})


def writefile(rel: str) -> None:
    body = (ROOT / rel).read_text(encoding="utf-8")
    code(f"%%writefile {rel}\n{body}", hide=True)


md("""
# The Validity Ladder: Can Combine Tracking Predict Future NFL Game Performance?

**NFL Big Data Bowl 2027: companion notebook to the writeup "From Combine Drills to NFL Performance: What Player-Tracking Metrics Tell Us".**

The writeup tests 10 Hz Combine tracking against a four-rung **validity ladder**:

1. **Full effort?** Does drill speed track the 40?
2. **Repeatable?** Does the same player get the same number twice?
3. **Valid?** Does it agree with the stopwatch test of the same trait?
4. **Transfers?** Does it predict regular-season NFL play beyond the 40, weight and draft slot?

Three drill families are tested: WR route breaks (Brake–Turn–Go), DL first-step burst, and big-man
drill pace.

**What this notebook does.** It reruns everything from the raw competition files:

- the Parquet cache;
- the engineered features;
- the measurement checks;
- the seven original pre-registered Combine → NFL tests;
- the follow-up on linemen's movement in games;
- the follow-up on three kinds of defensive-line pressure;
- the follow-up on receivers' burst and yards after the catch;
- the follow-up on linemen's whole speed curves, Combine against games;
- a comparison with stepwise regression and tier segmentation (in this notebook only);
- the numbers behind the coach's manual;
- the seven figures.

Every number in the writeup is printed here, and a ledger at the end lists them in one place.

**Reproducibility notes**

- All analysis code lives in `src/` and `scripts/`. It is written out verbatim below (collapsed cells),
  so this notebook runs exactly the code behind the writeup.
- Seeds are fixed (2027).
- The pre-registrations, with the date each was frozen, are in the project's research log.
  Each test section below says what was fixed in advance.
- Only aggregates are printed. The converted data is cached in a temporary folder and is not part of this
  notebook's output.
- Runtime: usually 10 to 20 minutes on a Kaggle CPU session. The
  longest steps are the CSV → Parquet conversion, the in-game break extraction and the lineman plays.
- Two independent runs from the raw CSVs reproduce every number in `results/*.json` exactly.
""")

md("## 0. Setup")
code("""
import os, sys, subprocess, importlib.metadata as md_
from pathlib import Path

# Work in /kaggle/working on Kaggle; elsewhere, in the current folder.
WORK = Path("/kaggle/working") if Path("/kaggle/working").exists() else Path.cwd()
os.chdir(WORK)
if WORK == Path("/kaggle/working"):
    # Cache converted competition data outside the notebook output, so it is never published with it.
    os.environ["NFL_INTERIM_DIR"] = "/tmp/nfl_interim"
for d in ["src/features", "src/models", "src/viz", "scripts", "results/figures", "reports"]:
    Path(d).mkdir(parents=True, exist_ok=True)
for pkg in ["src", "src/features", "src/models", "src/viz"]:
    Path(pkg, "__init__.py").touch()
sys.path[:0] = [str(WORK), str(WORK / "scripts")]

# The code was developed with polars 1.x/2.x APIs. Upgrade only if the image is older.
from packaging.version import Version
if Version(md_.version("polars")) < Version("1.20"):
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "polars>=1.20"], check=True)

for p in ["polars", "pandas", "numpy", "scipy", "statsmodels", "matplotlib"]:
    print(f"{p:12s} {md_.version(p)}")
print("working dir:", WORK)
""")

md("""
## 1. Library code (written out verbatim; expand to read)

| Module | Contents |
|---|---|
| `src/io.py` | Data paths and typed loaders. Finds the competition files under `/kaggle/input`, reads `NA`/empty as null, and caches everything as Parquet. |
| `src/features/kinematics.py` | Savitzky–Golay smoothing (0.5 s, quadratic) of x/y at 10 Hz. Gives speed, along-path acceleration $a_\\parallel = (\\mathbf v\\cdot\\mathbf a)/\\lVert\\mathbf v\\rVert$, and centripetal acceleration. |
| `src/features/btg.py`, `combine_btg.py` | **Brake–Turn–Go** break detection: turn first, then the speed minimum, two-pass at the drill's designed break depth. |
| `src/features/game_routes.py` | In-game routes, standardized to one direction and cut from the snap to the throw. |
| `src/features/burst.py` | DL first-step burst: speed 1.0 s after first reaching 1 yd/s. |
| `src/features/drill_agility.py` | Drill pace (path length / active time) and change-of-direction features for every drill. |
| `src/features/lineman_game.py` | Linemen's movement on every regular-season play: top speed, and burst on pass rushes. |
| `src/features/receiver_burst.py` | Receivers' burst and 98th-percentile (P98) acceleration, in the Combine and on NFL routes up to the throw. |
| `src/features/speed_curves.py` | Linemen's speed over the first 1.5 s after they start moving, in the Combine and on NFL pass rushes. |
| `src/models/route_transfer.py` | Route-matched transfer statistics: empirical-Bayes shrinkage, exact permutation tests, bootstrap. |
| `src/viz/figures.py` | The seven writeup figures (Okabe–Ito palette, checked for colour blindness). |
""")
for m in MODULES:
    writefile(m)

md("""
### Analysis scripts (written out verbatim; expand to read)
Each script runs one pre-registered analysis and saves only aggregates to `results/*.json`.
""")
for s in SCRIPTS:
    writefile(s)

md("""
## 2. Data: CSV → typed Parquet cache

- All 9 competition CSVs are read with explicit types and checked against the row counts from our data
  audit.
- Regular season only, applied downstream: `games.season_type == 'REG'`.
- Raw files are never modified.
""")
code("%run scripts/build_parquet.py")

md("""
## 3. Engineered features from 10 Hz tracking

- **WR Brake–Turn–Go metrics** for every route-drill attempt.
- **In-game breaks** on OUT, HITCH (curl/comeback), IN and CORNER routes.
- **DL first-step burst** in the 40 and the pass-rush drill.
- **Drill pace** for every drill attempt.
""")
code("%run scripts/build_features.py")

md("""
## 4. Rungs 1–3: measurement checks

These checks were set before any NFL outcome was examined:

- **Detection rates.** How often each detector finds the event it looks for.
- **Derived speed vs the provided `s`.** A check of the smoothing and differentiation pipeline.
- **WR cross-drill consistency** (Cronbach's α) and repeat-attempt agreement.
- **DL burst reliability** and agreement with the 10-yard split.
- **Drill pace vs the stopwatch.**
- **Outcome split-half reliabilities**, so we know the NFL targets are measurable at all.
""")
code("%run scripts/run_measurement_checks.py")

md("""
## 5. Pre-registered tests

Every test below was written down (model, controls, sample rules, one-sided direction, multiple-testing
rule) before its outcome association was computed. Nulls are reported as run.

### 5.1 H-A3: does WR break speed retention carry to separation on the *same* route type?

**Design.** Each receiver is their own control. Their drill metric for a route family is correlated with their
empirical-Bayes-shrunk separation over expected on the matching NFL route. That matched correlation is
compared with the mismatched pairings, using an exact permutation test over route bijections.
""")
code("%run scripts/run_h_a3.py")

md("""
### 5.2 H-A2: does Combine break movement show up in game break movement?

**Design.** The same matching, comparing movement with movement. **Positive control:** entry speed must
transfer for the primary result to be interpreted.
""")
code("%run scripts/run_h_a2.py")

md("""
### 5.3 H-B1: does DL first-step burst predict get-off beyond the stopwatch, weight and draft slot?

**Model.** Get-off over expected (alignment- and dropback-adjusted, empirical-Bayes shrunk) is regressed
on burst plus the baseline: 10-yd split, weight, log pick, undrafted flag, EDGE share and class. HC3
standard errors.

**Out-of-sample check.** Leave one draft class out.
""")
code("%run scripts/run_h_b1.py")

md("""
### 5.4 H-C1 / H-C2: is drill pace a real agility measure, including for players who skipped testing?

- **H-C1 (convergent validity):** Spearman correlation of drill pace with the 3-cone/shuttle time, by
  position, plus a partial correlation controlling for the 40 and weight.
- **H-C2 (selection):** do players who opted out of agility testing move differently in drills?
""")
code("%run scripts/run_direction_c.py")

md("""
### 5.5 H-C3: does big-man drill pace predict NFL pressure?

Two co-primary tests, Holm-corrected:

- **DL:** pressure rate over expected.
- **OL:** pressure-allowed rate over expected.

Rates are beta-binomial shrunk, with controls for the 40, weight, draft slot and class.
""")
code("%run scripts/run_h_c3.py")

md("""
### 5.6 H-D1 (follow-up): do linemen move in games the way they move in Combine drills?

**Added after the results above were known.** The measures, the three main tests and the decision rules were
written down before any lineman game movement was measured.

- **Game burst (DL):** speed 1.0 s after first reaching 1 yd/s, on pass rushes, relative to the same alignment.
- **Game top speed (DL, OL):** 90th percentile of peak speed per play, relative to the same alignment and play type.
- **Gates:** split-half reliability of at least 0.4, and a positive control (the 40 must track game top speed).
- **Main tests:** three Spearman correlations, Holm-corrected. The link from game movement to pressure was
  planned as exploratory.
""")
code("%run scripts/build_lineman_game.py")
code("%run scripts/run_h_d1.py")
md("""
The checks below were chosen **after** seeing the pressure link. They ask whether weight, role or draft slot explains
it, and whether it holds when burst and pressure come from different games.
""")
code("%run scripts/run_h_d1_diagnostics.py")

md("""
### 5.7 H-E1 (exploratory follow-up): does the pressure result change with the kind of pressure?

**Not pre-registered.** Requested after the results above were known. Definitions were written down before any association
was computed. Same players, model, controls and held-out check as H-C3, with three other outcomes:

- **Time to pressure:** average seconds, on rushes with a pressure only, so it uses the normal shrinkage from H-B1.
- **Quick-pressure rate:** pressures under 2.5 s per rush. Nine pressures have no flag; all took 2.6 s or more, so they
  count as not quick.
- **Unblocked-pressure rate:** very rare (243 in 27,354 rushes). Rushes with no flag had no pressure and count as none.

The code first checks that it reproduces the original pressure results. Holm correction covers the three new tests.
""")
code("%run scripts/run_h_e1.py")
md("""
The check below was chosen **after** seeing the results. The unblocked-pressure score mostly reflects whether a player
lines up on the edge, so its high held-out R² is not real predictive power. It disappears without shrinkage.
""")
code("%run scripts/run_h_e1_diagnostics.py")

md("""
### 5.8 H-F1 (exploratory follow-up): do receivers' burst and P98 acceleration go with yards after the catch?

**Not pre-registered.** Requested after the results above were known. The method was written down before any association with
yards after the catch (YAC) was computed.

- **Combine scores (tracked 40):** burst, and P98 acceleration (the 98th percentile of along-path acceleration in a run).
- **NFL outcomes:** YAC per catch, and YAC over expected. Players with at least 20 regular-season catches.
- **Tests:** two scores by two outcomes, Holm-corrected, with the same model and held-out check as H-C3.
- **Rule set in advance:** if an outcome's split-half r is below 0.4, a null means "too noisy to tell".
""")
code("%run scripts/run_h_f1.py")
md("""
**One test passed, and we do not trust it.** P98 acceleration passed against YAC over expected, but that outcome does not repeat
(split-half r = 0.05) and shrinkage left almost no difference between players. The checks below were chosen **after** seeing
this. Within the same Combine year, the link disappears. They also show that average burst scores differ between Combine years.
""")
code("%run scripts/run_h_f1_diagnostics.py")

md("""
### 5.9 H-G1 (exploratory follow-up): does the whole speed curve say more than burst?

**Not pre-registered.** Requested after the results above were known. The method was written down before any curve score was computed.

- **Curves:** speed at 0.1 to 1.5 s after first reaching 1 yd/s, in the 40, the pass-rush drill and NFL pass rushes.
- **Movement signatures:** the two main patterns of difference between players (functional principal components).
- **Combine against games:** is a player's Combine curve closer to their own game curve than to other players' curves? Chance is
  the 50th percentile.
- **Six main tests,** Holm-corrected. Scores are interpreted only if their reliability is at least 0.4.
""")
code("%run scripts/run_h_g1.py")
md("""
The checks below were chosen **after** seeing the result. The 40 curve matched better than chance, so they ask whether that survives
once stopwatch times, weight, role and draft slot are removed (not clearly), and whether one draft class drives it (no).
""")
code("%run scripts/run_h_g1_diagnostics.py")

md("""
### 5.10 H-H1 (exploratory comparison): would stepwise regression or tier segmentation change the answer?

**Not pre-registered, and not in the writeup.** Requested after every other result was known.

- **Stepwise regression:** known factors (40, 10-yard split, weight, draft slot) and tracking metrics compete. The best one enters
  while p < 0.05, and any whose p rises above 0.10 is dropped. Missing values are filled with the training median.
- **Fair test:** the choice is repeated from scratch on two draft classes and scored on the third. It is also repeated on 1,000
  shuffled outcomes, because stepwise selection finds patterns in random data.
- **Tier segmentation:** players are split into thirds on each metric, and the average NFL result is compared. The 24 Combine
  comparisons are Holm-corrected together.
""")
code("%run scripts/run_h_h1.py")
md("""
**The main answer does not change.** Stepwise picked no Combine tracking metric for pressure, pressure allowed, separation or yards
after the catch. On shuffled outcomes it still picked a tracking metric 9% to 30% of the time, so a single pick is weak evidence.

**One lead, not a finding.** Linemen who braked harder before changing direction in drills had more burst in games. This was the only
Combine tier comparison to pass. The link shrinks once weight and role are removed, is no longer clear once draft slot and the 40
are also removed, and drill braking showed no clear link to pressure. It needs a new draft class.

**Low game burst looks like the warning sign.** The bottom third had clearly less pressure than expected, while the middle and top
thirds were about equal. Burst and pressure come from the same games here.
""")

md("""
### 5.11 Numbers behind the coach's manual

How much must a burst score change before a coach can trust it? This uses players who ran the same drill twice at the same
Combine. The smallest change to trust is 1.96 x sqrt(2) x (noise in one rep) / sqrt(reps averaged), which assumes the
noise in each rep is independent. Tests weeks apart may vary more.

The manual is on GitHub: [Burst: A Coach's Manual (PDF)](https://github.com/Shiva9641725/nfl-combine-validity-ladder/blob/main/reports/coach_manual.pdf).
The last line below rebuilds it as `reports/coach_manual.html` from these results.
""")
code("""
%run scripts/run_coach_benchmarks.py
%run scripts/build_coach_manual.py
""")

md("""
## 6. Figures

Built from the cached features and the `results/*.json` files written above. Nothing is typed in except
labels. Figure 3 (drill speed vs the 40) is an **exploratory** check and is labelled as one.
""")
code("""
%run scripts/make_figures.py
from IPython.display import Image, display
for f in sorted(Path("results/figures").glob("fig0*.png")):
    print(f.name); display(Image(filename=str(f), width=1100))
""")

md("""
## 7. Results ledger

Every headline number in the writeup, read back from the result files this notebook just wrote. Rows marked \"Notebook only\" are extra
comparisons that are not in the writeup.
""")
code("""
import json, pandas as pd
R = {p.stem: json.loads(p.read_text()) for p in Path("results").glob("*.json")}
mc, a3, a2, b1, c, c3, r1, d1, d1x, e1, f1, cb, g1, g1x, h1 = (R[k] for k in ["measurement_checks", "h_a3_results", "h_a2_results", "h_b1_results",
                                            "direction_c_results", "h_c3_results", "rung1_full_effort",
                                            "h_d1_results", "h_d1_diagnostics", "h_e1_results",
                                            "h_f1_results", "coach_benchmarks", "h_g1_results", "h_g1_diagnostics", "h_h1_results"])
ci = lambda v, k=1: f"[{v[0]*k:+.2f}, {v[1]*k:+.2f}]"
rows = [
    ("1 Full effort", "WR route-drill top speed vs 40 (exploratory)", f"ρ = {r1['wr_route_vmax']['rho']:+.2f} {ci(r1['wr_route_vmax']['ci'])}", r1['wr_route_vmax']['n']),
    ("1 Full effort", "WR NFL top speed vs 40 (exploratory)", f"ρ = {r1['wr_game_speed']['rho']:+.2f} {ci(r1['wr_game_speed']['ci'])}", r1['wr_game_speed']['n']),
    ("1 Full effort", "DL pass-rush-drill top speed vs 40 (exploratory)", f"ρ = {r1['prd_vmax_DL']['rho']:+.2f} {ci(r1['prd_vmax_DL']['ci'])}", r1['prd_vmax_DL']['n']),
    ("2 Repeatable", "WR break retention, cross-drill α", f"{mc['wr']['cross_drill_alpha_speed_retention']:.2f} {ci(mc['wr']['alpha_ci'])}", mc['wr']['alpha_players_all_5_drills']),
    ("2 Repeatable", "DL burst two-attempt reliability (drill / 40)", f"{mc['dl']['v_1s_reliability']['PASS_RUSH_DRILL']['two_attempt_mean']:.2f} / {mc['dl']['v_1s_reliability']['FORTY_YARD_DASH']['two_attempt_mean']:.2f}", mc['dl']['v_1s_reliability']['PASS_RUSH_DRILL']['players']),
    ("2 Repeatable", "Drill-pace composite reliability (DL / OL)", f"{mc['drills']['pace_composite_reliability']['DL']['spearman_brown']:.2f} / {mc['drills']['pace_composite_reliability']['OL']['spearman_brown']:.2f}", ""),
    ("3 Valid", "Drill pace vs 3-cone/shuttle (H-C1)", f"ρ = {c['H_C1_primary']['rho']:+.2f} {ci(c['H_C1_primary']['ci'])}", c['H_C1_primary']['n']),
    ("3 Valid", "  DL / OL", f"ρ = {c['H_C1_per_position']['DL']['rho']:+.2f} / {c['H_C1_per_position']['OL']['rho']:+.2f}", f"{c['H_C1_per_position']['DL']['n']} / {c['H_C1_per_position']['OL']['n']}"),
    ("3 Valid", "Opt-outs vs testers, drill pace SMD (H-C2)", f"{c['H_C2_smd']['pace_c']['smd_tested_minus_optout']:+.2f} {ci(c['H_C2_smd']['pace_c']['ci'])}", f"{c['H_C2_smd']['pace_c']['n_tested']} / {c['H_C2_smd']['pace_c']['n_optout']}"),
    ("4 Transfers", "H-A3 matched ρ, retention → same-route separation", f"{a3['primary']['mean_matched']:+.2f} {ci(a3['primary']['matched_ci'])}; p = {a3['primary']['p_perm_one_sided']:.3f}", a3['primary']['players']),
    ("4 Transfers", "H-A2 matched ρ, retention → game retention", f"{a2['primary']['mean_matched']:+.2f} {ci(a2['primary']['ci'])}; p = {a2['primary']['p_perm_one_sided']:.3f}", a2['primary']['players']),
    ("4 Transfers", "H-A2 positive control, entry speed", f"{a2['positive_control']['mean_matched']:+.2f} {ci(a2['positive_control']['ci'])}", a2['positive_control']['players']),
    ("4 Transfers", "H-B1 burst → get-off (ms per SD)", f"{b1['primary']['beta_per_sd']*1000:+.1f} [{b1['primary']['ci'][0]*1000:+.0f}, {b1['primary']['ci'][1]*1000:+.0f}]; p = {b1['primary']['p_one_sided']:.2f}; LOCO ΔR² {b1['primary_loco']['delta']:+.2f}", b1['primary']['n']),
    ("4 Transfers", "H-C3 DL pace → pressure (pp per SD)", f"{c3['primary']['DL']['beta_pct_points_per_sd']:+.2f} {ci(c3['primary']['DL']['ci'])}; Holm p = {c3['primary']['DL']['p_holm']:.2f}", c3['primary']['DL']['n']),
    ("4 Transfers", "H-C3 OL pace → pressure allowed (pp per SD)", f"{c3['primary']['OL']['beta_pct_points_per_sd']:+.2f} {ci(c3['primary']['OL']['ci'])}; Holm p = {c3['primary']['OL']['p_holm']:.2f}", c3['primary']['OL']['n']),
    ("Follow-up", "H-D1 DL game burst, split-half r", f"{d1['reliability']['DL_game_burst']['r']:.2f}", d1['reliability']['DL_game_burst']['players']),
    ("Follow-up", "H-D1 DL drill burst → game burst", f"ρ = {d1['primary']['DL_burst']['rho']:+.2f} {ci(d1['primary']['DL_burst']['ci'])}; Holm p = {d1['primary']['DL_burst']['p_holm']:.2f}", d1['primary']['DL_burst']['n']),
    ("Follow-up", "H-D1 positive control, 40 vs game top speed (DL / OL): failed", f"ρ = {d1['positive_control']['DL']['rho']:+.2f} / {d1['positive_control']['OL']['rho']:+.2f}", f"{d1['positive_control']['DL']['n']} / {d1['positive_control']['OL']['n']}"),
    ("Follow-up", "DL game burst → pressure (exploratory)", f"ρ = {d1['exploratory_outcome']['DL game burst vs pressure']['rho']:+.2f} {ci(d1['exploratory_outcome']['DL game burst vs pressure']['ci'])}", d1['exploratory_outcome']['DL game burst vs pressure']['n']),
    ("Follow-up", "  controlling for weight, EDGE share, draft slot", f"ρ = {d1x['burst_vs_pressure_partial']['rho']:+.2f} {ci(d1x['burst_vs_pressure_partial']['ci'])}", d1x['burst_vs_pressure_partial']['n']),
    ("Follow-up", "  burst and pressure from different games (two ways)", " / ".join(f"{s['rho']:+.2f} {ci(s['ci'])}" for s in d1x['split_games'].values()), d1x['split_games']['burst_odd_vs_pressure_even']['n']),
    *[("Follow-up", f"H-E1 DL pace → {label} (exploratory)", f"{s['beta_per_sd']:+.3f} [{s['ci'][0]:+.3f}, {s['ci'][1]:+.3f}] {s['unit']} per SD; Holm p = {s['p_holm_3']:.2f}", s['n'])
      for label, s in ((lab, e1['pace'][k]['primary']) for k, lab in (("time", "time to pressure"), ("quick", "quick-pressure rate"), ("unblocked", "unblocked-pressure rate")))],
    *[("Follow-up", f"H-F1 WR {label} (exploratory)", f"{f1['primary'][k]['yards_per_sd']:+.2f} yd per SD {ci(f1['primary'][k]['ci'])}; Holm p = {f1['primary'][k]['p_holm']:.2f}", f1['primary'][k]['n'])
      for k, label in (("burst -> yac", "40 burst → YAC per catch"), ("p98 -> yac", "40 P98 acceleration → YAC per catch"),
                       ("burst -> yacoe", "40 burst → YAC over expected (outcome too noisy)"), ("p98 -> yacoe", "40 P98 → YAC over expected (outcome too noisy; not trusted)"))],
    *[("Follow-up", f"H-G1 {label} curve → own NFL curve, percentile (chance 50)", f"{s['mean_percentile']:.1f} [{s['ci'][0]:.1f}, {s['ci'][1]:.1f}]; {plabel} = {s.get('p_holm', s['p_one_sided']):.3f}", s['n'])
      for label, s, plabel in (("DL 40", g1['primary']['f40 whole curve'], "Holm p"), ("DL 40, known factors removed", g1x['f40 without everything teams know'], "p"), ("DL pass-rush drill", g1['primary']['prd whole curve'], "Holm p"))],
    *[("Notebook only", f"H-H1 stepwise, {k}: picked {', '.join(s['picked']) or 'nothing'}", f"R² {s['r2_same_players']:.2f} same players; {s['r2_new_class']:+.2f} new class", s['n']) for k, s in h1['stepwise'].items()],
    *[("Notebook only", f"H-H1 tiers, {lab}: top minus bottom third", f"{s['top_minus_bottom']:+.2f} {ci(s['ci'])}; {plab} = {s.get('p_holm', s['p_two_sided']):.3f}", s['n'])
      for lab, s, plab in (("DL drill braking → game burst (yd/s)", h1['tiers']['DL game burst (yd/s)']['drill braking'], "Holm p"),
                           ("DL game burst → pressure (pct points)", h1['tiers']['DL pressure, with GAME burst allowed in']['GAME burst'], "p"))],
    ("Manual", "DL 40 burst: smallest change to trust, 4 reps each time (yd/s)", f"{cb['combine']['forty']['retest']['mdc95_by_reps']['4']:.2f}", cb['combine']['forty']['retest']['players']),
]
pd.set_option("display.max_colwidth", 120)
display(pd.DataFrame(rows, columns=["Rung", "Quantity", "Estimate [95% CI]", "n"]))
""")

code("""
# Keep only code, aggregated results and PNG figures in the published output.
for f in Path("results/figures").glob("*.svg"):
    f.unlink()
if WORK == Path("/kaggle/working"):
    data_files = [str(f) for ext in ("*.csv", "*.parquet") for f in WORK.rglob(ext)]
    assert not data_files, f"competition data found in the output folder: {data_files}"
print("output files:", sorted(str(f.relative_to(WORK)) for d in ("results", "reports") for f in Path(WORK, d).rglob("*") if f.is_file()))
""")

md("""
## 8. Takeaways

- **WR route drills look self-paced:** drill speed barely tracks the 40. Their tracking shows no link to separation.
  The game-movement test is inconclusive, because its positive control failed.
- **DL burst is repeatable and agrees with the stopwatch,** but adds nothing to get-off once weight and
  draft slot are known.
- **Big-man drill pace is a valid agility measure.** It gives a rough estimate for linemen who skip the
  3-cone and shuttle, but shows no detectable link to NFL pressure.
- **No Combine measure predicts early-career pressure out of sample,** whether from tracking or the
  stopwatch.
- **Follow-up: burst in games goes with pressure** for defensive linemen (exploratory), but burst in the Combine
  pass-rush drill does not show who has it.
- **Follow-up: the kind of pressure does not change the result.** Drill pace showed no detectable link to time to
  pressure, quick pressure or unblocked pressure (exploratory).
- **Follow-up: receivers after the catch.** Burst and P98 acceleration in the 40 showed no reliable link to yards after the
  catch (exploratory).
- **Follow-up: whole speed curves.** The 40 curve matched a lineman's own game curve better than chance, but not clearly once
  known factors were removed. The pass-rush drill curve did not match (exploratory).
- **Comparison: stepwise regression and tiers** gave the same main answer (exploratory). Drill braking and game burst is a lead to
  test on a new draft class, not a finding.
- **For coaches:** track a lineman's burst against their own past scores. With four 40s each time, trust a change only if it is
  about 0.4 yd/s or more. Whether training burst adds pressure is untested.
- **For teams:** none of these metrics is a validated reason to raise or lower a player's draft, trade or roster value.

### Practical applications

When a lineman has no 3-cone or shuttle time, teams can use Combine drill pace as a rough estimate of agility relative to
tested peers. It is more reliable for defensive linemen than for offensive linemen.

Do not treat wide receiver route-drill tracking as evidence of game speed or separation. Drill speed barely tracked sprint
speed, likely because receivers run the drills at a controlled pace. Speed kept through breaks showed no detectable link to
NFL separation on matching routes.

None of the Combine metrics we tested detectably improved predictions of NFL game performance beyond draft slot, weight and
stopwatch times. They are not a validated basis for player valuation or trades. Our samples are small, so modest effects are
still possible.

All results are observational associations. The full discussion and limitations are in the writeup.

*Code licence: Apache-2.0. Data: competition data under CC BY-NC 4.0, not redistributed here.*
""")

nb = {"cells": cells, "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
                                   "language_info": {"name": "python"}},
      "nbformat": 4, "nbformat_minor": 5}
for i, c in enumerate(nb["cells"]):
    c["id"] = f"cell-{i:03d}"
OUT.write_text(json.dumps(nb, indent=1, ensure_ascii=False), encoding="utf-8")
print(f"wrote {OUT.relative_to(ROOT)}: {len(cells)} cells")
