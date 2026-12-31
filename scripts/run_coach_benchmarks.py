"""Benchmarks and trustworthy-change numbers for the defensive line burst manual. Aggregates only.

Descriptive follow-up (2026-12-30), not a hypothesis test. Uses the existing burst definition:
speed 1.0 s after the player first reaches 1 yd/s.

  SEM   = SD(rep 2 - rep 1) / sqrt(2)                     noise in one rep, same day
  MDC95 = 1.96 * sqrt(2) * SEM / sqrt(k)                  smallest change to trust, k reps averaged each time
                                                          (assumes rep errors are independent)
Output: results/coach_benchmarks.json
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
from run_h_d1 import MIN_RUSH, game_plays  # noqa: E402

SEED, N_BOOT, BLOCK = 2027, 4000, 50
PCT = [10, 25, 50, 75, 90]
OUT = ROOT / "results/coach_benchmarks.json"


def percentiles(v: np.ndarray) -> dict:
    return {"n": int(len(v)), **{f"p{p}": float(x) for p, x in zip(PCT, np.percentile(v, PCT))}}


def retest(b: pl.DataFrame, rng) -> dict:
    w = (b.sort("nfl_id", "time0").group_by("nfl_id", maintain_order=True).head(2)
         .with_columns(k=pl.int_range(pl.len()).over("nfl_id"))
         .pivot(on="k", index="nfl_id", values="v_1s").drop_nulls())
    a, c = w["0"].to_numpy(), w["1"].to_numpy()
    d, mean = c - a, float((a + c).mean() / 2)
    sem = lambda q: float(q.std(ddof=1) / np.sqrt(2))  # noqa: E731
    s = sem(d)
    boots = [sem(rng.choice(d, len(d))) for _ in range(N_BOOT)]
    mdc = {str(k): 1.96 * np.sqrt(2) * s / np.sqrt(k) for k in (1, 2, 4, 6)}
    return {"players": len(d), "mean": mean, "rep2_minus_rep1": float(d.mean()),
            "rep2_minus_rep1_ci": [float(d.mean() + z * d.std(ddof=1) / np.sqrt(len(d))) for z in (-1.96, 1.96)],
            "sem": s, "sem_ci": np.percentile(boots, [2.5, 97.5]).tolist(),
            "robust_sem": float(1.4826 * np.median(np.abs(d - np.median(d))) / np.sqrt(2)),
            "mdc95_by_reps": mdc, "mdc95_pct_by_reps": {k: 100 * v / mean for k, v in mdc.items()}}


def game(d: pl.DataFrame) -> dict:
    d = d.filter(pl.col("v_1s").is_not_null(), pl.col("lined_up_position").is_in(["EDGE", "INTERIOR_LINE"]))
    out = {}
    for pos in ("EDGE", "INTERIOR_LINE"):
        q = d.filter(pl.col("lined_up_position") == pos)
        p = q.group_by("nfl_id").agg(n=pl.len(), m=pl.mean("v_1s"), sd=pl.std("v_1s")).filter(pl.col("n") >= MIN_RUSH).sort("nfl_id")
        # Same player, back-to-back blocks of rushes. The spread includes real change, so this errs on the cautious side.
        blk = (q.sort("nfl_id", "game_id", "play_id").with_columns(b=pl.int_range(pl.len()).over("nfl_id") // BLOCK)
               .group_by("nfl_id", "b").agg(n=pl.len(), m=pl.mean("v_1s")).filter(pl.col("n") == BLOCK).sort("nfl_id", "b")
               .with_columns(diff=pl.col("m") - pl.col("m").shift(1).over("nfl_id")).drop_nulls("diff"))
        out[pos] = {"benchmarks": percentiles(p["m"].to_numpy()), "rushes": q.height, "within_player_sd_one_rush": float(p["sd"].mean()),
                    "block_size": BLOCK, "block_pairs": blk.height, "block_players": blk["nfl_id"].n_unique(),
                    "normal_block_to_block_change_95": float(1.96 * np.sqrt((blk["diff"] ** 2).mean()))}
    return out


def main() -> None:
    rng = np.random.default_rng(SEED)
    b = pl.read_parquet(io.interim_dir() / "dl_burst.parquet").filter(pl.col("detected"))
    out = {"seed": SEED, "combine": {}}
    for name, drill in (("forty", "FORTY_YARD_DASH"), ("pass_rush_drill", "PASS_RUSH_DRILL")):
        q = b.filter(pl.col("drill") == drill)
        out["combine"][name] = {"benchmarks": percentiles(q.group_by("nfl_id").agg(pl.mean("v_1s")).sort("nfl_id")["v_1s"].to_numpy()),
                                "retest": retest(q, rng)}
    out["game"] = game(game_plays())
    OUT.write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
