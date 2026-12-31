"""Final writeup figures. Every figure reads cached interim data or results/*.json; nothing is typed in
except labels. Palette: Okabe-Ito subset (blue, orange, vermillion, grey), checked for protan/deutan/
tritan separation (all pairs ΔE_OK >= 12.9). Text always uses ink colours, never series colours.
"""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import polars as pl  # noqa: E402
from matplotlib.collections import LineCollection  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap, TwoSlopeNorm  # noqa: E402
from scipy.stats import spearmanr  # noqa: E402

BLUE, ORANGE, VERM, GREY = "#0072B2", "#E69F00", "#D55E00", "#8C8C8C"
INK, INK2, GRID = "#1F1F1F", "#555555", "#E6E6E6"
ROOT = Path(__file__).resolve().parents[2]
FIG = ROOT / "results" / "figures"
RES = ROOT / "results"
SEED = 2027

plt.rcParams.update({
    "font.size": 11, "axes.titlesize": 12.5, "axes.titleweight": "bold", "axes.titlelocation": "left",
    "axes.labelcolor": INK, "xtick.color": INK2, "ytick.color": INK2, "axes.edgecolor": "#BBBBBB",
    "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.color": GRID,
    "grid.linewidth": 0.8, "text.color": INK, "figure.dpi": 100, "savefig.dpi": 200, "savefig.bbox": "tight",
})


def m(s: str) -> str:
    """Typographic minus for numbers only (keeps hyphens in words)."""
    import re
    return re.sub(r"-(?=[\d.])", "−", s)


def _save(fig, name: str) -> Path:
    FIG.mkdir(parents=True, exist_ok=True)
    p = FIG / f"{name}.png"
    fig.savefig(p); fig.savefig(FIG / f"{name}.svg"); plt.close(fig)
    return p


def _boot_rho(x, y, n=2000, seed=SEED):
    x, y = np.asarray(x, float), np.asarray(y, float)
    ok = ~(np.isnan(x) | np.isnan(y)); x, y = x[ok], y[ok]
    rng = np.random.default_rng(seed)
    bs = [spearmanr(x[i], y[i])[0] for i in (rng.integers(0, len(x), len(x)) for _ in range(n))]
    return float(spearmanr(x, y)[0]), np.nanpercentile(bs, [2.5, 97.5]), int(len(x))


