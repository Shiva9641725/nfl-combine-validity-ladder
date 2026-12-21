"""Convert the competition CSVs into a typed Parquet cache and verify row counts.

Usage (from the project root):
    <venv python> scripts/build_parquet.py
Reads from src.io.raw_dir(), writes to src.io.interim_dir(). Raw files are not modified.
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import polars as pl  # noqa: E402

from src import io  # noqa: E402


def main() -> None:
    print(f"raw:     {io.raw_dir()}")
    print(f"interim: {io.interim_dir()}")
    names = list(io.TABLES) + [f"game_tracking_{s}" for s in io.SEASONS]
    problems = []
    for name in names:
        t0 = time.time()
        df = io.read_csv_table(name)
        expected = io.EXPECTED_ROWS[name]
        if df.height != expected:
            problems.append(f"{name}: {df.height:,} rows, expected {expected:,}")
        if "time" in df.columns:
            bad_time = df["time"].null_count()
            if bad_time:
                problems.append(f"{name}: {bad_time:,} unparsed timestamps")
        df.write_parquet(io.parquet_path(name), compression="zstd")
        size_mb = io.parquet_path(name).stat().st_size / 1e6
        print(f"  {name:<26} {df.height:>11,} rows  {df.width:>3} cols  {size_mb:7.1f} MB  {time.time() - t0:5.1f}s")
    # Spot-check types that matter downstream.
    pp = io.load("player_play")
    # Boolean flags: (true, false, null) counts must match the audit of the raw text.
    expected_flags = {"blitzing": (36_973, 163_754), "target": (9_842, 304_355),
                      "pressure_allowed": (4_974, 55_829), "play_nullified_by_penalty": (12_490, 301_707)}
    for col, (n_true, n_false) in expected_flags.items():
        got = (int(pp[col].sum()), int((~pp[col]).sum()))
        status = "ok" if got == (n_true, n_false) else "MISMATCH"
        print(f"  {col}: true/false = {got} (audit {n_true}/{n_false}) {status}")
        if status != "ok":
            problems.append(f"{col}: true/false {got}, expected {(n_true, n_false)}")
    ct = io.load("combine_tracking")
    print("  combine_tracking time dtype:", ct["time"].dtype, "| event_id dtype:", ct["event_id"].dtype)
    if problems:
        print("PROBLEMS:\n  " + "\n  ".join(problems))
        sys.exit(1)
    print("All row counts match the audit; all timestamps parsed.")


if __name__ == "__main__":
    main()
