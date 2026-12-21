"""Kaggle Writeup card / thumbnail: 560 x 280 px (plus a 2x copy for sharp displays).

Usage: python scripts/make_card.py
Output: results/figures/card_560x280.png, results/figures/card_1120x560.png

The 3 x 4 verdict grid is the same result as Figure 1 (validity ladder), in miniature.
Okabe-Ito colours as in the figures; every verdict also carries a symbol, not colour alone.
"""
from __future__ import annotations

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyBboxPatch  # noqa: E402

BLUE, ORANGE, VERM, GREY = "#0072B2", "#E69F00", "#D55E00", "#8C8C8C"
INK, INK2, BG = "#1F1F1F", "#555555", "#FAFAF7"
FIELD = "#0B3D2E"
OUT = Path(__file__).resolve().parents[1] / "results" / "figures"

# rows: drill family; cols: rung 1-4 (same verdicts as Figure 1)
ROWS = [("WR routes", "FF–F"), ("DL burst", "PPPF"), ("DL/OL pace", "P~PF")]
STYLE = {"P": (BLUE, "✓"), "F": (VERM, "✗"), "~": (ORANGE, "~"), "–": (GREY, "–")}


def card(path: Path, dpi: int) -> None:
    fig = plt.figure(figsize=(5.6, 2.8), dpi=dpi, facecolor=BG)
    ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, 560); ax.set_ylim(0, 280); ax.axis("off")

    # left: title block on a dark field-green panel
    ax.add_patch(plt.Rectangle((0, 0), 250, 280, color=FIELD, lw=0))
    for yy in range(30, 280, 40):                      # faint yard lines
        ax.plot([0, 250], [yy, yy], color="white", alpha=0.07, lw=1)
    ax.text(20, 222, "THE VALIDITY", color="white", fontsize=20, fontweight="bold", va="center")
    ax.text(20, 194, "LADDER", color="white", fontsize=20, fontweight="bold", va="center")
    ax.text(20, 150, "Which Combine tracking\nsignals carry to the NFL?", color="#DDE8E3",
            fontsize=10.5, va="center", linespacing=1.3)
    ax.text(20, 48, "10 Hz Combine tracking · 510 rookies\n7 pre-registered NFL tests", color="#A9C2B8",
            fontsize=7.5, va="center", linespacing=1.4)
    ax.text(20, 18, "NFL Big Data Bowl 2027", color="#A9C2B8", fontsize=7.5, va="center", style="italic")

    # right: mini ladder grid
    x0, y0, cw, rh = 384, 205, 46, 46
    for j, lab in enumerate(["Full\neffort", "Repeat-\nable", "Valid", "NFL\ntransfer"]):
        ax.text(x0 + j * cw, 250, lab, ha="center", va="center", fontsize=7.2, color=INK2, linespacing=1.05)
    for i, (name, verdicts) in enumerate(ROWS):
        y = y0 - i * rh
        ax.text(x0 - 26, y, name, ha="right", va="center", fontsize=8.6, color=INK, fontweight="bold")
        for j, v in enumerate(verdicts):
            col, sym = STYLE[v]
            ax.add_patch(FancyBboxPatch((x0 + j * cw - 15, y - 15), 30, 30, boxstyle="round,pad=0,rounding_size=6",
                                        facecolor=col if v != "–" else "white", edgecolor=col, lw=1.5,
                                        linestyle="-" if v != "–" else "--"))
            ax.text(x0 + j * cw, y - 0.5, sym, ha="center", va="center", fontsize=13, fontweight="bold",
                    color={"–": GREY, "~": INK}.get(v, "white"))
    ax.text(405, 42, "Lineman drills measure up.\nNone added NFL signal.", ha="center", va="center", fontsize=10.5,
            color=INK, fontweight="bold", linespacing=1.2)
    fig.savefig(path, dpi=dpi, facecolor=BG)
    plt.close(fig)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for name, dpi in (("card_560x280.png", 100), ("card_1120x560.png", 200)):
        card(OUT / name, dpi)
        from PIL import Image
        print(name, Image.open(OUT / name).size)