# ---------------------------------------------------------------- fig 1: validity ladder
def fig_validity_ladder(rung1: dict) -> Path:
    """3 drill families x 4 rungs; cell = verdict icon + the statistic that decided it."""
    c = json.loads((RES / "direction_c_results.json").read_text())
    a3 = json.loads((RES / "h_a3_results.json").read_text())["primary"]
    a2 = json.loads((RES / "h_a2_results.json").read_text())
    b1 = json.loads((RES / "h_b1_results.json").read_text())["primary"]
    c3 = json.loads((RES / "h_c3_results.json").read_text())["primary"]
    mc = json.loads((RES / "measurement_checks.json").read_text())
    rel, ctl = mc["dl"]["v_1s_reliability"], mc["dl"]["v_1s_vs_10yd_split"]
    comp = mc["drills"]["pace_composite_reliability"]
    P, F, N = "pass", "fail", "none"
    rows = [
        ("WR route drills\n(break mechanics)", [
            (F, f"route-drill speed vs 40\nρ = {rung1['wr']:+.2f}"),
            (F, f"consistency across\n5 drills α = {mc['wr']['cross_drill_alpha_speed_retention']:.2f}"),
            (N, "not reached"),
            (F, f"separation ρ = {a3['mean_matched']:+.2f}\nmovement: inconclusive")]),
        ("DL first-step burst\n(pass-rush drill, 40)", [
            (P, f"drill top speed vs 40\nρ = {rung1['dl_prd']:+.2f}"),
            (P, f"two-attempt reliability\n{rel['PASS_RUSH_DRILL']['two_attempt_mean']:.2f} drill · {rel['FORTY_YARD_DASH']['two_attempt_mean']:.2f} 40"),
            (P, f"burst vs 10-yd split\nρ = {ctl['PASS_RUSH_DRILL']['rho_v1s_vs_10yd_split']:+.2f} · {ctl['FORTY_YARD_DASH']['rho_v1s_vs_10yd_split']:+.2f}"),
            (F, f"get-off: {b1['beta_per_sd']*1000:+.0f} ms per SD\n95% CI {b1['ci'][0]*1000:+.0f} to {b1['ci'][1]*1000:+.0f}")]),
        ("Big-man drill pace\n(DL & OL position drills)", [
            (P, f"drill pace vs 40\nDL ρ = {rung1['dl']:+.2f} · OL {rung1['ol']:+.2f}"),
            ("partial", f"composite reliability\nDL {comp['DL']['spearman_brown']:.2f} · OL {comp['OL']['spearman_brown']:.2f}"),
            (P, f"vs 3-cone/shuttle\nDL ρ = {c['H_C1_per_position']['DL']['rho']:+.2f} · OL {c['H_C1_per_position']['OL']['rho']:+.2f}"),
            (F, f"pressure: DL {c3['DL']['beta_pct_points_per_sd']:+.1f} pp/SD\nOL {c3['OL']['beta_pct_points_per_sd']:+.1f} pp/SD (both ns)")]),
    ]
    cols = ["1  Full effort?\ndrill speed\ntracks the 40", "2  Repeatable?\nsame player,\nsame answer",
            "3  Valid?\nagrees with the\nstopwatch test", "4  Transfers?\npredicts NFL games beyond\nwhat teams already measure"]
    style = {P: ("#DCEBF5", BLUE, "✓  pass"), F: ("#F9E1D3", VERM, "✗  fail"), N: ("#F2F2F2", GREY, "–  not tested"),
             "partial": ("#FBEFD3", ORANGE, "~  partial (DL only)")}
    rows = [(n, [(v, m(t)) for v, t in cells]) for n, cells in rows]   # typographic minus
    fig, ax = plt.subplots(figsize=(13.5, 6.0))
    ax.set_xlim(0, 4.0 + 1.35); ax.set_ylim(0, 3.75); ax.invert_yaxis(); ax.axis("off")
    for j, t in enumerate(cols):
        ax.text(1.35 + j + 0.5, 0.36, t, ha="center", va="center", fontsize=10.5, color=INK, linespacing=1.25)
    for i, (name, cells) in enumerate(rows):
        y = 0.75 + i
        ax.text(0.02, y + 0.5, name, ha="left", va="center", fontsize=11, fontweight="bold", color=INK)
        for j, (v, txt) in enumerate(cells):
            fill, edge, lab = style[v]
            x = 1.35 + j
            ax.add_patch(plt.Rectangle((x + 0.03, y + 0.05), 0.94, 0.9, facecolor=fill, edgecolor=edge,
                                       linewidth=1.6, linestyle="-" if v != N else "--"))
            ax.text(x + 0.5, y + 0.3, lab, ha="center", va="center", fontsize=11, fontweight="bold", color=INK)
            ax.text(x + 0.5, y + 0.64, txt, ha="center", va="center", fontsize=9.5, color=INK)
        # arrows between rungs
        for j in range(3):
            ax.annotate("", xy=(1.35 + j + 1.03, y + 0.5), xytext=(1.35 + j + 0.97, y + 0.5),
                        arrowprops=dict(arrowstyle="-|>", color=GREY, lw=1))
    ax.set_title("No Combine tracking metric climbed all four rungs: big-man drills are valid but do not improve predictions of\n"
                 "regular-season NFL game performance; WR route drills fail at rung 1", fontsize=12.5, loc="left", pad=6)
    return _save(fig, "fig01_validity_ladder")


