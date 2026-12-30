"""Run H-D1, lineman movement transfer (reports/methodology.md section 6). Aggregates only.

Needs interim/lineman_game.parquet (scripts/build_lineman_game.py) and interim/dl_burst.parquet.
Output: results/h_d1_results.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import polars as pl
import statsmodels.formula.api as smf
from scipy.stats import rankdata, spearmanr
from statsmodels.stats.multitest import multipletests

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts"))
from src import io  # noqa: E402
from run_direction_c import build as build_c  # noqa: E402
from run_h_c3 import frame as poe_frame  # noqa: E402

SEED = 2027
OUT = ROOT / "results/h_d1_results.json"
MIN_RUSH, MIN_PLAYS = 50, 100


def game_plays() -> pl.DataFrame:
    d = pl.read_parquet(io.parquet_path("lineman_game")).filter(pl.col("vmax") <= 12)
    cell = ["combine_position", "lined_up_position", "dropback"]
    d = d.with_columns(vmax_adj=pl.col("vmax") - pl.col("vmax").mean().over(cell),
                       rush=(pl.col("combine_position") == "DL") & pl.col("blitzing").fill_null(False) & pl.col("dropback"))
    for c in ("v_05", "v_1s"):
        d = d.with_columns(pl.when("rush").then(pl.col(c)).alias(c))
        d = d.with_columns((pl.col(c) - pl.col(c).mean().over("lined_up_position")).alias(f"{c}_adj"))
    return d.sort("nfl_id", "game_id", "play_id")


def player_table(d: pl.DataFrame) -> pd.DataFrame:
    return (d.group_by("nfl_id", maintain_order=True).agg(
        pl.first("combine_position"), n_plays=pl.len(), n_rush=pl.col("v_1s").count(),
        edge_share=(pl.col("lined_up_position") == "EDGE").mean(),
        game_top=pl.col("vmax_adj").quantile(0.9), game_burst=pl.mean("v_1s_adj"), game_v05=pl.mean("v_05_adj"))
        .to_pandas())


def split_half(d: pl.DataFrame, group: str, col: str, stat: str, min_n: int) -> dict:
    q = d.filter(pl.col("combine_position") == group, pl.col(col).is_not_null())
    q = q.with_columns(half=pl.int_range(pl.len()).over("nfl_id") % 2, n=pl.len().over("nfl_id")).filter(pl.col("n") >= min_n)
    agg = pl.col(col).quantile(0.9) if stat == "p90" else pl.col(col).mean()
    w = q.group_by("nfl_id", "half").agg(v=agg).pivot(on="half", index="nfl_id", values="v").drop_nulls().sort("nfl_id")
    return {"players": w.height, "r": float(np.corrcoef(w["0"], w["1"])[0, 1])}


def rho(q: pd.DataFrame, x: str, y: str, sign: int = 1, n_boot: int = 2000) -> dict:
    q = q.dropna(subset=[x, y]).sort_values("nfl_id")
    r, p2 = spearmanr(q[x], q[y])
    rng = np.random.default_rng(SEED)
    a, b = q[x].to_numpy(), q[y].to_numpy()
    boot = [spearmanr(a[i], b[i])[0] for i in rng.integers(0, len(a), (n_boot, len(a)))]
    return {"x": x, "y": y, "n": int(len(q)), "rho": float(r), "ci": np.percentile(boot, [2.5, 97.5]).tolist(),
            "p_one_sided": float(p2 / 2 if np.sign(r) == sign else 1 - p2 / 2)}


def partial_rho(q: pd.DataFrame, x: str, y: str, z: list[str]) -> dict:
    q = q.dropna(subset=[x, y, *z])
    Z = np.column_stack([np.ones(len(q))] + [rankdata(q[c]) for c in z])
    res = [v - Z @ np.linalg.lstsq(Z, v, rcond=None)[0] for v in (rankdata(q[x]), rankdata(q[y]))]
    return {"n": int(len(q)), "controls": z, "rho": float(np.corrcoef(*res)[0, 1])}


def beyond(q: pd.DataFrame, x: str, y: str, clock: str) -> dict:
    q = q.dropna(subset=[x, y, clock, "weight_z", "log_pick"]).copy()
    for c in (x, clock):
        q[f"{c}_s"] = (q[c] - q[c].mean()) / q[c].std()
    base = f"{clock}_s + weight_z + log_pick + udfa"
    m = smf.ols(f"{y} ~ {x}_s + {base} + C(draft_year)", q).fit(cov_type="HC3")
    b, p2 = m.params[f"{x}_s"], m.pvalues[f"{x}_s"]
    ys, p0, p1 = [], [], []
    for yr in sorted(q.draft_year.unique()):
        tr, te = q[q.draft_year != yr], q[q.draft_year == yr]
        ys += list(te[y]); p0 += list(smf.ols(f"{y} ~ {base}", tr).fit().predict(te))
        p1 += list(smf.ols(f"{y} ~ {x}_s + {base}", tr).fit().predict(te))
    ys, p0, p1 = map(np.array, (ys, p0, p1)); sst = ((ys - ys.mean()) ** 2).sum()
    r0, r1 = 1 - ((ys - p0) ** 2).sum() / sst, 1 - ((ys - p1) ** 2).sum() / sst
    return {"n": int(len(q)), "beta": float(b), "ci": m.conf_int().loc[f"{x}_s"].tolist(), "beta_std": float(b / q[y].std()),
            "p_one_sided": float(p2 / 2 if b > 0 else 1 - p2 / 2), "clock_beta_std": float(m.params[f"{clock}_s"] / q[y].std()),
            "oos_r2_base": float(r0), "oos_r2_plus": float(r1), "delta": float(r1 - r0)}


def rounded(v):
    """Round floats to 10 decimals, so thread order cannot change the saved file."""
    if isinstance(v, dict):
        return {k: rounded(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [rounded(x) for x in v]
    return round(float(v), 10) if isinstance(v, (float, np.floating)) else v


def main() -> None:
    d = game_plays()
    out: dict = {"seed": SEED, "plays": d.height}
    out["reliability"] = {
        "DL_game_burst": split_half(d, "DL", "v_1s_adj", "mean", MIN_RUSH),
        "DL_game_top": split_half(d, "DL", "vmax_adj", "p90", MIN_PLAYS),
        "OL_game_top": split_half(d, "OL", "vmax_adj", "p90", MIN_PLAYS)}

    c = build_c()[["nfl_id", "draft_year", "pace_c", "forty_z", "weight_z", "log_pick", "draft_overall_pick"]].copy()
    c["udfa"] = c.draft_overall_pick.isna().astype(int)
    b = (pl.read_parquet(io.interim_dir() / "dl_burst.parquet").filter(pl.col("detected"))
         .group_by("nfl_id", "drill").agg(pl.mean("v_1s")).pivot(on="drill", index="nfl_id", values="v_1s").to_pandas()
         .rename(columns={"PASS_RUSH_DRILL": "prd_v_1s", "FORTY_YARD_DASH": "f40_v_1s"}))
    split = io.load("combine_results").select("nfl_id", "ten_yd_split").to_pandas()
    p = player_table(d)
    n0 = len(p)
    p = p.merge(c, on="nfl_id", how="left").merge(b, on="nfl_id", how="left").merge(split, on="nfl_id", how="left")
    assert len(p) == n0
    dl, ol = p[p.combine_position == "DL"], p[p.combine_position == "OL"]
    dl_b, dl_t, ol_t = dl[dl.n_rush >= MIN_RUSH], dl[dl.n_plays >= MIN_PLAYS], ol[ol.n_plays >= MIN_PLAYS]
    out["players"] = {"DL_burst": len(dl_b), "DL_top": len(dl_t), "OL_top": len(ol_t)}
    out["positive_control"] = {"DL": rho(dl_t, "forty_z", "game_top", -1), "OL": rho(ol_t, "forty_z", "game_top", -1)}

    prim = {"DL_burst": rho(dl_b, "prd_v_1s", "game_burst"), "DL_pace": rho(dl_t, "pace_c", "game_top"),
            "OL_pace": rho(ol_t, "pace_c", "game_top")}
    holm = multipletests([v["p_one_sided"] for v in prim.values()], method="holm")[1]
    for v, h in zip(prim.values(), holm):
        v["p_holm"] = float(h)
    out["primary"] = prim
    out["beyond"] = {"DL_burst": beyond(dl_b, "prd_v_1s", "game_burst", "ten_yd_split"),
                     "DL_pace": beyond(dl_t, "pace_c", "game_top", "forty_z"), "OL_pace": beyond(ol_t, "pace_c", "game_top", "forty_z")}
    out["secondary"] = {
        "DL f40_v_1s vs game burst": rho(dl_b, "f40_v_1s", "game_burst"),
        "DL prd_v_1s vs game speed at 0.5 s": rho(dl_b, "prd_v_1s", "game_v05"),
        "DL 10-yd split vs game burst": rho(dl_b, "ten_yd_split", "game_burst", -1),
        "DL burst >=200 rushes": rho(dl[dl.n_rush >= 200], "prd_v_1s", "game_burst"),
        "DL pace >=200 plays": rho(dl[dl.n_plays >= 200], "pace_c", "game_top"),
        "OL pace >=200 plays": rho(ol[ol.n_plays >= 200], "pace_c", "game_top"),
        "DL burst EDGE": rho(dl_b[dl_b.edge_share >= 0.5], "prd_v_1s", "game_burst"),
        "DL burst interior": rho(dl_b[dl_b.edge_share < 0.5], "prd_v_1s", "game_burst"),
        "DL pace EDGE": rho(dl_t[dl_t.edge_share >= 0.5], "pace_c", "game_top"),
        "DL pace interior": rho(dl_t[dl_t.edge_share < 0.5], "pace_c", "game_top")}
    out["partial_weight"] = {"DL_burst": partial_rho(dl_b, "prd_v_1s", "game_burst", ["weight_z"]),
                             "DL_pace": partial_rho(dl_t, "pace_c", "game_top", ["weight_z"]),
                             "OL_pace": partial_rho(ol_t, "pace_c", "game_top", ["weight_z"])}
    poe = {g: poe_frame(g, 100)[["nfl_id", "poe"]] for g in ("DL", "OL")}
    out["exploratory_outcome"] = {
        "DL game burst vs pressure": rho(dl_b.merge(poe["DL"], on="nfl_id"), "game_burst", "poe"),
        "DL game top speed vs pressure": rho(dl_t.merge(poe["DL"], on="nfl_id"), "game_top", "poe"),
        "OL game top speed vs pressure allowed": rho(ol_t.merge(poe["OL"], on="nfl_id"), "game_top", "poe", -1)}
    OUT.write_text(json.dumps(rounded(out), indent=1, default=float), encoding="utf-8")

    def show(tag: str, s: dict) -> None:
        extra = f" Holm={s['p_holm']:.4f}" if "p_holm" in s else ""
        print(f"  {tag:40s} n={s['n']:3d} rho={s['rho']:+.2f} [{s['ci'][0]:+.2f}, {s['ci'][1]:+.2f}] p1={s['p_one_sided']:.4f}{extra}")
    print("players", out["players"]); print("GATE 1 split-half", out["reliability"])
    for title, block in (("GATE 2 40 time vs game top speed", "positive_control"), ("PRIMARY", "primary"),
                         ("SECONDARY", "secondary"), ("EXPLORATORY", "exploratory_outcome")):
        print(title)
        for k, s in out[block].items():
            show(k, s)
    print("PARTIAL (weight)", {k: (v["n"], round(v["rho"], 2)) for k, v in out["partial_weight"].items()})
    print("BEYOND stopwatch, weight, pick, class")
    for k, s in out["beyond"].items():
        print(f"  {k:10s} n={s['n']} b={s['beta']:+.3f} yd/s per SD [{s['ci'][0]:+.3f}, {s['ci'][1]:+.3f}] std={s['beta_std']:+.2f} p1={s['p_one_sided']:.4f} "
              f"| stopwatch std={s['clock_beta_std']:+.2f} | OOS R2 {s['oos_r2_base']:.3f} -> {s['oos_r2_plus']:.3f} (delta {s['delta']:+.3f})")


if __name__ == "__main__":
    main()
