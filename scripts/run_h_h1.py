"""Run H-H1: stepwise regression and tier segmentation, compared with the main analysis. Exploratory. Aggregates only.

Not pre-registered: requested after every other result was known. Stepwise selection finds patterns in random data, so every
model is also (a) refitted from scratch on two draft classes and scored on the third, and (b) rerun on shuffled outcomes.
Needs the caches from run_h_f1.py and run_h_g1.py. Output: results/h_h1_results.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import polars as pl
from scipy import stats
from statsmodels.stats.multitest import multipletests

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts"))
from src import io  # noqa: E402
from src.models import route_transfer as rt  # noqa: E402
from run_direction_c import build as build_c  # noqa: E402
from run_h_a3 import load_inputs  # noqa: E402
from run_h_b1 import eb_shrink  # noqa: E402
from run_h_c3 import frame, play_table, poe  # noqa: E402
from run_h_d1 import MIN_RUSH, game_plays, player_table, rho, rounded  # noqa: E402
from run_h_d1_diagnostics import partial  # noqa: E402
from run_h_f1 import MIN_CATCH, catches, outcome  # noqa: E402
from run_h_g1 import COLS, basis, centred, player_mean  # noqa: E402

SEED, P_IN, P_OUT, N_NULL, N_TIER, MIN_TARGETS = 2027, 0.05, 0.10, 1000, 4000, 100
OUT = ROOT / "results/h_h1_results.json"
KNOWN = ["forty_z", "ten_yd_split", "weight_z", "log_pick"]
DL_TRACK = ["pace_c", "cod_decel_c", "f40_burst", "f40_shape", "prd_burst", "prd_shape"]
WR_TRACK = ["pace_c", "cod_decel_c", "wr_burst", "wr_p98", "retention"]
LABEL = {"forty_z": "40 time", "ten_yd_split": "10-yd split", "weight_z": "weight", "log_pick": "draft slot", "pace_c": "drill pace",
         "cod_decel_c": "drill braking", "f40_burst": "40 burst", "f40_shape": "40 curve shape", "prd_burst": "pass-rush-drill burst",
         "prd_shape": "pass-rush-drill curve shape", "wr_burst": "40 burst", "wr_p98": "40 P98 acceleration", "retention": "break speed retention",
         "game_burst": "GAME burst", "game_shape": "GAME curve shape"}


def features() -> pd.DataFrame:
    """One row per Combine player. Burst and curve scores are compared within the same Combine year."""
    b = build_c()
    comb = centred(pl.read_parquet(io.interim_dir() / "dl_curves_combine.parquet"), ["drill", "draft_year"])
    game = centred(pl.read_parquet(io.interim_dir() / "dl_curves_game.parquet"), ["lined_up_position"])
    means = {d: player_mean(comb.filter(pl.col("drill") == d)) for d in ("f40", "prd")} | {"game": player_mean(game, MIN_RUSH)}
    shape = basis(means)[0][1]
    for k, m in means.items():
        b = b.merge(pd.DataFrame({"nfl_id": m.index, f"{k}_burst": m["c10"].to_numpy(), f"{k}_shape": m[COLS].to_numpy() @ shape}), on="nfl_id", how="left")
    wr = (pl.read_parquet(io.interim_dir() / "wr_burst.parquet").filter(pl.col("drill") == "FORTY_YARD_DASH", pl.col("v_1s").is_not_null())
          .with_columns([pl.col(c) - pl.col(c).mean().over("draft_year") for c in ("v_1s", "a_p98")])
          .group_by("nfl_id").agg(wr_burst=pl.mean("v_1s"), wr_p98=pl.mean("a_p98")).to_pandas())
    z = rt.combine_family_z(load_inputs()[0], "speed_retention", rt.DRILL_TO_FAMILY).to_pandas().set_index("nfl_id")
    z = z[[c for c in z.columns if c in rt.FAMILIES]].mean(axis=1).rename("retention").reset_index()
    return b.merge(wr, on="nfl_id", how="left").merge(z, on="nfl_id", how="left")


def separation() -> pd.DataFrame:
    wr = io.load("combine_results").filter(pl.col("combine_position") == "WR")["nfl_id"]
    d = (io.scan("player_play").filter(pl.col("nfl_id").is_in(wr.implode()), pl.col("game_id").is_in(io.reg_season_game_ids().implode()),
                                         pl.col("separation_at_pass_forward").is_not_null(), ~pl.col("play_nullified_by_penalty").fill_null(False))
         .select("nfl_id", "separation_at_pass_forward", "lined_up_position", "route_ran").collect())
    d = d.with_columns(s=pl.col("separation_at_pass_forward") - pl.col("separation_at_pass_forward").mean().over("route_ran", "lined_up_position"))
    return eb_shrink(d, "s", MIN_TARGETS).select("nfl_id", y="goe").to_pandas()


def scale(train: np.ndarray, test: np.ndarray | None = None):
    """Fill missing values with the training median and standardize, using training players only."""
    med = np.nanmedian(train, 0); a = np.where(np.isnan(train), med, train); mu, sd = a.mean(0), a.std(0)
    f = lambda q: (np.where(np.isnan(q), med, q) - mu) / sd  # noqa: E731
    return f(train) if test is None else (f(train), f(test))


def ols(X: np.ndarray, y: np.ndarray) -> tuple[np.ndarray, np.ndarray, float]:
    A = np.column_stack([np.ones(len(y)), X]); b = np.linalg.lstsq(A, y, rcond=None)[0]; r = y - A @ b; df = len(y) - A.shape[1]
    se = np.sqrt(np.diag(np.linalg.pinv(A.T @ A)) * (r @ r) / df)
    return b, 2 * stats.t.sf(np.abs(b / se), df), float(1 - (r @ r) / ((y - y.mean()) ** 2).sum())


def stepwise(X: np.ndarray, y: np.ndarray) -> list[int]:
    """Add the best variable while p < 0.05; drop any whose p rises above 0.10."""
    s: list[int] = []; seen = set()
    while len(s) < X.shape[1]:
        Q = np.linalg.qr(np.column_stack([np.ones(len(y)), X[:, s]]))[0]
        c = [j for j in range(X.shape[1]) if j not in s]
        rx, ry = X[:, c] - Q @ (Q.T @ X[:, c]), y - Q @ (Q.T @ y)
        r = np.abs(rx.T @ ry) / np.sqrt((rx ** 2).sum(0) * (ry @ ry)); df = len(y) - len(s) - 2; k = int(r.argmax())
        if 2 * stats.t.sf(r[k] * np.sqrt(df / (1 - r[k] ** 2)), df) >= P_IN:
            break
        s.append(c[k])
        while len(s) > 1:
            p = ols(X[:, s], y)[1][1:]
            if p.max() <= P_OUT:
                break
            s.pop(int(p.argmax()))
        if frozenset(s) in seen:
            break
        seen.add(frozenset(s))
    return s


def new_class(X: np.ndarray, y: np.ndarray, year: np.ndarray, fixed: list[int] | None = None) -> tuple[float, np.ndarray, list[list[int]]]:
    """Choose and fit on two draft classes, predict the third. R2 is against the training average."""
    pred, base, picks = np.zeros(len(y)), np.zeros(len(y)), []
    for yr in np.unique(year):
        t = year != yr; a, e = scale(X[t], X[~t]); s = stepwise(a, y[t]) if fixed is None else fixed
        base[~t] = y[t].mean(); picks.append(s)
        pred[~t] = np.column_stack([np.ones((~t).sum()), e[:, s]]) @ ols(a[:, s], y[t])[0] if s else y[t].mean()
    return float(1 - ((y - pred) ** 2).sum() / ((y - base) ** 2).sum()), pred, picks


def tier(x: np.ndarray, y: np.ndarray, rng: np.random.Generator) -> dict:
    """Bottom, middle and top third on x: average outcome, and top minus bottom."""
    k = ~np.isnan(x); x, y = x[k], y[k]; lo, hi = np.quantile(x, [1 / 3, 2 / 3]); g = np.where(x <= lo, 0, np.where(x >= hi, 2, 1))
    m = [float(y[g == i].mean()) for i in range(3)]; top, bot, d = y[g == 2], y[g == 0], m[2] - m[0]
    boot = top[rng.integers(0, len(top), (N_TIER, len(top)))].mean(1) - bot[rng.integers(0, len(bot), (N_TIER, len(bot)))].mean(1)
    P = rng.permuted(np.tile(y, (N_TIER, 1)), axis=1); null = P[:, g == 2].mean(1) - P[:, g == 0].mean(1)
    return {"n": len(y), "sizes": [int((g == i).sum()) for i in range(3)], "bottom": m[0], "middle": m[1], "top": m[2], "top_minus_bottom": d,
            "ci": np.percentile(boot, [2.5, 97.5]).tolist(), "p_two_sided": float((1 + (np.abs(null) >= abs(d) - 1e-12).sum()) / (N_TIER + 1))}


def braking_check() -> dict:
    """Post hoc: is the drill-braking link with game burst more than weight, role and draft slot?"""
    p = player_table(game_plays().filter(pl.col("combine_position") == "DL")); b = build_c()
    q = p[p.n_rush >= MIN_RUSH].merge(b[["nfl_id", "draft_year", "cod_decel_c", *KNOWN]], on="nfl_id"); x, y = "cod_decel_c", "game_burst"
    d = q.dropna(subset=[x, "weight_z"]); r2 = lambda c: new_class(d[c].to_numpy(float), d[y].to_numpy(float), d.draft_year.to_numpy(), list(range(len(c))))[0]  # noqa: E731
    return {"no controls": rho(q, x, y), "weight and role": partial(q, x, y, ["weight_z", "edge_share"]),
            "weight, role and draft slot": partial(q, x, y, ["weight_z", "edge_share", "log_pick"]),
            "weight, role, draft slot and 40": partial(q, x, y, ["weight_z", "edge_share", "log_pick", "forty_z"]),
            "by class": {str(yr): rho(q[q.draft_year == yr], x, y) for yr in sorted(q.draft_year.unique())},
            "pressure instead of game burst": rho(frame("DL", 100), x, "poe"),
            "new_class_r2": {"weight": r2(["weight_z"]), "weight and braking": r2(["weight_z", x])}}


def main() -> None:
    rng = np.random.default_rng(SEED); b = features()
    pct = lambda g: poe(play_table(g), 100).select("nfl_id", y=pl.col("poe") * 100).to_pandas()  # noqa: E731
    dl = pct("DL"); gb = b.loc[b.game_burst.notna(), ["nfl_id", "game_burst"]].rename(columns={"game_burst": "y"})
    yac = outcome(catches(), "yards_after_catch", MIN_CATCH)[["nfl_id", "poe"]].rename(columns={"poe": "y"})
    sets = {"DL pressure (pct points)": (dl, DL_TRACK), "DL game burst (yd/s)": (gb, DL_TRACK), "OL pressure allowed (pct points)": (pct("OL"), DL_TRACK[:2]),
            "WR separation (yd)": (separation(), WR_TRACK), "WR yards after catch (yd)": (yac, WR_TRACK),
            "DL pressure, with GAME burst allowed in": (dl, [*DL_TRACK, "game_burst", "game_shape"])}
    out: dict = {"status": "exploratory, requested after all other results", "seed": SEED, "p_enter": P_IN, "p_remove": P_OUT, "stepwise": {}, "tiers": {}}
    tests = []
    for name, (o, track) in sets.items():
        q = o.merge(b, on="nfl_id").dropna(subset=["y", "weight_z", "log_pick"]).sort_values("nfl_id"); cols = KNOWN + track
        X, y, yr = q[cols].to_numpy(float), q.y.to_numpy(float), q.draft_year.to_numpy(); Z = scale(X); s = stepwise(Z, y); names = lambda v: [LABEL[cols[j]] for j in v]  # noqa: E731
        r2 = ols(Z[:, s], y)[2] if s else 0.0; r2_new, _, picks = new_class(X, y, yr)
        null = [(stepwise(Z, yp), yp) for yp in (rng.permutation(y) for _ in range(N_NULL))]
        n_r2 = np.array([ols(Z[:, t], yp)[2] if t else 0.0 for t, yp in null])
        out["stepwise"][name] = {"n": len(y), "candidates": len(cols), "picked": names(s), "r2_same_players": r2, "r2_new_class": r2_new,
                                 "r2_new_class_known_factors": new_class(X, y, yr, list(range(len(KNOWN))))[0], "picked_by_held_out_class": [names(v) for v in picks],
                                 "shuffled": {"picks_anything": float(np.mean([bool(t) for t, _ in null])), "picks_tracking": float(np.mean([any(j >= len(KNOWN) for j in t) for t, _ in null])),
                                              "p_r2_this_large": float((1 + (n_r2 >= r2 - 1e-12).sum()) / (N_NULL + 1))}}
        combine = "GAME" not in name; t = {}
        for c in (track if combine else ["game_burst"]):
            t[LABEL[c]] = tier(q[c].to_numpy(float), y, rng)
            if combine:
                tests.append(t[LABEL[c]])
        if combine:
            t["earlier draft slot (known factor)"] = tier(-q.log_pick.to_numpy(float), y, rng)
        out["tiers"][name] = t
    for s, h in zip(tests, multipletests([s["p_two_sided"] for s in tests], method="holm")[1]):
        s["p_holm"] = float(h)
    out["combine_tier_tests"] = len(tests); out["combine_tiers_passing_holm"] = int(sum(s["p_holm"] < 0.05 for s in tests))
    out["braking_check"] = braking_check()
    OUT.write_text(json.dumps(rounded(out), indent=1, default=float), encoding="utf-8")

    print("STEPWISE (R2: same players / new draft class / new class with known factors only)")
    for k, s in out["stepwise"].items():
        print(f"  {k:42s} n={s['n']:2d} picked: {', '.join(s['picked']) or 'nothing'} | R2 {s['r2_same_players']:.2f} / {s['r2_new_class']:+.2f} / {s['r2_new_class_known_factors']:+.2f}"
              f" | shuffled data: picks a tracking metric {100 * s['shuffled']['picks_tracking']:.0f}%, p={s['shuffled']['p_r2_this_large']:.3f}")
        print("      picked by held-out class:", s["picked_by_held_out_class"])
    print(f"TIERS (average result by third; {out['combine_tiers_passing_holm']} of {len(tests)} Combine comparisons pass Holm)")
    for k, t in out["tiers"].items():
        for m, s in t.items():
            print(f"  {k:42s} {m:34s} n={s['n']:2d} bottom {s['bottom']:+.2f} middle {s['middle']:+.2f} top {s['top']:+.2f} | top-bottom {s['top_minus_bottom']:+.2f} "
                  f"[{s['ci'][0]:+.2f}, {s['ci'][1]:+.2f}] p={s['p_two_sided']:.4f}" + (f" Holm={s['p_holm']:.3f}" if "p_holm" in s else ""))
    print("BRAKING CHECK (drill braking vs game burst, chosen after seeing the result)")
    for k, s in out["braking_check"].items():
        for lab, v in (s.items() if k == "by class" else [(k, s)]):
            print(f"  {lab:34s}", {a: round(c, 3) for a, c in v.items()} if "rho" not in v else f"n={v['n']} rho={v['rho']:+.2f} [{v['ci'][0]:+.2f}, {v['ci'][1]:+.2f}]")


if __name__ == "__main__":
    main()
