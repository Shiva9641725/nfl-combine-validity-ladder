"""Run H-F1: receiver Combine burst and P98 acceleration vs yards after the catch (reports/methodology.md section 8).

Exploratory follow-up. Models, shrinkage and checks are the lineman functions. Aggregates only.
Caches: interim/wr_burst.parquet, interim/wr_route_burst.parquet. Output: results/h_f1_results.json
"""
from __future__ import annotations

import json
import multiprocessing as mp
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
import polars as pl
from scipy.stats import spearmanr
from statsmodels.stats.multitest import multipletests

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts"))
from src import io  # noqa: E402
from src.features.receiver_burst import ROUTE_DRILLS_EXCLUDED, combine_reps, measure_part, route_plays  # noqa: E402
from run_coach_benchmarks import percentiles, retest  # noqa: E402
from run_direction_c import build as build_c  # noqa: E402
from run_h_b1 import eb_shrink  # noqa: E402
from run_h_c3 import CTRL, loco  # noqa: E402
from run_h_d1 import rho  # noqa: E402
from run_h_d1_diagnostics import partial  # noqa: E402
from run_h_e1 import fit  # noqa: E402
from run_measurement_checks import icc31, split_half  # noqa: E402

SEED, MIN_CATCH, MIN_ROUTES, BLOCK = 2027, 20, 100, 20
OUT = ROOT / "results/h_f1_results.json"
PRED = {"burst": "f40_v_1s", "p98": "f40_a_p98"}
OUTC = {"yac": "yards_after_catch", "yacoe": "yacoe"}


def cached(name: str, fn) -> pl.DataFrame:
    path = io.interim_dir() / f"{name}.parquet"
    if not path.exists():
        fn().write_parquet(path)
    return pl.read_parquet(path)


def build_routes() -> pl.DataFrame:
    os.environ["POLARS_MAX_THREADS"] = "2"
    jobs = [(s, p, n) for s, n in {2023: 2, 2024: 4, 2025: 6}.items() for p in range(n)]
    with ProcessPoolExecutor(max(1, min(6, os.cpu_count() or 1)), mp_context=mp.get_context("spawn")) as ex:
        return pl.concat(list(ex.map(measure_part, jobs)))


def catches() -> pl.DataFrame:
    wr = io.load("combine_results").filter(pl.col("combine_position") == "WR").select("nfl_id")
    d = (io.scan("player_play").filter(pl.col("game_id").is_in(io.reg_season_game_ids().implode()),
                                         ~pl.col("play_nullified_by_penalty").fill_null(False), pl.col("yards_after_catch").is_not_null())
         .join(wr.lazy(), on="nfl_id").select("game_id", "play_id", "nfl_id", "lined_up_position", "yards_after_catch", "expected_yards_after_catch").collect())
    return d.with_columns(yards_after_catch=pl.col("yards_after_catch").cast(pl.Float64)).with_columns(
        yacoe=pl.col("yards_after_catch") - pl.col("expected_yards_after_catch"),
        cap=pl.col("yards_after_catch").clip(upper_bound=20)).sort("nfl_id", "game_id", "play_id")


def outcome(c: pl.DataFrame, col: str, min_n: int) -> pd.DataFrame:
    keep = c.group_by("nfl_id").len().filter(pl.col("len") >= min_n)["nfl_id"]
    d = c.filter(pl.col(col).is_not_null(), pl.col("nfl_id").is_in(keep.implode()))
    return eb_shrink(d, col, 2).select("nfl_id", catches="n", poe="goe", poe_raw="goe_raw").sort("nfl_id").to_pandas()


def test(q: pd.DataFrame, x: str, **kw) -> dict:
    s = fit(q, x, 1, **kw)          # run_h_c3.fit reports 100 x beta; YAC is in yards
    return {"x": x, "n": s["n"], "yards_per_sd": s["beta_pct_points_per_sd"] / 100, "ci": [v / 100 for v in s["ci"]],
            "beta_std": s["beta_std"], "p_one_sided": s["p_one_sided"], "leverage_1_players": s["leverage_1_players"]}