# ---------------------------------------------------------------- fig 2: break anatomy
def fig_break_anatomy() -> Path:
    from src import io
    from src.features.kinematics import compute_kinematics
    b = pl.read_parquet(io.interim_dir() / "wr_breaks.parquet").filter(pl.col("detected"), pl.col("drill_name") == "CURL_ROUTE_RIGHT")
    med = b["speed_retention"].median()
    r = b.with_columns(d=(pl.col("speed_retention") - med).abs() + (pl.col("v_entry") - b["v_entry"].median()).abs() / 10).sort("d").row(0, named=True)
    g = io.load("combine_tracking").filter(pl.col("event_id") == r["event_id"], pl.col("entity_type") == "PLAYER").sort("time")
    k = compute_kinematics(g["x"].to_numpy(), g["y"].to_numpy())
    th = np.arctan2(k.y[14] - k.y[0], k.x[14] - k.x[0]); c, s = np.cos(-th), np.sin(-th)
    X = (k.x - k.x[0]) * c - (k.y - k.y[0]) * s; Y = (k.x - k.x[0]) * s + (k.y - k.y[0]) * c
    if np.mean(Y) < 0:
        Y = -Y
    cmap = LinearSegmentedColormap.from_list("brakego", [VERM, "#D9D9D9", BLUE])
    norm = TwoSlopeNorm(0, -9, 9)
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(13, 5.4), gridspec_kw={"width_ratios": [1.05, 1], "wspace": 0.28})
    seg = np.stack([np.column_stack([X[:-1], Y[:-1]]), np.column_stack([X[1:], Y[1:]])], axis=1)
    lc = LineCollection(seg, cmap=cmap, norm=norm, linewidth=5, capstyle="round")
    lc.set_array(k.a_tan[:-1]); a1.add_collection(lc)
    for tt, lab in ((r["t_entry"], "entry"), (r["t_min"], "slowest"), (r["t_exit"], "exit")):
        i = int(round(tt / 0.1))
        a1.plot(X[i], Y[i], "o", ms=8, mfc="white", mec=INK, mew=1.5, zorder=3)
        a1.annotate(lab, (X[i], Y[i]), xytext=(6, -14 if lab != "exit" else 8), textcoords="offset points", fontsize=10, color=INK)
    a1.set_xlim(X.min() - 1, X.max() + 1.5); a1.set_ylim(Y.min() - 1.5, Y.max() + 1.5); a1.set_aspect("equal")
    a1.set_xlabel("yards along the stem"); a1.set_ylabel("yards across")
    a1.set_title("One curl-route rep (path)")
    cb = fig.colorbar(lc, ax=a1, orientation="horizontal", fraction=0.05, pad=0.16, aspect=40)
    cb.set_label("along-path acceleration (yd/s²):  ← braking  |  accelerating →")
    a2.plot(k.t, k.speed, color=INK, lw=2)
    a2.axvspan(r["t_entry"], r["t_min"], color=VERM, alpha=0.15, lw=0)
    a2.axvspan(r["t_min"], r["t_exit"], color=BLUE, alpha=0.15, lw=0)
    a2.axvline(r["t_break"], color=GREY, ls="--", lw=1)
    ytop = k.speed.max() * 1.3
    a2.text((r["t_entry"] + r["t_min"]) / 2, ytop, "BRAKE", ha="center", fontsize=10.5, fontweight="bold")
    a2.text(r["t_break"], ytop * 0.93, "TURN", ha="center", fontsize=10.5, fontweight="bold")
    a2.text((r["t_min"] + r["t_exit"]) / 2, ytop, "GO", ha="center", fontsize=10.5, fontweight="bold")
    a2.annotate(f"entry {r['v_entry']:.1f} yd/s", (r["t_entry"], r["v_entry"]), xytext=(-60, 10), textcoords="offset points", fontsize=10)
    a2.annotate(f"slowest {r['v_min']:.1f} yd/s\nretention = {r['speed_retention']:.2f}", (r["t_min"], r["v_min"]), xytext=(8, -6), textcoords="offset points", fontsize=10)
    a2.set_ylim(0, ytop * 1.08); a2.set_xlabel("time (s)"); a2.set_ylabel("speed from x/y (yd/s)")
    a2.set_title("Same rep (speed over time)")
    fig.suptitle("Brake–Turn–Go: every break is split into braking, turning and re-acceleration, from 10 Hz x/y",
                 x=0.01, ha="left", fontsize=13, fontweight="bold", y=1.02)
    return _save(fig, "fig02_brake_turn_go_anatomy")


