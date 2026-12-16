"""Demo data for screenshots / trying it out. Writes straight into the database
(CODEPAIR_DB) so that a finished interview can have a realistic 20-minute
keystroke timeline. Everything here is clearly demo data.

    CODEPAIR_DB=data/codepair.db python bench/demo_setup.py
Logins (password "codepair-demo", or $DEMO_PASSWORD): priya (interviewer), arjun (candidate), and 8 others.
"""
import json, os, random, sys, time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))
import codepair.app as A                       # noqa: E402
from codepair.crdt import Doc                  # noqa: E402
from codepair.problems import PROBLEMS, tests_for   # noqa: E402
from codepair.runner import execute            # noqa: E402

PEOPLE = [("priya", "Priya Sharma"), ("arjun", "Arjun Mehta"), ("kavya", "Kavya Iyer"), ("rohan", "Rohan Gupta"),
          ("sneha", "Sneha Rao"), ("dev", "Dev Patel"), ("tara", "Tara Menon"), ("yash", "Yash Kapoor"),
          ("aditi", "Aditi Joshi"), ("omar", "Omar Khan")]

BRUTE = """import sys

def main():
    data = sys.stdin.read().split()
    n, t = int(data[0]), int(data[1])
    a = list(map(int, data[2:2 + n]))
    count = 0
    for i in range(n):
        for j in range(i + 1, n):
            if a[i] + a[j] == t:
                count += 1
    print(count)

main()
"""
FAST = """import sys

def main():
    data = sys.stdin.read().split()
    n, t = int(data[0]), int(data[1])
    seen = {}
    count = 0
    for x in map(int, data[2:2 + n]):
        count += seen.get(t - x, 0)   # earlier values that pair with x
        seen[x] = seen.get(x, 0) + 1
    print(count)

main()
"""


def add_ops(c, doc_id, uid, ops, t0, gap=(0.12, 0.35), pause_every=None, rng=None):
    """Store ops with realistic timestamps; returns the time after the last op."""
    t = t0
    for k, op in enumerate(ops):
        t += rng.uniform(*gap)
        if pause_every and k and k % pause_every == 0:
            t += rng.uniform(8, 20)
        c.execute("INSERT INTO ops (doc_id, uid, user_id, op, ts) VALUES (?, ?, ?, ?, ?)",
                  (doc_id, A.op_uid(op), uid, json.dumps(op, separators=(",", ":")), t))
    A.DOCS.pop(doc_id, None)
    return t


def record_run(c, rid, doc, uid, pid, kind, code, ts):
    tests = list(tests_for(pid)) if kind == "submit" else [(i, o, False) for i, o in PROBLEMS[pid]["samples"]]
    r = execute(code, "python", tests, PROBLEMS[pid]["time_s"])
    c.execute("INSERT INTO runs (room_id, doc_id, user_id, problem_id, kind, lang, code, verdict, passed, total, result, ts) "
              "VALUES (?, ?, ?, ?, ?, 'python', ?, ?, ?, ?, ?, ?)",
              (rid, doc, uid, pid, kind, code, r.verdict, r.passed, r.total, json.dumps(r.to_dict()), ts))
    return r