def main() -> None:
    rng = np.random.default_rng(SEED)
    reps, routes, c = cached("wr_burst", combine_reps), cached("wr_route_burst", build_routes), catches()
    f40 = reps.filter(pl.col("drill") == "FORTY_YARD_DASH", pl.col("v_1s").is_not_null())
    feats = f40.group_by("nfl_id").agg(f40_v_1s=pl.mean("v_1s"), f40_a_p98=pl.mean("a_p98"), f40_device_p98=pl.mean("device_a_p98"))
    z = (pl.col("a_p98") - pl.col("a_p98").mean().over("drill", "draft_year")) / pl.col("a_p98").std().over("drill", "draft_year")
    drill = (reps.filter(~pl.col("drill").is_in(list(ROUTE_DRILLS_EXCLUDED))).with_columns(z=z).group_by("nfl_id", "drill").agg(pl.mean("z"))
             .group_by("nfl_id").agg(drill_a_p98=pl.mean("z")))
    plays = route_plays().join(routes, on=["game_id", "play_id", "nfl_id"])
    cell = ["lined_up_position", "route_ran"]
    plays = plays.with_columns(burst_adj=pl.col("v_1s") - pl.col("v_1s").mean().over(cell),
                               p98_adj=pl.col("a_p98") - pl.col("a_p98").mean().over(cell)).sort("nfl_id", "game_id", "play_id")
    game = (plays.group_by("nfl_id").agg(n_burst=pl.col("v_1s").count(), n_p98=pl.col("a_p98").count(), game_burst=pl.mean("burst_adj"), game_p98=pl.mean("p98_adj"),
                                          raw_burst=pl.mean("v_1s"), raw_p98=pl.mean("a_p98"))
            .with_columns(game_burst=pl.when(pl.col("n_burst") >= MIN_ROUTES).then("game_burst"),
                          game_p98=pl.when(pl.col("n_p98") >= MIN_ROUTES).then("game_p98")))
    base = build_c()
    base = base[base.combine_position == "WR"][["nfl_id", "draft_year", "forty_z", "weight_z", "log_pick", "draft_overall_pick", "ten_yd_split", "forty"]]
    base["udfa"] = base.draft_overall_pick.isna().astype(int)
    for t in (feats, drill, game):
        base = base.merge(t.to_pandas(), on="nfl_id", how="left")
    data = {k: outcome(c, col, MIN_CATCH).merge(base, on="nfl_id") for k, col in OUTC.items()}
    out: dict = {"status": "exploratory follow-up (methodology.md section 8)", "catches": c.height, "catches_with_expected": int(c["yacoe"].count()),
                 "mean_yac": float(c["yards_after_catch"].mean()), "route_plays_measured": plays.height, "players": {k: len(v) for k, v in data.items()}}

    chk: dict = {"outcome_split_half": {k: split_half(c.filter(pl.col(v).is_not_null()), v, MIN_CATCH) for k, v in OUTC.items()},
                 "outcome_split_half_min40": {k: split_half(c.filter(pl.col(v).is_not_null()), v, 40) for k, v in OUTC.items()},
                 "game_split_half": {k: split_half(plays.filter(pl.col(v).is_not_null()), v, MIN_ROUTES) for k, v in (("burst", "burst_adj"), ("p98", "p98_adj"))}}
    for k, col in (("burst", "v_1s"), ("p98", "a_p98")):
        w = (f40.sort("nfl_id", "time0").group_by("nfl_id", maintain_order=True).head(2).with_columns(k=pl.int_range(pl.len()).over("nfl_id"))
             .pivot(on="k", index="nfl_id", values=col).drop_nulls())
        chk[f"{k}_icc"] = {"players": w.height, "icc31": icc31(w["0"].to_numpy(), w["1"].to_numpy())}
        chk[f"{k}_vs_split"] = rho(base, PRED[k], "ten_yd_split", -1)
        chk[f"{k}_vs_forty"] = rho(base, PRED[k], "forty", -1)
    out["checks"] = chk

    prim = {f"{p} -> {o}": test(data[o], PRED[p]) | {"rho": rho(data[o], PRED[p], "poe"), "loco": loco(data[o], PRED[p])} for p in PRED for o in OUTC}
    for s, h in zip(prim.values(), multipletests([s["p_one_sided"] for s in prim.values()], method="holm")[1]):
        s["p_holm"] = float(h)
    out["primary"] = prim

    tr = {"burst": rho(base, "f40_v_1s", "game_burst"), "p98": rho(base, "f40_a_p98", "game_p98")}
    for s, h in zip(tr.values(), multipletests([s["p_one_sided"] for s in tr.values()], method="holm")[1]):
        s["p_holm"] = float(h)
    out["combine_to_game"] = tr
    g = {f"{x} -> {o}": rho(data[o], x, "poe") | {"with_controls": partial(data[o], x, "poe", ["weight_z", "log_pick"])}
         for x in ("game_burst", "game_p98") for o in OUTC}
    p2 = [2 * min(s["p_one_sided"], 1 - s["p_one_sided"]) for s in g.values()]
    for s, q in zip(g.values(), multipletests(p2, method="fdr_bh")[1]):
        s["q_bh"] = float(q)
    out["game_to_yac"] = g

    nf, sens = CTRL.replace("forty_z + ", ""), {}
    for o, col in OUTC.items():
        for p, x in PRED.items():
            t = {f"min_{m}": test(outcome(c, col, m).merge(base, on="nfl_id"), x) for m in (10, 30)}
            t |= {"no_forty": test(data[o], x, ctrl=nf), "unshrunk": test(data[o], x, outcome="poe_raw")}
            sens[f"{p} -> {o}"] = t
        sens[f"p98 -> {o}"] |= {"device_a": test(data[o], "f40_device_p98"), "route_drills": test(data[o], "drill_a_p98")}
    cap = outcome(c, "cap", MIN_CATCH).merge(base, on="nfl_id")
    for p, x in PRED.items():
        sens[f"{p} -> yac"]["cap_20_yd"] = test(cap, x)
    out["sensitivity"] = sens
    out["known_factors"] = {o: {f: rho(data[o], f, "poe", s) for f, s in (("forty", -1), ("ten_yd_split", -1), ("weight_z", 1), ("log_pick", -1))} for o in OUTC}

    ren = lambda col: f40.with_columns(v_1s=pl.col(col))  # noqa: E731
    blk = (c.with_columns(b=pl.int_range(pl.len()).over("nfl_id") // BLOCK).group_by("nfl_id", "b").agg(n=pl.len(), m=pl.mean("yards_after_catch"))
           .filter(pl.col("n") == BLOCK).sort("nfl_id", "b").with_columns(d=pl.col("m") - pl.col("m").shift(1).over("nfl_id")).drop_nulls("d"))
    out["manual"] = {
        "burst": {"benchmarks": percentiles(feats["f40_v_1s"].sort().to_numpy()), "retest": retest(ren("v_1s"), rng)},
        "p98": {"benchmarks": percentiles(feats["f40_a_p98"].sort().to_numpy()), "retest": retest(ren("a_p98"), rng)},
        "yac": {"benchmarks": percentiles(data["yac"]["poe_raw"].to_numpy()), "yacoe_benchmarks": percentiles(data["yacoe"]["poe_raw"].to_numpy()),
                "block": BLOCK, "pairs": blk.height, "players": blk["nfl_id"].n_unique(), "normal_change_95": float(1.96 * np.sqrt((blk["d"] ** 2).mean()))}}
    OUT.write_text(json.dumps(out, indent=1, default=float))

    print({k: out[k] for k in ("catches", "catches_with_expected", "route_plays_measured", "players")})
    print("CHECKS", json.dumps(chk, default=lambda v: round(float(v), 3)))
    line = lambda s: f"n={s['n']} b={s['yards_per_sd']:+.2f} yd/SD [{s['ci'][0]:+.2f}, {s['ci'][1]:+.2f}] std={s['beta_std']:+.2f} p1={s['p_one_sided']:.3f}"  # noqa: E731
    r = lambda s: f"n={s['n']} rho={s['rho']:+.2f} [{s['ci'][0]:+.2f}, {s['ci'][1]:+.2f}] p1={s['p_one_sided']:.3f}"  # noqa: E731
    for k, s in prim.items():
        print("PRIMARY", k, line(s), f"holm={s['p_holm']:.3f} |", r(s["rho"]), f"| dR2={s['loco']['delta']:+.3f} base={s['loco']['oos_r2_base']:+.3f}")
        for n, t in sens[k].items():
            print("    ", n, line(t))
    for k, s in tr.items():
        print("COMBINE->GAME", k, r(s), f"holm={s['p_holm']:.3f}")
    for k, s in g.items():
        w = s["with_controls"]; print("GAME->YAC", k, r(s), f"q={s['q_bh']:.3f} | controls {w['rho']:+.2f} [{w['ci'][0]:+.2f}, {w['ci'][1]:+.2f}] n={w['n']}")
    for o, t in out["known_factors"].items():
        for f, s in t.items():
            print("KNOWN", o, f, r(s))
    print("MANUAL", json.dumps(out["manual"], default=float))


if __name__ == "__main__":
    main()