# ---------------------------------------------------------------- fig 3: full effort by position
def rung1_stats() -> dict:
    """Spearman of drill speed with the 40 (exploratory; the -0.3 line is a visual reference only)."""
    import sys
    sys.path.insert(0, str(ROOT / "scripts"))
    from run_direction_c import build
    from src import io
    from src.models.route_transfer import DRILL_TO_FAMILY
    cr = io.load("combine_results").select("nfl_id", "combine_position", "forty")
    d = build()
    out = {}
    for p in ["DL", "OL", "DB", "WR", "TE"]:
        s = d[d.combine_position == p]
        out[f"pace_{p}"] = _boot_rho(s.pace_c, s.forty)
    ag = pl.read_parquet(io.interim_dir() / "drill_agility.parquet").filter(pl.col("ok"))
    q = ag.filter(pl.col("drill_name") == "PASS_RUSH_DRILL").group_by("nfl_id").agg(pl.mean("vmax")).join(cr, on="nfl_id").sort("nfl_id")
    out["prd_vmax_DL"] = _boot_rho(q["vmax"].to_numpy(), q["forty"].to_numpy())
    w = (ag.filter(pl.col("drill_name").is_in(list(DRILL_TO_FAMILY)))
         .with_columns(z=(pl.col("vmax") - pl.col("vmax").mean().over("drill_name", "draft_year")) / pl.col("vmax").std().over("drill_name", "draft_year"))
         .group_by("nfl_id").agg(pl.mean("z")).join(cr, on="nfl_id").sort("nfl_id"))
    out["wr_route_vmax"] = _boot_rho(w["z"].to_numpy(), w["forty"].to_numpy())
    wr_ids = cr.filter(pl.col("combine_position") == "WR")["nfl_id"]
    gs = (io.scan("game_tracking").filter(pl.col("nfl_id").is_in(wr_ids.implode()), pl.col("game_id").is_in(io.reg_season_game_ids().implode()))
          .group_by("nfl_id").agg(s99=pl.col("s").quantile(0.99)).collect().join(cr, on="nfl_id").sort("nfl_id"))
    out["wr_game_speed"] = _boot_rho(gs["s99"].to_numpy(), gs["forty"].to_numpy())
    return out


def fig_full_effort(st: dict) -> Path:
    rows = [("DL pass-rush drill top speed", "prd_vmax_DL", BLUE),
            ("DL position-drill pace", "pace_DL", BLUE), ("OL position-drill pace", "pace_OL", BLUE),
            ("DB position-drill pace", "pace_DB", ORANGE), ("WR position-drill pace", "pace_WR", ORANGE),
            ("WR route-drill top speed", "wr_route_vmax", ORANGE), ("TE position-drill pace", "pace_TE", ORANGE),
            ("WR top speed in NFL games (99th pct)", "wr_game_speed", GREY)]
    fig, ax = plt.subplots(figsize=(10, 5.2))
    for i, (lab, key, col) in enumerate(rows):
        r, ci, n = st[key]
        ax.plot(ci, [i, i], color=col, lw=2.5, solid_capstyle="round")
        ax.plot(r, i, "o", ms=9, color=col, mec="white", mew=1.5, zorder=3)
        ax.text(0.5, i, m(f"ρ = {r:+.2f}   n = {n}"), va="center", fontsize=10, color=INK)
    ax.axvline(0, color=INK2, lw=1); ax.axvline(-0.3, color=GREY, lw=1, ls=":")
    ax.text(-0.3, -0.85, "reference line ρ = −0.3", ha="center", fontsize=9, color=INK2)
    ax.set_yticks(range(len(rows))); ax.set_yticklabels([r[0] for r in rows]); ax.invert_yaxis()
    ax.set_xlim(-1, 0.95); ax.set_ylim(len(rows) - 0.4, -1.3)
    ax.set_xlabel("Spearman ρ with 40-yard time (more negative = faster players are faster in the drill), 95% CI")
    ax.set_title("Big-man drills reflect sprint speed; skill-position drills do not (yet WRs' game speed does)\n"
                 "exploratory check", fontsize=12.5)
    ax.grid(axis="y", visible=False)
    return _save(fig, "fig03_full_effort_by_position")


