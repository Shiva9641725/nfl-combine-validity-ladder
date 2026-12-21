"""Phase 2 data audit for the NFL Big Data Bowl 2027 competition data.

Streams every CSV straight out of the Kaggle zip (nothing is extracted) using only
the Python standard library, and writes aggregate statistics -- never raw rows --
to a JSON file.

Usage:
    python -I scripts/data_audit.py <path-to-nfl-big-data-bowl-2027.zip> <output.json>
"""
from __future__ import annotations

import csv
import io
import json
import math
import sys
import time
import zipfile
from collections import Counter, defaultdict
from datetime import datetime

PREFIX = "nfl-big-data-bowl-2027/"
LOWCARD_MAX = 60  # keep value counts only for columns with at most this many distinct values
NO_TOP = {"display_name", "play_description", "time", "birth_date", "event_id", "game_clock"}
NULL_TOKENS = {"", "NA", "NAN", "NULL", "NONE", "N/A"}
GT_PROFILE_ROWS = 2_000_000  # game tracking: full key scan, but column profile on the first N rows


def to_float(v: str) -> float | None:
    try:
        f = float(v)
    except ValueError:
        return None
    return None if math.isnan(f) else f


class ColStats:
    __slots__ = ("n", "null", "null_tokens", "numeric", "nonnum", "mn", "mx", "total", "top", "overflow")

    def __init__(self) -> None:
        self.n = self.null = self.numeric = self.nonnum = 0
        self.null_tokens: Counter = Counter()
        self.mn, self.mx, self.total = math.inf, -math.inf, 0.0
        self.top: Counter = Counter()
        self.overflow = False

    def add(self, v: str) -> None:
        self.n += 1
        if v.strip().upper() in NULL_TOKENS:
            self.null += 1
            self.null_tokens[v] += 1
            return
        if not self.overflow:
            self.top[v] += 1
            if len(self.top) > LOWCARD_MAX:
                self.overflow, self.top = True, Counter()
        f = to_float(v)
        if f is None:
            self.nonnum += 1
        else:
            self.numeric += 1
            self.total += f
            self.mn = min(self.mn, f)
            self.mx = max(self.mx, f)

    def to_dict(self, name: str) -> dict:
        d = {
            "rows": self.n,
            "null": self.null,
            "null_pct": round(100 * self.null / self.n, 2) if self.n else None,
            "null_tokens": dict(self.null_tokens),
            "numeric_values": self.numeric,
            "non_numeric_values": self.nonnum,
        }
        if self.numeric:
            d.update(min=self.mn, max=self.mx, mean=round(self.total / self.numeric, 4))
        if not self.overflow and name not in NO_TOP:
            d["value_counts"] = dict(self.top.most_common())
        else:
            d["distinct"] = f">{LOWCARD_MAX}" if self.overflow else len(self.top)
        return d


def scan(zf: zipfile.ZipFile, fname: str, hook=None, profile_limit: int | None = None,
         key_hook=None) -> dict:
    """Per-column profile plus file-specific checks.

    `hook(row, idx)` and the column profile run on the first `profile_limit` rows (all rows if
    None); `key_hook(row, idx)` always runs on every row (use it for cheap key bookkeeping).
    """
    t0 = time.time()
    with zf.open(PREFIX + fname) as raw:
        reader = csv.reader(io.TextIOWrapper(raw, encoding="utf-8", newline=""))
        header = next(reader)
        idx = {c: i for i, c in enumerate(header)}
        stats = [ColStats() for _ in header]
        nrows = bad = 0
        for row in reader:
            if len(row) != len(header):
                bad += 1
                continue
            nrows += 1
            if key_hook:
                key_hook(row, idx)
            if profile_limit is None or nrows <= profile_limit:
                for s, v in zip(stats, row):
                    s.add(v)
                if hook:
                    hook(row, idx)
    print(f"  {fname}: {nrows:,} rows in {time.time() - t0:.0f}s", flush=True)
    return {
        "columns": header,
        "rows": nrows,
        "malformed_rows": bad,
        "profiled_rows": nrows if profile_limit is None else min(nrows, profile_limit),
        "column_profile": {c: s.to_dict(c) for c, s in zip(header, stats)},
    }


