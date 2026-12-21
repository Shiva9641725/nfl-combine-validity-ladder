"""H-A3 route-matched transfer analysis (pre-registered in reports/methodology.md section 1).

Pipeline: Combine drill z-scores per player x route family  +  shrunk separation over expected (SOE)
per player x route family  ->  correlation matrix R[drill family, game route]  ->  matched-minus-
unmatched contrast D, an exact permutation test over drill-to-route bijections, and a player bootstrap.
"""
from __future__ import annotations

from itertools import permutations

import numpy as np
import polars as pl
from scipy.stats import rankdata

from src.features.combine_btg import standardize_within_drill_year

FAMILIES = ["SLANT", "OUT", "HITCH", "IN", "CORNER"]
DRILL_TO_FAMILY = {
    "SLANT_ROUTE_LEFT": "SLANT",
    "SPEED_OUT_ROUTE_LEFT": "OUT",
    "CURL_ROUTE_RIGHT": "HITCH",
    "COMEBACK_ROUTE_RIGHT": "HITCH",
    "DAGGER_ROUTE_LEFT": "IN",
    "SLOT_SAIL_ROUTE_RIGHT": "CORNER",
}
CELL_KEYS = ["route_ran", "team_coverage_man_zone", "lined_up_position"]


def combine_family_z(breaks: pl.DataFrame, metric: str, drills: dict[str, str] = DRILL_TO_FAMILY) -> pl.DataFrame:
    """Wide table: nfl_id x family, value = mean z of `metric` over that family's drills (z within drill x year)."""
    b = breaks.filter(pl.col("detected"), pl.col("drill_name").is_in(list(drills)))
    z = standardize_within_drill_year(b, [metric])
    z = z.with_columns(family=pl.col("drill_name").replace_strict(drills))
    # A drill x year with zero variance gives NaN z; treat as missing (not as a value).
    long = (z.with_columns(pl.col(f"{metric}_z").fill_nan(None))
            .group_by("nfl_id", "family").agg(pl.mean(f"{metric}_z").alias("z")))
    return long.pivot(on="family", index="nfl_id", values="z")


def valid_families(Z: np.ndarray, S: np.ndarray, min_players: int = 20) -> list[int]:
    """Indices of families usable in the test: enough players with both a Combine z and a game cell,
    and non-zero variance of the Combine z (e.g. slant speed retention is constant at 1.0)."""
    keep = []
    for i in range(Z.shape[1]):
        ok = ~np.isnan(Z[:, i]) & ~np.isnan(S[:, i])
        if ok.sum() >= min_players and np.nanstd(Z[ok, i]) > 1e-9:
            keep.append(i)
    return keep


def play_soe(plays: pl.DataFrame) -> pl.DataFrame:
    """Separation over expected: separation minus the cohort mean of its route x coverage x alignment cell."""
    p = plays.with_columns([pl.col(c).fill_null("NA") for c in CELL_KEYS])
    return p.with_columns(soe=pl.col("separation_at_pass_forward")
                          - pl.col("separation_at_pass_forward").mean().over(CELL_KEYS))


def shrunk_cells(soe: pl.DataFrame, min_n: int = 10, shrink: bool = True) -> pl.DataFrame:
    """Player x route-family SOE, empirical-Bayes shrunk per route (method of moments)."""
    s = soe.filter(pl.col("route_ran").is_in(FAMILIES))
    cells = s.group_by("nfl_id", "route_ran").agg(n=pl.len(), raw=pl.mean("soe"), var=pl.var("soe"))
    out = []
    for r in FAMILIES:
        c = cells.filter(pl.col("route_ran") == r, pl.col("n") >= min_n)
        if c.height < 3:
            continue
        n, m = c["n"].to_numpy().astype(float), c["raw"].to_numpy()
        sig2 = float(np.average(c["var"].to_numpy(), weights=n - 1))          # pooled within-player var
        grand = float(np.average(m, weights=n))
        tau2 = max(float(np.var(m, ddof=1) - np.mean(sig2 / n)), 1e-4)
        w = n / (n + sig2 / tau2) if shrink else np.ones_like(n)
        out.append(c.with_columns(soe=pl.Series(grand + w * (m - grand)), weight=pl.Series(w),
                                  tau2=pl.lit(tau2), sig2=pl.lit(sig2)))
    return pl.concat(out).rename({"route_ran": "family"})


