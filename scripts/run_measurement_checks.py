"""Measurement checks behind rungs 1-3 of the validity ladder and the outcome reliabilities (Table 1).

Usage: python scripts/run_measurement_checks.py
Output: results/measurement_checks.json (aggregates only). These are the gate checks set before each
outcome test (reports/decisions.md, reports/methodology.md); collected here so the notebook reruns them.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402
import polars as pl  # noqa: E402
from scipy.stats import spearmanr  # noqa: E402

from src import io  # noqa: E402
from src.features.combine_btg import WR_PRIMARY_BREAK_DRILLS, standardize_within_drill_year  # noqa: E402
from src.features.drill_agility import EXCLUDED_DRILLS  # noqa: E402

SEED = 2027
OUT = ROOT / "results" / "measurement_checks.json"


def cronbach_alpha(M: np.ndarray) -> float:
    k = M.shape[1]
    return float(k / (k - 1) * (1 - M.var(axis=0, ddof=1).sum() / M.sum(axis=1).var(ddof=1)))


def icc31(a: np.ndarray, c: np.ndarray) -> float:
    """ICC(3,1) for two attempts per player."""
    M = np.column_stack([a, c]); n, k = M.shape; gm = M.mean()
    msr = k * ((M.mean(1) - gm) ** 2).sum() / (n - 1)
    sse = ((M - M.mean(1, keepdims=True) - M.mean(0, keepdims=True) + gm) ** 2).sum()
    mse = sse / ((n - 1) * (k - 1))
    return float((msr - mse) / (msr + (k - 1) * mse))


def split_half(d: pl.DataFrame, value: str, min_n: int) -> dict:
    """Odd/even plays in chronological order; Pearson r between halves and its Spearman-Brown value."""
    d = (d.sort("nfl_id", "game_id", "play_id")
         .with_columns(k=pl.int_range(pl.len()).over("nfl_id"), n=pl.len().over("nfl_id")).filter(pl.col("n") >= min_n))
    w = (d.group_by("nfl_id", (pl.col("k") % 2).alias("h")).agg(pl.col(value).cast(pl.Float64).mean())
         .pivot(on="h", index="nfl_id", values=value).drop_nulls())
    r = float(np.corrcoef(w["0"], w["1"])[0, 1])
    return {"min_plays": min_n, "players": w.height, "r": r, "spearman_brown": 2 * r / (1 + r)}


def wr_checks(rng) -> dict:
    allb = pl.read_parquet(io.interim_dir() / "wr_breaks.parquet")
    prim = allb.filter(pl.col("drill_name").is_in(WR_PRIMARY_BREAK_DRILLS))
    b = prim.filter(pl.col("detected"))
    z = standardize_within_drill_year(b, ["speed_retention"])
    M = (z.group_by("nfl_id", "drill_name").agg(pl.mean("speed_retention_z"))
         .pivot(on="drill_name", index="nfl_id", values="speed_retention_z").sort("nfl_id")   # fixed order for the seeded bootstrap
         .select(WR_PRIMARY_BREAK_DRILLS).drop_nulls().to_numpy())
    boots = [cronbach_alpha(M[rng.integers(0, len(M), len(M))]) for _ in range(2000)]
    rep = (z.group_by("nfl_id", "drill_name").agg(pl.len().alias("n"), pl.col("speed_retention_z").sort_by("attempt").alias("v"))
           .filter(pl.col("n") >= 2))
    a1, a2 = np.array([v[0] for v in rep["v"]]), np.array([v[1] for v in rep["v"]])
    ratio = prim["speed_vs_s"].drop_nulls()
    return {"detection_rate_primary_drills": float(prim["detected"].mean()), "attempts": prim.height,
            "derived_speed_over_s_median": float(ratio.median()),
            "cross_drill_alpha_speed_retention": cronbach_alpha(M), "alpha_ci": np.percentile(boots, [2.5, 97.5]).tolist(),
            "alpha_players_all_5_drills": int(len(M)),
            "retest_r": float(np.corrcoef(a1, a2)[0, 1]), "retest_pairs": int(rep.height)}


def separation_reliability() -> dict:
    wr_ids = pl.read_parquet(io.interim_dir() / "wr_breaks.parquet")["nfl_id"].unique()
    pp = (io.scan("player_play")
          .filter(pl.col("nfl_id").is_in(wr_ids.implode()), pl.col("game_id").is_in(io.reg_season_game_ids().implode()),
                  pl.col("separation_at_pass_forward").is_not_null(), ~pl.col("play_nullified_by_penalty").fill_null(False))
          .select("nfl_id", "game_id", "play_id", "route_ran", "team_coverage_man_zone", "lined_up_position", "separation_at_pass_forward")
          .collect())
    pp = pp.with_columns(pl.col(c).fill_null("NA") for c in ("route_ran", "team_coverage_man_zone", "lined_up_position"))
    pp = pp.with_columns(sep_adj=pl.col("separation_at_pass_forward")
                         - pl.col("separation_at_pass_forward").mean().over("route_ran", "team_coverage_man_zone", "lined_up_position"))
    return {f"min_{t}": {"raw": split_half(pp, "separation_at_pass_forward", t), "adjusted": split_half(pp, "sep_adj", t)}
            for t in (50, 100, 200)}


def dl_checks() -> dict:
    cr = io.load("combine_results")
    b = pl.read_parquet(io.interim_dir() / "dl_burst.parquet")
    out = {"detection_rate": {d: float(b.filter(pl.col("drill") == d)["detected"].mean()) for d in ("PASS_RUSH_DRILL", "FORTY_YARD_DASH")}}
    rel, ctrl = {}, {}
    pm = b.filter(pl.col("detected")).group_by("nfl_id", "drill").agg(pl.mean("v_1s")).join(cr.select("nfl_id", "ten_yd_split"), on="nfl_id")
    for d in ("PASS_RUSH_DRILL", "FORTY_YARD_DASH"):
        s = b.filter(pl.col("drill") == d, pl.col("detected")).sort("nfl_id", "time0")
        w = (s.group_by("nfl_id", maintain_order=True).head(2).with_columns(k=pl.int_range(pl.len()).over("nfl_id"))
             .pivot(on="k", index="nfl_id", values="v_1s").drop_nulls())
        i = icc31(w["0"].to_numpy(), w["1"].to_numpy())
        rel[d] = {"players": w.height, "icc31": i, "two_attempt_mean": 2 * i / (1 + i)}
        q = pm.filter(pl.col("drill") == d).drop_nulls(["v_1s", "ten_yd_split"])
        r, p = spearmanr(q["v_1s"], q["ten_yd_split"])
        ctrl[d] = {"rho_v1s_vs_10yd_split": float(r), "p": float(p), "n": q.height}
    out["v_1s_reliability"], out["v_1s_vs_10yd_split"] = rel, ctrl
    dl = cr.filter(pl.col("combine_position") == "DL")["nfl_id"]
    go = (io.scan("player_play").filter(pl.col("nfl_id").is_in(dl.implode()), pl.col("game_id").is_in(io.reg_season_game_ids().implode()),
                                        pl.col("player_get_off").is_not_null(), ~pl.col("play_nullified_by_penalty").fill_null(False))
          .select("game_id", "play_id", "nfl_id", "player_get_off").collect())
    out["get_off_split_half"] = split_half(go, "player_get_off", 100)
    return out


def drill_checks() -> dict:
    ag = pl.read_parquet(io.interim_dir() / "drill_agility.parquet").filter(pl.col("ok"))
    cr = io.load("combine_results")
    a = ag.join(cr.select("nfl_id", "combine_position", "three_cone", "short_shuttle", "forty"), on="nfl_id")
    stop = {}
    for d, col in (("FORTY_YARD_DASH", "forty"), ("THREE_CONE_DRILL", "three_cone"), ("SHORT_SHUTTLE", "short_shuttle")):
        q = a.filter(pl.col("drill_name") == d).group_by("nfl_id").agg(pl.mean("active_time"), pl.first(col)).drop_nulls()
        r, _ = spearmanr(q["active_time"], q[col])
        stop[d] = {"rho_tracked_active_time_vs_official": float(r), "n": q.height}
    x = a.filter(~pl.col("drill_name").is_in(list(EXCLUDED_DRILLS)))
    inc = (x.group_by("combine_position", "drill_name").agg(att=pl.len(), cod=pl.median("n_cod"))
           .filter(pl.col("att") >= 30, pl.col("cod") >= 1).select("combine_position", "drill_name"))
    x = x.join(inc, on=["combine_position", "drill_name"])
    g = ["drill_name", "draft_year", "combine_position"]
    x = x.with_columns(pace_z=(pl.col("pace") - pl.col("pace").mean().over(g)) / pl.col("pace").std().over(g))
    pdm = x.group_by("combine_position", "nfl_id", "drill_name").agg(pl.mean("pace_z"))
    comp = {}
    for p in ["DB", "DL", "OL", "TE", "WR"]:
        w = pdm.filter(pl.col("combine_position") == p).pivot(on="drill_name", index="nfl_id", values="pace_z").drop("nfl_id").to_pandas()
        C = w.corr(min_periods=20).to_numpy(); k = C.shape[0]
        r = float(np.nanmean(C[np.triu_indices(k, 1)]))
        comp[p] = {"drills": k, "mean_inter_drill_r": r, "spearman_brown": k * r / (1 + (k - 1) * r)}
    return {"tracked_vs_stopwatch": stop, "pace_composite_reliability": comp}


def pressure_reliability() -> dict:
    cr = io.load("combine_results").select("nfl_id", "combine_position")
    pp = (io.scan("player_play").filter(pl.col("game_id").is_in(io.reg_season_game_ids().implode()),
                                         ~pl.col("play_nullified_by_penalty").fill_null(False)).join(cr.lazy(), on="nfl_id"))
    dl = (pp.filter(pl.col("combine_position") == "DL", pl.col("blitzing") == True, pl.col("pass_result").fill_null("") != "")  # noqa: E712
          .with_columns(y=pl.col("time_to_pressure").is_not_null()).select("nfl_id", "game_id", "play_id", "y").collect())
    ol = (pp.filter(pl.col("combine_position") == "OL", pl.col("pressure_allowed").is_not_null())
          .with_columns(y=pl.col("pressure_allowed")).select("nfl_id", "game_id", "play_id", "y").collect())
    return {"DL_pressure": {"base_rate": float(dl["y"].mean()), **split_half(dl, "y", 200)},
            "OL_pressure_allowed": {"base_rate": float(ol["y"].mean()), **split_half(ol, "y", 200)}}


def main() -> None:
    rng = np.random.default_rng(SEED)
    out = {"seed": SEED, "wr": wr_checks(rng), "separation_split_half": separation_reliability(),
           "dl": dl_checks(), "drills": drill_checks(), "pressure": pressure_reliability()}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, indent=1, default=float))
    w, d, c = out["wr"], out["dl"], out["drills"]
    print(f"WR: detection {100*w['detection_rate_primary_drills']:.1f}% | derived/s {w['derived_speed_over_s_median']:.3f} | "
          f"alpha {w['cross_drill_alpha_speed_retention']:.2f} {np.round(w['alpha_ci'], 2).tolist()} (n={w['alpha_players_all_5_drills']}) | "
          f"retest r {w['retest_r']:.2f} (n={w['retest_pairs']})")
    for t, v in out["separation_split_half"].items():
        print(f"  separation split-half {t}: raw SB {v['raw']['spearman_brown']:.2f} r {v['raw']['r']:.2f} / adj SB {v['adjusted']['spearman_brown']:.2f} r {v['adjusted']['r']:.2f} (n={v['raw']['players']})")
    for k in ("PASS_RUSH_DRILL", "FORTY_YARD_DASH"):
        r, p = d["v_1s_reliability"][k], d["v_1s_vs_10yd_split"][k]
        print(f"DL {k}: detection {100*d['detection_rate'][k]:.1f}% | ICC {r['icc31']:.2f} two-attempt {r['two_attempt_mean']:.2f} (n={r['players']}) | vs 10-yd split rho {p['rho_v1s_vs_10yd_split']:+.2f} (n={p['n']})")
    g = d["get_off_split_half"]; print(f"  get-off split-half r {g['r']:.2f} SB {g['spearman_brown']:.2f} (n={g['players']})")
    print("tracked vs stopwatch:", {k: round(v["rho_tracked_active_time_vs_official"], 2) for k, v in c["tracked_vs_stopwatch"].items()})
    print("pace composite reliability:", {k: round(v["spearman_brown"], 2) for k, v in c["pace_composite_reliability"].items()})
    for k, v in out["pressure"].items():
        print(f"{k}: base rate {100*v['base_rate']:.1f}% | split-half r {v['r']:.2f} SB {v['spearman_brown']:.2f} (n={v['players']})")


if __name__ == "__main__":
    main()
