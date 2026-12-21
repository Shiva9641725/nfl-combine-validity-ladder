"""Build the four engineered-feature caches used by every analysis (interim/*.parquet).

Usage: python scripts/build_features.py
Needs the Parquet cache from scripts/build_parquet.py. These are the exact recipes run during the
analysis phase (previously run interactively; collected here so the pipeline is reproducible).

  wr_breaks.parquet      Brake-Turn-Go metrics for every WR route-drill attempt (src/features/combine_btg.py)
  game_breaks.parquet    the same metrics for in-game OUT/HITCH/IN/CORNER routes (src/features/game_routes.py)
  dl_burst.parquet       first-step burst for DL in the 40 and pass-rush drill (src/features/burst.py)
  drill_agility.parquet  pace / change-of-direction features for every drill attempt (src/features/drill_agility.py)
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import polars as pl  # noqa: E402

from src import io  # noqa: E402
from src.features.burst import burst_metrics  # noqa: E402
from src.features.combine_btg import (WR_PRIMARY_BREAK_DRILLS, WR_SECONDARY_BREAK_DRILLS,  # noqa: E402
                                      extract_breaks, harmonize_drills)
from src.features.drill_agility import extract as extract_agility  # noqa: E402
from src.features.game_routes import route_frames, route_signatures  # noqa: E402
from src.features.kinematics import compute_kinematics  # noqa: E402

GAME_ROUTES = ["OUT", "HITCH", "IN", "CORNER"]


def build_wr_breaks(ct: pl.DataFrame) -> pl.DataFrame:
    b = extract_breaks(ct, WR_PRIMARY_BREAK_DRILLS + WR_SECONDARY_BREAK_DRILLS)
    return b.with_columns(dev=(pl.col("break_dist") - pl.col("target_break_dist")).abs())


def build_game_breaks(wr_ids: pl.Series) -> pl.DataFrame:
    plays = (io.scan("player_play")
             .filter(pl.col("nfl_id").is_in(wr_ids.implode()), pl.col("game_id").is_in(io.reg_season_game_ids().implode()),
                     pl.col("separation_at_pass_forward").is_not_null(), ~pl.col("play_nullified_by_penalty").fill_null(False),
                     pl.col("route_ran").is_in(GAME_ROUTES))
             .select("game_id", "play_id", "nfl_id", "play_direction", "route_ran").collect())
    fr = route_frames(io.scan("game_tracking"), plays)
    return route_signatures(fr, min_turn_deg=30.0).join(
        plays.select("game_id", "play_id", "nfl_id", "route_ran"), on=["game_id", "play_id", "nfl_id"], how="right")


def build_dl_burst(ct: pl.DataFrame) -> pl.DataFrame:
    cr = io.load("combine_results")
    dl_ids = cr.filter(pl.col("combine_position") == "DL")["nfl_id"]
    d = ct.filter(pl.col("entity_type") == "PLAYER", pl.col("nfl_id").is_in(dl_ids.implode()),
                  pl.col("drill_name").is_in(["FORTY_YARD_DASH", "PASS_RUSH_DRILL"])).sort("event_id", "time")
    rows = []
    for (eid,), g in d.group_by("event_id", maintain_order=True):
        r = burst_metrics(compute_kinematics(g["x"].to_numpy(), g["y"].to_numpy()))
        rows.append({"event_id": eid, "nfl_id": int(g["nfl_id"][0]), "drill": g["drill_name"][0], "draft_year": int(g["draft_year"][0]),
                     "time0": g["time"][0], "y0": float(g["y"][0]), "detected": r is not None, **(r or {})})
    return pl.DataFrame(rows, infer_schema_length=None)


def main() -> None:
    out = io.interim_dir()
    ct = io.load("combine_tracking")
    steps = [("wr_breaks", lambda: build_wr_breaks(ct)),
             ("game_breaks", lambda: build_game_breaks(pl.read_parquet(out / "wr_breaks.parquet")["nfl_id"].unique())),
             ("dl_burst", lambda: build_dl_burst(ct)),
             ("drill_agility", lambda: extract_agility(harmonize_drills(ct)))]
    for name, fn in steps:
        t0 = time.time()
        df = fn()
        df.write_parquet(out / f"{name}.parquet")
        print(f"  {name:<14} {df.height:>7,} rows  {time.time() - t0:6.1f}s")


if __name__ == "__main__":
    main()