def _corr(a: np.ndarray, b: np.ndarray, method: str) -> float:
    ok = ~(np.isnan(a) | np.isnan(b))
    if ok.sum() < 8:
        return np.nan
    a, b = a[ok], b[ok]
    if method == "spearman":
        a, b = rankdata(a), rankdata(b)
    return float(np.corrcoef(a, b)[0, 1])


def build_panel(z_wide: pl.DataFrame, cells: pl.DataFrame) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Arrays over players: Z[player, family] (Combine), S[player, route] (SOE, NaN if no cell), ids."""
    soe_w = cells.pivot(on="family", index="nfl_id", values="soe")
    # sort so that seeded bootstrap/permutation draws are identical run to run (group_by order is arbitrary)
    panel = z_wide.join(soe_w, on="nfl_id", how="inner", suffix="_soe").sort("nfl_id")
    Z = np.column_stack([panel[f].to_numpy() if f in z_wide.columns else np.full(panel.height, np.nan) for f in FAMILIES]).astype(float)
    S = np.column_stack([panel[f"{f}_soe"].to_numpy() if f"{f}_soe" in panel.columns else np.full(panel.height, np.nan) for f in FAMILIES]).astype(float)
    return Z, S, panel["nfl_id"].to_numpy()


def corr_matrix(Z: np.ndarray, S: np.ndarray, method: str = "spearman") -> np.ndarray:
    """R[f, r] = correlation across players between Combine family f and game SOE on route r."""
    k = Z.shape[1]
    return np.array([[_corr(Z[:, f], S[:, r], method) for r in range(k)] for f in range(k)])


def contrast(R: np.ndarray, mapping: tuple[int, ...] | None = None) -> float:
    """D = mean over routes r of [R[map(r), r] - mean of R[f, r] over f != map(r)]."""
    k = R.shape[0]
    mapping = mapping or tuple(range(k))
    d = []
    for r in range(k):
        f = mapping[r]
        others = [R[g, r] for g in range(k) if g != f]
        if np.isnan(R[f, r]):
            continue
        d.append(R[f, r] - np.nanmean(others))
    return float(np.mean(d))


def permutation_test(R: np.ndarray) -> tuple[float, float, np.ndarray]:
    """Exact test over all bijections of drill families to routes. Returns D_obs, one-sided p, null D."""
    k = R.shape[0]
    null = np.array([contrast(R, p) for p in permutations(range(k))])
    d_obs = contrast(R)
    return d_obs, float(np.mean(null >= d_obs - 1e-12)), null


def bootstrap(Z: np.ndarray, S: np.ndarray, n_boot: int = 2000, seed: int = 2027, method: str = "spearman") -> dict:
    """Player bootstrap of D and of the mean matched correlation."""
    rng = np.random.default_rng(seed)
    n = Z.shape[0]
    D, M = [], []
    for _ in range(n_boot):
        i = rng.integers(0, n, n)
        R = corr_matrix(Z[i], S[i], method)
        D.append(contrast(R)); M.append(np.nanmean(np.diag(R)))
    D, M = np.array(D), np.array(M)
    return {"D_ci": np.nanpercentile(D, [2.5, 97.5]).tolist(), "matched_ci": np.nanpercentile(M, [2.5, 97.5]).tolist()}


def long_cells(z_wide: pl.DataFrame, cells: pl.DataFrame) -> pl.DataFrame:
    """Player x route rows with the matched Combine z and the mean of the player's other-family z."""
    zl = z_wide.unpivot(index="nfl_id", variable_name="family", value_name="z")
    zo = zl.join(zl, on="nfl_id", suffix="_o").filter(pl.col("family") != pl.col("family_o")) \
           .group_by("nfl_id", "family").agg(z_other=pl.mean("z_o"))
    return (cells.join(zl, on=["nfl_id", "family"], how="inner").join(zo, on=["nfl_id", "family"], how="left")
            .filter(pl.col("z").is_not_null(), ~pl.col("z").is_nan(),
                    pl.col("z_other").is_not_null(), ~pl.col("z_other").is_nan()))
