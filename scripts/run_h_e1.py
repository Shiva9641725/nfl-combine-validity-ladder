"""Run H-E1: H-C3 (DL) repeated for three kinds of pressure (reports/methodology.md section 7). Exploratory. Aggregates only.

The model, checks and shrinkage are the original functions from run_h_c3, run_h_b1, run_h_d1 and run_h_d1_diagnostics.
Output: results/h_e1_results.json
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
from run_h_b1 import eb_shrink  # noqa: E402
from run_h_c3 import CTRL, fit as fit_c3, loco, poe  # noqa: E402
from run_h_d1 import MIN_RUSH, game_plays, player_table, rho, rounded  # noqa: E402
from run_h_d1_diagnostics import partial  # noqa: E402
from run_measurement_checks import split_half  # noqa: E402

OUT = ROOT / "results/h_e1_results.json"
SIGN = {"original": +1, "time": -1, "quick": +1, "unblocked": +1}
NEW = ["time", "quick", "unblocked"]
PLAY_COL = {"original": "y_original", "time": "time_to_pressure", "quick": "y_quick", "unblocked": "y_unblocked"}


def fit(d: pd.DataFrame, x: str, sign: int, outcome: str = "poe", ctrl: str = CTRL) -> dict:
    """run_h_c3.fit, plus a guard. A player with leverage 1 (for example the only undrafted one) is fitted perfectly, so his HC3
    term is 0/0 and the interval is numerical noise. He does not affect beta. If there is one, the errors are computed without him."""
    s = fit_c3(d, x, sign, outcome=outcome, ctrl=ctrl)
    q = d.dropna(subset=[outcome, x] + [c for c in ("forty_z", "weight_z", "log_pick") if c in ctrl]).copy()
    q["xz"] = (q[x] - q[x].mean()) / q[x].std()
    lev = smf.ols(f"{outcome} ~ xz + {ctrl}", q).fit().get_influence().hat_matrix_diag
    s["leverage_1_players"] = int((lev > 1 - 1e-8).sum())
    if s["leverage_1_players"]:
        k = q[lev <= 1 - 1e-8]
        m = smf.ols(f"{outcome} ~ xz + " + (ctrl if k.udfa.nunique() > 1 else ctrl.replace(" + udfa", "")), k).fit(cov_type="HC3")
        b, p2 = m.params["xz"], m.pvalues["xz"]
        assert abs(b * 100 - s["beta_pct_points_per_sd"]) < 1e-6
        s.update(ci=(m.conf_int().loc["xz"] * 100).tolist(), p_one_sided=float(p2 / 2 if np.sign(b) == sign else 1 - p2 / 2))
    return s


def rushes() -> pl.DataFrame:
    """Same play filter and alignment cells as run_h_c3.play_table("DL"), with all outcomes attached."""
    cr = io.load("combine_results").select("nfl_id", "combine_position")
    d = (io.scan("player_play")
         .filter(pl.col("game_id").is_in(io.reg_season_game_ids().implode()), ~pl.col("play_nullified_by_penalty").fill_null(False))
         .join(cr.lazy(), on="nfl_id")
         .filter(pl.col("combine_position") == "DL", pl.col("blitzing") == True, pl.col("pass_result").fill_null("") != "")  # noqa: E712
         .select("game_id", "play_id", "nfl_id", "lined_up_position", "time_to_pressure", "quick_pressure", "unblocked_pressure")
         .collect())
    main = ["EDGE", "INTERIOR_LINE"]
    return d.with_columns(
        cell=pl.when(pl.col("lined_up_position").is_in(main)).then(pl.col("lined_up_position")).otherwise(pl.lit("OTHER")),
        y_original=pl.col("time_to_pressure").is_not_null().cast(pl.Float64),
        y_quick=pl.col("quick_pressure").fill_null(False).cast(pl.Float64),
        y_unblocked=pl.col("unblocked_pressure").fill_null(False).cast(pl.Float64)).sort("nfl_id", "game_id", "play_id")


def rate_outcome(d: pl.DataFrame, col: str, min_n: int) -> pl.DataFrame:
    return poe(d.with_columns(y=pl.col(col)).with_columns(exp=pl.col("y").mean().over("cell")), min_n)


def time_outcome(d: pl.DataFrame, min_n: int, min_pressures: int = 2) -> pl.DataFrame:
    """Mean time to pressure minus the alignment mean, shrunk with the H-B1 normal model. poe is in seconds."""
    p = d.filter(pl.col("time_to_pressure").is_not_null()).with_columns(
        t_res=pl.col("time_to_pressure") - pl.col("time_to_pressure").mean().over("cell"))
    keep = d.group_by("nfl_id").agg(rush=pl.len()).filter(pl.col("rush") >= min_n)
    s = eb_shrink(p.filter(pl.col("nfl_id").is_in(keep["nfl_id"].implode())), "t_res", min_pressures)
    return s.select("nfl_id", k="n", poe="goe", poe_raw="goe_raw").join(keep.rename({"rush": "n"}), on="nfl_id")


def outcome(d: pl.DataFrame, name: str, min_n: int, **kw) -> pl.DataFrame:
    return time_outcome(d, min_n, **kw) if name == "time" else rate_outcome(d, PLAY_COL[name], min_n)


def shrink_weight(o: pl.DataFrame, name: str) -> dict:
    """How much of each player's own number survives shrinkage (0 = none, 1 = all)."""
    n, k = o["n"].to_numpy().astype(float), o["k"].to_numpy().astype(float)
    if name == "time":
        w = np.polyfit(o["poe_raw"], o["poe"], 1)[0]
        return {"slope_shrunk_on_raw": float(w)}
    p = k / n; mu = np.average(p, weights=n)
    tau2 = np.average((p - mu) ** 2, weights=n) - mu * (1 - mu) * np.mean(1 / n)
    ab = mu * (1 - mu) / max(tau2, 1e-6) - 1
    w = n / (n + ab)
    return {"tau_pp": float(100 * np.sqrt(max(tau2, 0))), "variance_floor_hit": bool(tau2 <= 1e-6), "weight_median": float(np.median(w)),
            "weight_min": float(w.min()), "weight_max": float(w.max())}


