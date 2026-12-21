"""Run the pre-registered H-A2 movement-transfer analysis (reports/methodology.md section 2).

Needs interim/wr_breaks.parquet (Combine) and interim/game_breaks.parquet (in-game breaks, built by
src/features/game_routes.py). Writes aggregates only: results/h_a2_results.json.
"""
from __future__ import annotations

import json
import sys
from itertools import permutations
from pathlib import Path

import numpy as np
import polars as pl
from scipy.stats import rankdata
from statsmodels.stats.multitest import multipletests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src import io  # noqa: E402
from src.models import route_transfer as rt  # noqa: E402

SEED = 2027
ROUTES = ["OUT", "HITCH", "IN", "CORNER"]
OUT = Path("results/h_a2_results.json")


def game_cells(gb: pl.DataFrame, metric: str, min_n: int = 5, residualize: bool = True) -> pl.DataFrame:
    """Player x route game metric: residualized on turn angle and break depth within route, then EB-shrunk."""
    d = gb.filter(pl.col("has_break"), pl.col(metric).is_not_null(), pl.col(metric).is_finite())
    parts = []
    for r in ROUTES:
        s = d.filter(pl.col("route_ran") == r)
        y = s[metric].to_numpy()
        if residualize:
            X = np.column_stack([np.ones(len(s)), s["turn_angle"].to_numpy(), s["break_depth"].to_numpy()])
            beta, *_ = np.linalg.lstsq(X, y, rcond=None)
            y = y - X @ beta
        parts.append(s.with_columns(soe=pl.Series(y)))
    # reuse the H-A3 shrinkage (column name `soe` is just the value being shrunk)
    return rt.shrunk_cells(pl.concat(parts), min_n=min_n)


def split_half(gb: pl.DataFrame, metric: str, min_n: int = 10) -> dict:
    d = gb.filter(pl.col("has_break"), pl.col(metric).is_finite()).sort("nfl_id", "game_id", "play_id")
    out = {}
    for r in ROUTES:
        s = d.filter(pl.col("route_ran") == r).with_columns(k=pl.int_range(pl.len()).over("nfl_id"), n=pl.len().over("nfl_id"))
        s = s.filter(pl.col("n") >= min_n)
        h = s.group_by("nfl_id", (pl.col("k") % 2).alias("half")).agg(pl.mean(metric)).pivot(on="half", index="nfl_id", values=metric).drop_nulls()
        if h.height < 10:
            continue
        rr = float(np.corrcoef(rankdata(h["0"]), rankdata(h["1"]))[0, 1])
        out[r] = {"players": h.height, "r": round(rr, 3), "spearman_brown": round(2 * rr / (1 + rr), 3)}
    return out


def mean_matched(Z, S, method="spearman"):
    return float(np.nanmean([rt._corr(Z[:, i], S[:, i], method) for i in range(Z.shape[1])]))


def perm_players(Z, S, n_perm=5000, seed=SEED):
    rng = np.random.default_rng(seed)
    obs = mean_matched(Z, S)
    null = np.empty(n_perm)
    for b in range(n_perm):
        Sp = S.copy()
        for i in range(S.shape[1]):
            Sp[:, i] = S[rng.permutation(S.shape[0]), i]
        null[b] = mean_matched(Z, Sp)
    return obs, float((1 + (null >= obs).sum()) / (n_perm + 1))


def boot_mean_matched(Z, S, n_boot=2000, seed=SEED):
    rng = np.random.default_rng(seed)
    n = Z.shape[0]
    v = [mean_matched(Z[i], S[i]) for i in (rng.integers(0, n, n) for _ in range(n_boot))]
    return np.nanpercentile(v, [2.5, 97.5]).tolist()


def partial_spearman(x, y, covs):
    ok = ~np.isnan(x) & ~np.isnan(y) & ~np.isnan(covs).any(axis=1)
    if ok.sum() < 10:
        return np.nan, int(ok.sum())
    C = np.column_stack([np.ones(ok.sum())] + [rankdata(c) for c in covs[ok].T])
    rx, ry = rankdata(x[ok]), rankdata(y[ok])
    ex = rx - C @ np.linalg.lstsq(C, rx, rcond=None)[0]
    ey = ry - C @ np.linalg.lstsq(C, ry, rcond=None)[0]
    return float(np.corrcoef(ex, ey)[0, 1]), int(ok.sum())