class UnitCheck:
    """Compares `dis` with the x/y step between consecutive frames and with s * 0.1 s,
    on frames with s > 3 yd/s (where positional jitter is small relative to the step)."""

    def __init__(self) -> None:
        self.prev = None  # (key, x, y)
        self.dis_over_step: Counter = Counter()
        self.dis_over_s10: Counter = Counter()

    def add(self, key, x: float | None, y: float | None, s: float | None, dis: float | None) -> None:
        if x is None or y is None:
            self.prev = None
            return
        if self.prev and self.prev[0] == key and s is not None and dis is not None and s > 3:
            step = math.hypot(x - self.prev[1], y - self.prev[2])
            if step > 0.05:
                self.dis_over_step[round(dis / step, 2)] += 1
            self.dis_over_s10[round(dis / (s / 10), 2)] += 1
        self.prev = (key, x, y)

    @staticmethod
    def _median(c: Counter):
        total = sum(c.values())
        run = 0
        for k in sorted(c):
            run += c[k]
            if run >= total / 2:
                return k
        return None

    def to_dict(self) -> dict:
        return {"frames_compared": sum(self.dis_over_step.values()),
                "median_dis_over_xy_step": self._median(self.dis_over_step),
                "median_dis_over_s_times_0.1": self._median(self.dis_over_s10),
                "note": "0.914 would mean dis is in metres while x/y are in yards"}


def ts(v: str) -> datetime | None:
    try:
        return datetime.fromisoformat(v)
    except ValueError:
        return None


def delta_counter_add(counter: Counter, prev: datetime | None, cur: datetime | None) -> None:
    if prev and cur:
        counter[round((cur - prev).total_seconds(), 2)] += 1