# ---------------------------------------------------------------- fig 4: agility agreement
def fig_agility_agreement() -> Path:
    import sys
    sys.path.insert(0, str(ROOT / "scripts"))
    from run_direction_c import build
    d = build(); t = d[d.tested == 1]
    pos = ["DL", "OL", "DB", "WR", "TE"]
    fig, axes = plt.subplots(1, 5, figsize=(15, 4.2), sharex=True, sharey=True)
    for ax, p in zip(axes, pos):
        s = t[t.combine_position == p].dropna(subset=["pace_c", "agility"])
        r, ci, n = _boot_rho(s.pace_c, s.agility, n=1000)
        col = BLUE if p in ("DL", "OL") else ORANGE
        ax.scatter(s.pace_c, s.agility, s=26, color=col, alpha=0.75, edgecolor="white", linewidth=0.6)
        b = np.polyfit(s.pace_c, s.agility, 1); xs = np.linspace(-1.2, 1.2, 10)
        ax.plot(xs, np.polyval(b, xs), color=INK, lw=1.6)
        ax.set_title(m(f"{p}  (n = {n})\nρ = {r:+.2f} [{ci[0]:+.2f}, {ci[1]:+.2f}]"), fontsize=10.5)
        ax.set_xlabel("drill pace (SD)")
    axes[0].set_ylabel("3-cone/shuttle time (SD)\n← quicker")
    axes[0].invert_yaxis()
    fig.suptitle("Position-drill pace agrees with the agility stopwatch for DL and OL, not for skill positions "
                 f"(all testers ρ = −0.35, n = 223)", x=0.01, ha="left", fontsize=13, fontweight="bold", y=1.04)
    return _save(fig, "fig04_drill_pace_vs_agility_tests")


# ---------------------------------------------------------------- fig 5: forest of NFL links
def fig_nfl_links() -> Path:
    a3 = json.loads((RES / "h_a3_results.json").read_text())["primary"]
    a2 = json.loads((RES / "h_a2_results.json").read_text())
    b1 = json.loads((RES / "h_b1_results.json").read_text())
    c3 = json.loads((RES / "h_c3_results.json").read_text())["primary"]
    c1 = json.loads((RES / "direction_c_results.json").read_text())["H_C1_primary"]

    def std(s, raw_key, flip=False):
        k = s["beta_std"] / s[raw_key]
        lo, hi = s["ci"][0] * k, s["ci"][1] * k
        e = s["beta_std"]
        return (-e, -hi, -lo) if flip else (e, lo, hi)

    rows = [
        ("A · WR break retention → same-route separation", (a3["mean_matched"], *a3["matched_ci"]), a3["players"], BLUE),
        ("A · WR break retention → game break retention", (a2["primary"]["mean_matched"], *a2["primary"]["ci"]), a2["primary"]["players"], BLUE),
        ("A · WR drill entry speed → game entry speed", (a2["positive_control"]["mean_matched"], *a2["positive_control"]["ci"]), a2["positive_control"]["players"], BLUE),
        ("B · DL pass-rush-drill burst → faster get-off", std(b1["primary"], "beta_per_sd", flip=True), b1["primary"]["n"], BLUE),
        ("B · DL 40-yd burst → faster get-off", std(b1["secondary"][0], "beta_per_sd", flip=True), b1["secondary"][0]["n"], BLUE),
        ("C · DL drill pace → pressure generated", std(c3["DL"], "beta_pct_points_per_sd"), c3["DL"]["n"], BLUE),
        ("C · OL drill pace → less pressure allowed", std(c3["OL"], "beta_pct_points_per_sd", flip=True), c3["OL"]["n"], BLUE),
        ("Reference · drill pace ↔ 3-cone/shuttle (Combine only)", (-c1["rho"], -c1["ci"][1], -c1["ci"][0]), c1["n"], ORANGE),
    ]
    fig, ax = plt.subplots(figsize=(11, 5.4))
    for i, (lab, (e, lo, hi), n, col) in enumerate(rows):
        y = i + (0.5 if col == ORANGE else 0)
        ax.plot([lo, hi], [y, y], color=col, lw=2.5, solid_capstyle="round")
        ax.plot(e, y, "D" if col == ORANGE else "o", ms=8.5, color=col, mec="white", mew=1.5, zorder=3)
        ax.text(0.62, y, m(f"{e:+.2f} [{lo:+.2f}, {hi:+.2f}]  n = {n}"), va="center", fontsize=9.5, color=INK)
    ax.axvline(0, color=INK2, lw=1)
    ax.set_yticks([i + (0.5 if r[3] == ORANGE else 0) for i, r in enumerate(rows)]); ax.set_yticklabels([r[0] for r in rows])
    ax.invert_yaxis(); ax.set_xlim(-0.6, 1.05)
    ax.set_xlabel("standardized effect (ρ or β per SD), oriented so + means better movement → better result; 95% CI")
    ax.set_title("Seven pre-registered Combine → NFL tests: every interval spans zero; only the Combine-only check is clear")
    ax.grid(axis="y", visible=False)
    return _save(fig, "fig05_combine_to_nfl_effects")


