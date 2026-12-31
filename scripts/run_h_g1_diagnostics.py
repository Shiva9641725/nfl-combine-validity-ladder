"""Checks on H-G1 chosen after seeing its results (reports/methodology.md section 9.9). Aggregates only.

Does the whole-curve match between the 40 and NFL games survive what teams already know, and is it driven by one draft class?
Output: results/h_g1_diagnostics.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import polars as pl

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts"))
from src import io  # noqa: E402
from src.features.speed_curves import COLS, combine_curves  # noqa: E402
from run_direction_c import build as build_c  # noqa: E402
from run_h_d1 import MIN_RUSH, rounded  # noqa: E402
from run_h_f1 import cached  # noqa: E402
from run_h_g1 import SEED, build_game, centred, match, player_mean, residual  # noqa: E402


def main() -> None:
    rng = np.random.default_rng(SEED)
    raw_g = cached("dl_curves_game", build_game)
    game = player_mean(centred(raw_g, ["lined_up_position"]), MIN_RUSH)
    comb = centred(cached("dl_curves_combine", combine_curves), ["drill", "draft_year"])
    b = build_c()[["nfl_id", "draft_year", "forty_z", "ten_yd_split", "weight_z", "log_pick"]]
    b = b.merge(raw_g.group_by("nfl_id").agg(edge_share=(pl.col("lined_up_position") == "EDGE").mean()).to_pandas(), on="nfl_id").set_index("nfl_id")
    out = {}
    for d in ("f40", "prd"):
        c = player_mean(comb.filter(pl.col("drill") == d))
        ids = c.index.intersection(game.index).intersection(b.index)
        C, G, z = c.loc[ids, COLS].to_numpy(), game.loc[ids, COLS].to_numpy(), b.loc[ids]
        for tag, cols in (("weight", ["weight_z"]), ("role", ["edge_share"]), ("40 time and split", ["forty_z", "ten_yd_split"]),
                          ("everything teams know", ["forty_z", "ten_yd_split", "weight_z", "log_pick", "edge_share"])):
            ok = z[cols].notna().all(axis=1).to_numpy(); Z = z.loc[ok, cols].to_numpy()
            out[f"{d} without {tag}"] = match(residual(C[ok], Z), residual(G[ok], Z), rng)
        yr = z.draft_year.to_numpy(); Gy = G.copy()
        for y in np.unique(yr):
            Gy[yr == y] -= G[yr == y].mean(0)
            out[f"{d} leaving out {int(y)}"] = match(C[yr != y], G[yr != y], rng)
        out[f"{d} game curves within class"] = match(C, Gy, rng)
    (ROOT / "results/h_g1_diagnostics.json").write_text(json.dumps(rounded(out), indent=1, default=float), encoding="utf-8")
    for k, s in out.items():
        print(f"{k:36s} n={s['n']} percentile {s['mean_percentile']:.1f} [{s['ci'][0]:.1f}, {s['ci'][1]:.1f}] p={s['p_one_sided']:.4f}")


if __name__ == "__main__":
    main()
