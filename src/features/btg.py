"""Brake-Turn-Go (BTG) decomposition of a change of direction.

A break is the frame of minimum speed at which the path turns the most: we search local speed minima
(after the athlete is running) and pick the one with the largest heading change between the approach
and the exit. Around it:

  approach (entry) frame : frame of max speed in the BRAKE_WINDOW before the minimum
  exit frame             : frame of max speed in the GO_WINDOW after the minimum

Metrics (football meaning in brackets):
  v_entry, v_min, v_exit        speeds, yd/s
  speed_retention = v_min / v_entry          [how much speed is kept through the break; 1 = no loss]
  speed_lost      = v_entry - v_min          [yd/s given up to make the cut]
  peak_decel      = -min(a_tan) on approach  [hardest braking, yd/s^2, positive number]
  brake_time      = t_min - t_entry          [s spent slowing down]
  turn_angle      = |heading(exit) - heading(entry)|, degrees  [how sharp the break is]
  peak_turn_acc   = max(a_cen) in the break  [lateral force while turning, yd/s^2]
  reaccel_time    = time from t_min to 90% of v_exit  [s to get back to speed]
  peak_reaccel    = max(a_tan) after the minimum      [yd/s^2]
  break_time      = t_exit - t_entry          [total time through the break]
"""
from __future__ import annotations

import numpy as np

from .kinematics import DT, Kinematics

BRAKE_WINDOW = 1.5      # s searched before the minimum for the entry speed
GO_WINDOW = 1.5         # s searched after the minimum for the exit speed
MIN_RUN_TIME = 0.8      # s; ignore minima before the athlete is underway
MIN_ENTRY_SPEED = 3.0   # yd/s; the approach must be a real run
MIN_TURN_DEG = 45.0     # a "break" must turn at least this much


def _local_minima(v: np.ndarray) -> np.ndarray:
    return np.where((v[1:-1] <= v[:-2]) & (v[1:-1] < v[2:]))[0] + 1


def detect_break(k: Kinematics, min_turn_deg: float = MIN_TURN_DEG, t_max: float | None = None,
                 strategy: str = "first") -> dict | None:
    """Return the BTG metrics of one break, or None if no qualifying break exists.

    strategy="first"   : the earliest qualifying break (the route break; later turns are usually the
                         run after the catch).
    strategy="sharpest": the qualifying break with the largest turn angle.
    t_max limits the search to the first t_max seconds."""
    v, n = k.speed, len(k.speed)
    nb, ng = int(round(BRAKE_WINDOW / DT)), int(round(GO_WINDOW / DT))
    minima = _local_minima(v)
    best = None
    for j, m in enumerate(minima):
        if k.t[m] < MIN_RUN_TIME or (t_max is not None and k.t[m] > t_max):
            continue
        # Phase windows are bounded by the neighbouring speed minima, so the approach cannot start
        # before the previous break and the exit cannot run into the next one (e.g. the turn upfield
        # after a curl).
        prev_m = minima[j - 1] if j > 0 else 0
        next_m = minima[j + 1] if j + 1 < len(minima) else n - 1
        i0, i1 = max(prev_m, m - nb), min(next_m, m + ng)
        if i0 == m or i1 == m:
            continue
        e = i0 + int(np.argmax(v[i0:m]))           # entry: fastest frame before the minimum
        x = m + 1 + int(np.argmax(v[m + 1:i1 + 1]))  # exit: fastest frame after the minimum
        if v[e] < MIN_ENTRY_SPEED:
            continue
        turn = abs(np.degrees(k.heading[x] - k.heading[e]))
        if turn < min_turn_deg:
            continue
        if strategy == "first":
            best = ((turn, v[e] - v[m]), e, m, x)
            break
        # sharpest: prefer the largest turn; tie-break on larger speed drop.
        score = (turn, v[e] - v[m])
        if best is None or score > best[0]:
            best = (score, e, m, x)
    if best is None:
        return None
    _, e, m, x = best
    target = 0.9 * v[x]
    after = np.where(v[m:x + 1] >= target)[0]
    reacc_time = after[0] * DT if len(after) else np.nan
    return {
        "t_entry": k.t[e], "t_min": k.t[m], "t_exit": k.t[x],
        "v_entry": v[e], "v_min": v[m], "v_exit": v[x],
        "speed_retention": v[m] / v[e],
        "speed_lost": v[e] - v[m],
        "peak_decel": -float(np.min(k.a_tan[e:m + 1])),
        "brake_time": k.t[m] - k.t[e],
        "turn_angle": abs(np.degrees(k.heading[x] - k.heading[e])),
        "peak_turn_acc": float(np.max(k.a_cen[e:x + 1])),
        "reaccel_time": reacc_time,
        "peak_reaccel": float(np.max(k.a_tan[m:x + 1])),
        "break_time": k.t[x] - k.t[e],
        "x_break": k.x[m], "y_break": k.y[m],
    }


