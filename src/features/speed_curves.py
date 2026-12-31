"""Start-up speed curves of defensive linemen, in the Combine and on NFL pass rushes (reports/methodology.md section 9)."""
from __future__ import annotations

import numpy as np
import polars as pl

from src import io

from .burst import ONSET_SPEED, _crossing
from .kinematics import DT, Kinematics, compute_kinematics
from .lineman_game import KEYS, MAX_ONSET, lineman_plays, play_frames

GRID = np.round(np.arange(1, 16) * 0.1, 1)      # s after first reaching 1 yd/s
COLS = [f"c{i:02d}" for i in range(1, 16)]
DRILLS = {"FORTY_YARD_DASH": "f40", "PASS_RUSH_DRILL": "prd"}


def curve(k: Kinematics, t0: float | None) -> dict | None:
    """Speed at each GRID time after onset t0, or None if the track ends too early."""
    if t0 is None or t0 + GRID[-1] > k.t[-1] + 1e-9:
        return None
    return dict(zip(COLS, np.interp(t0 + GRID, k.t, k.speed).tolist()))


def combine_curves() -> pl.DataFrame:
    """One row per DL rep of the 40 or the pass-rush drill."""
    dl = io.load("combine_results").filter(pl.col("combine_position") == "DL")["nfl_id"]
    d = (io.load("combine_tracking").filter(pl.col("entity_type") == "PLAYER", pl.col("nfl_id").is_in(dl.implode()),
                                            pl.col("drill_name").is_in(list(DRILLS))).sort("event_id", "time"))
    rows = []
    for (eid,), g in d.group_by("event_id", maintain_order=True):
        k = compute_kinematics(g["x"].to_numpy(), g["y"].to_numpy())
        c = curve(k, _crossing(k.t, k.speed, ONSET_SPEED))
        if c is not None:
            rows.append({"event_id": eid, "nfl_id": int(g["nfl_id"][0]), "drill": DRILLS[g["drill_name"][0]],
                         "draft_year": int(g["draft_year"][0]), "time0": g["time"][0], **c})
    return pl.DataFrame(rows)


def measure_part(job: tuple[int, int, int]) -> pl.DataFrame:
    """Pass-rush curves for one season and one slice of players (run in a worker process)."""
    season, part, n_parts = job
    plays = lineman_plays().filter(pl.col("combine_position") == "DL", pl.col("blitzing").fill_null(False), pl.col("dropback"))
    ids = plays.select("nfl_id").unique().sort("nfl_id")["nfl_id"].gather_every(n_parts, part)
    plays = plays.filter(pl.col("nfl_id").is_in(ids.implode()))
    rows = []
    for key, g in play_frames(io.scan(f"game_tracking_{season}"), plays).group_by(KEYS, maintain_order=True):
        rel = g["rel"].to_numpy()
        if len(rel) < 10 or np.diff(rel).max() > 1.5 * DT:
            continue
        k = compute_kinematics(g["x"].to_numpy(), g["y"].to_numpy())
        start = int(np.searchsorted(rel, -1e-6))
        t0 = _crossing(k.t, k.speed, ONSET_SPEED, start=start) if k.speed[start] < ONSET_SPEED else None
        if t0 is None or t0 + rel[0] > MAX_ONSET or k.speed[rel >= 0].max() > 12:
            continue
        c = curve(k, t0)
        if c is not None:
            rows.append(dict(zip(KEYS, key)) | c)
    return pl.DataFrame(rows).join(plays.select(*KEYS, "lined_up_position"), on=KEYS)
