"""Run H-G1: whole start-up speed curves of defensive linemen (reports/methodology.md section 9).

Exploratory follow-up. Aggregates only. Caches: interim/dl_curves_combine.parquet, interim/dl_curves_game.parquet.
Output: results/h_g1_results.json
"""
from __future__ import annotations

import json
import multiprocessing as mp
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
import polars as pl
from scipy.spatial.distance import cdist
from scipy.stats import spearmanr
from statsmodels.stats.multitest import multipletests

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts"))
from src import io  # noqa: E402
from src.features.speed_curves import COLS, GRID, combine_curves, measure_part  # noqa: E402
from run_direction_c import build as build_c  # noqa: E402
from run_h_c3 import fit, loco, play_table, poe  # noqa: E402
from run_h_d1 import MIN_RUSH, beyond, rho, rounded  # noqa: E402
from run_h_d1_diagnostics import partial  # noqa: E402
from run_h_f1 import cached  # noqa: E402

SEED = 2027
OUT = ROOT / "results/h_g1_results.json"
SRC = ("f40", "prd", "game")


def build_game() -> pl.DataFrame:
    os.environ["POLARS_MAX_THREADS"] = "2"
    jobs = [(s, p, n) for s, n in {2023: 2, 2024: 4, 2025: 6}.items() for p in range(n)]
    with ProcessPoolExecutor(max(1, min(6, os.cpu_count() or 1)), mp_context=mp.get_context("spawn")) as ex:
        return pl.concat(list(ex.map(measure_part, jobs))).sort("nfl_id", "game_id", "play_id")


def centred(d: pl.DataFrame, by: list[str]) -> pl.DataFrame:
    return d.with_columns([(pl.col(c) - pl.col(c).mean().over(by)).alias(c) for c in COLS])


def player_mean(d: pl.DataFrame, min_n: int = 1) -> pd.DataFrame:
    m = d.group_by("nfl_id").agg(pl.len().alias("n"), *[pl.mean(c) for c in COLS]).filter(pl.col("n") >= min_n).sort("nfl_id")
    return m.to_pandas().set_index("nfl_id")


def basis(means: dict[str, pd.DataFrame]) -> tuple[np.ndarray, np.ndarray]:
    """Shared components: every source gets the same total variance, whatever its spread or number of players."""
    x = []
    for m in means.values():
        a = m[COLS].to_numpy(); a = a - a.mean(0)
        x.append(a / np.sqrt((a ** 2).sum()))
    _, sv, vt = np.linalg.svd(np.vstack(x), full_matrices=False)
    v = vt[:2].copy()
    v[0] *= np.sign(v[0].sum())
    v[1] *= np.sign(v[1][:7].mean() - v[1][7:].mean())
    return v, sv ** 2 / (sv ** 2).sum()


def match(c: np.ndarray, g: np.ndarray, rng: np.random.Generator, n_perm: int = 10000) -> dict:
    """Mean percentile rank of each player's own game curve by closeness to their Combine curve (chance 50)."""
    z = lambda a: (a - a.mean(0)) / a.std(0)  # noqa: E731
    dist, n = cdist(z(c), z(g)), len(c)
    pct = 100 * (1 - (dist.argsort(1).argsort(1)) / (n - 1))          # 100 = closest of all
    own, idx = pct[np.arange(n), np.arange(n)], np.arange(n)
    null = np.array([pct[idx, rng.permutation(n)].mean() for _ in range(n_perm)])
    boot = [own[i].mean() for i in rng.integers(0, n, (2000, n))]
    return {"n": n, "mean_percentile": float(own.mean()), "ci": np.percentile(boot, [2.5, 97.5]).tolist(),
            "chance_range_95": np.percentile(null, [2.5, 97.5]).tolist(), "p_one_sided": float((1 + (null >= own.mean()).sum()) / (n_perm + 1)),
            "closest_10pct": float((own >= 90).mean())}


def residual(a: np.ndarray, z: np.ndarray) -> np.ndarray:
    Z = np.column_stack([np.ones(len(z)), z])
    return a - Z @ np.linalg.lstsq(Z, a, rcond=None)[0]


def holm(tests: dict) -> None:
    for s, h in zip(tests.values(), multipletests([s["p_one_sided"] if "p_two_sided" not in s else s["p_two_sided"] for s in tests.values()], method="holm")[1]):
        s["p_holm"] = float(h)


