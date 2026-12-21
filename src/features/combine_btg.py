"""Apply the BTG decomposition to Combine drill attempts and build player-level composites.

Pre-specified drill sets are recorded in reports/decisions.md (2026-12-16).
"""
from __future__ import annotations

import numpy as np
import polars as pl

from .btg import BTG_METRICS, detect_break, detect_turn_break
from .kinematics import compute_kinematics

# Same drill recorded under different names in different years (same path shape; see eda01 figure).
DRILL_NAME_MAP = {
    "SPEED_OUT_LEFT": "SPEED_OUT_ROUTE_LEFT",
    "PASS_PRO-MIRROR_DRILL": "PASS_PRO_MIRROR_DRILL",
    "OVER_THE_SHOULDER_ADJUST": "OVER_SHOULDER_ADJUST",
    "LINE": "LINE_DRILL",
}

WR_PRIMARY_BREAK_DRILLS = ["CURL_ROUTE_RIGHT", "COMEBACK_ROUTE_RIGHT", "SPEED_OUT_ROUTE_LEFT",
                           "DAGGER_ROUTE_LEFT", "SLOT_SAIL_ROUTE_RIGHT"]
WR_SECONDARY_BREAK_DRILLS = ["SLANT_ROUTE_LEFT", "SLOT_STRIKE_ROUTE_LEFT", "POST_CORNER_ROUTE_RIGHT",
                             "POST_CORNER_ROUTE_LEFT"]

# The slant is a soft (~45 deg) break; use a lower turn threshold there.
MIN_TURN_BY_DRILL = {"SLANT_ROUTE_LEFT": 25.0}


def harmonize_drills(df: pl.DataFrame) -> pl.DataFrame:
    return df.with_columns(pl.col("drill_name").replace(DRILL_NAME_MAP).alias("drill_name"))


def extract_breaks(tracking: pl.DataFrame, drills: list[str], strategy: str = "sharpest",
                   window: int | None = None, method: str = "turn") -> pl.DataFrame:
    """One row per attempt (event_id) with BTG metrics; `detected` is False when no break qualifies.

    `tracking` is combine_tracking (any filter); only PLAYER frames of the requested drills are used."""
    """With method="turn" (default) detection is two-pass: pass 1 finds the sharpest turn in every
    attempt; the median break depth (distance along the path) per drill x year is the drill's designed
    break point; pass 2 keeps, in each attempt, the turn closest to that depth (within 5 yd). This stops
    turns after the catch or at the release from being taken as the route break."""
    from .kinematics import SG_WINDOW
    df = (harmonize_drills(tracking)
          .filter(pl.col("entity_type") == "PLAYER", pl.col("drill_name").is_in(drills))
          .sort("event_id", "time"))
    attempts = []
    for (event_id,), g in df.group_by("event_id", maintain_order=True):
        drill = g["drill_name"][0]
        base = {"event_id": event_id, "nfl_id": int(g["nfl_id"][0]), "draft_year": int(g["draft_year"][0]),
                "drill_name": drill, "attempt": int(g["attempt"][0]), "n_frames": g.height}
        try:
            k = compute_kinematics(g["x"].to_numpy(), g["y"].to_numpy(), window=window or SG_WINDOW)
        except ValueError:
            k = None
        s_ratio = None
        if k is not None and (k.speed > 3).any():
            # cross-check derived speed against the provided `s` (1.0 if the pipeline is right)
            s_ratio = float(np.nanmedian(k.speed[k.speed > 3] / g["s"].to_numpy()[k.speed > 3]))
        attempts.append((base, k, s_ratio))

    def run(targets: dict | None) -> list[dict]:
        rows = []
        for base, k, s_ratio in attempts:
            if k is None:
                rows.append({**base, "detected": False})
                continue
            min_turn = MIN_TURN_BY_DRILL.get(base["drill_name"], 45.0)
            if method == "turn":
                tgt = None if targets is None else targets.get((base["drill_name"], base["draft_year"]))
                res = detect_turn_break(k, min_turn_deg=min_turn, strategy=strategy, target_dist=tgt)
            else:
                res = detect_break(k, min_turn_deg=min_turn, strategy=strategy)
            rows.append({**base, "detected": res is not None, "n_glitch": k.n_glitch, "speed_vs_s": s_ratio,
                         "vmax": float(k.speed.max()), "duration": float(k.t[-1]), **(res or {})})
        return rows

    rows = run(None)
    if method == "turn":
        first = pl.DataFrame(rows, infer_schema_length=None)
        targets = {(r["drill_name"], r["draft_year"]): r["break_dist"] for r in
                   first.filter(pl.col("detected")).group_by("drill_name", "draft_year")
                   .agg(pl.median("break_dist")).iter_rows(named=True)}
        rows = run(targets)
        for r in rows:
            r["target_break_dist"] = targets.get((r["drill_name"], r["draft_year"]))
    out = pl.DataFrame(rows, infer_schema_length=None)
    for m in BTG_METRICS:
        if m not in out.columns:
            out = out.with_columns(pl.lit(None, dtype=pl.Float64).alias(m))
    return out


def standardize_within_drill_year(breaks: pl.DataFrame, metrics: list[str]) -> pl.DataFrame:
    """z-score each metric within drill x draft_year (layouts changed between years)."""
    return breaks.with_columns([
        ((pl.col(m) - pl.col(m).mean().over("drill_name", "draft_year"))
         / pl.col(m).std().over("drill_name", "draft_year")).alias(f"{m}_z") for m in metrics])
