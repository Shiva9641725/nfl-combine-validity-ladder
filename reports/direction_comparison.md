# Comparison of Research Directions A, B and C

*Written 2026-12-17. Every number below comes from a pre-registered analysis that was run and logged
(reports/methodology.md §1–4, reports/hypotheses.md, results/*.json), unless it is marked
**exploratory**. Rubric ratings in §4 are my judgement, not measurements.*

## 1. One-line summary

| | Direction A: WR route-break mechanics | Direction B: DL first step → get-off | Direction C: drill agility vs 3-cone/shuttle |
|---|---|---|---|
| **Question** | Does how a WR brakes, turns and re-accelerates in Combine route drills carry to NFL separation? | Does Combine burst predict in-game get-off beyond the stopwatch? | Do position drills measure the same agility as the 3-cone/shuttle, including for opt-outs? |
| **Verdict** | Three nulls | Gates pass, outcome null | Convergent validity supported; NFL link (H-C3) null |
| **Links to NFL games?** (pass/fail gate) | Yes (separation, game movement) | Yes (get-off) | Yes, via H-C3 (DL pressure, OL pressure allowed) |

## 2. Where each direction stops on the "validity ladder"

A Combine tracking metric is only useful if it climbs four rungs in order. This framing emerged from the
results, so it is a synthesis, not a pre-registered test.

| Rung | A (WR route drills) | B (DL burst) | C (drill pace) |
|---|---|---|---|
| **1. Is the drill run at full effort?** Drill speed tracks the 40 | ✗ route-drill speed vs 40: ρ ≈ −0.1 (n = 97, exploratory) | ✓ v_1s vs 10-yd split ρ −0.34 (pass-rush drill) / −0.49 (40) | ✓ DL/OL; ✗ skill positions (pace vs agility: DL −0.66, OL −0.36, WR −0.17, DB −0.14) |
| **2. Is the metric reliable within a player?** | ✗ cross-drill α 0.30 [−0.06, 0.51]; retest r 0.45 (n = 39) | ✓ two-attempt 0.61 (pass-rush), 0.83 (40) | ~ composite 0.30–0.59 (DL best) |
| **3. Does it agree with an established measure?** | not reached | ✓ (rung 1 check) | ✓ ρ = −0.35 [−0.47, −0.22], n = 223 |
| **4. Does it carry to NFL games beyond what teams already know?** | ✗ separation D = −0.03, p = 0.63; game movement ρ = −0.05, positive control failed | ✗ +8 ms per SD [−23, +39], p = 0.69; out-of-sample ΔR² < 0 | ✗ pressure: DL +0.12 pp/SD [−0.53, +0.76], OL +0.13 pp/SD [−0.25, +0.51]; out-of-sample ΔR² < 0 |

**Reading:** A fails at rungs 1–2; B and C pass rungs 1–3 for the big-man positions and fail at rung 4.
**No direction found a tracking metric that adds NFL signal beyond the 40, weight and draft capital.**
For pressure, even those baseline measures have no out-of-sample skill.

## 3. Evidence quality

| | A | B | C |
|---|---|---|---|
| Sample (main test) | 70 WRs (H-A3); 66 (H-A2) | 65 DL (82 without the split control) | 223 testers; 510 players for selection |
| Outcome reliability | Separation split-half 0.90 (route-adjusted 0.76) | Get-off split-half 0.93 | Agility times (stopwatch) |
| Pre-registered tests | Gate 2, H-A3, H-A2 | Gates 1–3, H-B1 | H-C1, H-C2 |
| Deviations | H-A3: slant dropped (no variance), a bug fix, a weighting substitution, all documented | None | None |
| Out-of-sample check | — (contrast design) | Leave-one-class-out: ΔR² −0.14 | Leave-one-class-out: ΔR² 0.000 |
| Main uncertainty | Single-attempt drill metric (r ≈ 0.45) | Recording starts after first movement (untested explanation) | Low composite reliability; DB/WR/TE small n for testers |

## 4. Fit to the judging rubric (my assessment, 0–10)

| Criterion (weight) | A | B | C | Combined story (§5) |
|---|---|---|---|---|
| Football (30%): usable, handles position/role/opportunity, new | 4: rigorous route matching, but negative | 4: clean, but get-off is an NGS staple | 6: the opt-out gap is real for teams; a proxy for 56% of players | **7** |
| Data science (30%): correct, claims backed, suitable models | 8: pre-registered, within-player design | 8: gates, controls, out-of-sample check | 7: validated vs stopwatch; composite weak | **9** |
| Writeup (20%): clear motivation | 5: hard to make a null compelling alone | 5 | 6 | **8**: one question, one ladder, three answers |
| Visualization (20%) | Break paths and speed traces exist | Burst curves | Agreement scatter by position | **8**: a ladder figure is distinctive |
| Pass/fail gate 1 (links to NFL) | ✓ | ✓ | ✓ (H-C3) | ✓ |

## 5. Recommendation for the writeup

**Do not pick one direction. Use all three as evidence for one question:
"Which Combine tracking signals are real, and which carry to the NFL?"**

- **Hook:** tracking gives teams a speed trace for every drill and every prospect, including the 56% who
  skip the agility tests. Which of those traces should a scout trust?
- **Method:** the four-rung validity ladder, applied with pre-registration to three drill families.
- **Findings:**
  1. WR route drills are run below full effort and are drill-specific (rungs 1–2 fail). Their tracking
     carries no break skill into games.
  2. DL burst is reliable and real (rungs 1–3), but adds nothing to get-off beyond weight and draft
     capital (rung 4).
  3. Big-man position-drill pace agrees with the 3-cone/shuttle (DL ρ −0.66) and opt-outs move like
     testers, so drills can give an agility estimate for players who skip testing.
- **Team use:** a checklist for which drill data to trust; a DL/OL agility proxy for opt-outs; and
  guidance not to overweight WR route-drill tracking.
- **Honesty is the strength:** the four nulls are well-powered and pre-registered, which is rare in this
  competition.
- **NFL link for C, done (H-C3):** drill agility does not predict pressure, but neither does any Combine
  measure. The honest football message is that Combine athleticism (stopwatch or tracking) explains
  little of early-career pressure once draft capital is known.

## 6. Status of the original hypotheses

| ID | Status |
|---|---|
| H-A1 | Blocked at measurement (cross-drill α 0.30) |
| H-A2 | Not supported; positive control failed |
| H-A3 | Pre-registered null |
| H-A4 | Not run (depends on H-A1) |
| H-B1 | Pre-registered null |
| H-B2 | Not run (bend → pressure; ~45 EDGE, low power) |
| H-C1 | Supported (convergent validity); no added prediction |
| H-C2 | Opt-outs not different in movement; weak pick effect |
| H-C3 | Pre-registered null (drill agility → DL/OL pressure) |
