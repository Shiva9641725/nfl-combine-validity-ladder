# Figure and table plan (writeup budget: ≤ 9 combined; current 6)

Built by `scripts/make_figures.py` → `src/viz/figures.py`, saved to `results/figures/` as PNG (200 dpi) + SVG.
Palette: Okabe–Ito blue #0072B2, orange #E69F00, vermillion #D55E00, grey #8C8C8C; all pairs ΔE_OK ≥ 12.9
under protan/deutan/tritan simulation (checked in Python; the skill's node validator was unavailable).
Verdicts never rely on colour alone (icons, labels, marker shapes).

| # | File | Argument it carries | Data source | Status |
|---|---|---|---|---|
| Fig 1 | fig01_validity_ladder | No tracking signal climbs all four rungs | results/*.json, rung1_full_effort.json | done |
| Fig 2 | fig02_brake_turn_go_anatomy | What Brake–Turn–Go measures, on one real rep | wr_breaks.parquet + combine tracking (median-retention curl rep, unnamed) | done |
| Fig 3 | fig03_full_effort_by_position | Rung 1: big-man drills are full effort, skill drills are not (exploratory) | rung1_full_effort.json | done |
| Fig 4 | fig04_drill_pace_vs_agility_tests | Rung 3: drill pace agrees with 3-cone/shuttle for DL/OL | run_direction_c.build() | done |
| Fig 5 | fig05_combine_to_nfl_effects | Rung 4: all seven NFL-link intervals span zero | h_a3, h_a2, h_b1, h_c3, direction_c JSON | done |
| Table 1 | (markdown) | Design of each NFL-link test | methodology.md | done |

Spare budget (3): candidates are an opt-out coverage chart (H-C2) or a DL burst curve. Add only if a
judge-facing argument needs it.
