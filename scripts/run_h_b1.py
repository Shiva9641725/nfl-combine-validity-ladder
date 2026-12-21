"""Run the pre-registered H-B1 analysis (reports/methodology.md section 3). Writes aggregates only.

Needs interim/dl_burst.parquet (built in Phase B gate checks from src/features/burst.py).
Output: results/h_b1_results.json.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import polars as pl
import statsmodels.formula.api as smf
from scipy.stats import spearmanr
from statsmodels.stats.multitest import multipletests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src import io  # noqa: E402

SEED = 2027
OUT = Path("results/h_b1_results.json")
B0 = "ten_yd_split_z + weight_z + log_pick_z + udfa + edge_share_z + C(draft_year)"


def eb_shrink(df: pl.DataFrame, value: str, min_n: int) -> pl.DataFrame:
    g = df.group_by("nfl_id").agg(n=pl.len(), raw=pl.mean(value), var=pl.var(value),
                                  edge_share=(pl.col("lined_up_position") == "EDGE").mean())
    g = g.filter(pl.col("n") >= min_n)
    n, m = g["n"].to_numpy().astype(float), g["raw"].to_numpy()
    sig2 = float(np.average(g["var"].to_numpy(), weights=n - 1))
    grand = float(np.average(m, weights=n))
    tau2 = max(float(np.var(m, ddof=1) - np.mean(sig2 / n)), 1e-6)
    w = n / (n + sig2 / tau2)
    return g.with_columns(goe=pl.Series(grand + w * (m - grand)), goe_raw=pl.Series(m))


def build(min_n: int = 50) -> pd.DataFrame:
    cr = io.load("combine_results")
    players = io.load("players").select("nfl_id", "draft_overall_pick")
    dl = cr.filter(pl.col("combine_position") == "DL")
    pp = (io.scan("player_play")
          .filter(pl.col("nfl_id").is_in(dl["nfl_id"].implode()), pl.col("game_id").is_in(io.reg_season_game_ids().implode()),
                  pl.col("player_get_off").is_not_null(), ~pl.col("play_nullified_by_penalty").fill_null(False))
          .select("nfl_id", "player_get_off", "lined_up_position", "pass_result").collect()
          .with_columns(dropback=pl.col("pass_result").fill_null("") != "", lined_up_position=pl.col("lined_up_position").fill_null("NA")))
    pp = pp.with_columns(go_res=pl.col("player_get_off") - pl.col("player_get_off").mean().over("lined_up_position", "dropback"))
    goe = eb_shrink(pp, "go_res", min_n)
    burst = pl.read_parquet(io.interim_dir() / "dl_burst.parquet").filter(pl.col("detected"))
    feats = burst.group_by("nfl_id", "drill").agg(pl.mean("v_1s"), pl.mean("d_1s"), pl.mean("a_peak_1s"), att=pl.len())
    wide = (feats.filter(pl.col("drill") == "PASS_RUSH_DRILL").select("nfl_id", prd_v_1s="v_1s", prd_d_1s="d_1s", prd_a_peak_1s="a_peak_1s", prd_att="att")
            .join(feats.filter(pl.col("drill") == "FORTY_YARD_DASH").select("nfl_id", f40_v_1s="v_1s"), on="nfl_id", how="full", coalesce=True))
    df = (goe.join(dl.select("nfl_id", "draft_year", "ten_yd_split", "combine_weight"), on="nfl_id")
          .join(players, on="nfl_id", how="left").join(wide, on="nfl_id", how="left")
          .with_columns(udfa=pl.col("draft_overall_pick").is_null().cast(pl.Int8),
                        log_pick=pl.col("draft_overall_pick").fill_null(260).log()))
    d = df.to_pandas()
    for c, src in [("weight_z", "combine_weight"), ("log_pick_z", "log_pick"), ("edge_share_z", "edge_share"), ("ten_yd_split_z", "ten_yd_split")]:
        d[c] = (d[src] - d[src].mean()) / d[src].std()
    return d


def fit(d: pd.DataFrame, x: str, outcome: str = "goe", controls: str = B0) -> dict:
    cols = [outcome, x] + [c for c in ["ten_yd_split_z", "weight_z", "log_pick_z", "udfa", "edge_share_z", "draft_year"] if c in controls or c == "draft_year"]
    q = d.dropna(subset=cols).copy()
    q["xz"] = (q[x] - q[x].mean()) / q[x].std()
    m = smf.ols(f"{outcome} ~ xz + {controls}", q).fit(cov_type="HC3")
    m0 = smf.ols(f"{outcome} ~ {controls}", q).fit()
    p_one = m.pvalues["xz"] / 2 if m.params["xz"] < 0 else 1 - m.pvalues["xz"] / 2
    return {"x": x, "n": int(len(q)), "beta_per_sd": float(m.params["xz"]), "ci": m.conf_int().loc["xz"].tolist(),
            "p_one_sided": float(p_one), "beta_std": float(m.params["xz"] / q[outcome].std()),
            "r2_b0": float(m0.rsquared), "r2_full": float(m.rsquared)}


def loco(d: pd.DataFrame, x: str, controls: str = B0.replace(" + C(draft_year)", "")) -> dict:
    cols = ["goe", x, "ten_yd_split_z", "weight_z", "log_pick_z", "udfa", "edge_share_z", "draft_year"]
    q = d.dropna(subset=cols).copy()
    q["xz"] = (q[x] - q[x].mean()) / q[x].std()
    pred0, pred1, ys = [], [], []
    for yr in sorted(q["draft_year"].unique()):
        tr, te = q[q.draft_year != yr], q[q.draft_year == yr]
        m0 = smf.ols(f"goe ~ {controls}", tr).fit(); m1 = smf.ols(f"goe ~ xz + {controls}", tr).fit()
        pred0 += list(m0.predict(te)); pred1 += list(m1.predict(te)); ys += list(te["goe"])
    y, p0, p1 = map(np.array, (ys, pred0, pred1))
    sst = ((y - y.mean()) ** 2).sum()
    r0, r1 = 1 - ((y - p0) ** 2).sum() / sst, 1 - ((y - p1) ** 2).sum() / sst
    return {"x": x, "n": int(len(y)), "oos_r2_b0": float(r0), "oos_r2_b0_plus_burst": float(r1), "delta": float(r1 - r0)}


def main() -> None:
    d = build(50)
    out = {"seed": SEED, "n_players_goe": int(len(d)), "n_with_prd": int(d["prd_v_1s"].notna().sum()),
           "n_with_split": int(d["ten_yd_split"].notna().sum())}
    out["primary"] = fit(d, "prd_v_1s")
    out["primary_loco"] = loco(d, "prd_v_1s")
    sec = [fit(d, x) for x in ("f40_v_1s", "prd_d_1s", "prd_a_peak_1s")]
    _, q, *_ = multipletests([s["p_one_sided"] for s in sec], method="fdr_bh")
    for s, qq in zip(sec, q):
        s["q_bh"] = float(qq)
    out["secondary"] = sec
    out["secondary_loco_f40"] = loco(d, "f40_v_1s")
    biv = {}
    for x in ("prd_v_1s", "f40_v_1s", "ten_yd_split"):
        q2 = d.dropna(subset=[x, "goe"]); r, p = spearmanr(q2[x], q2["goe"]); biv[x] = {"rho": float(r), "p": float(p), "n": int(len(q2))}
    out["bivariate_spearman"] = biv
    no_split = B0.replace("ten_yd_split_z + ", "")
    d100 = build(100)
    out["sensitivity"] = {
        "no_split_control": fit(d, "prd_v_1s", controls=no_split),
        "min_100_plays": fit(d100, "prd_v_1s"),
        "raw_goe": fit(d, "prd_v_1s", outcome="goe_raw"),
        "edge_majority": fit(d[d.edge_share >= 0.5], "prd_v_1s", controls=B0.replace(" + edge_share_z", "")),
        "interior_majority": fit(d[d.edge_share < 0.5], "prd_v_1s", controls=B0.replace(" + edge_share_z", "")),
        "f40_no_split_control": fit(d, "f40_v_1s", controls=no_split),
    }
    OUT.write_text(json.dumps(out, indent=1, default=float))

    print(f"players with GOE (>=50 plays): {out['n_players_goe']} | with pass-rush burst: {out['n_with_prd']} | with 10-yd split: {out['n_with_split']}")
    def show(tag, s):
        print(f"{tag:28s} n={s['n']:3d}  b={s['beta_per_sd']*1000:+6.1f} ms/SD [{s['ci'][0]*1000:+.1f}, {s['ci'][1]*1000:+.1f}]  "
              f"std beta={s['beta_std']:+.2f}  p1={s['p_one_sided']:.4f}  R2 {s['r2_b0']:.2f}->{s['r2_full']:.2f}" + (f"  q={s['q_bh']:.3f}" if "q_bh" in s else ""))
    show("PRIMARY prd_v_1s", out["primary"])
    L = out["primary_loco"]; print(f"  LOCO out-of-sample R2: B0={L['oos_r2_b0']:.3f}  B0+burst={L['oos_r2_b0_plus_burst']:.3f}  delta={L['delta']:+.3f} (n={L['n']})")
    for s in sec:
        show(f"SECONDARY {s['x']}", s)
    L = out["secondary_loco_f40"]; print(f"  LOCO f40: B0={L['oos_r2_b0']:.3f} +burst={L['oos_r2_b0_plus_burst']:.3f} delta={L['delta']:+.3f}")
    print("bivariate:", {k: (round(v['rho'], 2), round(v['p'], 4), v['n']) for k, v in biv.items()})
    for k, s in out["sensitivity"].items():
        show(f"SENS {k}", s)


if __name__ == "__main__":
    main()