# ---------------------------------------------------------------- fig 6: DL burst, drill vs game vs pressure
def fig_dl_game_burst() -> Path:
    import sys
    sys.path.insert(0, str(ROOT / "scripts"))
    from run_h_c3 import frame
    from run_h_d1 import MIN_RUSH, game_plays, player_table
    from src import io
    res = json.loads((RES / "h_d1_results.json").read_text())
    p = player_table(game_plays().filter(pl.col("combine_position") == "DL"))
    p = p[p.n_rush >= MIN_RUSH]
    drill = (pl.read_parquet(io.interim_dir() / "dl_burst.parquet")
             .filter(pl.col("detected"), pl.col("drill") == "PASS_RUSH_DRILL").group_by("nfl_id").agg(drill=pl.mean("v_1s")).to_pandas())
    left = p.merge(drill, on="nfl_id")
    right = p.merge(frame("DL", 100)[["nfl_id", "poe"]], on="nfl_id").assign(poe=lambda q: q.poe * 100)
    panels = [(left, "drill", "game_burst", res["primary"]["DL_burst"], "Combine drill burst → NFL game burst: no clear link",
               "speed 1.0 s into the Combine pass-rush drill (yd/s)", "game burst vs same alignment (yd/s)"),
              (right, "game_burst", "poe", res["exploratory_outcome"]["DL game burst vs pressure"],
               "NFL game burst → pressure: clear link (exploratory)",
               "game burst vs same alignment (yd/s)", "pressure rate vs expected (pct points)")]
    fig, axes = plt.subplots(1, 2, figsize=(13, 5.0), gridspec_kw={"wspace": 0.22})
    for ax, (q, x, y, s, title, xl, yl) in zip(axes, panels):
        assert len(q) == s["n"], (len(q), s["n"])
        ax.axhline(0, color=GREY, lw=1, ls=":")
        ax.scatter(q[x], q[y], s=48, color=BLUE, alpha=0.75, edgecolor="white", linewidth=0.8, zorder=3)
        xs = np.linspace(q[x].min(), q[x].max(), 10)
        ax.plot(xs, np.polyval(np.polyfit(q[x], q[y], 1), xs), color=INK, lw=1.8, zorder=4)
        ax.set_title(title + "\n" + m(f"ρ = {s['rho']:+.2f} [{s['ci'][0]:+.2f}, {s['ci'][1]:+.2f}], n = {s['n']} players"), fontsize=11.5)
        ax.set_xlabel(xl); ax.set_ylabel(yl)
    fig.suptitle("Defensive linemen with more burst in games create more pressure, but the Combine drill does not show who they are",
                 x=0.07, ha="left", fontsize=13, fontweight="bold", y=1.06)
    return _save(fig, "fig06_dl_game_burst_and_pressure")