def main():
    c = A.connect()
    c.executescript(A.SCHEMA)
    if A.PRODUCTION and "--force" not in sys.argv:
        raise SystemExit("refusing to add demo users to a production database (pass --force if you really mean it)")
    pw = A.hash_password(os.environ.get("DEMO_PASSWORD", "codepair-demo"))
    ids = {}
    for u, n in PEOPLE:
        c.execute("INSERT OR IGNORE INTO users (username, name, password_hash, created_at) VALUES (?, ?, ?, ?)", (u, n, pw, time.time()))
        ids[u] = c.execute("SELECT id FROM users WHERE username=?", (u,)).fetchone()[0]
    rng = random.Random(4)

    # ---- a finished 20-minute interview: brute force first, a hint, then the hash-map solution
    t0 = time.time() - 3 * 3600
    rid = A.new_room_id()
    c.execute("INSERT INTO rooms (id, mode, title, host_id, problems, status, created_at, started_at, duration_s) "
              "VALUES (?, 'interview', 'Backend intern · round 1', ?, '[\"pair-sum\"]', 'live', ?, ?, 3600)", (rid, ids["priya"], t0, t0))
    c.execute("INSERT INTO members VALUES (?, ?, 'interviewer', ?)", (rid, ids["priya"], t0))
    c.execute("INSERT INTO members VALUES (?, ?, 'candidate', ?)", (rid, ids["arjun"], t0 + 5))
    did = A.new_doc(c, rid, None, "pair-sum", "python")
    c.execute("UPDATE ops SET ts=? WHERE doc_id=?", (t0, did))
    rep = A.replica(c, did)
    d = Doc.from_snapshot(f"u{ids['arjun']}.demo", rep.snapshot())
    t = t0 + 95                                                   # reads the problem first
    ops = d.local_delete(0, d.visible_len())
    t = add_ops(c, did, ids["arjun"], ops, t, gap=(0.01, 0.02), rng=rng)
    ops = d.local_insert(0, BRUTE)
    t = add_ops(c, did, ids["arjun"], ops, t + 4, pause_every=60, rng=rng)
    record_run(c, rid, did, ids["arjun"], "pair-sum", "run", BRUTE, t + 6)
    r = record_run(c, rid, did, ids["arjun"], "pair-sum", "submit", BRUTE, t + 40)
    c.execute("INSERT INTO notes (room_id, user_id, text, at_s, ts) VALUES (?, ?, ?, ?, ?)",
              (rid, ids["priya"], "Clear O(n²) first, explained it well", round(t + 45 - t0), t + 45))
    c.execute("INSERT INTO hints (room_id, problem_id, level) VALUES (?, 'pair-sum', 2)", (rid,))
    t += 140                                                      # long think after the hint
    ops = d.local_delete(0, d.visible_len())
    t = add_ops(c, did, ids["arjun"], ops, t, gap=(0.005, 0.01), rng=rng)
    ops = d.local_insert(0, FAST)
    t = add_ops(c, did, ids["arjun"], ops, t + 3, pause_every=90, rng=rng)
    record_run(c, rid, did, ids["arjun"], "pair-sum", "run", FAST, t + 5)
    record_run(c, rid, did, ids["arjun"], "pair-sum", "submit", FAST, t + 25)
    c.execute("INSERT INTO notes (room_id, user_id, text, at_s, ts) VALUES (?, ?, ?, ?, ?)",
              (rid, ids["priya"], "Got to the hash map after hint 2; good complexity talk", round(t + 30 - t0), t + 30))
    c.execute("INSERT INTO scorecards VALUES (?, ?, ?, ?, ?)", (rid, ids["priya"], ids["arjun"], json.dumps(
        {"problem_solving": 3, "code_quality": 4, "communication": 4, "testing": 2, "recommendation": "yes",
         "summary": "Strong communicator, reached the optimal solution with a nudge.", "by": "Priya Sharma"}), t + 60))
    c.execute("UPDATE rooms SET status='ended', ended_at=?, result='{\"reason\": \"ended by host\"}' WHERE id=?", (t + 70, rid))
    A.DOCS.pop(did, None)
    print("replay:", rid, "brute force verdict", r.verdict)

    # ---- past duels so the ladder has ratings
    names = list(ids)[2:]
    for k in range(24):
        a, b = rng.sample(names, 2)
        room = {"id": A.new_room_id(), "mode": "duel"}
        c.execute("INSERT INTO rooms (id, mode, title, host_id, problems, status, created_at, started_at, duration_s) "
                  "VALUES (?, 'duel', ?, ?, '[\"valid-brackets\"]', 'live', ?, ?, 1800)",
                  (room["id"], f"{a} vs {b}", ids[a], time.time() - 86400 + k * 600, time.time() - 86400 + k * 600))
        for u in (a, b):
            c.execute("INSERT INTO members VALUES (?, ?, 'player', ?)", (room["id"], ids[u], time.time()))
        skill = {"kavya": 3, "dev": 2.5, "tara": 2, "rohan": 1.6, "sneha": 1.4, "yash": 1, "aditi": 0.8, "omar": 0.6}
        win = a if rng.random() < skill[a] / (skill[a] + skill[b]) else b
        A.finish(c, A.load_room(c, room["id"]), "solved", winner=ids[win])
    print("duels seeded")
    print("ids", ids)


if __name__ == "__main__":
    main()
