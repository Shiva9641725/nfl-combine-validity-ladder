"""Data paths and typed loaders for the NFL Big Data Bowl 2027 data.

Path resolution (first match wins), so the same code runs locally and on Kaggle:
  raw data:     $NFL_DATA_DIR      -> configs/local_paths.json "raw_dir"     -> /kaggle/input/nfl-big-data-bowl-2027 -> <project>/data/raw
  interim data: $NFL_INTERIM_DIR   -> configs/local_paths.json "interim_dir" -> /kaggle/working/interim             -> <project>/data/interim

Loaders return polars DataFrames with explicit types. Conventions applied here (see reports/data_audit.md):
  * "NA" and empty strings are read as null. In player_play:
      - lined_up_position null  -> play killed by a pre-snap penalty (host-confirmed)
      - pass_result null        -> not a dropback (host: dropbacks are pass_result != "")
  * "TRUE"/"FALSE" columns become Boolean; play_nullified_by_penalty "Y"/"N" becomes Boolean.
  * Tracking `time` is parsed to a naive Datetime (ms). event_id is kept as a string (format differs by year).
  * Raw files are never modified.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import polars as pl

PROJECT_ROOT = Path(__file__).resolve().parents[1]
KAGGLE_INPUT = Path("/kaggle/input/nfl-big-data-bowl-2027")
SEASONS = (2023, 2024, 2025)

TABLES = ("players", "combine_results", "combine_tracking", "player_career_successes",
          "games", "player_play")

PLAYER_PLAY_BOOL = ["in_motion_at_ball_snap", "target", "pressure_allowed", "quick_pressure",
                    "unblocked_pressure", "blitzing", "recovered_fumble", "tackle_for_loss"]

# Row counts verified by scripts/data_audit.py on 2026-12-16 (used as integrity checks).
EXPECTED_ROWS = {
    "players": 510, "combine_results": 510, "combine_tracking": 463_189,
    "player_career_successes": 510, "games": 1_002, "player_play": 314_197,
    "game_tracking_2023": 3_665_443, "game_tracking_2024": 7_827_944, "game_tracking_2025": 11_160_903,
}


def _local_config() -> dict:
    cfg = PROJECT_ROOT / "configs" / "local_paths.json"
    if cfg.exists():
        return json.loads(cfg.read_text(encoding="utf-8"))
    return {}


def raw_dir() -> Path:
    if os.environ.get("NFL_DATA_DIR"):
        return Path(os.environ["NFL_DATA_DIR"])
    cfg = _local_config().get("raw_dir")
    if cfg and Path(cfg).exists():
        return Path(cfg)
    if (KAGGLE_INPUT / "players.csv").exists():
        return KAGGLE_INPUT
    if KAGGLE_INPUT.parent.exists():
        # Kaggle's mount point varies (e.g. /kaggle/input/competitions/<name>); find the files rather than guess.
        hits = sorted(KAGGLE_INPUT.parent.rglob("combine_tracking.csv"))
        if hits:
            return hits[0].parent
        raise FileNotFoundError("Competition data not found under /kaggle/input. Attach it with Add Input.")
    return PROJECT_ROOT / "data" / "raw"


def interim_dir() -> Path:
    if os.environ.get("NFL_INTERIM_DIR"):
        path = Path(os.environ["NFL_INTERIM_DIR"])
    elif _local_config().get("interim_dir"):
        path = Path(_local_config()["interim_dir"])
    elif Path("/kaggle/working").exists():
        path = Path("/kaggle/working/interim")
    else:
        path = PROJECT_ROOT / "data" / "interim"
    path.mkdir(parents=True, exist_ok=True)
    return path


# ---------------------------------------------------------------------------
# CSV readers (typed). Use these once to build the Parquet cache; afterwards use load()/scan().
# ---------------------------------------------------------------------------
def _read_csv(name: str, **kwargs) -> pl.DataFrame:
    return pl.read_csv(raw_dir() / f"{name}.csv", null_values=["NA", ""], **kwargs)


def _to_bool(cols: list[str], true: str = "TRUE", false: str = "FALSE") -> list[pl.Expr]:
    """Map text flags to Boolean (null stays null). Works whether polars inferred the column as
    String or already as Boolean (a Boolean cast to String gives "true"/"false")."""
    exprs = []
    for c in cols:
        txt = pl.col(c).cast(pl.Utf8).str.to_uppercase()
        exprs.append(pl.when(txt == true.upper()).then(True)
                     .when(txt == false.upper()).then(False)
                     .otherwise(None).alias(c))
    return exprs


def _parse_time(df: pl.DataFrame) -> pl.DataFrame:
    return df.with_columns(
        pl.col("time").str.to_datetime("%Y-%m-%dT%H:%M:%S%.f", time_unit="ms", strict=False))


TRACKING_COMBINE_SCHEMA = {
    "draft_year": pl.Int16, "event_id": pl.Utf8, "nfl_id": pl.Int64, "entity_type": pl.Utf8,
    "time": pl.Utf8, "drill_type": pl.Utf8, "drill_name": pl.Utf8, "attempt": pl.Int16,
    "x": pl.Float64, "y": pl.Float64, "s": pl.Float64, "a": pl.Float64, "dis": pl.Float64,
    "dir": pl.Float64,
}
TRACKING_GAME_SCHEMA = {
    "game_id": pl.Int64, "play_id": pl.Int64, "nfl_id": pl.Int64, "time": pl.Utf8,
    "x": pl.Float64, "y": pl.Float64, "s": pl.Float64, "a": pl.Float64, "dis": pl.Float64,
    "o": pl.Float64, "dir": pl.Float64, "event": pl.Utf8,
}


def read_csv_table(name: str) -> pl.DataFrame:
    """Read one competition CSV with explicit types and project conventions."""
    if name == "combine_tracking":
        return _parse_time(_read_csv(name, schema_overrides=TRACKING_COMBINE_SCHEMA))
    if name.startswith("game_tracking_"):
        season = int(name.rsplit("_", 1)[1])
        df = _read_csv(name, schema_overrides=TRACKING_GAME_SCHEMA)
        return _parse_time(df).with_columns(pl.lit(season, dtype=pl.Int16).alias("season"))
    if name == "player_play":
        df = _read_csv(name, infer_schema_length=None,
                       schema_overrides={"game_id": pl.Int64, "play_id": pl.Int64, "nfl_id": pl.Int64})
        return df.with_columns(*_to_bool(PLAYER_PLAY_BOOL),
                               *_to_bool(["play_nullified_by_penalty"], true="Y", false="N"))
    return _read_csv(name, infer_schema_length=None)


# ---------------------------------------------------------------------------
# Parquet cache
# ---------------------------------------------------------------------------
def parquet_path(name: str) -> Path:
    return interim_dir() / f"{name}.parquet"


def load(name: str) -> pl.DataFrame:
    """Load a table from the Parquet cache (build it with scripts/build_parquet.py)."""
    path = parquet_path(name)
    if not path.exists():
        raise FileNotFoundError(f"{path} missing - run scripts/build_parquet.py first")
    return pl.read_parquet(path)


def scan(name: str) -> pl.LazyFrame:
    """Lazy scan of a cached table. Use name='game_tracking' to scan all three seasons."""
    if name == "game_tracking":
        return pl.scan_parquet([parquet_path(f"game_tracking_{s}") for s in SEASONS])
    return pl.scan_parquet(parquet_path(name))


def reg_season_game_ids() -> pl.Series:
    """game_ids of regular-season games (the competition's target population)."""
    return load("games").filter(pl.col("season_type") == "REG")["game_id"]
