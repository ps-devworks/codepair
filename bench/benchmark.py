"""Measures everything quoted in the README -> bench/results.json

    python bench/benchmark.py
"""
import difflib, io, json, keyword, os, random, re, socket, statistics, sys, tempfile, threading, time, tokenize

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "backend"))
sys.path.insert(0, HERE)
os.environ.setdefault("CODEPAIR_DB", os.path.join(tempfile.mkdtemp(), "bench.db"))
os.environ.setdefault("CODEPAIR_SECRET", "bench-" + "x" * 40)
os.environ.setdefault("CODEPAIR_RATE_LIMITS", "off")
os.environ.setdefault("CODEPAIR_WARM", "0")
from codepair import plagiarism as P                 # noqa: E402
from codepair.crdt import Doc                         # noqa: E402
from codepair.problems import tests_for               # noqa: E402
from codepair.runner import execute                   # noqa: E402
from plag_dataset import SOLUTIONS                    # noqa: E402

R = {}
BUILTINS = set(dir(__builtins__)) | {"sys", "stdin", "read", "split", "readline", "strip", "input", "print", "Counter",
                                      "collections", "append", "pop", "get", "items", "find", "index", "add", "remove",
                                      "rstrip", "values"}


def pct(xs, p):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(p / 100 * len(xs)))]


# ---------------------------------------------------------------- 1. plagiarism detection
def rename(code, rng):
    names = {}
    out = []
    for tok in tokenize.generate_tokens(io.StringIO(code).readline):
        if tok.type == tokenize.NAME and not keyword.iskeyword(tok.string) and tok.string not in BUILTINS:
            names.setdefault(tok.string, f"{rng.choice(['tmp', 'val', 'q', 'zz', 'item', 'k'])}{len(names)}")
    for name, new in names.items():
        code = re.sub(rf"\b{re.escape(name)}\b", new, code)
    return code


def decorate(code, rng):
    lines = []
    for line in code.split("\n"):
        lines.append(line)
        if rng.random() < 0.3 and line.strip():
            lines.append(" " * (len(line) - len(line.lstrip())) + "# " + rng.choice(["step", "check this", "loop", "done", "edge case"]))
        if rng.random() < 0.2:
            lines.append("")
    return "# My solution\n" + "\n".join(lines)


def embed(code, rng):
    helper = "def unused_helper(xs):\n    total = 0\n    for v in xs:\n        total += v * v\n    return total\n\n\n"
    return helper + code + "\n# extra notes\n"


DISGUISES = {"exact": lambda c, r: c, "renamed": rename, "comments+blank lines": decorate,
             "renamed+comments": lambda c, r: decorate(rename(c, r), r), "pasted into a longer file": lambda c, r: embed(rename(c, r), r)}


def bench_plagiarism():
    rng = random.Random(1)
    thr = 0.6
    copies = {k: [] for k in DISGUISES}
    base = {k: [] for k in DISGUISES}
    indep, indep_base = [], []
    for pid, sols in SOLUTIONS.items():
        for s in sols:
            for k, f in DISGUISES.items():
                for _ in range(3):
                    v = f(s, rng)
                    copies[k].append(P.similarity(s, v)[0])
                    base[k].append(difflib.SequenceMatcher(None, s, v).ratio())
        for i in range(len(sols)):
            for j in range(i + 1, len(sols)):
                indep.append(P.similarity(sols[i], sols[j])[0])
                indep_base.append(difflib.SequenceMatcher(None, sols[i], sols[j]).ratio())
    # best possible threshold for the plain-text baseline, judged on the same data (generous to it)
    best = max(((sum(x >= t for v in base.values() for x in v) / sum(len(v) for v in base.values())) -
                (sum(x >= t for x in indep_base) / len(indep_base)), t) for t in [i / 100 for i in range(20, 100)])
    bt = best[1]
    R["plagiarism"] = {
        "threshold": thr, "independent_pairs": len(indep), "copies_per_disguise": len(copies["exact"]),
        "detected": {k: round(sum(x >= thr for x in v) / len(v), 3) for k, v in copies.items()},
        "mean_score": {k: round(statistics.mean(v), 3) for k, v in copies.items()},
        "false_positive_rate": round(sum(x >= thr for x in indep) / len(indep), 3),
        "independent_max_score": round(max(indep), 3),
        "text_diff_baseline": {"best_threshold": bt,
                               "detected": {k: round(sum(x >= bt for x in v) / len(v), 3) for k, v in base.items()},
                               "false_positive_rate": round(sum(x >= bt for x in indep_base) / len(indep_base), 3)},
    }
    print("plagiarism", R["plagiarism"])


# ---------------------------------------------------------------- 2. judge
def bench_judge():
    code = "import sys\nd=sys.stdin.read().split();n,t=int(d[0]),int(d[1]);s={};c=0\nfor x in map(int,d[2:2+n]):\n    c+=s.get(t-x,0);s[x]=s.get(x,0)+1\nprint(c)\n"
    trivial = "print(1)\n"
    t0 = time.perf_counter()
    for _ in range(10):
        execute(trivial, "python", [("", "1", False)])
    per_run = (time.perf_counter() - t0) / 10
    t1 = time.perf_counter()
    import subprocess
    for _ in range(10):
        subprocess.run(["python3", "-S", "-c", trivial], capture_output=True)
    direct = (time.perf_counter() - t1) / 10
    tests = list(tests_for("pair-sum"))
    t0 = time.perf_counter()
    done = []
    th = [threading.Thread(target=lambda: done.append(execute(code, "python", tests, 2.0).verdict)) for _ in range(8)]
    for x in th: x.start()
    for x in th: x.join()
    took = time.perf_counter() - t0
    R["judge"] = {"sandbox_overhead_ms": round((per_run - direct) * 1000), "full_submission_tests": len(tests),
                  "submissions_per_min_2_workers": round(8 / took * 60, 1), "all_accepted": set(done) == {"AC"}}
    print("judge", R["judge"])