def analyse(breaks, gb, cr, metric, min_n=5, residualize=True, n_boot=2000, full=True) -> dict:
    z = rt.combine_family_z(breaks, metric).select("nfl_id", *[r for r in ROUTES])
    cells = game_cells(gb, metric, min_n=min_n, residualize=residualize)
    Z, S, ids = rt.build_panel(z, cells)
    idx = [rt.FAMILIES.index(r) for r in ROUTES]
    Z, S = Z[:, idx], S[:, idx]
    obs, p = perm_players(Z, S)
    res = {"metric": metric, "min_n": min_n, "residualize": residualize, "players": int(len(ids)),
           "n_per_route": {r: int((~np.isnan(Z[:, i]) & ~np.isnan(S[:, i])).sum()) for i, r in enumerate(ROUTES)},
           "matched": {r: round(rt._corr(Z[:, i], S[:, i], "spearman"), 3) for i, r in enumerate(ROUTES)},
           "mean_matched": obs, "p_perm_one_sided": p}
    if not full:
        return res
    res["ci"] = boot_mean_matched(Z, S, n_boot)
    R = rt.corr_matrix(Z, S)
    d, pd_, _ = rt.permutation_test(R)
    res["R"] = np.round(R, 3).tolist()
    res["D"], res["p_D"] = d, pd_
    # composite: player mean over available families vs player mean over available routes
    zc, sc = np.nanmean(Z, axis=1), np.nanmean(S, axis=1)
    res["composite_rho"] = rt._corr(zc, sc, "spearman")
    rng = np.random.default_rng(SEED)
    bs = [rt._corr(zc[i], sc[i], "spearman") for i in (rng.integers(0, len(zc), len(zc)) for _ in range(n_boot))]
    res["composite_ci"] = np.nanpercentile(bs, [2.5, 97.5]).tolist()
    res["composite_n"] = int((~np.isnan(zc) & ~np.isnan(sc)).sum())
    # partial Spearman controlling for forty and weight, per route then averaged
    cov = (pl.DataFrame({"nfl_id": ids}).join(cr.select("nfl_id", "forty", "combine_weight"), on="nfl_id", how="left")
           .select("forty", "combine_weight").to_numpy().astype(float))
    pr = [partial_spearman(Z[:, i], S[:, i], cov) for i in range(len(ROUTES))]
    res["partial"] = {r: {"rho": round(v, 3), "n": n} for r, (v, n) in zip(ROUTES, pr)}
    res["partial_mean"] = float(np.nanmean([v for v, _ in pr]))
    res["split_half_game"] = split_half(gb, metric)
    return res


def main() -> None:
    breaks = pl.read_parquet(io.interim_dir() / "wr_breaks.parquet")
    gb = pl.read_parquet(io.interim_dir() / "game_breaks.parquet").with_columns(pl.col("has_break").fill_null(False))
    cr = io.load("combine_results")
    out = {"seed": SEED, "detection_rate": {r: round(float(gb.filter(pl.col("route_ran") == r)["has_break"].mean()), 3) for r in ROUTES},
           "game_breaks": int(gb["has_break"].sum())}
    out["positive_control"] = analyse(breaks, gb, cr, "v_entry")
    out["primary"] = analyse(breaks, gb, cr, "speed_retention")
    sec = [analyse(breaks, gb, cr, m) for m in ("peak_decel", "speed_lost")]
    _, q, *_ = multipletests([s["p_perm_one_sided"] for s in sec], method="fdr_bh")
    for s, qq in zip(sec, q):
        s["q_bh"] = float(qq)
    out["secondary"] = sec
    out["sensitivity"] = {f"{m}_min10": analyse(breaks, gb, cr, m, min_n=10, full=False) for m in ("speed_retention", "peak_decel", "speed_lost", "v_entry")}
    out["sensitivity"].update({f"{m}_nores": analyse(breaks, gb, cr, m, residualize=False, full=False) for m in ("speed_retention", "peak_decel", "speed_lost", "v_entry")})
    OUT.write_text(json.dumps(out, indent=1, default=float))

    print("detection rate:", out["detection_rate"], "| game breaks:", out["game_breaks"])
    for name, s in [("POSITIVE CONTROL", out["positive_control"]), ("PRIMARY", out["primary"])] + [("SECONDARY", s) for s in sec]:
        print(f"\n{name} {s['metric']}: players={s['players']} n/route={s['n_per_route']}")
        print(f"  matched rho: {s['matched']}")
        print(f"  mean matched rho={s['mean_matched']:.3f} [{s['ci'][0]:.3f}, {s['ci'][1]:.3f}]  p_perm={s['p_perm_one_sided']:.4f}" + (f"  q_BH={s['q_bh']:.3f}" if "q_bh" in s else ""))
        print(f"  matched-unmatched D={s['D']:.3f} p_bijection={s['p_D']:.3f} | composite rho={s['composite_rho']:.3f} [{s['composite_ci'][0]:.3f}, {s['composite_ci'][1]:.3f}] n={s['composite_n']}")
        print(f"  partial (forty, weight) mean={s['partial_mean']:.3f} {s['partial']}")
        print(f"  game split-half: {s['split_half_game']}")
    for k, s in out["sensitivity"].items():
        print(f"SENS {k:22s}: mean matched={s['mean_matched']:.3f} p={s['p_perm_one_sided']:.4f} players={s['players']}")


if __name__ == "__main__":
    main()
