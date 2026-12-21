"""Run the pre-registered H-A3 analysis (reports/methodology.md section 1). Writes aggregates only.

Usage:  python scripts/run_h_a3.py
Output: results/h_a3_results.json, printed summary.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import polars as pl
import statsmodels.formula.api as smf
from statsmodels.stats.multitest import multipletests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src import io  # noqa: E402
from src.models import route_transfer as rt  # noqa: E402

SEED = 2027
OUT = Path("results/h_a3_results.json")


def load_inputs() -> tuple[pl.DataFrame, pl.DataFrame]:
    breaks = pl.read_parquet(io.interim_dir() / "wr_breaks.parquet")
    wr_ids = breaks["nfl_id"].unique()
    plays = (io.scan("player_play")
             .filter(pl.col("nfl_id").is_in(wr_ids.implode()),
                     pl.col("game_id").is_in(io.reg_season_game_ids().implode()),
                     pl.col("separation_at_pass_forward").is_not_null(),
                     ~pl.col("play_nullified_by_penalty").fill_null(False))
             .select("game_id", "play_id", "nfl_id", "separation_at_pass_forward", *rt.CELL_KEYS)
             .collect())
    return breaks, plays


def analyse(breaks, plays, metric="speed_retention", min_n=10, shrink=True, method="spearman",
            drills=rt.DRILL_TO_FAMILY, player_filter=None, n_boot=2000, model=False, min_players=20) -> dict:
    z = rt.combine_family_z(breaks, metric, drills)
    cells = rt.shrunk_cells(rt.play_soe(plays), min_n=min_n, shrink=shrink)
    if player_filter is not None:
        z = z.filter(pl.col("nfl_id").is_in(player_filter.implode()))
    Z, S, _ = rt.build_panel(z, cells)
    keep = rt.valid_families(Z, S, min_players=min_players)
    if len(keep) < 3:
        return {"metric": metric, "families": [rt.FAMILIES[i] for i in keep], "players": int(Z.shape[0]),
                "D": float("nan"), "p_perm_one_sided": float("nan"), "mean_matched": float("nan"),
                "note": "fewer than 3 usable route families"}
    fams = [rt.FAMILIES[i] for i in keep]
    Z, S = Z[:, keep], S[:, keep]
    R = rt.corr_matrix(Z, S, method)
    d, p, null = rt.permutation_test(R)
    n_r = [int((~np.isnan(Z[:, i]) & ~np.isnan(S[:, i])).sum()) for i in range(len(fams))]
    res = {"metric": metric, "min_n": min_n, "shrink": shrink, "method": method, "families": fams,
           "players": int(Z.shape[0]), "n_matched_per_route": dict(zip(fams, n_r)),
           "R": np.round(R, 3).tolist(), "matched": dict(zip(fams, np.round(np.diag(R), 3).tolist())),
           "mean_matched": float(np.nanmean(np.diag(R))),
           "mean_unmatched": float(np.nanmean(R[~np.eye(len(R), dtype=bool)])),
           "D": d, "p_perm_one_sided": p, "n_bijections": len(null),
           "rank_of_true_mapping": int((null > d + 1e-12).sum()) + 1}
    if n_boot:
        res.update(rt.bootstrap(Z, S, n_boot=n_boot, seed=SEED, method=method))
    if model:
        lc = rt.long_cells(z.select("nfl_id", *fams), cells.filter(pl.col("family").is_in(fams))).to_pandas()
        mm = smf.mixedlm("soe ~ C(family) + z + z_other", lc, groups=lc["nfl_id"]).fit(reml=True)
        wls = smf.wls("soe ~ C(family) + z + z_other", lc, weights=lc["n"]).fit(
            cov_type="cluster", cov_kwds={"groups": lc["nfl_id"]})
        res["mixed_model"] = {"cells": len(lc), "players": int(lc["nfl_id"].nunique()),
                              "b_z": float(mm.params["z"]), "ci_z": mm.conf_int().loc["z"].tolist(), "p_z": float(mm.pvalues["z"]),
                              "b_z_other": float(mm.params["z_other"]), "ci_z_other": mm.conf_int().loc["z_other"].tolist()}
        res["wls_cluster"] = {"b_z": float(wls.params["z"]), "ci_z": wls.conf_int().loc["z"].tolist(), "p_z": float(wls.pvalues["z"]),
                              "b_z_other": float(wls.params["z_other"]), "ci_z_other": wls.conf_int().loc["z_other"].tolist()}
    return res


def main() -> None:
    breaks, plays = load_inputs()
    out = {"seed": SEED, "plays_used": plays.height}
    out["primary"] = analyse(breaks, plays, model=True)
    # secondary metrics (exploratory, BH across the three)
    sec = [analyse(breaks, plays, metric=m, n_boot=0) for m in ("peak_decel", "speed_lost", "v_exit")]
    rej, q, *_ = multipletests([s["p_perm_one_sided"] for s in sec], method="fdr_bh")
    for s, qq in zip(sec, q):
        s["q_bh"] = float(qq)
    out["secondary"] = sec
    # sensitivity
    no_comeback = {k: v for k, v in rt.DRILL_TO_FAMILY.items() if k != "COMEBACK_ROUTE_RIGHT"}
    out["sensitivity"] = {
        "min_n_20": analyse(breaks, plays, min_n=20, n_boot=0),
        "raw_soe": analyse(breaks, plays, shrink=False, n_boot=0),
        "pearson": analyse(breaks, plays, method="pearson", n_boot=0),
        "no_comeback": analyse(breaks, plays, drills=no_comeback, n_boot=0),
    }
    by_class = {}
    for yr in (2023, 2024, 2025):
        ids = breaks.filter(pl.col("draft_year") == yr)["nfl_id"].unique()
        by_class[str(yr)] = analyse(breaks, plays, player_filter=ids, n_boot=0, min_players=8)
    out["by_draft_class"] = by_class
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, indent=1, default=float))

    P = out["primary"]
    print(f"PRIMARY (speed_retention, Spearman, shrunk SOE, >=10 routes): players={P['players']}  n per route={P['n_matched_per_route']}")
    print(f"  matched rho by route: {P['matched']}")
    print(f"  mean matched={P['mean_matched']:.3f} [{P['matched_ci'][0]:.3f}, {P['matched_ci'][1]:.3f}]   mean unmatched={P['mean_unmatched']:.3f}")
    print(f"  families used: {P['families']}")
    print(f"  D={P['D']:.3f} [{P['D_ci'][0]:.3f}, {P['D_ci'][1]:.3f}]  exact permutation p(one-sided)={P['p_perm_one_sided']:.3f}  (true mapping rank {P['rank_of_true_mapping']}/{P['n_bijections']})")
    mm, w = P["mixed_model"], P["wls_cluster"]
    print(f"  mixed model ({mm['cells']} cells, {mm['players']} players): b_matched={mm['b_z']:.3f} yd/SD [{mm['ci_z'][0]:.3f}, {mm['ci_z'][1]:.3f}] p={mm['p_z']:.3f}; b_other={mm['b_z_other']:.3f} [{mm['ci_z_other'][0]:.3f}, {mm['ci_z_other'][1]:.3f}]")
    print(f"  WLS cluster-robust: b_matched={w['b_z']:.3f} [{w['ci_z'][0]:.3f}, {w['ci_z'][1]:.3f}] p={w['p_z']:.3f}; b_other={w['b_z_other']:.3f}")
    print("  R matrix (rows = Combine drill family, cols = game route):", P["families"])
    for f, row in zip(P["families"], P["R"]):
        print(f"   {f:7s}", " ".join(f"{v:6.2f}" for v in row))
    for s in sec:
        print(f"SECONDARY {s['metric']:11s} {s['families']}: D={s['D']:.3f} p={s['p_perm_one_sided']:.3f} q_BH={s['q_bh']:.3f} mean matched={s['mean_matched']:.3f}")
    for k, s in out["sensitivity"].items():
        print(f"SENS {k:11s}: D={s['D']:.3f} p={s['p_perm_one_sided']:.3f} mean matched={s['mean_matched']:.3f} players={s['players']}")
    for k, s in by_class.items():
        print(f"CLASS {k}: D={s['D']:.3f} p={s['p_perm_one_sided']:.3f} mean matched={s['mean_matched']:.3f} players={s['players']}")


if __name__ == "__main__":
    main()
