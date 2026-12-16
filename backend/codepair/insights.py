"""Turn a session's keystroke log into what an interviewer wants to know.

Input: the ops of one editor (each with its timestamp and author) and the runs
and submissions made. Everything is derived from the log, so it can be
recomputed for any past session.
"""
from collections import defaultdict

PAUSE_S = 45          # no typing for this long while the session is live = a thinking pause
PASTE_CHARS = 40      # this many characters arriving in one burst from one author
BURST_S = 0.35


def analyse(ops, runs, started, ended, owner_site_prefix=None):
    """ops: [{ts, t, site, n}] in order (n = 1 per op); runs: [{ts, kind, verdict, passed, total}]."""
    edits = [o for o in ops if o["t"] in ("ins", "del")]
    if owner_site_prefix:
        mine = [o for o in edits if o["site"].startswith(owner_site_prefix)]
    else:
        mine = edits
    end = ended or (edits[-1]["ts"] if edits else started)
    out = {"duration_s": round(max(0, end - started)), "chars_typed": 0, "chars_deleted": 0,
           "first_keystroke_s": None, "first_run_s": None, "first_pass_s": None,
           "runs": sum(r["kind"] == "run" for r in runs), "submissions": sum(r["kind"] == "submit" for r in runs),
           "pauses": [], "pastes": [], "activity": [], "progress": []}
    if mine:
        out["first_keystroke_s"] = round(mine[0]["ts"] - started)
        out["chars_typed"] = sum(o["t"] == "ins" for o in mine)
        out["chars_deleted"] = sum(o["t"] == "del" for o in mine)
    # thinking pauses: gaps in typing (runs don't count as typing)
    prev = started
    for o in mine:
        gap = o["ts"] - prev
        if gap >= PAUSE_S:
            out["pauses"].append({"at_s": round(prev - started), "length_s": round(gap)})
        prev = o["ts"]
    # pastes: many inserts from one site within a fraction of a second
    burst, b_start, b_site = 0, None, None
    for o in mine + [{"ts": float("inf"), "t": "end", "site": ""}]:
        if o["t"] == "ins" and b_start is not None and o["site"] == b_site and o["ts"] - b_start <= BURST_S:
            burst += 1
            continue
        if burst >= PASTE_CHARS:
            out["pastes"].append({"at_s": round(b_start - started), "chars": burst})
        if o["t"] == "ins":
            burst, b_start, b_site = 1, o["ts"], o["site"]
        else:
            burst, b_start, b_site = 0, None, None
    # typing activity per minute (for a sparkline)
    per_min = defaultdict(int)
    for o in mine:
        per_min[int((o["ts"] - started) // 60)] += 1
    minutes = int(out["duration_s"] // 60) + 1
    out["activity"] = [per_min.get(m, 0) for m in range(minutes)]
    for r in runs:
        at = round(r["ts"] - started)
        if out["first_run_s"] is None:
            out["first_run_s"] = at
        if r.get("total"):
            out["progress"].append({"at_s": at, "passed": r["passed"], "total": r["total"], "kind": r["kind"]})
        if r["verdict"] == "AC" and r["kind"] == "submit" and out["first_pass_s"] is None:
            out["first_pass_s"] = at
    if out["duration_s"]:
        out["chars_per_min"] = round(out["chars_typed"] / max(1, out["duration_s"]) * 60, 1)
    out["rewrite_ratio"] = round(out["chars_deleted"] / out["chars_typed"], 2) if out["chars_typed"] else 0
    return out


# ------------------------------------------------------------------ ratings
def expected(ra, rb):
    return 1 / (1 + 10 ** ((rb - ra) / 400))


def elo(ra, rb, score_a, games_a, games_b):
    """New ratings after one duel. K = 40 for a player's first 20 duels, then 24."""
    ka = 40 if games_a < 20 else 24
    kb = 40 if games_b < 20 else 24
    ea = expected(ra, rb)
    return round(ra + ka * (score_a - ea)), round(rb + kb * ((1 - score_a) - (1 - ea)))
