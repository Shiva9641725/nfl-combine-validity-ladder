"""In-game route paths and break signatures for receivers (regular season).

Coordinates are standardized so the offense always moves toward +x (play_direction == "left" is
mirrored: x' = 120 - x, y' = 53.3 - y). Each route is cut from the ball_snap frame to
pass_forward + POST_THROW s (or SNAP_WINDOW s after the snap when there is no throw).
"""
from __future__ import annotations

import numpy as np
import polars as pl

from .btg import detect_turn_break
from .kinematics import compute_kinematics

FIELD_W = 53.3
POST_THROW = 0.3     # s kept after pass_forward
SNAP_WINDOW = 4.0    # s after snap when there is no pass_forward


def route_frames(tracking: pl.LazyFrame, plays: pl.DataFrame) -> pl.DataFrame:
    """Frames of the requested (game_id, play_id, nfl_id) routes, standardized and cut to the route.

    `plays` needs game_id, play_id, nfl_id, play_direction."""
    keys = plays.select("game_id", "play_id", "nfl_id", "play_direction")
    df = (tracking.join(keys.lazy(), on=["game_id", "play_id", "nfl_id"], how="inner")
          .sort("game_id", "play_id", "nfl_id", "time")
          .with_columns(
              x=pl.when(pl.col("play_direction") == "left").then(120 - pl.col("x")).otherwise(pl.col("x")),
              y=pl.when(pl.col("play_direction") == "left").then(FIELD_W - pl.col("y")).otherwise(pl.col("y")))
          .collect())
    g = ["game_id", "play_id", "nfl_id"]
    snap_t = pl.col("time").filter(pl.col("event") == "ball_snap").first().over(g)
    pf_t = pl.col("time").filter(pl.col("event") == "pass_forward").first().over(g)
    df = df.with_columns(snap_t=snap_t, pf_t=pf_t).filter(pl.col("snap_t").is_not_null())
    end = (pl.when(pl.col("pf_t").is_not_null()).then(pl.col("pf_t") + pl.duration(milliseconds=int(POST_THROW * 1000)))
           .otherwise(pl.col("snap_t") + pl.duration(milliseconds=int(SNAP_WINDOW * 1000))))
    return df.filter(pl.col("time") >= pl.col("snap_t"), pl.col("time") <= end)


def route_signatures(frames: pl.DataFrame, min_turn_deg: float = 30.0) -> pl.DataFrame:
    """One row per route: depth and width of the break relative to the snap position, the turn angle,
    whether the break turns back toward the line of scrimmage, whether it turns toward the field
    centre (inside), and the BTG metrics of the sharpest turn."""
    rows = []
    for (gid, pid, nid), g in frames.group_by("game_id", "play_id", "nfl_id", maintain_order=True):
        x, y = g["x"].to_numpy(), g["y"].to_numpy()
        base = {"game_id": gid, "play_id": pid, "nfl_id": nid, "n_frames": len(x)}
        if len(x) < 8:
            rows.append({**base, "has_break": False}); continue
        k = compute_kinematics(x, y)
        res = detect_turn_break(k, min_turn_deg=min_turn_deg, strategy="sharpest")
        if res is None:
            rows.append({**base, "has_break": False, "route_depth": float(k.x[-1] - k.x[0])}); continue
        i_e = int(round(res["t_entry"] / 0.1)); i_x = int(round(res["t_exit"] / 0.1))
        h_in, h_out = k.heading[i_e], k.heading[i_x]
        vx_out, vy_out = np.cos(h_out), np.sin(h_out)
        y0 = y[0]
        toward_centre = np.sign(FIELD_W / 2 - y0) == np.sign(vy_out) if abs(vy_out) > 0.2 else None
        rows.append({**base, "has_break": True,
                     "break_depth": float(res["x_break"] - k.x[0]),       # yd downfield of snap spot
                     "turn_signed": float(np.degrees(h_out - h_in)),
                     "exit_upfield": float(vx_out),                       # <0: coming back to the QB
                     "inside": toward_centre,
                     **{m: res[m] for m in ("turn_angle", "speed_retention", "speed_lost", "peak_decel",
                                            "v_entry", "v_min", "v_exit", "t_break")}})
    return pl.DataFrame(rows, infer_schema_length=None)