def attach(o: pl.DataFrame, c: pd.DataFrame, edge: pd.DataFrame) -> pd.DataFrame:
    return o.sort("nfl_id").to_pandas().merge(c, on="nfl_id").merge(edge, on="nfl_id")


def rescale(s: dict, name: str) -> dict:
    """run_h_c3.fit reports 100 x beta (percentage points). Time to pressure is in seconds."""
    f = 0.01 if name == "time" else 1.0
    return {"x": s["x"], "n": s["n"], "beta_per_sd": s["beta_pct_points_per_sd"] * f, "ci": [v * f for v in s["ci"]],
            "unit": "seconds" if name == "time" else "percentage points", "beta_std": s["beta_std"], "p_one_sided": s["p_one_sided"],
            "leverage_1_players": s["leverage_1_players"]}


def r2(q: pd.DataFrame, x: str) -> dict:
    q = q.dropna(subset=["poe", x, "forty_z", "weight_z", "log_pick"])
    m0, m1 = smf.ols(f"poe ~ {CTRL}", q).fit(), smf.ols(f"poe ~ {x} + {CTRL}", q).fit()
    return {"in_sample_base": m0.rsquared, "in_sample_plus": m1.rsquared, "adj_base": m0.rsquared_adj, "adj_plus": m1.rsquared_adj}


