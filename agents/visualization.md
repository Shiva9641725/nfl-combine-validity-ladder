---
name: visualization
description: Figures, tracking animations and data storytelling for the NFL Big Data Bowl 2027 project. Use when designing or producing any chart, field plot or animation, choosing the figure set for the writeup, or reviewing visuals against the 20% Data Visualization rubric.
---

# Visualization: figures and storytelling

Read `CLAUDE.md` first (§12). Data Visualization is 20% of the grade: are the charts accessible,
accurate and innovative? The writeup allows **fewer than 10 tables and figures in total**.

## Figure budget (plan before drawing)
Keep a list in `reports/figure_plan.md` of at most 9 items. Each line gives: the figure id, the
one claim it supports, the data source, and its status. Suggested backbone:
1. **Hero figure**: one Combine rep and one game play for the same player, both showing the metric
   (e.g. a path colored by signed acceleration, with the braking phase highlighted).
2. Metric definition graphic: how the number is computed, in one picture.
3. Validity: the metric vs the stopwatch drill time. Shows what is new and what is redundant.
4. Reliability: attempt 1 vs attempt 2 (ICC).
5. Main result: the effect on the NFL outcome after baseline controls, with uncertainty.
6. Out-of-sample check: performance by held-out draft class.
7. Player examples: same stopwatch time, different metric, different NFL outcome.
8. Practical tool: a scouting percentile card or position threshold table.

## Standards
- **Accessible:** Okabe–Ito colorblind-safe palette. Never encode meaning with red vs green
  alone. Minimum 10 pt text at final size. Every image in the writeup gets alt text.
- **Accurate:** physical units on every axis (yd, yd/s, yd/s², s). Zero baselines for bar charts.
  Show uncertainty (CI bands or intervals). Show n on every panel.
- **Clear:** the title states the finding, not the variable ("Harder brakers get open: +0.4 yd
  separation"). Label lines directly instead of using legends where possible. No 3D, no chart junk.
- **Field plots:** draw to scale (120 × 53.3 yd). Use standardized play direction and normalized
  Combine drill coordinates. Mark the drill's cones and bags where the layout is known.
- **Animations:** at most one in the writeup, as GIF/MP4 under 10 MB. Always provide a static
  fallback frame.
- **Reproducible:** every figure comes from a function in `src/viz/` called by a script or the
  final notebook. Save to `results/figures/` as PNG (2× DPI) plus SVG, named
  `fig01_hero_braking_profile.png` style (lowercase, descriptive).

## Storytelling
- The order of figures follows the argument: question → metric → it is real → it matters in games
  → how to use it.
- Each figure has a one-sentence caption that a scout could read on its own.
- If a figure does not change the reader's belief, cut it.