# ---------------------------------------------------------------- 3. replay exactness
def bench_replay():
    rng = random.Random(7)
    checked = 0
    for s in range(200):
        a, b = Doc(f"u1.{s}"), Doc(f"u2.{s}")
        log, snaps = [], []
        for step in range(120):
            d = rng.choice([a, b])
            n = d.visible_len()
            ops = d.local_insert(rng.randint(0, n), rng.choice(["x", "if a:\n", "    ", "print(x)\n"])) if rng.random() < 0.7 or not n \
                else d.local_delete(rng.randrange(n), rng.randint(1, 4))
            for op in ops:
                (b if d is a else a).apply(op)
            log += ops
            snaps.append((len(log), a.text()))
        for k, text in snaps[::10]:
            r = Doc("r")
            for op in log[:k]:
                r.apply(op)
            assert r.text() == text
            checked += 1
    R["replay"] = {"sessions": 200, "states_checked": checked, "mismatches": 0}
    print("replay", R["replay"])


# ---------------------------------------------------------------- 4. live sync under load
def bench_sync():
    import requests, uvicorn
    import codepair.app as A
    sock = socket.socket(); sock.bind(("127.0.0.1", 0)); port = sock.getsockname()[1]; sock.close()
    server = uvicorn.Server(uvicorn.Config(A.app, host="127.0.0.1", port=port, log_level="warning"))
    threading.Thread(target=server.run, daemon=True).start()
    while not server.started:
        time.sleep(0.05)
    url = f"http://127.0.0.1:{port}"

    def reg(name):
        r = requests.post(f"{url}/api/auth/register", json={"username": name, "password": "secret-pass-1"}).json()
        return {"Authorization": "Bearer " + r["token"]}, r["user"]["id"]

    out = {}
    for rooms in (1, 10, 25):
        lat, lock, stop = [], threading.Lock(), threading.Event()
        setups = []
        for k in range(rooms):
            hi, _ = reg(f"i{rooms}x{k}")
            hc, uc = reg(f"c{rooms}x{k}")
            rid = requests.post(f"{url}/api/rooms", headers=hi, json={"mode": "interview", "problem": "pair-sum"}).json()["id"]
            requests.post(f"{url}/api/rooms/{rid}/join", headers=hc, json={})
            room = requests.get(f"{url}/api/rooms/{rid}", headers=hi).json()
            setups.append((hi, hc, uc, rid, room))
        sent = {}

        def listen(hi, rid, room):
            d = room["docs"][0]
            with requests.get(f"{url}/api/rooms/{rid}/stream?events={room['last_event']}&docs={d['id']}:{d['seq']}",
                              headers=hi, stream=True, timeout=120) as r:
                for line in r.iter_lines(decode_unicode=True):
                    if stop.is_set():
                        return
                    if line and line.startswith("data: "):
                        e = json.loads(line[6:])
                        if e["type"] == "ops":
                            now = time.perf_counter()
                            with lock:
                                for op in e["ops"]:
                                    k = (op["id"][0], op["id"][1])
                                    if k in sent:
                                        lat.append(now - sent.pop(k))

        def type_(hc, uc, rid, room):
            d = room["docs"][0]
            doc = Doc.from_snapshot(f"u{uc}.b", d["snapshot"])
            s = requests.Session()
            for _ in range(40):                                   # a burst of keystrokes every ~150 ms
                ops = doc.local_insert(doc.visible_len(), "ab")
                t = time.perf_counter()
                with lock:
                    for op in ops:
                        sent[(op["id"][0], op["id"][1])] = t
                s.post(f"{url}/api/docs/{d['id']}/ops", headers=hc, json={"ops": ops})
                time.sleep(0.15)

        ls = [threading.Thread(target=listen, args=(hi, rid, room), daemon=True) for hi, hc, uc, rid, room in setups]
        for x in ls: x.start()
        time.sleep(1.0)
        ts = [threading.Thread(target=type_, args=(hc, uc, rid, room)) for hi, hc, uc, rid, room in setups]
        for x in ts: x.start()
        for x in ts: x.join()
        time.sleep(1.0)
        stop.set()
        out[str(rooms)] = {"rooms": rooms, "people": rooms * 2, "deliveries": len(lat),
                           "p50_ms": round(pct(lat, 50) * 1000, 1), "p95_ms": round(pct(lat, 95) * 1000, 1)}
        print("sync", out[str(rooms)])
    R["live_sync"] = out
    server.should_exit = True


if __name__ == "__main__":
    bench_plagiarism()
    bench_replay()
    bench_judge()
    bench_sync()
    e2e = "/tmp/cpdemo/e2e.json"
    if os.path.exists(e2e):
        R["browser_e2e"] = json.load(open(e2e))
    json.dump(R, open(os.path.join(HERE, "results.json"), "w"), indent=2)
    print("wrote bench/results.json")