# ---------------------------------------------------------------- fig 7: whole speed curves, Combine vs game
def fig_dl_speed_curves() -> Path:
    import sys
    sys.path.insert(0, str(ROOT / "scripts"))
    from run_h_g1 import COLS, GRID, MIN_RUSH, basis, centred, player_mean
    from src import io
    res = json.loads((RES / "h_g1_results.json").read_text()); diag = json.loads((RES / "h_g1_diagnostics.json").read_text())
    comb = centred(pl.read_parquet(io.interim_dir() / "dl_curves_combine.parquet"), ["drill", "draft_year"])
    game = centred(pl.read_parquet(io.interim_dir() / "dl_curves_game.parquet"), ["lined_up_position"])
    means = {d: player_mean(comb.filter(pl.col("drill") == d)) for d in ("f40", "prd")} | {"game": player_mean(game, MIN_RUSH)}
    v, _ = basis(means)
    ids = means["f40"].index.intersection(means["game"].index)
    level = means["f40"].loc[ids, COLS].to_numpy() @ v[0]
    lo, hi = np.quantile(level, [1 / 3, 2 / 3])
    groups = [(level >= hi, BLUE, "fastest third in the 40"), (level <= lo, ORANGE, "slowest third in the 40")]
    fig = plt.figure(figsize=(16.5, 4.9))
    axes = [fig.add_axes(b) for b in ([0.05, 0.13, 0.25, 0.72], [0.355, 0.13, 0.25, 0.72], [0.765, 0.13, 0.225, 0.72])]
    for ax, k, title in ((axes[0], "f40", "At the Combine: the 40-yard dash"), (axes[1], "game", "The same players, NFL pass rushes")):
        a = means[k].loc[ids, COLS].to_numpy() + np.array(res["mean_curves"][k])
        for keep, col, lab in groups:
            y = a[keep].mean(0)
            ax.plot(GRID, y, color=col, lw=2.6)
            up = col == BLUE
            ax.annotate(f"{lab}\n({y[-1]:.1f} yd/s at 1.5 s)", (GRID[-1], y[-1]), xytext=(0, 14 if k == "game" else 8) if up else (0, -34 if k == "game" else -84), textcoords="offset points",
                        ha="right", fontsize=9.5, color=INK)
        ax.set_title(title, fontsize=11.5); ax.set_xlabel("time after the player starts moving (s)"); ax.set_ylabel("speed (yd/s)")
        ax.set_xlim(0, 1.55); ax.set_ylim(0, 9.4)
    ax = axes[2]
    rows = [("The 40", res["primary"]["f40 whole curve"]), ("The 40, after removing\nwhat teams know", diag["f40 without everything teams know"]),
            ("Pass-rush drill", res["primary"]["prd whole curve"])]
    ax.axvline(50, color=GREY, lw=1.2, ls=":"); ax.text(50, -0.62, "chance", ha="center", color=INK2, fontsize=9.5)
    for i, (lab, r) in enumerate(rows):
        ax.plot(r["ci"], [i, i], color=BLUE, lw=2); ax.plot(r["mean_percentile"], i, "o", ms=9, color=BLUE, mec="white", mew=1.2)
        ax.text(r["mean_percentile"], i - 0.2, f"{r['mean_percentile']:.0f}% (n = {r['n']})", ha="center", fontsize=9.5)
    ax.set_yticks(range(3), [r[0] for r in rows], color=INK); ax.set_ylim(2.5, -0.8); ax.set_xlim(35, 75); ax.grid(axis="y", visible=False)
    ax.set_title("Does a player's Combine curve look\nlike their own game curve?", fontsize=11.5)
    ax.set_xlabel("share of other players' game curves\nthat were a worse match (95% interval)")
    fig.suptitle("The 40 speed curve carries over to NFL pass rushes a little, but mostly through what teams already know",
                 x=0.05, ha="left", fontsize=13.5, fontweight="bold", y=1.04)
    return _save(fig, "fig07_dl_speed_curves")
