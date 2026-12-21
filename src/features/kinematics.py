"""Kinematics from 10 Hz x/y tracking: glitch repair, smoothing, velocity and signed acceleration.

Why not use the provided columns: `a` is an unsigned device magnitude (host-confirmed), combine `dis`
does not match x/y (median ratio 0.58, reports/data_audit.md), and glitch frames exist. Everything here
is derived from x/y, with `s` used only as a cross-check.

Conventions: positions in yards, time step DT = 0.1 s (10 Hz verified), angles in radians internally.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.signal import savgol_filter

DT = 0.1                 # s, 10 Hz
MAX_STEP_YD = 1.5        # yd per frame (15 yd/s): beyond any human sprint, treated as a glitch
SG_WINDOW = 5            # Savitzky-Golay window (frames) = 0.5 s
SG_POLY = 2


@dataclass
class Kinematics:
    """Per-frame derived kinematics for one continuous track."""
    t: np.ndarray          # s from first frame
    x: np.ndarray          # smoothed position, yd
    y: np.ndarray
    vx: np.ndarray         # yd/s
    vy: np.ndarray
    speed: np.ndarray      # yd/s
    a_tan: np.ndarray      # signed tangential acceleration, yd/s^2 (<0 = braking)
    a_cen: np.ndarray      # centripetal (turning) acceleration magnitude, yd/s^2
    heading: np.ndarray    # unwrapped direction of motion, rad
    n_glitch: int          # frames repaired by interpolation


def repair_glitches(x: np.ndarray, y: np.ndarray, max_step: float = MAX_STEP_YD) -> tuple[np.ndarray, np.ndarray, int]:
    """Replace frames that jump more than `max_step` yd from the previous valid frame by linear
    interpolation between valid neighbours. Returns repaired x, y and the number of repaired frames."""
    x, y = x.astype(float).copy(), y.astype(float).copy()
    n = len(x)
    bad = np.zeros(n, dtype=bool)
    last = 0
    for i in range(1, n):
        if np.hypot(x[i] - x[last], y[i] - y[last]) > max_step * (i - last):
            bad[i] = True
        else:
            last = i
    if bad.any() and (~bad).sum() >= 2:
        idx = np.arange(n)
        x[bad] = np.interp(idx[bad], idx[~bad], x[~bad])
        y[bad] = np.interp(idx[bad], idx[~bad], y[~bad])
    return x, y, int(bad.sum())


def compute_kinematics(x: np.ndarray, y: np.ndarray, window: int = SG_WINDOW, poly: int = SG_POLY,
                       dt: float = DT) -> Kinematics:
    """Smooth x/y with a Savitzky-Golay filter and differentiate analytically (deriv=1, 2).

    a_tan = (v . a) / |v|   (rate of change of speed; negative while braking)
    a_cen = |v x a| / |v|   (acceleration perpendicular to the path; = v^2 / turn radius)
    """
    x, y, n_glitch = repair_glitches(np.asarray(x), np.asarray(y))
    n = len(x)
    w = min(window, n if n % 2 == 1 else n - 1)
    if w <= poly:
        raise ValueError(f"track too short for smoothing ({n} frames)")
    xs = savgol_filter(x, w, poly)
    ys = savgol_filter(y, w, poly)
    vx = savgol_filter(x, w, poly, deriv=1, delta=dt)
    vy = savgol_filter(y, w, poly, deriv=1, delta=dt)
    ax = savgol_filter(x, w, poly, deriv=2, delta=dt)
    ay = savgol_filter(y, w, poly, deriv=2, delta=dt)
    speed = np.hypot(vx, vy)
    safe = np.where(speed > 1e-6, speed, np.nan)
    a_tan = (vx * ax + vy * ay) / safe
    a_cen = np.abs(vx * ay - vy * ax) / safe
    heading = np.unwrap(np.arctan2(vy, vx))
    return Kinematics(t=np.arange(n) * dt, x=xs, y=ys, vx=vx, vy=vy, speed=speed,
                      a_tan=np.nan_to_num(a_tan), a_cen=np.nan_to_num(a_cen), heading=heading,
                      n_glitch=n_glitch)
