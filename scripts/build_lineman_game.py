"""Build interim/lineman_game.parquet: one row per lineman play (reports/methodology.md section 6).

Uses no Combine movement data: only position, to choose the players.
"""
from __future__ import annotations

import multiprocessing as mp
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import polars as pl

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src import io  # noqa: E402
from src.features.lineman_game import KEYS, lineman_plays, measure_part  # noqa: E402

PARTS = {2023: 2, 2024: 4, 2025: 6}     # slices of players per season, roughly equal in size


def main() -> None:
    workers = max(1, min(6, os.cpu_count() or 1))
    os.environ["POLARS_MAX_THREADS"] = "2"          # read by the worker processes when they start
    jobs = [(s, p, n) for s, n in PARTS.items() for p in range(n)]
    # "spawn" because polars is not safe to use after a fork
    with ProcessPoolExecutor(workers, mp_context=mp.get_context("spawn")) as ex:
        m = pl.concat(list(ex.map(measure_part, jobs)), how="diagonal_relaxed")
    plays = lineman_plays()
    d = plays.join(m, on=KEYS, how="inner").sort("nfl_id", "game_id", "play_id")
    assert d.height == m.height
    d.write_parquet(io.parquet_path("lineman_game"))
    print("eligible plays", plays.height, "| with tracking and snap", d.height, "| frame gaps", d["gap"].sum(),
          "| peak > 12 yd/s", d.filter(pl.col("vmax") > 12).height)
    rush = d.filter(pl.col("combine_position") == "DL", pl.col("blitzing").fill_null(False), pl.col("dropback"))
    print("DL rushes", rush.height, "| burst measured", rush["v_1s"].is_not_null().sum())


if __name__ == "__main__":
    main()