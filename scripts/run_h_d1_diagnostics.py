"""Exploratory checks on the H-D1 side results (decided after seeing them). Aggregates only.

1. Is game burst -> pressure explained by weight, role or draft slot, or by using the same plays on both sides?
2. Are the stopwatch split and 40-yard burst -> game burst links explained by weight and role?
Output: results/h_d1_diagnostics.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import polars as pl
from scipy.stats import rankdata, t as t_dist
from statsmodels.stats.multitest import multipletests

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts"))
from src import io  # noqa: E402
from run_direction_c import build as build_c  # noqa: E402
from run_h_c3 import play_table, poe  # noqa: E402
from run_h_d1 import MIN_RUSH, OUT as MAIN_OUT, SEED, game_plays, player_table, rho, rounded  # noqa: E402


def partial(q: pd.DataFrame, x: str, y: str, z: list[str], n_boot: int = 1000) -> dict:
    q = q.dropna(subset=[x, y, *z]).sort_values("nfl_id")

    def est(f: pd.DataFrame) -> float:
        Z = np.column_stack([np.ones(len(f))] + [rankdata(f[c]) for c in z])
        a, b = (v - Z @ np.linalg.lstsq(Z, v, rcond=None)[0] for v in (rankdata(f[x]), rankdata(f[y])))
        return float(np.corrcoef(a, b)[0, 1])
    r, rng = est(q), np.random.default_rng(SEED)
    boot = [est(q.iloc[rng.integers(0, len(q), len(q))]) for _ in range(n_boot)]
    df = len(q) - 2 - len(z)
    return {"n": len(q), "controls": z, "rho": r, "ci": np.percentile(boot, [2.5, 97.5]).tolist(),
            "p_two_sided": float(2 * t_dist.sf(abs(r) * np.sqrt(df / (1 - r * r)), df))}


def main() -> None:
    d = game_plays()
    c = build_c()[["nfl_id", "weight_z", "log_pick"]]
    f40 = (pl.read_parquet(io.interim_dir() / "dl_burst.parquet").filter(pl.col("detected"), pl.col("drill") == "FORTY_YARD_DASH")
           .group_by("nfl_id").agg(f40_v_1s=pl.mean("v_1s")).to_pandas())
    split = io.load("combine_results").select("nfl_id", "ten_yd_split").to_pandas()
    p = player_table(d.filter(pl.col("combine_position") == "DL"))
    p = p[p.n_rush >= MIN_RUSH].merge(c, on="nfl_id").merge(f40, on="nfl_id", how="left").merge(split, on="nfl_id", how="left")
    press = poe(play_table("DL"), 100).select("nfl_id", "poe", "poe_raw").to_pandas()
    q = p.merge(press, on="nfl_id")
    ctrl = ["weight_z", "edge_share", "log_pick"]
    out = {"burst_vs_pressure_partial": partial(q, "game_burst", "poe", ctrl)}

    # different plays on each side: burst from odd games, pressure from even games, and the reverse
    y = (io.scan("player_play").filter(pl.col("blitzing").fill_null(False)).select(
        "game_id", "play_id", "nfl_id", hit=pl.col("time_to_pressure").is_not_null().cast(pl.Float64)).collect())
    r = d.filter(pl.col("rush")).join(y, on=["game_id", "play_id", "nfl_id"], how="inner")
    r = r.with_columns(hit_adj=pl.col("hit") - pl.col("hit").mean().over("lined_up_position"),
                       half=(pl.col("game_id").rank("dense").over("nfl_id") % 2).cast(pl.Int64))
    w = r.group_by("nfl_id", "half").agg(b=pl.mean("v_1s_adj"), h=pl.mean("hit_adj"), n=pl.len()).filter(pl.col("n") >= MIN_RUSH)
    w = w.pivot(on="half", index="nfl_id", values=["b", "h"]).drop_nulls().to_pandas()
    out["split_games"] = {"burst_odd_vs_pressure_even": rho(w, "b_1", "h_0"), "burst_even_vs_pressure_odd": rho(w, "b_0", "h_1")}
    # pre-contact version: speed 0.5 s after onset
    out["v05_vs_pressure"] = rho(q, "game_v05", "poe")
    out["v05_vs_pressure_partial"] = partial(q, "game_v05", "poe", ctrl)
    out["split_vs_game_burst_partial"] = partial(p, "ten_yd_split", "game_burst", ["weight_z", "edge_share"])
    out["f40_vs_game_burst_partial"] = partial(p, "f40_v_1s", "game_burst", ["weight_z", "edge_share"])
    main_out = json.loads(MAIN_OUT.read_text(encoding="utf-8"))
    pv = {**{k: v["p_one_sided"] for k, v in main_out["secondary"].items()},
          **{k: v["p_one_sided"] for k, v in main_out["exploratory_outcome"].items()}}
    out["bh_q_secondary_and_exploratory"] = dict(zip(pv, multipletests(list(pv.values()), method="fdr_bh")[1]))
    (ROOT / "results/h_d1_diagnostics.json").write_text(json.dumps(rounded(out), indent=1, default=float), encoding="utf-8")
    for k, v in out.items():
        for kk, s in ({k: v} if "rho" in v else v).items():
            print(f"{kk:42s}", s if not isinstance(s, dict) else {a: (np.round(s[a], 3).tolist() if a != 'controls' else s[a])
                                                                 for a in s if a not in ("x", "y")})


if __name__ == "__main__":
    main()
