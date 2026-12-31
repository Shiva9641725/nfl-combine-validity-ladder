"""Build the coach's manual (HTML) from results/coach_benchmarks.json and results/h_f1_results.json.

Output: reports/coach_manual.html. Print to PDF with Edge or Chrome (reports/coach_manual.pdf).
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
B = json.loads((ROOT / "results/coach_benchmarks.json").read_text())
F, P = B["combine"]["forty"], B["combine"]["pass_rush_drill"]
E, I = B["game"]["EDGE"], B["game"]["INTERIOR_LINE"]
fb, fr, pr = F["benchmarks"], F["retest"], P["retest"]
mdc = fr["mdc95_by_reps"]
H = json.loads((ROOT / "results/h_f1_results.json").read_text())
Y = {r["year"]: r["on1"] for r in json.loads((ROOT / "results/h_f1_diagnostics.json").read_text())["year_means"]["DL"]}
K = json.loads((ROOT / "results/h_g1_results.json").read_text())
KD = json.loads((ROOT / "results/h_g1_diagnostics.json").read_text())
W, WB, WP, WG = H["manual"], H["primary"]["burst -> yac"], H["primary"]["p98 -> yac"], H["combine_to_game"]["burst"]


def curve_row(label: str, k: str) -> str:
    v = K["mean_curves"][k]
    return f"<tr><td>{label}</td>" + "".join(f"<td>{v[i]:.1f}</td>" for i in (4, 9, 14)) + "</tr>"


def wy(s: dict) -> str:
    return f"{s['yards_per_sd']:+.1f} yards, range {s['ci'][0]:+.1f} to {s['ci'][1]:+.1f}".replace("-", "−")


def bench_row(name: str, b: dict) -> str:
    return f"<tr><td>{name}</td><td>{b['n']}</td>" + "".join(f"<td>{b[f'p{p}']:.2f}</td>" for p in (10, 25, 50, 75, 90)) + "</tr>"


def scale_svg() -> str:
    lo, hi, x0, x1 = 4.9, 6.7, 40, 660
    X = lambda v: x0 + (v - lo) / (hi - lo) * (x1 - x0)  # noqa: E731
    ticks = "".join(f'<line x1="{X(v):.0f}" x2="{X(v):.0f}" y1="78" y2="83" stroke="#777"/><text x="{X(v):.0f}" y="96" text-anchor="middle">{v:.1f}</text>'
                    for v in (5.0, 5.5, 6.0, 6.5))
    m = fb["p50"]
    return f"""<svg viewBox="0 0 700 122" role="img" aria-label="Burst in the 40 for {fb['n']} defensive linemen: middle half {fb['p25']:.1f} to {fb['p75']:.1f} yards per second, median {m:.1f}. A trustworthy change with four reps is {mdc['4']:.2f}, about half the width of the middle half.">