def main() -> None:
    d = rushes()
    c = pl.from_pandas(build_c()).filter(pl.col("combine_position") == "DL").select(
        "nfl_id", "draft_year", "pace_c", "cod_decel_c", "forty_z", "weight_z", "log_pick", "agility", "draft_overall_pick")
    c = c.with_columns(udfa=pl.col("draft_overall_pick").is_null().cast(pl.Int8)).to_pandas()
    edge = d.group_by("nfl_id").agg(edge_share=(pl.col("lined_up_position") == "EDGE").mean()).to_pandas()
    out: dict = {"status": "exploratory follow-up (methodology.md section 7)", "rushes": d.height,
                 "events": {k: int(d[PLAY_COL[k]].count() if k == "time" else d[PLAY_COL[k]].sum()) for k in SIGN}}

    res, data = {}, {}
    for name, sign in SIGN.items():
        o = outcome(d, name, 100); q = attach(o, c, edge); data[name] = q
        assert q.nfl_id.is_unique and len(q) == o.height
        noforty = CTRL.replace("forty_z + ", "")
        r = {"players": len(q), "events_per_player_median": float(q.k.median()), "players_zero_events": int((q.k == 0).sum()),
             "shrinkage": shrink_weight(o, name),
             "primary": rescale(fit(q, "pace_c", sign), name), "r2": r2(q, "pace_c"), "loco": loco(q, "pace_c")}
        q200 = attach(outcome(d, name, 200), c, edge)
        r["sensitivity"] = {
            "no_forty": rescale(fit(q, "pace_c", sign, ctrl=noforty), name), "min_200": rescale(fit(q200, "pace_c", sign), name),
            "raw": rescale(fit(q, "pace_c", sign, outcome="poe_raw"), name), "cod_decel": rescale(fit(q, "cod_decel_c", sign), name),
            "agility_time": rescale(fit(q, "agility", -sign), name)}
        if name == "time":
            q10 = attach(outcome(d, name, 100, min_pressures=10), c, edge)
            r["sensitivity"]["min_10_pressures"] = rescale(fit(q10, "pace_c", sign), name)
        r["groups"] = {}
        for g, sel in (("EDGE", q.edge_share >= 0.5), ("interior", q.edge_share < 0.5)):
            r["groups"][g] = {"players": int(sel.sum()), "model": rescale(fit(q[sel], "pace_c", sign), name),
                              "rho": rho(q[sel], "pace_c", "poe", sign), "loco": loco(q[sel], "pace_c")}
        if name == "time":
            r["split_half"] = {"min_20_pressures": split_half(d.filter(pl.col("time_to_pressure").is_not_null()), "time_to_pressure", 20)}
        else:
            r["split_half"] = {"min_200_rushes": split_half(d, PLAY_COL[name], 200)}
        res[name] = r

    c3 = json.loads((ROOT / "results/h_c3_results.json").read_text(encoding="utf-8"))
    ol = c3["primary"]["OL"]["p_one_sided"]
    p_new = [res[k]["primary"]["p_one_sided"] for k in NEW]
    h3 = multipletests(p_new, method="holm")[1]
    h5 = multipletests([res["original"]["primary"]["p_one_sided"], ol, *p_new], method="holm")[1]
    for k, a, b in zip(NEW, h3, h5[2:]):
        res[k]["primary"].update(p_holm_3=float(a), p_holm_5=float(b))
    res["original"]["primary"]["p_holm_registered"] = c3["primary"]["DL"]["p_holm"]
    out["pace"] = res

    # Gate: the original result must come back unchanged
    a, b = res["original"], c3
    pairs = [(a["primary"]["beta_per_sd"], b["primary"]["DL"]["beta_pct_points_per_sd"]), (a["primary"]["p_one_sided"], b["primary"]["DL"]["p_one_sided"]),
             (a["loco"]["delta"], b["loco"]["DL"]["delta"]), (a["loco"]["oos_r2_base"], b["loco"]["DL"]["oos_r2_base"])]
    old = {"no_forty": "no_forty", "min_200": "min_200", "raw": "raw_poe", "cod_decel": "cod_decel", "agility_time": "exploratory_agility_time"}
    pairs += [(a["sensitivity"][k]["beta_per_sd"], b["sensitivity"]["DL"][v]["beta_pct_points_per_sd"]) for k, v in old.items()]

    # H-D1 exploratory link: game burst vs each outcome
    gp = game_plays()
    pt = player_table(gp.filter(pl.col("combine_position") == "DL"))
    pt = pt[pt.n_rush >= MIN_RUSH].merge(build_c()[["nfl_id", "weight_z", "log_pick"]], on="nfl_id")
    half = d.select("game_id", "play_id", "nfl_id", "cell", *[v for v in PLAY_COL.values()])
    rush = gp.filter(pl.col("rush")).select("game_id", "play_id", "nfl_id", "lined_up_position", "v_1s_adj").join(half, on=["game_id", "play_id", "nfl_id"])
    rush = rush.with_columns(half=(pl.col("game_id").rank("dense").over("nfl_id") % 2).cast(pl.Int64))
    burst = {}
    for name, sign in SIGN.items():
        q = pt.merge(data[name][["nfl_id", "poe"]], on="nfl_id")
        s = {"rho": rho(q, "game_burst", "poe", sign), "partial": partial(q, "game_burst", "poe", ["weight_z", "edge_share", "log_pick"])}
        s["groups"] = {g: rho(q[m], "game_burst", "poe", sign) for g, m in (("EDGE", q.edge_share >= 0.5), ("interior", q.edge_share < 0.5))}
        col = PLAY_COL[name]
        w = rush.with_columns(h=pl.col(col) - pl.col(col).mean().over("lined_up_position")).group_by("nfl_id", "half").agg(
            b=pl.mean("v_1s_adj"), h=pl.mean("h"), n=pl.len()).filter(pl.col("n") >= MIN_RUSH)
        w = w.pivot(on="half", index="nfl_id", values=["b", "h"]).drop_nulls().to_pandas()
        s["split_games"] = {"burst_odd_outcome_even": rho(w, "b_1", "h_0", sign), "burst_even_outcome_odd": rho(w, "b_0", "h_1", sign)}
        burst[name] = s
    for k, v in zip(NEW, multipletests([burst[k]["rho"]["p_one_sided"] for k in NEW], method="fdr_bh")[1]):
        burst[k]["rho"]["q_bh_3"] = float(v)
    out["game_burst"] = burst
    d1 = json.loads((ROOT / "results/h_d1_results.json").read_text(encoding="utf-8"))["exploratory_outcome"]["DL game burst vs pressure"]
    dx = json.loads((ROOT / "results/h_d1_diagnostics.json").read_text(encoding="utf-8"))
    o = burst["original"]
    pairs += [(o["rho"]["rho"], d1["rho"]), (o["rho"]["ci"][0], d1["ci"][0]), (o["partial"]["rho"], dx["burst_vs_pressure_partial"]["rho"]),
              (o["split_games"]["burst_odd_outcome_even"]["rho"], dx["split_games"]["burst_odd_vs_pressure_even"]["rho"]),
              (o["split_games"]["burst_even_outcome_odd"]["rho"], dx["split_games"]["burst_even_vs_pressure_odd"]["rho"])]
    gap = max(abs(x - y) for x, y in pairs)
    assert gap < 1e-8, pairs
    out["reproduction_gate"] = {"values_compared": len(pairs), "passed": True}
    m = data["original"][["nfl_id", "poe"]].rename(columns={"poe": "original"})
    for k in NEW:
        m = m.merge(data[k][["nfl_id", "poe"]].rename(columns={"poe": k}), on="nfl_id", how="left")
    out["outcome_overlap_spearman"] = m.drop(columns="nfl_id").corr(method="spearman").to_dict()
    OUT.write_text(json.dumps(rounded(out), indent=1, default=float), encoding="utf-8")

    print("GATE passed: original reproduced on", len(pairs), "values, max gap", f"{gap:.1e}", "| rushes", d.height, out["events"])
    f = lambda s: f"n={s['n']:2d} b={s['beta_per_sd']:+.3f} [{s['ci'][0]:+.3f}, {s['ci'][1]:+.3f}] std={s['beta_std']:+.2f} p1={s['p_one_sided']:.3f} lev1={s['leverage_1_players']}"  # noqa: E731
    g = lambda s: f"n={s['n']:2d} rho={s['rho']:+.2f} [{s['ci'][0]:+.2f}, {s['ci'][1]:+.2f}] p1={s.get('p_one_sided', np.nan):.3f}"  # noqa: E731
    for k, r in res.items():
        print(f"\n== {k}: players {r['players']}, events/player {r['events_per_player_median']}, zero {r['players_zero_events']}, shrink {r['shrinkage']}")
        print("  split-half", r["split_half"]); print("  PRIMARY", f(r["primary"]), {a: round(v, 3) for a, v in r["primary"].items() if a.startswith("p_holm")})
        print("  R2", {a: round(v, 3) for a, v in r["r2"].items()}, "LOCO", {a: round(v, 3) for a, v in r["loco"].items()})
        for a, s in r["sensitivity"].items():
            print(f"    {a:18s}", f(s))
        for a, s in r["groups"].items():
            print(f"    {a:18s}", f(s["model"]), "|", g(s["rho"]), "| LOCO delta", round(s["loco"]["delta"], 3))
        s = burst[k]
        print("  BURST", g(s["rho"]), "q", s["rho"].get("q_bh_3"), "| partial", g(s["partial"]))
        for a, v in {**s["groups"], **s["split_games"]}.items():
            print(f"    {a:26s}", g(v))
    print("\noverlap"); print(m.drop(columns="nfl_id").corr(method="spearman").round(2))


if __name__ == "__main__":
    main()
