"""Run the pre-registered Direction C analyses (reports/methodology.md section 4). Aggregates only.

Output: results/direction_c_results.json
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

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src import io  # noqa: E402
from src.features.drill_agility import EXCLUDED_DRILLS  # noqa: E402

SEED = 2027
OUT = Path("results/direction_c_results.json")
POS = ["DB", "DL", "OL", "TE", "WR"]
METRICS = ["pace", "active_time", "cod_decel"]


def build() -> pd.DataFrame:
    ag = pl.read_parquet(io.interim_dir() / "drill_agility.parquet").filter(pl.col("ok"))
    cr = io.load("combine_results")
    pk = io.load("players").select("nfl_id", "draft_overall_pick")
    a = ag.join(cr.select("nfl_id", "combine_position"), on="nfl_id").filter(~pl.col("drill_name").is_in(list(EXCLUDED_DRILLS)))
    inc = (a.group_by("combine_position", "drill_name").agg(att=pl.len(), cod=pl.median("n_cod"))
           .filter(pl.col("att") >= 30, pl.col("cod") >= 1).select("combine_position", "drill_name"))
    a = a.join(inc, on=["combine_position", "drill_name"])
    g = ["drill_name", "draft_year", "combine_position"]
    a = a.with_columns([((pl.col(m) - pl.col(m).mean().over(g)) / pl.col(m).std().over(g)).fill_nan(None).alias(m) for m in METRICS])
    comp = (a.group_by("nfl_id", "drill_name").agg([pl.mean(m) for m in METRICS])
            .group_by("nfl_id").agg([pl.mean(m).alias(f"{m}_c") for m in METRICS], n_drills=pl.len()))
    zpos = lambda c: ((pl.col(c) - pl.col(c).mean().over("combine_position")) / pl.col(c).std().over("combine_position"))
    df = (cr.join(comp, on="nfl_id", how="left").join(pk, on="nfl_id", how="left")
          .with_columns(cone_z=zpos("three_cone"), shuttle_z=zpos("short_shuttle"), forty_z=zpos("forty"),
                        weight_z=zpos("combine_weight"),
                        log_pick=pl.col("draft_overall_pick").fill_null(260).log(),
                        tested=(pl.col("three_cone").is_not_null() | pl.col("short_shuttle").is_not_null()).cast(pl.Int8))
          .with_columns(agility=pl.mean_horizontal("cone_z", "shuttle_z")))
    return df.to_pandas()


def boot_rho(x, y, n=2000, seed=SEED):
    rng = np.random.default_rng(seed)
    ok = ~(np.isnan(x) | np.isnan(y)); x, y = x[ok], y[ok]
    r, p = spearmanr(x, y)
    bs = [spearmanr(x[i], y[i])[0] for i in (rng.integers(0, len(x), len(x)) for _ in range(n))]
    return {"rho": float(r), "ci": np.nanpercentile(bs, [2.5, 97.5]).tolist(), "p_one_sided": float(p / 2 if r < 0 else 1 - p / 2), "n": int(len(x))}


def partial(x, y, covs):
    ok = ~(np.isnan(x) | np.isnan(y) | np.isnan(covs).any(1))
    C = np.column_stack([np.ones(ok.sum())] + [rankdata(c) for c in covs[ok].T])
    rx, ry = rankdata(x[ok]), rankdata(y[ok])
    ex = rx - C @ np.linalg.lstsq(C, rx, rcond=None)[0]; ey = ry - C @ np.linalg.lstsq(C, ry, rcond=None)[0]
    r = float(np.corrcoef(ex, ey)[0, 1]); n = int(ok.sum())
    from scipy.stats import t
    tt = r * np.sqrt((n - 2 - covs.shape[1]) / (1 - r ** 2))
    return {"rho": r, "n": n, "p_one_sided": float(t.cdf(tt, n - 2 - covs.shape[1]))}


def loco(d: pd.DataFrame) -> dict:
    q = d.dropna(subset=["agility", "pace_c", "forty_z", "weight_z"])
    ys, p0, p1 = [], [], []
    for yr in sorted(q.draft_year.unique()):
        tr, te = q[q.draft_year != yr], q[q.draft_year == yr]
        m0 = smf.ols("agility ~ forty_z + weight_z + C(combine_position)", tr).fit()
        m1 = smf.ols("agility ~ forty_z + weight_z + pace_c + C(combine_position)", tr).fit()
        ys += list(te.agility); p0 += list(m0.predict(te)); p1 += list(m1.predict(te))
    y, p0, p1 = map(np.array, (ys, p0, p1)); sst = ((y - y.mean()) ** 2).sum()
    r0, r1 = 1 - ((y - p0) ** 2).sum() / sst, 1 - ((y - p1) ** 2).sum() / sst
    full = smf.ols("agility ~ forty_z + weight_z + pace_c + C(combine_position)", q).fit(cov_type="HC3")
    return {"n": int(len(y)), "oos_r2_base": float(r0), "oos_r2_plus_pace": float(r1), "delta": float(r1 - r0),
            "b_pace_in_sample": float(full.params["pace_c"]), "ci_pace": full.conf_int().loc["pace_c"].tolist()}


def smd(d: pd.DataFrame, col: str, seed=SEED) -> dict:
    q = d.dropna(subset=[col])
    a, b = q[q.tested == 1][col].to_numpy(), q[q.tested == 0][col].to_numpy()
    f = lambda a, b: (a.mean() - b.mean()) / np.sqrt((a.var(ddof=1) + b.var(ddof=1)) / 2)
    rng = np.random.default_rng(seed)
    bs = [f(a[rng.integers(0, len(a), len(a))], b[rng.integers(0, len(b), len(b))]) for _ in range(2000)]
    return {"smd_tested_minus_optout": float(f(a, b)), "ci": np.percentile(bs, [2.5, 97.5]).tolist(), "n_tested": len(a), "n_optout": len(b)}


def main() -> None:
    d = build()
    t = d[d.tested == 1]
    out = {"seed": SEED, "players": int(len(d)), "testers": int(len(t)), "with_pace": int(d.pace_c.notna().sum())}
    out["H_C1_primary"] = boot_rho(t.pace_c.to_numpy(float), t.agility.to_numpy(float))
    per = {p: boot_rho(t[t.combine_position == p].pace_c.to_numpy(float), t[t.combine_position == p].agility.to_numpy(float), n=1000) for p in POS}
    sec = {"partial_forty_weight": partial(t.pace_c.to_numpy(float), t.agility.to_numpy(float), t[["forty_z", "weight_z"]].to_numpy(float)),
           "active_time_c": boot_rho(t.active_time_c.to_numpy(float) * -1, t.agility.to_numpy(float), n=1000),   # sign: shorter time = better
           "cod_decel_c": boot_rho(t.cod_decel_c.to_numpy(float), t.agility.to_numpy(float), n=1000)}
    keys = [f"pos_{p}" for p in POS] + list(sec)
    ps = [per[p]["p_one_sided"] for p in POS] + [sec[k]["p_one_sided"] for k in sec]
    _, q, *_ = multipletests(ps, method="fdr_bh")
    out["H_C1_per_position"] = per
    out["H_C1_secondary"] = sec
    out["H_C1_bh_q"] = dict(zip(keys, map(float, q)))
    out["H_C1_loco"] = loco(t)
    out["forty_vs_agility_context"] = boot_rho(t.forty_z.to_numpy(float) * -1, t.agility.to_numpy(float), n=1000)
    out["pace_vs_forty_context"] = boot_rho(d.pace_c.to_numpy(float), d.forty_z.to_numpy(float), n=1000)
    out["H_C2_smd"] = {c: smd(d, c) for c in ("pace_c", "forty_z", "weight_z", "log_pick")}
    out["H_C2_smd_by_position"] = {p: {c: smd(d[d.combine_position == p], c) for c in ("pace_c", "log_pick")} for p in POS}
    lq = d.dropna(subset=["pace_c", "weight_z"])
    lm = smf.logit("tested ~ pace_c + log_pick + weight_z + C(combine_position)", lq).fit(disp=0)
    out["H_C2_logit"] = {k: {"b": float(lm.params[k]), "ci": lm.conf_int().loc[k].tolist(), "p": float(lm.pvalues[k])} for k in ("pace_c", "log_pick", "weight_z")}
    out["H_C2_logit"]["n"] = int(lm.nobs)
    OUT.write_text(json.dumps(out, indent=1, default=float))

    P = out["H_C1_primary"]
    print(f"players={out['players']} testers={out['testers']} with pace composite={out['with_pace']}")
    print(f"H-C1 PRIMARY pace vs agility time: rho={P['rho']:+.3f} [{P['ci'][0]:+.3f}, {P['ci'][1]:+.3f}] p1={P['p_one_sided']:.2g} n={P['n']}")
    for p in POS:
        s = per[p]; print(f"  {p}: rho={s['rho']:+.2f} [{s['ci'][0]:+.2f}, {s['ci'][1]:+.2f}] n={s['n']} q={out['H_C1_bh_q']['pos_'+p]:.3f}")
    for k, s in sec.items():
        print(f"  {k}: rho={s['rho']:+.3f} n={s['n']} p1={s['p_one_sided']:.3g} q={out['H_C1_bh_q'][k]:.3f}" + (f" CI {s['ci']}" if 'ci' in s else ""))
    L = out["H_C1_loco"]; print(f"  LOCO R2: forty+weight={L['oos_r2_base']:.3f} -> +pace={L['oos_r2_plus_pace']:.3f} (delta {L['delta']:+.3f}, n={L['n']}); in-sample b_pace={L['b_pace_in_sample']:+.3f} {np.round(L['ci_pace'],3)}")
    c = out["forty_vs_agility_context"]; print(f"  context: forty vs agility rho={-c['rho']:+.2f} (n={c['n']}) | pace vs forty rho={out['pace_vs_forty_context']['rho']:+.2f} (n={out['pace_vs_forty_context']['n']})")
    print("H-C2 SMD tested - opt-out:")
    for k, s in out["H_C2_smd"].items():
        print(f"  {k:9s} {s['smd_tested_minus_optout']:+.2f} [{s['ci'][0]:+.2f}, {s['ci'][1]:+.2f}]  n={s['n_tested']}/{s['n_optout']}")
    for p, v in out["H_C2_smd_by_position"].items():
        print(f"  {p}: pace {v['pace_c']['smd_tested_minus_optout']:+.2f} {np.round(v['pace_c']['ci'],2)} | log_pick {v['log_pick']['smd_tested_minus_optout']:+.2f} {np.round(v['log_pick']['ci'],2)}")
    print("H-C2 logit (tested):", {k: (round(v['b'], 2), np.round(v['ci'], 2).tolist(), round(v['p'], 4)) for k, v in out["H_C2_logit"].items() if k != "n"}, "n=", out["H_C2_logit"]["n"])


if __name__ == "__main__":
    main()