<rect x="{X(fb['p10']):.0f}" y="20" width="{X(fb['p90']) - X(fb['p10']):.0f}" height="16" rx="3" fill="#cfe0d6"/>
<rect x="{X(fb['p25']):.0f}" y="20" width="{X(fb['p75']) - X(fb['p25']):.0f}" height="16" fill="#1f6b4a"/>
<line x1="{X(m):.0f}" x2="{X(m):.0f}" y1="16" y2="40" stroke="#fff" stroke-width="3"/>
<text x="{X(m):.0f}" y="12" text-anchor="middle">Median {m:.1f}</text>
<text x="{X(fb['p75']) + 6:.0f}" y="12">Dark: middle half of players</text>
<rect x="{X(m):.0f}" y="52" width="{X(m + mdc['4']) - X(m):.0f}" height="10" fill="#c65a11"/>
<text x="{X(m + mdc['4']) + 8:.0f}" y="61">Smallest change to trust with 4 reps: {mdc['4']:.2f}</text>
<line x1="{x0}" x2="{x1}" y1="78" y2="78" stroke="#777"/>{ticks}
<text x="350" y="116" text-anchor="middle">Burst in the 40 (yd/s)</text></svg>"""


REFS = [
    ("Xu et al. 2025", "Resisted sprint loads, 49 studies", "10.1111/sms.70182"),
    ("Alcaraz et al. 2018", "Resisted sled training, 13 studies", "10.1007/s40279-018-0947-8"),
    ("Aldrich et al. 2024", "Resisted vs plain sprinting, 15 studies", "10.70252/VKAV1115"),
    ("West et al. 2013", "Sled training in 20 professional rugby players", "10.1519/JSC.0b013e3182606cff"),
    ("Gautam et al. 2024", "Contrast-style priming, 16 studies", "10.1016/j.jbmt.2024.02.006"),
    ("Thurlow et al. 2023", "Sprint distance and rest in team sports, 176 studies", "10.1007/s40279-023-01853-w"),
]

CSS = """
@page { size: Letter; margin: 0.6in 0.65in; }
* { box-sizing: border-box; }
body { font: 10.5pt/1.42 "Segoe UI", Arial, sans-serif; color: #1c2420; max-width: 7.2in; margin: 0 auto; }
h1 { font-size: 23pt; line-height: 1.12; margin: 0 0 4pt; color: #123d2b; }
h2 { font-size: 14.5pt; margin: 0 0 6pt; color: #123d2b; }
h3 { font-size: 11pt; margin: 11pt 0 3pt; }
p { margin: 0 0 6pt; } ul, ol { margin: 0 0 6pt; padding-left: 16pt; } li { margin-bottom: 2.5pt; }
.sub { font-size: 11.5pt; color: #44524b; margin-bottom: 10pt; }
.page { break-before: page; }
.box { background: #eef4f0; padding: 9pt 12pt; margin: 8pt 0 10pt; border-radius: 4pt; }
.box p:last-child, .box ul:last-child { margin-bottom: 0; }
table { border-collapse: collapse; width: 100%; margin: 4pt 0 8pt; font-size: 9.6pt; break-inside: avoid; }
th { text-align: left; border-bottom: 1.5pt solid #123d2b; padding: 3pt 6pt; vertical-align: bottom; }
td { border-bottom: .5pt solid #c4cec8; padding: 4pt 6pt; vertical-align: top; }
.num td:not(:first-child), .num th:not(:first-child) { text-align: right; font-variant-numeric: tabular-nums; }
.log { width: calc(100% - 2px); } .log td { height: 21pt; } .log td, .log th { border: .5pt solid #9aa8a0; }
.small { font-size: 9pt; color: #44524b; }
svg { width: 100%; height: auto; font: 11px "Segoe UI", Arial, sans-serif; fill: #1c2420; margin: 2pt 0 4pt; }
a { color: #17573c; }
@media screen { body { padding: 24px; } .page { margin-top: 40px; } }
"""

HTML = f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>Burst: A Coach's Manual for Defensive Linemen and Receivers</title><style>{CSS}</style></head><body>

<h1>Burst: A Coach's Manual</h1>
<p class="sub">For defensive linemen and wide receivers: how to test it, train it and check it in games with 10 Hz player tracking</p>

<div class="box"><p><b>Bottom line:</b> Use burst to follow one player over time, not to rank players or predict who will create
pressure or yards after the catch. For linemen, test with four 40s and trust a change only if it is about <b>0.4 yd/s or more</b>. Then look
at burst in games, because that is where it went with pressure. <b>Receivers are different: see section 5.</b></p></div>

<h2>What burst means</h2>
<p><b>Burst is a player's speed one second after they start moving.</b> The clock starts when they first reach 1 yd/s. It does not
measure reaction to the snap or the first move out of the stance.</p>

<h2>The six-week cycle for linemen</h2>
<table><tr><th style="width:17%">When</th><th style="width:30%">What to do</th><th>What you learn</th></tr>
<tr><td><b>Week 0</b></td><td>Four tracked 40s</td><td>The player's own starting point</td></tr>
<tr><td><b>Weeks 1–6</b></td><td>Two burst sessions a week</td><td>Whether the player handles the work</td></tr>
<tr><td><b>After week 6</b></td><td>Four 40s, same setup</td><td>Whether burst changed by 0.4 yd/s or more</td></tr>
<tr><td><b>In season</b></td><td>Compare blocks of 50 pass rushes</td><td>Whether game burst is changing too</td></tr></table>

<h2>What we know and what we don't</h2>
<table><tr><th style="width:50%">What our data showed</th><th>What that means for you</th></tr>
<tr><td>Linemen with more burst in NFL games also had more pressure (ρ = +0.38, 65 players). This was an exploratory finding.</td><td>Game burst is worth watching.</td></tr>
<tr><td>Burst in the Combine pass-rush drill did not show who had burst in games (ρ = +0.10, 76 players; the interval includes zero).</td><td>Don't grade a player up or down on Combine burst.</td></tr>
<tr><td>Receivers' burst and acceleration in the 40 showed no reliable link to yards after the catch.</td><td>Don't use them to project YAC.</td></tr>
<tr><td>No player in our data was trained and measured again.</td><td>We can't say this program adds pressure. Treat it as something to test.</td></tr></table>
<p class="small">Data: defensive linemen and receivers who entered the NFL in 2023–2025, Combine tracking and regular-season games. ρ runs from −1 to +1; zero means no link.</p>

<section class="page"><h2>1. Test (defensive linemen)</h2>
<h3>Set up</h3>
<ul><li>Use the same surface, shoes, stance, tracking system and time of day every time.</li>
<li>Warm up fully. Test before lifting, on a rested day.</li>
<li>Run four 40s at full effort with full recovery between them.</li>
<li>Start recording before the player moves. Throw out any rep with a slip, a false start or a jump in the tracking.</li></ul>

<h3>Score each rep (for the analyst)</h3>
<ol><li>Smooth the x and y positions over 0.5 seconds, then calculate speed.</li>
<li>Find the moment speed first reaches 1 yd/s.</li>
<li>Read the speed exactly one second later. That is the burst score.</li>
<li>Average the four reps.</li></ol>

<h3>Where does the player stand?</h3>
{scale_svg()}
<table class="num"><tr><th>Burst (yd/s)</th><th>Players</th><th>Lowest 10%</th><th>25%</th><th>Middle</th><th>75%</th><th>Top 10%</th></tr>
{bench_row("40-yard dash", fb)}{bench_row("Pass-rush drill", P["benchmarks"])}</table>
<p class="small">Rough guides only. With the same scoring, the average 40 burst was {Y[2023]:.1f} yd/s at the 2023 Combine and {Y[2025]:.1f} in 2025, so compare a player with their own past scores on the same system.</p>

<h3>How big a change can you trust?</h3>
<table class="num"><tr><th>Reps averaged at each test</th><th>1</th><th>2</th><th>4</th><th>6</th></tr>
<tr><td>40-yard dash (yd/s)</td>{"".join(f"<td>{mdc[k]:.2f}</td>" for k in "1246")}</tr>
<tr><td>Pass-rush drill (yd/s)</td>{"".join(f"<td>{pr['mdc95_by_reps'][k]:.2f}</td>" for k in "1246")}</tr></table>
<p>Smaller changes can happen by chance, even when the player hasn't changed. The 40 is steadier than the pass-rush drill, so use it to
track progress.</p>
<p class="small">Based on {fr['players']} players with two 40s and {pr['players']} with two pass-rush reps at the same Combine. Tests weeks apart may vary more. To check your own
setup, test a few players twice in one week with no training in between.</p></section>

<section class="page"><h2>2. Train (defensive linemen)</h2>
<p>This is an example session. The strength coach should adjust it, and medical staff should clear the player first. Most of the research
is on soccer and rugby players, not NFL linemen.</p>
<p><b>Warm up for 10–12 minutes:</b> leg swings, lunges with rotation, ankle rocks, A-skips, pogo hops, and two sets of three broad jumps.</p>
<table><tr><th style="width:27%">Drill</th><th style="width:19%">Work</th><th style="width:17%">Rest</th><th>Why, and what the research says</th></tr>
<tr><td><b>1. Sled sprints</b></td><td>4 × 10 yd at 20–50% of body weight</td><td>2 min</td><td>Drive power. This load range beat plain sprinting in the largest review. Loads of 80% or more also did, but 50–80% did not. [1]</td></tr>
<tr><td><b>2. Sled, then free sprint</b></td><td>3 pairs: 10 yd sled, then 15 yd free</td><td>3 min inside and between pairs</td><td>May sharpen the free sprint. Results were mixed: nine studies found a benefit and six did not. [5]</td></tr>
<tr><td><b>3. Stance sprints</b></td><td>4 × 15 yd from the player's game stance</td><td>90 sec</td><td>Acceleration in the position they play from. Plain sprinting also works. [3, 4]</td></tr>
<tr><td><b>4. 5-10-5 shuttle</b></td><td>4 reps, 2 each way</td><td>2 min</td><td>Braking and re-starting. Included on coaching judgment.</td></tr>
<tr><td><b>5. Ball-movement starts</b></td><td>4 × 10 yd</td><td>90 sec</td><td>Reacting to the ball. The burst score does not measure this. Included on coaching judgment.</td></tr></table>

<h3>Weekly plan</h3>
<ul><li>Two sessions a week, not on back-to-back days, for at least six weeks. [2]</li>
<li>Do burst work before heavy lower-body lifting.</li>
<li>Keep sprints short and rest long. Short sprints with longer rest limit fatigue. [6]</li>
<li>Stop the session when speed drops clearly or technique breaks down.</li></ul>

<h3>Coaching cues</h3>
<ul><li>Push the ground back. Don't pop straight up.</li><li>Drive the elbows back hard.</li><li>On the shuttle, sink the hips before the plant foot lands.</li></ul>
<p class="small">These cues are common coaching practice. Tracking can't see shin angle, arm action or hip height, so use video for those.</p>

<h3>Set honest expectations</h3>
<p>In one study of 20 professional rugby players, six weeks of sprint training cut 10-meter time by about 1%, and by about 2% when sleds were
added. [4] That is a different measure from burst, but it suggests one player's gain may be too small for this test to confirm. The
average change across a position group is easier to see.</p></section>

<section class="page"><h2>3. Decide (defensive linemen)</h2>
<table><tr><th style="width:31%">Change after six weeks (four 40s each time)</th><th style="width:28%">What it means</th><th>What to do</th></tr>
<tr><td><b>Up 0.4 yd/s or more</b></td><td>Probably a real gain</td><td>Keep the plan. Check whether game burst follows.</td></tr>
<tr><td><b>Between −0.4 and +0.4</b></td><td>Can't tell</td><td>Don't call it a success or a failure. Look at film, strength numbers and how the player handled the work.</td></tr>
<tr><td><b>Down 0.4 yd/s or more</b></td><td>Probably a real drop</td><td>Check the setup first, then fatigue. Talk to medical staff.</td></tr></table>
<p class="small">Even with no real change, at least 1 player in 20 will cross one of these lines by chance. Retest before making a big decision.</p>

<h2>4. Check in games (defensive linemen)</h2>
<p>Score burst the same way on pass rushes. <b>Compare edge rushes with edge rushes, and interior with interior.</b></p>
<table class="num"><tr><th>Average game burst (yd/s)</th><th>Players</th><th>Lowest 10%</th><th>25%</th><th>Middle</th><th>75%</th><th>Top 10%</th></tr>
{bench_row("Lined up on the edge", E["benchmarks"])}{bench_row("Lined up inside", I["benchmarks"])}</table>
<p><b>Don't react to one game.</b> From one block of 50 rushes to the next, the same player's average usually moved by up to {E['normal_block_to_block_change_95']:.1f} yd/s on
the edge and {I['normal_block_to_block_change_95']:.1f} inside. A smaller move is normal. A bigger one is a reason to check film, role and health.</p>
<p class="small">Players with at least 50 rushes from that spot. Block-to-block changes: {E['block_players']} edge and {I['block_players']} interior players.</p>

<h3>Should you look at the whole speed curve?</h3>
<table class="num"><tr><th>Average speed (yd/s) after the player starts moving</th><th>0.5 s</th><th>1.0 s</th><th>1.5 s</th></tr>
{curve_row("40-yard dash", "f40")}{curve_row("Pass-rush drill", "prd")}{curve_row("NFL pass rushes", "game")}</table>
<ul><li><b>One burst score is usually enough.</b> Most of the difference between linemen's curves ({100*K["variance_explained"][0]:.0f}%) was being faster the whole way.</li>
<li><b>Some linemen start fast and others build late, and this is steady in games.</b> Neither pattern clearly went with more pressure, so don't coach one into the other.</li>
<li><b>Compare games with the 40, not the pass-rush drill.</b> The 40 curve looked a little like the player's own game curve. The drill curve did not.</li></ul>
</section><section class="page"><h2>For scouts and front offices</h2>
<ul><li><b>Hidden talent:</b> When a lineman skips the 3-cone and shuttle, pace through the Combine position drills gives a rough idea of
agility. It is more reliable for defensive linemen than offensive linemen. It did not predict pressure.</li>
<li><b>The 40 speed curve:</b> It matched a player's own game curve better than {K["primary"]["f40 whole curve"]["mean_percentile"]:.0f}% of other players' (chance is 50%).
Without stopwatch times, weight, role and draft slot, that fell to {KD["f40 without everything teams know"]["mean_percentile"]:.0f}%, so it adds nothing clear to a grade.</li>
<li><b>Avoiding busts:</b> Don't raise a grade because of Combine burst or drill pace. Neither clearly improved predictions of NFL
performance beyond draft slot, weight and stopwatch times.</li>
<li><b>Player development:</b> Track each player against their own past numbers, first in testing and then in games.</li></ul>

<h2>Limits</h2>
<ul><li>The groups are small, and players with few rushes are left out.</li>
<li>The link between game burst and pressure doesn't prove that raising burst raises pressure.</li>
<li>To test the program properly, compare players who do it with similar players who train as usual.</li></ul></section>

<section class="page"><h2>5. Wide receivers: burst and yards after the catch</h2>
<div class="box"><p><b>Bottom line:</b> Don't use burst or acceleration from the 40 to project yards after the catch (YAC). We found no
reliable link, and receivers' scores changed too much from one 40 to the next.</p></div>
<p><b>Two scores, both from the tracked 40.</b> Burst is speed one second after the player starts moving. P98 acceleration is close to the
fastest pickup in speed during the run: only 2% of readings are higher.</p>

<table><tr><th style="width:52%">What our data showed</th><th>What that means for you</th></tr>
<tr><td>Receivers with clearly more burst than average gained about the same YAC per catch ({wy(WB)}, {WB['n']} players).</td><td>Don't raise a grade for YAC because of burst.</td></tr>
<tr><td>P98 acceleration showed no clear link either ({wy(WP)}, {WP['n']} players).</td><td>The same goes for peak acceleration.</td></tr>
<tr><td>Burst in the 40 did not show who had burst on NFL routes (ρ = {WG['rho']:+.2f}, {WG['n']} players; the interval includes zero).</td><td>Measure burst on NFL routes instead. It was steady for each player, but it did not clearly go with more YAC.</td></tr></table>
<p class="small">The yards shown are the YAC difference for a one-step-better score (one standard deviation), with the range that fits the data. Draft slot, weight, 40 time and class are accounted for.</p>

<h3>Reference numbers</h3>
<table class="num"><tr><th></th><th>Players</th><th>Lowest 10%</th><th>25%</th><th>Middle</th><th>75%</th><th>Top 10%</th></tr>
{bench_row("Burst in the 40 (yd/s)", W["burst"]["benchmarks"])}{bench_row("P98 acceleration in the 40 (yd/s²)", W["p98"]["benchmarks"])}{bench_row("NFL YAC per catch (yards)", W["yac"]["benchmarks"])}</table>
<p class="small">YAC: receivers with at least 20 regular-season catches. Combine averages shifted between years, so these are rough guides.</p>

<h3>How to use this</h3>
<ul><li><b>Testing:</b> With four 40s each time, trust a change only if burst moves by about {W["burst"]["retest"]["mdc95_by_reps"]["4"]:.1f} yd/s, or P98 by about {W["p98"]["retest"]["mdc95_by_reps"]["4"]:.1f} yd/s².
That is more than twice the lineman number for burst.</li>
<li><b>Get a clean start:</b> Have the player hold still. Throw out reps where the tracking creeps forward before the real start.</li>
<li><b>Judging YAC:</b> Wait for at least 40 catches. From one block of 20 catches to the next, the same receiver's average often moved by up to
{W["yac"]["normal_change_95"]:.1f} yards per catch.</li>
<li><b>YAC over expected:</b> Don't grade a young receiver on it yet. It did not repeat from one half of a player's catches to the other.</li>
<li><b>Training:</b> The session in section 2 can be used for speed work, but we can't say it adds YAC.</li></ul>
<p class="small">Limits: few receivers had enough catches, and YAC also depends on the throw, the blocking and the play call. A small link could still exist.</p></section>

<section class="page"><h2>Player record</h2>
<p>Player: ______________________________ &nbsp; Position: ______________ &nbsp; Coach: ______________________</p>
<table class="log"><tr><th style="width:17%">Test</th><th>Date</th><th>Rep 1</th><th>Rep 2</th><th>Rep 3</th><th>Rep 4</th><th>Average</th><th>Change</th></tr>
<tr><td>Week 0</td>{"<td></td>" * 7}</tr><tr><td>After week 6</td>{"<td></td>" * 7}</tr><tr><td>Follow-up</td>{"<td></td>" * 7}</tr></table>
<p class="small">Surface: ________________ &nbsp; Shoes: ________________ &nbsp; Tracking system: ________________</p>
<table class="log"><tr><th style="width:17%">Game block</th><th>Weeks</th><th>Alignment</th><th>Rushes or catches</th><th>Average</th><th>Change</th><th style="width:25%">Notes</th></tr>
{"".join(f"<tr><td>Block {i}</td>{'<td></td>' * 6}</tr>" for i in range(1, 5))}</table>

<h3>Example for a lineman, with made-up numbers</h3>
<p>A player averages 5.60 yd/s before training and 5.85 after, a gain of 0.25. That is less than 0.4, so the honest answer is “can't tell
yet.” If they averaged 6.05, the gain of 0.45 would probably be real.</p>

<h2>Sources</h2>
<p class="small">Training research was found through PubMed; we read the published abstracts. Everything else comes from our own analysis of the NFL Big Data Bowl 2027 data.</p>
<ol class="small">{"".join(f'<li>{a}. {t}. <a href="https://doi.org/{d}">doi.org/{d}</a></li>' for a, t, d in REFS)}</ol></section>
</body></html>"""

if __name__ == "__main__":
    out = ROOT / "reports/coach_manual.html"
    out.write_text(HTML, encoding="utf-8")
    print("wrote", out)
