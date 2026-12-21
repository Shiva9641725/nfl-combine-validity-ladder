"""Run the pre-registered H-C3 analysis (reports/methodology.md section 5). Aggregates only.

Output: results/h_c3_results.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import polars as pl
import statsmodels.formula.api as smf
from statsmodels.stats.multitest import multipletests

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts"))
from src import io  # noqa: E402
from run_direction_c import build as build_c  # noqa: E402

SEED = 2027
OUT = ROOT / "results/h_c3_results.json"
CTRL = "forty_z + weight_z + log_pick + udfa + C(draft_year)"


def play_table(group: str) -> pl.DataFrame:
    cr = io.load("combine_results").select("nfl_id", "combine_position")
    pp = (io.scan("player_play").filter(pl.col("game_id").is_in(io.reg_season_game_ids().implode()),
                                         ~pl.col("play_nullified_by_penalty").fill_null(False))
          .join(cr.lazy(), on="nfl_id").filter(pl.col("combine_position") == group))
    if group == "DL":
        d = pp.filter(pl.col("blitzing") == True, pl.col("pass_result").fill_null("") != "").with_columns(y=pl.col("time_to_pressure").is_not_null())
        main = ["EDGE", "INTERIOR_LINE"]
    else:
        d = pp.filter(pl.col("pressure_allowed").is_not_null()).with_columns(y=pl.col("pressure_allowed"))
        main = ["T", "G", "C"]
    d = d.select("nfl_id", "y", "lined_up_position").collect()
    d = d.with_columns(cell=pl.when(pl.col("lined_up_position").is_in(main)).then(pl.col("lined_up_position")).otherwise(pl.lit("OTHER")),
                       y=pl.col("y").cast(pl.Float64))
    return d.with_columns(exp=pl.col("y").mean().over("cell"))


def poe(d: pl.DataFrame, min_n: int) -> pl.DataFrame:
    g = d.group_by("nfl_id").agg(n=pl.len(), k=pl.sum("y"), e=pl.mean("exp")).filter(pl.col("n") >= min_n)
    n, k = g["n"].to_numpy().astype(float), g["k"].to_numpy()
    p = k / n; mu = np.average(p, weights=n)
    # beta-binomial method of moments: between-player variance of true rates
    s2 = np.average((p - mu) ** 2, weights=n)
    tau2 = max(s2 - mu * (1 - mu) * np.mean(1 / n), 1e-6)
    a_plus_b = mu * (1 - mu) / tau2 - 1
    a, b = mu * a_plus_b, (1 - mu) * a_plus_b
    shr = (k + a) / (n + a + b)
    return g.with_columns(poe=pl.Series(shr) - pl.col("e"), poe_raw=pl.Series(p) - pl.col("e"))


def frame(group: str, min_n: int) -> pd.DataFrame:
    c = pl.from_pandas(build_c()).filter(pl.col("combine_position") == group).select(
        "nfl_id", "draft_year", "pace_c", "cod_decel_c", "forty_z", "weight_z", "log_pick", "agility", "draft_overall_pick")
    out = poe(play_table(group), min_n).join(c, on="nfl_id").with_columns(udfa=pl.col("draft_overall_pick").is_null().cast(pl.Int8))
    return out.to_pandas()


def fit(d, x, sign, outcome="poe", ctrl=CTRL):
    cols = [outcome, x] + [c for c in ("forty_z", "weight_z", "log_pick") if c in ctrl]
    q = d.dropna(subset=cols).copy()
    q["xz"] = (q[x] - q[x].mean()) / q[x].std()
    m = smf.ols(f"{outcome} ~ xz + {ctrl}", q).fit(cov_type="HC3")
    b, p2 = m.params["xz"], m.pvalues["xz"]
    p1 = p2 / 2 if np.sign(b) == sign else 1 - p2 / 2
    return {"x": x, "n": int(len(q)), "beta_pct_points_per_sd": float(b * 100), "ci": (m.conf_int().loc["xz"] * 100).tolist(),
            "p_one_sided": float(p1), "beta_std": float(b / q[outcome].std())}


def loco(d, x):
    q = d.dropna(subset=["poe", x, "forty_z", "weight_z", "log_pick"]).copy()
    q["xz"] = (q[x] - q[x].mean()) / q[x].std()
    ctrl = CTRL.replace(" + C(draft_year)", "")
    ys, p0, p1 = [], [], []
    for yr in sorted(q.draft_year.unique()):
        tr, te = q[q.draft_year != yr], q[q.draft_year == yr]
        ys += list(te.poe); p0 += list(smf.ols(f"poe ~ {ctrl}", tr).fit().predict(te)); p1 += list(smf.ols(f"poe ~ xz + {ctrl}", tr).fit().predict(te))
    y, p0, p1 = map(np.array, (ys, p0, p1)); sst = ((y - y.mean()) ** 2).sum()
    r0, r1 = 1 - ((y - p0) ** 2).sum() / sst, 1 - ((y - p1) ** 2).sum() / sst
    return {"n": int(len(y)), "oos_r2_base": float(r0), "oos_r2_plus": float(r1), "delta": float(r1 - r0)}


def main():
    out = {"seed": SEED}
    sign = {"DL": +1, "OL": -1}
    data = {g: frame(g, 100) for g in ("DL", "OL")}
    prim = {g: fit(data[g], "pace_c", sign[g]) for g in ("DL", "OL")}
    _, holm, *_ = multipletests([prim["DL"]["p_one_sided"], prim["OL"]["p_one_sided"]], method="holm")
    for g, h in zip(("DL", "OL"), holm):
        prim[g]["p_holm"] = float(h)
    out["primary"] = prim
    out["loco"] = {g: loco(data[g], "pace_c") for g in ("DL", "OL")}
    sens = {}
    for g in ("DL", "OL"):
        d200 = frame(g, 200)
        sens[g] = {"no_forty": fit(data[g], "pace_c", sign[g], ctrl=CTRL.replace("forty_z + ", "")),
                   "min_200": fit(d200, "pace_c", sign[g]),
                   "raw_poe": fit(data[g], "pace_c", sign[g], outcome="poe_raw"),
                   "cod_decel": fit(data[g], "cod_decel_c", sign[g]),
                   "exploratory_agility_time": fit(data[g], "agility", -sign[g])}   # lower time = more agile
    out["sensitivity"] = sens
    out["n_players"] = {g: int(len(data[g])) for g in data}
    OUT.write_text(json.dumps(out, indent=1, default=float))
    show = lambda t, s: print(f"{t:34s} n={s['n']:3d}  b={s['beta_pct_points_per_sd']:+.2f} pp/SD [{s['ci'][0]:+.2f}, {s['ci'][1]:+.2f}]  std={s['beta_std']:+.2f}  p1={s['p_one_sided']:.3f}" + (f"  p_holm={s['p_holm']:.3f}" if "p_holm" in s else ""))
    print("players with >=100 snaps and Combine data:", out["n_players"])
    for g in ("DL", "OL"):
        show(f"PRIMARY {g} pace", prim[g]); L = out["loco"][g]
        print(f"   LOCO R2 base={L['oos_r2_base']:.3f} +pace={L['oos_r2_plus']:.3f} delta={L['delta']:+.3f} n={L['n']}")
        for k, s in sens[g].items():
            show(f"   {g} {k}", s)


if __name__ == "__main__":
    main()
