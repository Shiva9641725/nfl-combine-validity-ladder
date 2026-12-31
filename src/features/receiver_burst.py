"""Receiver burst and P98 acceleration, in the Combine and on NFL routes (reports/methodology.md section 8)."""
from __future__ import annotations

import numpy as np
import polars as pl

from src import io

from .burst import ONSET_SPEED, _crossing, burst_metrics
from .kinematics import DT, compute_kinematics
from .lineman_game import KEYS, MAX_ONSET, play_frames

ROUTE_DRILLS_EXCLUDED = {"FORTY_YARD_DASH", "SHORT_SHUTTLE", "THREE_CONE_DRILL"}


def combine_reps() -> pl.DataFrame:
    """One row per WR Combine rep: burst and 98th-percentile along-path acceleration."""
    wr = io.load("combine_results").filter(pl.col("combine_position") == "WR")["nfl_id"]
    d = (io.load("combine_tracking").filter(pl.col("entity_type") == "PLAYER", pl.col("nfl_id").is_in(wr.implode()))
         .sort("event_id", "time"))
    rows = []
    for (eid, nid), g in d.group_by("event_id", "nfl_id", maintain_order=True):
        if g.height < 10:
            continue
        k = compute_kinematics(g["x"].to_numpy(), g["y"].to_numpy())
        rows.append({"event_id": eid, "nfl_id": nid, "drill": g["drill_name"][0], "draft_year": int(g["draft_year"][0]), "time0": g["time"][0],
                     "v_1s": (burst_metrics(k) or {}).get("v_1s"), "a_p98": float(np.percentile(k.a_tan, 98)),
                     "device_a_p98": float(g["a"].quantile(0.98, "linear"))})
    return pl.DataFrame(rows, infer_schema_length=None)


def route_plays() -> pl.DataFrame:
    wr = io.load("combine_results").filter(pl.col("combine_position") == "WR").select("nfl_id")
    return (io.scan("player_play")
            .filter(pl.col("game_id").is_in(io.reg_season_game_ids().implode()), ~pl.col("play_nullified_by_penalty").fill_null(False),
                    pl.col("route_ran").is_not_null(), ~pl.col("in_motion_at_ball_snap").fill_null(False),
                    pl.col("lined_up_position").is_in(["WR", "SLOT_WR"]))
            .join(wr.lazy(), on="nfl_id").select(*KEYS, "lined_up_position", "route_ran").collect())


def measure_part(job: tuple[int, int, int]) -> pl.DataFrame:
    """Snap-to-throw burst and P98 acceleration for one season and one slice of players."""
    season, part, n_parts = job
    plays = route_plays()
    ids = plays.select("nfl_id").unique().sort("nfl_id")["nfl_id"].gather_every(n_parts, part)
    frames = play_frames(io.scan(f"game_tracking_{season}"), plays.filter(pl.col("nfl_id").is_in(ids.implode())))
    rows = []
    for key, g in frames.group_by(KEYS, maintain_order=True):
        rel, thrown = g["rel"].to_numpy(), g.filter(pl.col("event") == "pass_forward")["rel"]
        if len(rel) < 10 or np.diff(rel).max() > 1.5 * DT or len(thrown) == 0:
            continue
        k = compute_kinematics(g["x"].to_numpy(), g["y"].to_numpy())
        window = (rel >= -1e-6) & (rel <= thrown[0] + 1e-6)
        if window.sum() < 10 or k.speed.max() > 12.5:
            continue
        row = dict(zip(KEYS, key)) | {"a_p98": float(np.percentile(k.a_tan[window], 98)), "v_1s": None}
        start = int(np.searchsorted(rel, -1e-6))
        t0 = _crossing(k.t, k.speed, ONSET_SPEED, start=start) if k.speed[start] < ONSET_SPEED else None
        if t0 is not None and t0 + rel[0] <= MAX_ONSET and t0 + rel[0] + 1.0 <= thrown[0]:
            row["v_1s"] = float(np.interp(t0 + 1.0, k.t, k.speed))
        rows.append(row)
    return pl.DataFrame(rows, schema_overrides={"v_1s": pl.Float64}, infer_schema_length=None)