def main() -> None:
    rng = np.random.default_rng(SEED)
    raw_c, raw_g = cached("dl_curves_combine", combine_curves), cached("dl_curves_game", build_game)
    comb, game = centred(raw_c, ["drill", "draft_year"]), centred(raw_g, ["lined_up_position"])
    game = game.with_columns(half=pl.int_range(pl.len()).over("nfl_id") % 2, ghalf=(pl.col("game_id").rank("dense").over("nfl_id") % 2).cast(pl.Int64))
    src = {d: comb.filter(pl.col("drill") == d) for d in ("f40", "prd")} | {"game": game}
    means = {k: player_mean(v, MIN_RUSH if k == "game" else 1) for k, v in src.items()}
    v, ev = basis(means)
    score = lambda m, j: pd.Series(m[COLS].to_numpy() @ v[j], index=m.index)  # noqa: E731
    out: dict = {"status": "exploratory follow-up (methodology.md section 9)", "seed": SEED, "grid_s": GRID.tolist(),
                 "rushes": game.height, "combine_reps": {d: src[d].height for d in ("f40", "prd")}, "players": {k: len(m) for k, m in means.items()},
                 "variance_explained": ev[:4].tolist(), "loadings": {"level": v[0].tolist(), "shape": v[1].tolist()},
                 "mean_curves": {"f40": raw_c.filter(pl.col("drill") == "f40").select([pl.mean(c) for c in COLS]).row(0),
                                 "prd": raw_c.filter(pl.col("drill") == "prd").select([pl.mean(c) for c in COLS]).row(0),
                                 "game": raw_g.select([pl.mean(c) for c in COLS]).row(0)},
                 "score_sd": {k: [float(score(m, j).std()) for j in (0, 1)] for k, m in means.items()}}

    rel = {}
    for k, d in src.items():
        if k == "game":
            two = [player_mean(d.filter(pl.col("half") == h), MIN_RUSH // 2) for h in (0, 1)]
        else:
            r = d.sort("nfl_id", "time0").with_columns(k=pl.int_range(pl.len()).over("nfl_id"))
            two = [player_mean(r.filter(pl.col("k") == h)) for h in (0, 1)]
        ids = two[0].index.intersection(two[1].index)
        if k == "game":
            ids = ids.intersection(means["game"].index)
        for j, name in enumerate(("level", "shape")):
            r = float(np.corrcoef(score(two[0].loc[ids], j), score(two[1].loc[ids], j))[0, 1])
            rel[f"{k}_{name}"] = {"players": len(ids), "r": r, "spearman_brown": 2 * r / (1 + r)}
    out["reliability"] = rel

    b = build_c()
    b = b[b.combine_position == "DL"][["nfl_id", "draft_year", "forty_z", "weight_z", "log_pick", "draft_overall_pick", "ten_yd_split"]].copy()
    b["udfa"] = b.draft_overall_pick.isna().astype(int)
    edge = raw_g.group_by("nfl_id").agg(edge_share=(pl.col("lined_up_position") == "EDGE").mean(), n_rush=pl.len()).to_pandas()
    b = b.merge(edge, on="nfl_id", how="left")
    for k, m in means.items():
        for j, name in enumerate(("level", "shape")):
            b = b.merge(score(m, j).rename(f"{k}_{name}").reset_index(), on="nfl_id", how="left")
        b = b.merge(m["c10"].rename(f"{k}_burst").reset_index(), on="nfl_id", how="left")
    out["shape_vs_burst"] = {k: float(b[[f"{k}_shape", f"{k}_burst"]].corr("spearman").iloc[0, 1]) for k in SRC}
    out["level_vs_burst"] = {k: float(b[[f"{k}_level", f"{k}_burst"]].corr("spearman").iloc[0, 1]) for k in SRC}

    prim, sec = {}, {}
    for d in ("f40", "prd"):
        for name in ("level", "shape"):
            prim[f"{d} {name}"] = rho(b, f"{d}_{name}", f"game_{name}")
            sec[f"beyond {d} {name}"] = beyond(b, f"{d}_{name}", f"game_{name}", "ten_yd_split")
        ids = means[d].index.intersection(means["game"].index)
        C, G = means[d].loc[ids, COLS].to_numpy(), means["game"].loc[ids, COLS].to_numpy()
        prim[f"{d} whole curve"] = match(C, G, rng)
        w = b.set_index("nfl_id").loc[ids, ["weight_z", "edge_share"]]
        ok = w.notna().all(axis=1).to_numpy(); Z = w.to_numpy()[ok]
        sec[f"match {d} without weight and role"] = match(residual(C[ok], Z), residual(G[ok], Z), rng)
        sec[f"match {d} 1.0 s window"] = match(C[:, :10], G[:, :10], rng)
        big = b.set_index("nfl_id").loc[ids, "n_rush"].to_numpy() >= 200
        sec[f"match {d} >=200 rushes"] = match(C[big], G[big], rng)
        for tag, keep in (("EDGE", b.edge_share >= 0.5), ("interior", b.edge_share < 0.5), (">=200 rushes", b.n_rush >= 200)):
            for name in ("level", "shape"):
                sec[f"{d} {name} {tag}"] = rho(b[keep], f"{d}_{name}", f"game_{name}")
    holm(prim)
    out["primary"], out["secondary"] = prim, sec

    p = poe(play_table("DL"), 100).to_pandas()[["nfl_id", "poe", "poe_raw"]].merge(b, on="nfl_id")
    press = {}
    for d in ("f40", "prd"):
        for name in ("level", "shape"):
            s = fit(p, f"{d}_{name}", 1)
            press[f"{d} {name}"] = s | {"p_two_sided": 2 * min(s["p_one_sided"], 1 - s["p_one_sided"]), "loco": loco(p, f"{d}_{name}")}
    holm(press)
    out["combine_to_pressure"] = press

    ctrl = ["weight_z", "edge_share", "log_pick"]
    g = {n: partial(p, f"game_{n}", "poe", ctrl) | {"no_controls": rho(p, f"game_{n}", "poe")} for n in ("level", "shape")}
    for s, q in zip(g.values(), multipletests([s["p_two_sided"] for s in g.values()], method="fdr_bh")[1]):
        s["q_bh"] = float(q)
    g["shape, level also controlled"] = partial(p, "game_shape", "poe", [*ctrl, "game_level"])
    g["shape, burst also controlled"] = partial(p, "game_shape", "poe", [*ctrl, "game_burst"])
    y = (io.scan("player_play").filter(pl.col("blitzing").fill_null(False)).select(
        "game_id", "play_id", "nfl_id", hit=pl.col("time_to_pressure").is_not_null().cast(pl.Float64)).collect())
    r = game.join(y, on=["game_id", "play_id", "nfl_id"]).with_columns(h=pl.col("hit") - pl.col("hit").mean().over("lined_up_position"))
    w = r.group_by("nfl_id", "ghalf").agg(pl.len().alias("n"), pl.mean("h"), *[pl.mean(c) for c in COLS]).filter(pl.col("n") >= MIN_RUSH).sort("nfl_id").to_pandas()
    for j, name in enumerate(("level", "shape")):
        w[name] = w[COLS].to_numpy() @ v[j]
    w = w.pivot(index="nfl_id", columns="ghalf", values=["h", "level", "shape"]).dropna()
    w.columns = [f"{a}_{int(c)}" for a, c in w.columns]; w = w.reset_index()
    for name in ("level", "shape"):
        g[f"{name}, different games"] = {"a": rho(w, f"{name}_1", "h_0"), "b": rho(w, f"{name}_0", "h_1")}
    out["game_to_pressure"] = g
    OUT.write_text(json.dumps(rounded(out), indent=1, default=float), encoding="utf-8")

    print({k: out[k] for k in ("rushes", "combine_reps", "players")}); print("variance", np.round(ev[:4], 3))
    print("level", np.round(v[0], 2)); print("shape", np.round(v[1], 2))
    print("vs burst: level", out["level_vs_burst"], "shape", out["shape_vs_burst"])
    for k, s in rel.items():
        print("RELIABILITY", k, s)
    def line(s: dict) -> str:
        if "mean_percentile" in s:
            return f"n={s['n']} pct={s['mean_percentile']:.1f} [{s['ci'][0]:.1f}, {s['ci'][1]:.1f}] chance {np.round(s['chance_range_95'], 1)} p={s['p_one_sided']:.4f}"
        if "delta" in s:
            return f"n={s['n']} std={s['beta_std']:+.2f} p={s['p_one_sided']:.3f} dR2={s['delta']:+.3f}"
        return f"n={s['n']} rho={s['rho']:+.2f} [{s['ci'][0]:+.2f}, {s['ci'][1]:+.2f}]"
    for k, s in prim.items():
        print("PRIMARY", k, line(s), f"holm={s['p_holm']:.4f}")
    for k, s in sec.items():
        print("  secondary", k, line(s))
    for k, s in press.items():
        print("COMBINE->PRESSURE", k, f"n={s['n']} b={s['beta_pct_points_per_sd']:+.2f} pp/SD {np.round(s['ci'], 2)} holm={s['p_holm']:.3f} dR2={s['loco']['delta']:+.3f}")
    for k, s in g.items():
        print("GAME->PRESSURE", k, line(s) if "rho" in s else (line(s["a"]), line(s["b"])), f"q={s['q_bh']:.4f} raw {line(s['no_controls'])}" if "q_bh" in s else "")


if __name__ == "__main__":
    main()
