"""First-step burst from 10 Hz x/y tracking.

Combine recordings begin with the athlete already moving (median first-frame speed about 0.5-0.65 yd/s,
no stationary frames), so the true moment of first movement is not observed. Burst is therefore
anchored to a fixed speed threshold, which does not depend on when the recording started:

  t0          time the smoothed speed first reaches ONSET_SPEED (1.0 yd/s), linearly interpolated
  v_1s        speed at t0 + 1.0 s (yd/s)                      [primary: "how fast after one second"]
  d_1s        distance travelled along the path in [t0, t0 + 1.0 s] (yd)
  t_1to5      time from 1 to 5 yd/s (s)                       [lower = more explosive]
  a_peak_1s   peak tangential acceleration in [t0, t0 + 1.0 s] (yd/s^2)
"""
from __future__ import annotations

import numpy as np

from .kinematics import DT, Kinematics

ONSET_SPEED = 1.0
TARGET_SPEED = 5.0
WINDOW = 1.0


def _crossing(t: np.ndarray, v: np.ndarray, level: float, start: int = 0) -> float | None:
    idx = np.where(v[start:] >= level)[0]
    if len(idx) == 0:
        return None
    i = start + idx[0]
    if i == 0:
        return None          # already above the level at the first frame: onset not observed
    return float(t[i - 1] + (level - v[i - 1]) / (v[i] - v[i - 1]) * DT)


def burst_metrics(k: Kinematics) -> dict | None:
    t, v = k.t, k.speed
    t0 = _crossing(t, v, ONSET_SPEED)
    if t0 is None or t0 + WINDOW > t[-1]:
        return None
    t5 = _crossing(t, v, TARGET_SPEED, start=int(t0 / DT))
    v_1s = float(np.interp(t0 + WINDOW, t, v))
    grid = np.arange(t0, t0 + WINDOW + 1e-9, DT / 10)
    d_1s = float(np.trapezoid(np.interp(grid, t, v), grid))
    m = (t >= t0) & (t <= t0 + WINDOW)
    return {"t0": t0, "v_1s": v_1s, "d_1s": d_1s,
            "t_1to5": (t5 - t0) if t5 is not None else np.nan,
            "a_peak_1s": float(np.max(k.a_tan[m])) if m.any() else np.nan}