TURN_HALF_WINDOW = 0.5  # s; heading change is measured over [t - 0.5 s, t + 0.5 s]
MIN_TURN_SPEED = 1.0    # yd/s; heading is unreliable below this speed
EXIT_WINDOW = 1.2       # s after the speed minimum searched for the exit speed


def turn_profile(k: Kinematics, half_window: float = TURN_HALF_WINDOW) -> np.ndarray:
    """Heading change (degrees) across a centred window at every frame; NaN where either end of the
    window is too slow for heading to be meaningful."""
    w = int(round(half_window / DT))
    n = len(k.speed)
    out = np.full(n, np.nan)
    for i in range(w, n - w):
        if k.speed[i - w] > MIN_TURN_SPEED and k.speed[i + w] > MIN_TURN_SPEED:
            out[i] = abs(np.degrees(k.heading[i + w] - k.heading[i - w]))
    return out


def path_distance(k: Kinematics) -> np.ndarray:
    """Cumulative distance travelled along the smoothed path (yd), from x/y (not `dis`)."""
    return np.r_[0.0, np.cumsum(np.hypot(np.diff(k.x), np.diff(k.y)))]


def detect_turn_break(k: Kinematics, min_turn_deg: float = MIN_TURN_DEG, strategy: str = "sharpest",
                      target_dist: float | None = None, max_dev: float = 5.0) -> dict | None:
    """Turn-first break detection (v2). A break is a peak of heading change, whether or not the
    athlete slows down (well-run rounded breaks may show no speed dip).

    1. T(t) = heading change over [t-0.5 s, t+0.5 s]; candidates are local maxima of T with
       T >= min_turn_deg, occurring after MIN_RUN_TIME with entry speed >= MIN_ENTRY_SPEED.
    2. strategy "sharpest" keeps the largest T; "first" keeps the earliest candidate.
       If target_dist is given (the drill's designed break depth along the path, yd), only candidates
       within max_dev yd of it are eligible and the closest one wins (ties -> sharper).
    3. Around the break centre c: v_min = slowest frame within c +/- 0.5 s; entry = fastest frame in the
       BRAKE_WINDOW before v_min; exit = fastest frame in the EXIT_WINDOW after v_min.
    """
    T = turn_profile(k)
    cum = path_distance(k)
    v, n = k.speed, len(k.speed)
    w = int(round(TURN_HALF_WINDOW / DT))
    nb, ne = int(round(BRAKE_WINDOW / DT)), int(round(EXIT_WINDOW / DT))
    cands = []
    for c in range(1, n - 1):
        if np.isnan(T[c]) or T[c] < min_turn_deg or k.t[c] < MIN_RUN_TIME:
            continue
        left = T[c - 1] if not np.isnan(T[c - 1]) else -1
        right = T[c + 1] if not np.isnan(T[c + 1]) else -1
        if T[c] >= left and T[c] > right:
            cands.append(c)
    best = None
    for c in cands:
        lo, hi = max(0, c - w), min(n - 1, c + w)
        m = lo + int(np.argmin(v[lo:hi + 1]))
        e0 = max(0, m - nb)
        e = e0 + int(np.argmax(v[e0:m + 1]))
        x1 = min(n - 1, m + ne)
        x = m + int(np.argmax(v[m:x1 + 1]))
        if v[e] < MIN_ENTRY_SPEED or x == m:
            continue
        if target_dist is not None:
            dev = abs(cum[c] - target_dist)
            if dev > max_dev:
                continue
            key = (-dev, T[c])
            if best is None or key > best[4]:
                best = (c, e, m, x, key)
            continue
        if strategy == "first":
            best = (c, e, m, x, None)
            break
        if best is None or T[c] > T[best[0]]:
            best = (c, e, m, x, None)
    if best is None:
        return None
    c, e, m, x, _ = best
    target = 0.9 * v[x]
    after = np.where(v[m:x + 1] >= target)[0]
    return {
        "t_entry": k.t[e], "t_min": k.t[m], "t_exit": k.t[x], "t_break": k.t[c],
        "v_entry": v[e], "v_min": v[m], "v_exit": v[x],
        "speed_retention": v[m] / v[e],
        "speed_lost": v[e] - v[m],
        "peak_decel": -float(np.min(k.a_tan[e:m + 1])) if m > e else 0.0,
        "brake_time": k.t[m] - k.t[e],
        "turn_angle": float(T[c]),
        "turn_angle_entry_exit": abs(np.degrees(k.heading[x] - k.heading[e])),
        "peak_turn_acc": float(np.max(k.a_cen[max(0, c - w):min(n, c + w + 1)])),
        "reaccel_time": after[0] * DT if len(after) else np.nan,
        "peak_reaccel": float(np.max(k.a_tan[m:x + 1])),
        "break_time": k.t[x] - k.t[e],
        "x_break": k.x[c], "y_break": k.y[c],
        "break_dist": float(cum[c]),
    }


BTG_METRICS = ["speed_retention", "speed_lost", "peak_decel", "brake_time", "turn_angle",
               "peak_turn_acc", "reaccel_time", "peak_reaccel", "break_time", "v_entry", "v_min", "v_exit"]
