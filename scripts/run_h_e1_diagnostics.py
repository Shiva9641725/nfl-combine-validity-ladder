"""Post-hoc check on H-E1 (decided after seeing it): is a shrunk outcome partly just the player's alignment? Aggregates only.

The original pipeline shrinks a player's rate toward the overall DL rate, then subtracts the rate expected for his alignment.
When few events exist, little of the player's own rate survives and what is left is mostly minus the expected rate.
Here each result is compared with (a) the unshrunk outcome and (b) shrinkage of (rate - expected) toward zero.
Output: results/h_e1_diagnostics.json
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd
import polars as pl

from run_h_e1 import (MIN_RUSH, PLAY_COL, ROOT, SIGN, attach, build_c, fit, game_plays, loco, outcome, partial, player_table,
                      rescale, rho, rounded, rushes)


def centred(o: pl.DataFrame, name: str) -> pl.DataFrame:
    """Same shrinkage weight as the original, applied to (rate - expected), so zero events never encode alignment."""
    if name == "time":
        return o                                   # already adjusted before shrinkage
    n, k = o["n"].to_numpy().astype(float), o["k"].to_numpy()
    p = k / n; mu = np.average(p, weights=n)
    tau2 = max(np.average((p - mu) ** 2, weights=n) - mu * (1 - mu) * np.mean(1 / n), 1e-6)
    w = n / (n + mu * (1 - mu) / tau2 - 1)
    return o.with_columns(poe=pl.Series(w) * pl.col("poe_raw"))


def main() -> None:
    d = rushes()
    c = pl.from_pandas(build_c()).filter(pl.col("combine_position") == "DL").select(
        "nfl_id", "draft_year", "pace_c", "forty_z", "weight_z", "log_pick", "draft_overall_pick").with_columns(
        udfa=pl.col("draft_overall_pick").is_null().cast(pl.Int8)).to_pandas()
    edge = d.group_by("nfl_id").agg(edge_share=(pl.col("lined_up_position") == "EDGE").mean()).to_pandas()
    pt = player_table(game_plays().filter(pl.col("combine_position") == "DL"))
    pt = pt[pt.n_rush >= MIN_RUSH].merge(build_c()[["nfl_id", "weight_z", "log_pick"]], on="nfl_id")
    out: dict = {}
    for name, sign in SIGN.items():
        o = outcome(d, name, 100)
        versions = {"as_run": o, "raw": o.with_columns(poe=pl.col("poe_raw")), "centred": centred(o, name)}
        out[name] = {}
        for v, tab in versions.items():
            q = attach(tab, c, edge)
            b = pt.merge(q[["nfl_id", "poe"]], on="nfl_id")
            out[name][v] = {"rho_with_edge_share": float(q[["poe", "edge_share"]].corr(method="spearman").iloc[0, 1]),
                            "pace": rescale(fit(q, "pace_c", sign), name), "loco": loco(q, "pace_c"),
                            "game_burst": rho(b, "game_burst", "poe", sign),
                            "game_burst_partial": partial(b, "game_burst", "poe", ["weight_z", "edge_share", "log_pick"])}
    (ROOT / "results/h_e1_diagnostics.json").write_text(json.dumps(rounded(out), indent=1, default=float), encoding="utf-8")
    for name, vs in out.items():
        for v, s in vs.items():
            p, l, g, h = s["pace"], s["loco"], s["game_burst"], s["game_burst_partial"]
            print(f"{name:10s}{v:8s} edge rho {s['rho_with_edge_share']:+.2f} | pace {p['beta_per_sd']:+.3f} [{p['ci'][0]:+.3f}, {p['ci'][1]:+.3f}] p1 {p['p_one_sided']:.3f}"
                  f" | LOCO {l['oos_r2_base']:+.3f} -> {l['oos_r2_plus']:+.3f} | burst {g['rho']:+.2f} [{g['ci'][0]:+.2f}, {g['ci'][1]:+.2f}]"
                  f" partial {h['rho']:+.2f} [{h['ci'][0]:+.2f}, {h['ci'][1]:+.2f}]")


if __name__ == "__main__":
    main()
