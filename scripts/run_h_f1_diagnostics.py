"""H-F1 checks chosen after seeing its results (reports/methodology.md section 8.9). Aggregates only.

1. Later start rules for burst (2 and 3 yd/s), because slow drift before the start can trigger the 1 yd/s clock early.
2. Scores standardized within Combine year, because average scores differ between years.
3. Is the P98 -> YAC over expected result carried by one player, and does it survive without shrinkage?
Output: results/h_f1_diagnostics.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import polars as pl

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts"))
from src import io  # noqa: E402
from src.features.burst import _crossing  # noqa: E402
from src.features.kinematics import compute_kinematics  # noqa: E402
from run_direction_c import build as build_c  # noqa: E402
from run_h_d1 import rho  # noqa: E402
from run_h_f1 import catches, outcome, test  # noqa: E402
from run_measurement_checks import icc31  # noqa: E402

OUT = ROOT / "results/h_f1_diagnostics.json"
METRICS = ["on1", "on2", "on3", "p98"]


def reps(group: str) -> pl.DataFrame:
    ids = io.load("combine_results").filter(pl.col("combine_position") == group)["nfl_id"]
    d = (io.load("combine_tracking").filter(pl.col("entity_type") == "PLAYER", pl.col("drill_name") == "FORTY_YARD_DASH",
                                            pl.col("nfl_id").is_in(ids.implode())).sort("event_id", "time"))
    rows = []
    for (eid, nid), g in d.group_by("event_id", "nfl_id", maintain_order=True):
        k = compute_kinematics(g["x"].to_numpy(), g["y"].to_numpy())
        row = {"nfl_id": nid, "year": int(g["draft_year"][0]), "time0": g["time"][0], "p98": float(np.percentile(k.a_tan, 98))}
        for lv in (1, 2, 3):
            t0 = _crossing(k.t, k.speed, float(lv))
            row[f"on{lv}"] = None if t0 is None or t0 + 1 > k.t[-1] else float(np.interp(t0 + 1, k.t, k.speed))
        rows.append(row)
    return pl.DataFrame(rows, infer_schema_length=None)


def icc(d: pl.DataFrame, col: str) -> dict:
    w = (d.drop_nulls(col).sort("nfl_id", "time0").group_by("nfl_id", maintain_order=True).head(2)
         .with_columns(k=pl.int_range(pl.len()).over("nfl_id")).pivot(on="k", index="nfl_id", values=col).drop_nulls())
    q = (w["1"] - w["0"]).to_numpy()
    return {"players": w.height, "icc31": icc31(w["0"].to_numpy(), w["1"].to_numpy()), "sem": float(q.std(ddof=1) / 2 ** .5)}


def main() -> None:
    out: dict = {"year_means": {}, "repeatability": {}}
    data = {g: reps(g) for g in ("WR", "DL")}
    for g, d in data.items():
        out["year_means"][g] = d.group_by("year").agg(pl.len().alias("reps"), *[pl.mean(m) for m in METRICS]).sort("year").to_dicts()
        z = d.with_columns([(pl.col(m) - pl.col(m).mean().over("year")) / pl.col(m).std().over("year") for m in METRICS])
        out["repeatability"][g] = {m: {"raw": icc(d, m), "within_year": icc(z, m)} for m in METRICS}
        data[g] = z
    wr = data["WR"].group_by("nfl_id").agg([pl.mean(m) for m in METRICS]).to_pandas()
    base = build_c(); base["udfa"] = base.draft_overall_pick.isna().astype(int)
    base = base[["nfl_id", "draft_year", "forty_z", "weight_z", "log_pick", "udfa", "ten_yd_split", "forty"]].merge(wr, on="nfl_id")
    out["agreement"] = {m: {"split": rho(base, m, "ten_yd_split", -1), "forty": rho(base, m, "forty", -1)} for m in METRICS}
    c = catches(); q = outcome(c, "yards_after_catch", 20).merge(base, on="nfl_id")
    out["yac"] = {m: test(q, m) | {"rho": rho(q, m, "poe")} for m in METRICS}
    e = outcome(c, "yacoe", 20).merge(base, on="nfl_id")
    full = test(e, "p98", outcome="poe_raw")
    drop = [test(e[e.nfl_id != i], "p98", outcome="poe_raw") for i in e.dropna(subset=["p98", "forty_z"]).nfl_id]
    out["p98_yacoe"] = {"sd_after_shrinkage": float(e.poe.std()), "unshrunk": full, "drop_one_beta_range": [min(s["yards_per_sd"] for s in drop), max(s["yards_per_sd"] for s in drop)],
                        "drop_one_max_p_one_sided": max(s["p_one_sided"] for s in drop), "rho_within_year": rho(e, "p98", "poe_raw")}
    OUT.write_text(json.dumps(out, indent=1, default=float))
    for g in data:
        print(g, [{k: round(v, 2) for k, v in r.items()} for r in out["year_means"][g]])
        print("  ICC raw/within-year", {m: (round(v["raw"]["icc31"], 2), round(v["within_year"]["icc31"], 2)) for m, v in out["repeatability"][g].items()})
    for m in METRICS:
        a, s = out["agreement"][m], out["yac"][m]
        print(m, f"split {a['split']['rho']:+.2f} forty {a['forty']['rho']:+.2f} | YAC n={s['n']} b={s['yards_per_sd']:+.2f} [{s['ci'][0]:+.2f}, {s['ci'][1]:+.2f}] rho={s['rho']['rho']:+.2f} [{s['rho']['ci'][0]:+.2f}, {s['rho']['ci'][1]:+.2f}] n={s['rho']['n']}")
    print("P98->YACOE", json.dumps(out["p98_yacoe"], default=float))


if __name__ == "__main__":
    main()