def main(zip_path: str, out_path: str) -> None:
    zf = zipfile.ZipFile(zip_path)
    out: dict = {"source_zip_entries": {i.filename: i.file_size for i in zf.infolist()}}
    files: dict = {}

    # ---- players -------------------------------------------------------------
    players: dict[str, dict] = {}

    def h_players(r, i):
        players[r[i["nfl_id"]]] = {"pos": r[i["nfl_position"]], "year": r[i["draft_year"]],
                                   "round": r[i["draft_round"]]}

    files["players.csv"] = scan(zf, "players.csv", h_players)
    files["players.csv"]["distinct_nfl_id"] = len(players)

    # ---- combine_results -----------------------------------------------------
    cr_ids: Counter = Counter()
    tests = ["ten_yd_split", "forty", "vertical", "broad_jump", "three_cone", "short_shuttle", "bench_reps"]
    cr_pos_n: Counter = Counter()
    cr_pos_present: dict = defaultdict(Counter)

    def h_cr(r, i):
        cr_ids[r[i["nfl_id"]]] += 1
        p = r[i["combine_position"]]
        cr_pos_n[p] += 1
        for t in tests:
            if t in i and r[i[t]].strip().upper() not in NULL_TOKENS:
                cr_pos_present[p][t] += 1

    files["combine_results.csv"] = scan(zf, "combine_results.csv", h_cr)
    files["combine_results.csv"]["distinct_nfl_id"] = len(cr_ids)
    files["combine_results.csv"]["nfl_id_with_multiple_rows"] = sum(1 for v in cr_ids.values() if v > 1)
    files["combine_results.csv"]["test_completion_pct_by_combine_position"] = {
        p: {"n": n, **{t: round(100 * cr_pos_present[p][t] / n, 1) for t in tests}}
        for p, n in sorted(cr_pos_n.items())
    }

    # ---- combine_tracking ----------------------------------------------------
    ev: dict = {}
    ct_delta: Counter = Counter()
    ct_unit_check = UnitCheck()
    state = {"key": None, "t": None}

    def h_ct(r, i):
        e, ent = r[i["event_id"]], r[i["entity_type"]]
        d = ev.get(e)
        if d is None:
            d = ev[e] = {"drill_type": r[i["drill_type"]], "drill_name": r[i["drill_name"]],
                         "nfl_ids": set(), "entities": Counter(), "attempt": r[i["attempt"]],
                         "year": r[i["draft_year"]]}
        d["nfl_ids"].add(r[i["nfl_id"]])
        d["entities"][ent] += 1
        cur = ts(r[i["time"]])
        key = (e, ent)
        if key == state["key"]:
            delta_counter_add(ct_delta, state["t"], cur)
        state["key"], state["t"] = key, cur
        if ent == "PLAYER":
            ct_unit_check.add(key, to_float(r[i["x"]]), to_float(r[i["y"]]),
                              to_float(r[i["s"]]), to_float(r[i["dis"]]))

    files["combine_tracking.csv"] = scan(zf, "combine_tracking.csv", h_ct)
    ct = files["combine_tracking.csv"]
    ct["distinct_event_id"] = len(ev)
    ct["frame_delta_seconds_consecutive_rows_same_event_entity"] = dict(ct_delta.most_common(15))
    ct["distance_unit_check"] = ct_unit_check.to_dict()
    ct["events_with_multiple_nfl_ids"] = sum(1 for d in ev.values() if len(d["nfl_ids"]) > 1)
    ct["entity_mix_per_event"] = dict(Counter("+".join(sorted(d["entities"])) for d in ev.values()))
    player_frames = sorted(d["entities"].get("PLAYER", 0) for d in ev.values())
    if player_frames:
        q = lambda p: player_frames[min(len(player_frames) - 1, int(p * len(player_frames)))]
        ct["player_frames_per_event_quantiles"] = {"min": player_frames[0], "p10": q(.1), "p50": q(.5),
                                                   "p90": q(.9), "max": player_frames[-1]}
    drill_events: Counter = Counter()
    drill_players: dict = defaultdict(set)
    for d in ev.values():
        k = f'{d["drill_type"]} | {d["drill_name"]}'
        drill_events[k] += 1
        drill_players[k] |= {x for x in d["nfl_ids"] if x}
    ct["drills"] = {k: {"events": drill_events[k], "players": len(drill_players[k])}
                    for k in sorted(drill_events)}
    ct_ids = set().union(*(d["nfl_ids"] for d in ev.values())) - {""}
    ct["distinct_nfl_id"] = len(ct_ids)
    # players per drill_type x NFL position
    dt_pos: dict = defaultdict(lambda: defaultdict(set))
    for d in ev.values():
        for pid in d["nfl_ids"]:
            if pid in players:
                dt_pos[d["drill_type"]][players[pid]["pos"]].add(pid)
    ct["players_by_drill_type_and_nfl_position"] = {
        dt: {p: len(s) for p, s in sorted(v.items())} for dt, v in sorted(dt_pos.items())}

    # ---- career --------------------------------------------------------------
    career_ids: set = set()
    files["player_career_successes.csv"] = scan(
        zf, "player_career_successes.csv", lambda r, i: career_ids.add(r[i["nfl_id"]]))

    # ---- games ---------------------------------------------------------------
    games: dict = {}
    files["games.csv"] = scan(zf, "games.csv", lambda r, i: games.__setitem__(
        r[i["game_id"]], (r[i["season"]], r[i["season_type"]], r[i["week"]])))
    files["games.csv"]["season_by_type"] = dict(Counter(f"{s} {t}" for s, t, _ in games.values()))

    # ---- player_play ---------------------------------------------------------
    pp_keys: set = set()
    pp_dupes = [0]
    pp_games: set = set()
    pp_ids: Counter = Counter()
    pp_ids_reg: Counter = Counter()
    pos_rows: Counter = Counter()
    pos_nonnull: dict = defaultdict(Counter)
    header_holder: list = []

    def h_pp(r, i):
        if not header_holder:
            header_holder.extend(sorted(i, key=i.get))
        g, p, n = r[i["game_id"]], r[i["play_id"]], r[i["nfl_id"]]
        k = (g, p, n)
        if k in pp_keys:
            pp_dupes[0] += 1
        pp_keys.add(k)
        pp_games.add(g)
        pp_ids[n] += 1
        gi = games.get(g)
        if gi and gi[1] == "REG":
            pp_ids_reg[n] += 1
        pos = r[i["lined_up_position"]]
        pos_rows[pos] += 1
        for c, j in i.items():
            if r[j].strip().upper() not in NULL_TOKENS:
                pos_nonnull[pos][c] += 1

    files["player_play.csv"] = scan(zf, "player_play.csv", h_pp)
    pp = files["player_play.csv"]
    pp["distinct_game_play_player"] = len(pp_keys)
    pp["duplicate_game_play_player_rows"] = pp_dupes[0]
    pp["distinct_nfl_id"] = len(pp_ids)
    pp["distinct_game_id"] = len(pp_games)
    pp["game_ids_not_in_games_csv"] = len(pp_games - set(games))
    pp["rows_by_game_season_type"] = dict(Counter(
        (games[g][1] if g in games else "NOT_IN_GAMES") for g, _, _ in pp_keys))
    pp["nonnull_pct_by_lined_up_position"] = {
        pos: {"rows": n, **{c: round(100 * pos_nonnull[pos][c] / n, 1) for c in header_holder}}
        for pos, n in pos_rows.most_common()}

    # ---- game tracking -------------------------------------------------------
    gt_summary: dict = {}
    gt_keys_all: set = set()
    for yr in ("2023", "2024", "2025"):
        fname = f"game_tracking_{yr}.csv"
        keys: set = set()
        gids: set = set()
        ids: set = set()
        delta: Counter = Counter()
        unit = UnitCheck()
        st = {"key": None, "t": None}

        def k_gt(r, i, keys=keys, gids=gids, ids=ids):
            k = (r[i["game_id"]], r[i["play_id"]], r[i["nfl_id"]])
            keys.add(k)
            gids.add(k[0])
            ids.add(k[2])

        def h_gt(r, i, delta=delta, unit=unit, st=st):
            k = (r[i["game_id"]], r[i["play_id"]], r[i["nfl_id"]])
            cur = ts(r[i["time"]])
            if k == st["key"]:
                delta_counter_add(delta, st["t"], cur)
            st["key"], st["t"] = k, cur
            unit.add(k, to_float(r[i["x"]]), to_float(r[i["y"]]), to_float(r[i["s"]]), to_float(r[i["dis"]]))

        res = scan(zf, fname, h_gt, profile_limit=GT_PROFILE_ROWS, key_hook=k_gt)
        not_in_games = gids - set(games)
        res.update({
            "distinct_game_play_player": len(keys),
            "distinct_game_id": len(gids),
            "distinct_nfl_id": len(ids),
            "game_ids_by_season_type": dict(Counter(games[g][1] if g in games else "NOT_IN_GAMES" for g in gids)),
            "game_ids_not_in_games_csv_by_month": dict(Counter(g[4:6] for g in not_in_games)),
            "frame_delta_seconds_consecutive_rows_same_key_profiled_rows": dict(delta.most_common(15)),
            "distance_unit_check_profiled_rows": unit.to_dict(),
            "player_play_keys_without_player_play_row": len(keys - pp_keys),
        })
        files[fname] = res
        gt_keys_all |= keys
        gt_summary[yr] = len(keys)

    # ---- cross-file linkage --------------------------------------------------
    pid = set(players)
    gt_ids = {k[2] for k in gt_keys_all}
    reg_plays = pp_ids_reg
    link = {
        "players": len(pid),
        "combine_results_ids_in_players": len(set(cr_ids) & pid),
        "combine_tracking_ids_in_players": len(ct_ids & pid),
        "career_ids_in_players": len(career_ids & pid),
        "player_play_ids_in_players": len(set(pp_ids) & pid),
        "game_tracking_ids_in_players": len(gt_ids & pid),
        "ids_in_combine_tracking_and_player_play": len(ct_ids & set(pp_ids)),
        "player_play_rows_with_tracking": len(pp_keys & gt_keys_all),
        "player_play_rows_without_tracking": len(pp_keys - gt_keys_all),
    }
    # exposure: REG-season player-play rows per player, by position, for players with combine tracking
    thresholds = (1, 100, 300, 1000)
    by_pos: dict = defaultdict(Counter)
    for p in ct_ids & pid:
        pos = players[p]["pos"]
        by_pos[pos]["with_combine_tracking"] += 1
        for t in thresholds:
            if reg_plays.get(p, 0) >= t:
                by_pos[pos][f"reg_season_plays_ge_{t}"] += 1
    link["combine_tracked_players_by_position_and_reg_season_exposure"] = {
        p: dict(c) for p, c in sorted(by_pos.items())}
    link["players_by_position_and_draft_year"] = dict(sorted(Counter(
        f'{v["pos"]} {v["year"]}' for v in players.values()).items()))
    link["udfa_players"] = sum(1 for v in players.values() if v["round"].strip().upper() in NULL_TOKENS)
    out["files"] = files
    out["linkage"] = link

    def str_keys(o):
        if isinstance(o, dict):
            return {(k if isinstance(k, (str, int, float, bool)) or k is None else str(k)): str_keys(v)
                    for k, v in o.items()}
        if isinstance(o, (list, tuple)):
            return [str_keys(v) for v in o]
        return o

    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(str_keys(out), f, indent=1, default=str)
    print(f"wrote {out_path}")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
