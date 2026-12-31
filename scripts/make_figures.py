"""Build all final writeup figures into results/figures/ (PNG at 2x + SVG).

Usage: python scripts/make_figures.py
Needs the interim caches and results/*.json from the analysis scripts, including
results/measurement_checks.json (scripts/run_measurement_checks.py).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts"))
from src.viz import figures as F  # noqa: E402


def main() -> None:
    st = F.rung1_stats()
    (ROOT / "results" / "rung1_full_effort.json").write_text(json.dumps(
        {k: {"rho": v[0], "ci": list(v[1]), "n": v[2]} for k, v in st.items()}, indent=1))
    rung1 = {"wr": st["wr_route_vmax"][0], "dl_prd": st["prd_vmax_DL"][0], "dl": st["pace_DL"][0], "ol": st["pace_OL"][0]}
    for p in (F.fig_validity_ladder(rung1), F.fig_break_anatomy(), F.fig_full_effort(st),
              F.fig_agility_agreement(), F.fig_nfl_links(), F.fig_dl_game_burst(), F.fig_dl_speed_curves()):
        print("saved", p.relative_to(ROOT))


if __name__ == "__main__":
    main()
