"""In-game movement measures for linemen from game tracking (reports/methodology.md section 6)."""
from __future__ import annotations

import numpy as np
import polars as pl

from src import io

from .burst import ONSET_SPEED, _crossing
from .kinematics import DT, compute_kinematics

PRE_SNAP = 0.5        # s kept before the snap so smoothing is not cut off at the first step
MAX_AFTER = 8.0       # s after the snap
MAX_ONSET = 1.5       # s after the snap by which the player must have started moving
END_EVENTS = ["tackle", "out_of_bounds", "touchdown", "qb_sack", "qb_strip_sack", "pass_outcome_incomplete",
              "pass_outcome_touchdown", "pass_outcome_interception", "qb_slide", "qb_kneel", "qb_spike", "safety"]
KEYS = ["game_id", "play_id", "nfl_id"]


def play_frames(tracking: pl.LazyFrame, plays: pl.DataFrame) -> pl.DataFrame:
    """Frames from PRE_SNAP before the snap to the first play-ending event (at most MAX_AFTER s)."""
    df = (tracking.join(plays.select(KEYS).lazy(), on=KEYS, how="inner")
          .select(*KEYS, "time", "x", "y", "event").sort(*KEYS, "time").collect())
    df = df.with_columns(snap_t=pl.col("time").filter(pl.col("event") == "ball_snap").first().over(KEYS))
    df = df.filter(pl.col("snap_t").is_not_null()).with_columns(
        rel=(pl.col("time") - pl.col("snap_t")).dt.total_milliseconds() / 1000)
    end = pl.col("rel").filter(pl.col("event").is_in(END_EVENTS) & (pl.col("rel") > 0)).min().over(KEYS)
    df = df.with_columns(end=pl.min_horizontal(end.fill_null(MAX_AFTER), pl.lit(MAX_AFTER)))
    return df.filter(pl.col("rel") >= -PRE_SNAP - 1e-6, pl.col("rel") <= pl.col("end") + 1e-6)


def play_measures(frames: pl.DataFrame) -> pl.DataFrame:
    """One row per player-play: peak speed after the snap, and speed 0.5 s and 1.0 s after onset."""
    rows = []
    for (gid, pid, nid), g in frames.group_by(KEYS, maintain_order=True):
        rel = g["rel"].to_numpy()
        row = {"game_id": gid, "play_id": pid, "nfl_id": nid, "n_frames": len(rel),
               "gap": bool(len(rel) > 1 and np.diff(rel).max() > 1.5 * DT)}
        if len(rel) >= 10 and not row["gap"]:
            k = compute_kinematics(g["x"].to_numpy(), g["y"].to_numpy())
            row["vmax"] = float(k.speed[rel >= 0].max())
            start = int(np.searchsorted(rel, -1e-6))
            t0 = _crossing(k.t, k.speed, ONSET_SPEED, start=start) if k.speed[start] < ONSET_SPEED else None
            if t0 is not None and t0 + rel[0] <= MAX_ONSET and t0 + 1.0 <= k.t[-1]:
                row["onset"] = t0 + rel[0]
                row["v_05"] = float(np.interp(t0 + 0.5, k.t, k.speed))
                row["v_1s"] = float(np.interp(t0 + 1.0, k.t, k.speed))
        rows.append(row)
    return pl.DataFrame(rows, infer_schema_length=None)


def lineman_plays() -> pl.DataFrame:
    """Regular-season, non-nullified plays of the DL and OL in the cohort."""
    pos = io.load("combine_results").select("nfl_id", "combine_position").filter(pl.col("combine_position").is_in(["DL", "OL"]))
    plays = (io.scan("player_play")
             .filter(pl.col("game_id").is_in(io.reg_season_game_ids().implode()),
                     ~pl.col("play_nullified_by_penalty").fill_null(False), pl.col("lined_up_position").is_not_null())
             .join(pos.lazy(), on="nfl_id")
             .select(*KEYS, "combine_position", "lined_up_position", "blitzing",
                     dropback=pl.col("pass_result").is_not_null()).collect())
    assert plays.select(KEYS).is_duplicated().sum() == 0
    return plays


def measure_part(job: tuple[int, int, int]) -> pl.DataFrame:
    """Measures for one season and one slice of players (run in a worker process)."""
    season, part, n_parts = job
    ids = lineman_plays().select("nfl_id").unique().sort("nfl_id")["nfl_id"].gather_every(n_parts, part)
    plays = lineman_plays().filter(pl.col("nfl_id").is_in(ids.implode()))
    return play_measures(play_frames(io.scan(f"game_tracking_{season}"), plays))
