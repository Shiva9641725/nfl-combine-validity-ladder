"""Drill-level agility features from Combine tracking, for any drill (Direction C).

Per attempt:
  active window   first frame >= 1 yd/s .. last frame >= 1 yd/s (recordings start already moving)
  pace            path length / active duration (yd/s)   ["how fast he gets through the drill"]
  n_cod           number of change-of-direction events (heading change >= 45 deg over +/-0.5 s,
                  local maxima at least 0.8 s apart)
  cod_vmin        mean speed at the slowest frame of each COD (yd/s)  ["speed carried through cuts"]
  cod_decel       mean peak braking (yd/s^2) in the 1.0 s before each COD's slowest frame
  cod_reaccel     mean peak acceleration (yd/s^2) in the 1.0 s after it
"""
from __future__ import annotations

import numpy as np
import polars as pl

from .btg import turn_profile
from .kinematics import DT, Kinematics, compute_kinematics

ACTIVE_SPEED = 1.0
COD_MIN_TURN = 45.0
COD_MIN_GAP = 0.8      # s between COD events
HALF = 0.5             # s window for the speed minimum around a COD centre
PHASE = 1.0            # s braking / re-acceleration windows

EXCLUDED_DRILLS = {"FORTY_YARD_DASH", "SHORT_SHUTTLE", "THREE_CONE_DRILL"}   # the tests themselves


def cod_events(k: Kinematics) -> list[dict]:
    T = turn_profile(k)
    n = len(T)
    peaks = [i for i in range(1, n - 1) if np.isfinite(T[i]) and T[i] >= COD_MIN_TURN
             and T[i] >= np.nan_to_num(T[i - 1], nan=-1) and T[i] > np.nan_to_num(T[i + 1], nan=-1)]
    peaks.sort(key=lambda i: -T[i])
    chosen: list[int] = []
    gap = int(round(COD_MIN_GAP / DT))
    for i in peaks:
        if all(abs(i - j) >= gap for j in chosen):
            chosen.append(i)
    h, p = int(round(HALF / DT)), int(round(PHASE / DT))
    out = []
    for c in sorted(chosen):
        lo, hi = max(0, c - h), min(n - 1, c + h)
        m = lo + int(np.argmin(k.speed[lo:hi + 1]))
        out.append({"turn": float(T[c]), "v_min": float(k.speed[m]),
                    "decel": float(-np.min(k.a_tan[max(0, m - p):m + 1])),
                    "reaccel": float(np.max(k.a_tan[m:min(n, m + p + 1)]))})
    return out


def attempt_features(x: np.ndarray, y: np.ndarray) -> dict | None:
    k = compute_kinematics(x, y)
    act = np.where(k.speed >= ACTIVE_SPEED)[0]
    if len(act) < 10:
        return None
    a0, a1 = act[0], act[-1]
    path = float(np.sum(np.hypot(np.diff(k.x[a0:a1 + 1]), np.diff(k.y[a0:a1 + 1]))))
    dur = float(k.t[a1] - k.t[a0])
    ev = cod_events(k)
    f = {"pace": path / dur if dur > 0 else np.nan, "active_time": dur, "path_len": path, "n_cod": len(ev),
         "vmax": float(k.speed.max())}
    if ev:
        f.update({"cod_vmin": float(np.mean([e["v_min"] for e in ev])),
                  "cod_decel": float(np.mean([e["decel"] for e in ev])),
                  "cod_reaccel": float(np.mean([e["reaccel"] for e in ev]))})
    return f


def extract(tracking: pl.DataFrame, drills: list[str] | None = None) -> pl.DataFrame:
    """One row per attempt (PLAYER frames only)."""
    df = tracking.filter(pl.col("entity_type") == "PLAYER")
    if drills is not None:
        df = df.filter(pl.col("drill_name").is_in(drills))
    rows = []
    for (eid,), g in df.sort("event_id", "time").group_by("event_id", maintain_order=True):
        f = attempt_features(g["x"].to_numpy(), g["y"].to_numpy())
        rows.append({"event_id": eid, "nfl_id": int(g["nfl_id"][0]), "drill_name": g["drill_name"][0],
                     "draft_year": int(g["draft_year"][0]), "time0": g["time"][0], "ok": f is not None, **(f or {})})
    return pl.DataFrame(rows, infer_schema_length=None)
