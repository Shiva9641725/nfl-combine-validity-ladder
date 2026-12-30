"""Kaggle writeup cover image, 1920 x 960 px (2:1, the shape Kaggle uses; the green panel is the square thumbnail).

Usage: python scripts/make_cover.py
Output: results/figures/cover.png

Shows the same two correlations as Figure 6, read from results/h_d1_results.json.
"""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results" / "figures" / "cover.png"
BLUE, VERM, INK, INK2, BG, FIELD, PALE = "#0072B2", "#D55E00", "#1F1F1F", "#555555", "#FAFAF7", "#0B3D2E", "#C9DAD2"


def main() -> None:
    r = json.loads((ROOT / "results/h_d1_results.json").read_text(encoding="utf-8"))
    game, drill = r["exploratory_outcome"]["DL game burst vs pressure"], r["primary"]["DL_burst"]
    fig = plt.figure(figsize=(19.2, 9.6), dpi=100, facecolor=BG)
    ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, 1920); ax.set_ylim(60, 1050); ax.axis("off")

    ax.add_patch(plt.Rectangle((0, 0), 880, 1080, color=FIELD, lw=0))
    for y in range(90, 1080, 150):                       # faint yard lines
        ax.plot([0, 880], [y, y], color="white", alpha=0.06, lw=3)
    ax.text(70, 725, "From Combine\nDrills to NFL\nPerformance", color="white", fontsize=68, fontweight="bold",
            va="center", linespacing=1.12)
    ax.text(70, 415, "What Player-Tracking\nMetrics Tell Us", color=PALE, fontsize=43, va="center", linespacing=1.2)
    ax.text(70, 165, "NFL Big Data Bowl 2027", color=PALE, fontsize=28, va="center")

    # right: two correlations on one shared scale
    x0, unit = 1130, 850                                 # pixel position of zero, pixels per 1.0 correlation
    ax.text(950, 985, "Defensive line burst", color=INK, fontsize=36, fontweight="bold", va="center")
    rows = [(game, BLUE, 700, "Burst in NFL games", "went with quarterback pressure"),
            (drill, VERM, 440, "Burst in the Combine drill", "did not detectably show game burst")]
    for s, col, y, head, sub in rows:
        ax.text(950, y + 145, head, color=INK, fontsize=33, fontweight="bold", va="center")
        ax.text(950, y + 92, sub, color=INK2, fontsize=27, va="center")
        ax.plot([x0, x0], [y - 48, y + 48], color="#8C8C8C", lw=3, zorder=1)
        ax.plot([x0 + v * unit for v in s["ci"]], [y, y], color=col, lw=11, solid_capstyle="round", zorder=2)
        ax.scatter([x0 + s["rho"] * unit], [y], s=1000, color=col, edgecolor=BG, linewidth=4, zorder=3)
        ax.text(1850, y, f"{s['rho']:+.2f}", color=INK, fontsize=38, fontweight="bold", va="center", ha="right")
    ax.text(x0, 368, "0 = no link", color=INK2, fontsize=22, ha="center", va="center")
    ax.text(950, 295, f"Correlations with 95% intervals ({game['n']} and {drill['n']} players).\nThe pressure link is exploratory.",
            color=INK2, fontsize=21, va="center", linespacing=1.3)
    ax.plot([950, 1850], [232, 232], color="#D0D0CA", lw=2)
    ax.text(950, 145, "Combine tracking did not detectably\nimprove NFL predictions", color=INK, fontsize=31, fontweight="bold",
            va="center", linespacing=1.25)
    fig.savefig(OUT, dpi=100, facecolor=BG)
    print(OUT.name, "game", game["rho"], game["ci"], game["n"], "| drill", drill["rho"], drill["ci"], drill["n"])


if __name__ == "__main__":
    main()
