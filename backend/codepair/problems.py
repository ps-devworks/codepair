"""Interview problem bank.

Each problem has a statement, samples, three graded hints, starter code, a
trusted reference solution (plain Python, run in-process) and a generator.
Hidden tests = edge cases + random small cases + large cases that only an
efficient solution passes in time.
"""
import heapq
import random
from bisect import bisect_left
from functools import lru_cache

STARTERS = {
    "python": "import sys\n\ndef main():\n    data = sys.stdin.read().split()\n    # your code here\n\nmain()\n",
    "c": "#include <stdio.h>\n\nint main(void) {\n    // your code here\n    return 0;\n}\n",
    "cpp": "#include <bits/stdc++.h>\nusing namespace std;\n\nint main() {\n    ios::sync_with_stdio(false);\n    cin.tie(nullptr);\n    // your code here\n    return 0;\n}\n",
}


# ------------------------------------------------------------------ reference solutions
def ref_pair_sum(inp):
    d = inp.split()
    n, t = int(d[0]), int(d[1])
    seen, cnt = {}, 0
    for x in map(int, d[2:2 + n]):
        cnt += seen.get(t - x, 0)
        seen[x] = seen.get(x, 0) + 1
    return str(cnt)


def ref_brackets(inp):
    s = inp.strip()
    st, pair = [], {")": "(", "]": "[", "}": "{"}
    for ch in s:
        if ch in "([{":
            st.append(ch)
        elif not st or st.pop() != pair[ch]:
            return "NO"
    return "NO" if st else "YES"


def ref_max_subarray(inp):
    d = inp.split()
    n = int(d[0])
    best, cur = None, 0
    for x in map(int, d[1:1 + n]):
        cur = max(x, cur + x)
        best = cur if best is None else max(best, cur)
    return str(best)


def ref_longest_unique(inp):
    s = inp.strip()
    last, start, best = {}, 0, 0
    for i, ch in enumerate(s):
        if last.get(ch, -1) >= start:
            start = last[ch] + 1
        last[ch] = i
        best = max(best, i - start + 1)
    return str(best)


def ref_merge(inp):
    d = list(map(int, inp.split()))
    n = d[0]
    iv = sorted((d[1 + 2 * i], d[2 + 2 * i]) for i in range(n))
    out = []
    for a, b in iv:
        if out and a <= out[-1][1]:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return "\n".join([str(len(out))] + [f"{a} {b}" for a, b in out])


def ref_islands(inp):
    lines = inp.split()
    r, c = int(lines[0]), int(lines[1])
    g = [list(row) for row in lines[2:2 + r]]
    cnt = 0
    for i in range(r):
        for j in range(c):
            if g[i][j] == "#":
                cnt += 1
                stack = [(i, j)]
                g[i][j] = "."
                while stack:
                    x, y = stack.pop()
                    for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                        if 0 <= nx < r and 0 <= ny < c and g[nx][ny] == "#":
                            g[nx][ny] = "."
                            stack.append((nx, ny))
    return str(cnt)


def ref_lis(inp):
    d = inp.split()
    n = int(d[0])
    tails = []
    for x in map(int, d[1:1 + n]):
        k = bisect_left(tails, x)
        if k == len(tails):
            tails.append(x)
        else:
            tails[k] = x
    return str(len(tails))


def ref_dijkstra(inp):
    d = list(map(int, inp.split()))
    n, m = d[0], d[1]
    adj = [[] for _ in range(n + 1)]
    for i in range(m):
        u, v, w = d[2 + 3 * i: 5 + 3 * i]
        adj[u].append((v, w))
        adj[v].append((u, w))
    dist = [None] * (n + 1)
    pq = [(0, 1)]
    while pq:
        dd, u = heapq.heappop(pq)
        if dist[u] is not None:
            continue
        dist[u] = dd
        for v, w in adj[u]:
            if dist[v] is None:
                heapq.heappush(pq, (dd + w, v))
    return str(dist[n] if dist[n] is not None else -1)


# ------------------------------------------------------------------ generators
def g_pair_sum(rng, size):
    n = {"small": rng.randint(1, 8), "medium": rng.randint(50, 300), "large": 200000}[size]
    hi = 10 if size == "small" else 10 ** 9 if size == "large" else 1000
    a = [rng.randint(-hi, hi) for _ in range(n)]
    t = rng.choice(a) + rng.choice(a) if rng.random() < 0.8 else rng.randint(-hi, hi)
    return f"{n} {t}\n{' '.join(map(str, a))}\n"


def g_brackets(rng, size):
    n = {"small": rng.randint(1, 10), "medium": rng.randint(20, 200), "large": 200000}[size]
    if rng.random() < 0.5:                         # build a balanced one, maybe break it
        s, st = [], []
        for _ in range(n // 2):
            if st and rng.random() < 0.5:
                s.append({"(": ")", "[": "]", "{": "}"}[st.pop()])
            else:
                o = rng.choice("([{")
                st.append(o); s.append(o)
        while st:
            s.append({"(": ")", "[": "]", "{": "}"}[st.pop()])
        if s and rng.random() < 0.4:
            i = rng.randrange(len(s))
            s[i] = rng.choice("()[]{}")
        return ("".join(s) or "()") + "\n"
    return "".join(rng.choice("()[]{}") for _ in range(n)) + "\n"


def g_max_subarray(rng, size):
    n = {"small": rng.randint(1, 8), "medium": rng.randint(30, 300), "large": 200000}[size]
    neg = rng.random() < 0.2
    a = [rng.randint(-1000, -1) if neg else rng.randint(-1000, 1000) for _ in range(n)]
    return f"{n}\n{' '.join(map(str, a))}\n"


def g_longest_unique(rng, size):
    n = {"small": rng.randint(1, 12), "medium": rng.randint(30, 300), "large": 200000}[size]
    alpha = "abcdefghijklmnopqrstuvwxyz"[: rng.choice([2, 5, 26])]
    return "".join(rng.choice(alpha) for _ in range(n)) + "\n"


def g_merge(rng, size):
    n = {"small": rng.randint(1, 6), "medium": rng.randint(20, 200), "large": 100000}[size]
    hi = 30 if size == "small" else 10 ** 9
    iv = []
    for _ in range(n):
        a = rng.randint(0, hi)
        iv.append((a, a + rng.randint(0, max(1, hi // max(4, n // 3)))))
    return f"{n}\n" + "\n".join(f"{a} {b}" for a, b in iv) + "\n"


def g_islands(rng, size):
    r, c = {"small": (rng.randint(1, 5), rng.randint(1, 5)), "medium": (rng.randint(10, 40), rng.randint(10, 40)),
            "large": (1000, 1000)}[size]
    p = rng.choice([0.2, 0.45, 0.6])
    rows = ["".join("#" if rng.random() < p else "." for _ in range(c)) for _ in range(r)]
    return f"{r} {c}\n" + "\n".join(rows) + "\n"


def g_lis(rng, size):
    n = {"small": rng.randint(1, 8), "medium": rng.randint(30, 300), "large": 200000}[size]
    a = [rng.randint(1, 10 if size == "small" else 10 ** 9) for _ in range(n)]
    if size == "large" and rng.random() < 0.5:
        a.sort()
    return f"{n}\n{' '.join(map(str, a))}\n"


def g_dijkstra(rng, size):
    n = {"small": rng.randint(2, 6), "medium": rng.randint(20, 200), "large": 100000}[size]
    m = {"small": rng.randint(0, 8), "medium": rng.randint(n, 4 * n), "large": 200000}[size]
    edges = []
    for i in range(2, n + 1) if size != "small" or rng.random() < 0.7 else []:
        edges.append((rng.randint(1, i - 1), i, rng.randint(1, 1000)))
    while len(edges) < m:
        edges.append((rng.randint(1, n), rng.randint(1, n), rng.randint(1, 1000)))
    edges = edges[:max(m, len(edges))]
    rng.shuffle(edges)
    return f"{n} {len(edges)}\n" + "\n".join(f"{u} {v} {w}" for u, v, w in edges) + "\n"


# ------------------------------------------------------------------ the bank
PROBLEMS = {
    "pair-sum": dict(
        title="Pair Sum", difficulty="Easy", ref=ref_pair_sum, gen=g_pair_sum, time_s=2.0,
        statement="Given an array of **n** integers and a target **t**, count the pairs of positions `i < j` with `a[i] + a[j] = t`.",
        input="First line: `n t`. Second line: `n` integers.",
        output="The number of pairs.",
        constraints="1 ≤ n ≤ 200 000 · |a[i]|, |t| ≤ 2·10⁹ (the answer can exceed 32 bits)",
        samples=[("5 6\n1 5 3 3 2\n", None), ("4 2\n1 1 1 1\n", None)],
        hints=["Checking every pair is O(n²): too slow for n = 200 000.",
               "For each element x you want to know how many earlier elements equal t − x.",
               "Keep a hash map of value → count of values seen so far; add count[t − x] before storing x. Use 64-bit counts."]),
    "valid-brackets": dict(
        title="Valid Brackets", difficulty="Easy", ref=ref_brackets, gen=g_brackets, time_s=1.0,
        statement="A string of `()[]{}` is **valid** if every bracket is closed by the same type, in the right order. Print `YES` or `NO`.",
        input="One line: the string.", output="`YES` or `NO`.", constraints="1 ≤ length ≤ 200 000",
        samples=[("([]{})\n", None), ("([)]\n", None)],
        hints=["The most recently opened bracket must be closed first.",
               "That's last-in, first-out: a stack.",
               "Push opening brackets; on a closing one, the stack must be non-empty with the matching opener on top. At the end the stack must be empty."]),
    "max-subarray": dict(
        title="Maximum Subarray", difficulty="Easy", ref=ref_max_subarray, gen=g_max_subarray, time_s=1.0,
        statement="Find the largest sum of a **non-empty** contiguous subarray.",
        input="First line: `n`. Second line: `n` integers.", output="The maximum sum.",
        constraints="1 ≤ n ≤ 200 000 · |a[i]| ≤ 1000",
        samples=[("8\n-2 1 -3 4 -1 2 1 -5\n", None), ("3\n-3 -1 -2\n", None)],
        hints=["Think about the best subarray that ends exactly at position i.",
               "It either starts fresh at i or extends the best one ending at i − 1.",
               "Kadane: cur = max(a[i], cur + a[i]); best = max(best, cur). Careful when every number is negative."]),
    "longest-unique": dict(
        title="Longest Unique Substring", difficulty="Medium", ref=ref_longest_unique, gen=g_longest_unique, time_s=1.0,
        statement="Find the length of the longest substring with **no repeated characters**.",
        input="One line: a string of lowercase letters.", output="The length.", constraints="1 ≤ length ≤ 200 000",
        samples=[("abcabcbb\n", None), ("bbbb\n", None)],
        hints=["Try a window [left, right] that always holds distinct characters.",
               "When s[right] already appears inside the window, move left just past its previous position.",
               "Store each character's last index; left = max(left, last[c] + 1). O(n)."]),
    "merge-intervals": dict(
        title="Merge Intervals", difficulty="Medium", ref=ref_merge, gen=g_merge, time_s=2.0,
        statement="Merge all overlapping intervals (touching ones like `[1,3]` and `[3,5]` count as overlapping). Print how many remain, then each one in increasing order.",
        input="First line: `n`. Then `n` lines `a b` with a ≤ b.", output="`k`, then `k` lines `a b`.",
        constraints="1 ≤ n ≤ 100 000 · 0 ≤ a ≤ b ≤ 2·10⁹",
        samples=[("4\n1 3\n2 6\n8 10\n15 18\n", None), ("2\n1 4\n4 5\n", None)],
        hints=["Overlaps are easy to see once intervals are in order.",
               "Sort by start; then each interval either extends the last merged one or starts a new one.",
               "If a ≤ last.end then last.end = max(last.end, b), else append [a, b]."]),
    "count-islands": dict(
        title="Count Islands", difficulty="Medium", ref=ref_islands, gen=g_islands, time_s=2.0,
        statement="A grid has land `#` and water `.`. Count the islands (groups of land connected up/down/left/right).",
        input="First line: `r c`. Then `r` lines of `c` characters.", output="The number of islands.",
        constraints="1 ≤ r, c ≤ 1000",
        samples=[("4 5\n##...\n##..#\n...##\n.#...\n", None), ("1 1\n.\n", None)],
        hints=["Each time you find unvisited land, that's a new island.",
               "From it, visit every connected land cell so you never count it again.",
               "BFS or an explicit stack, not recursion: a 1000×1000 island would overflow the call stack."]),
    "lis": dict(
        title="Longest Increasing Subsequence", difficulty="Hard", ref=ref_lis, gen=g_lis, time_s=2.0,
        statement="Find the length of the longest **strictly increasing** subsequence (not necessarily contiguous).",
        input="First line: `n`. Second line: `n` integers.", output="The length.",
        constraints="1 ≤ n ≤ 200 000 · 1 ≤ a[i] ≤ 10⁹",
        samples=[("8\n10 9 2 5 3 7 101 18\n", None), ("4\n7 7 7 7\n", None)],
        hints=["The O(n²) DP (best ending at each i) is correct but too slow here.",
               "Keep tails[k] = the smallest possible last value of an increasing subsequence of length k + 1.",
               "For each x, binary-search the first tail ≥ x and replace it (or append). Answer = len(tails)."]),
    "shortest-path": dict(
        title="Shortest Path", difficulty="Hard", ref=ref_dijkstra, gen=g_dijkstra, time_s=3.0,
        statement="An undirected graph has `n` nodes and `m` weighted edges. Print the shortest distance from node 1 to node n, or `-1` if it can't be reached.",
        input="First line: `n m`. Then `m` lines `u v w`.", output="The distance or `-1`.",
        constraints="2 ≤ n ≤ 100 000 · 0 ≤ m ≤ 200 000 · 1 ≤ w ≤ 1000 (use 64-bit distances)",
        samples=[("4 4\n1 2 1\n2 4 5\n1 3 2\n3 4 1\n", None), ("3 1\n1 2 5\n", None)],
        hints=["All weights are positive: think Dijkstra.",
               "Use a priority queue keyed by the distance found so far.",
               "Skip a node if it was already finalised when popped; adjacency lists, not a matrix."]),
}

# ------------------------------------------------------------------ brute forces for the original 8
def _b_pair_sum(inp):
    d = list(map(int, inp.split()))
    a = d[2:2 + d[0]]
    return str(sum(1 for i in range(len(a)) for j in range(i + 1, len(a)) if a[i] + a[j] == d[1]))


def _b_brackets(inp):
    s = inp.strip()
    while any(p in s for p in ("()", "[]", "{}")):
        for p in ("()", "[]", "{}"):
            s = s.replace(p, "")
    return "YES" if not s else "NO"


def _b_max_sub(inp):
    d = list(map(int, inp.split()))
    a = d[1:1 + d[0]]
    return str(max(sum(a[i:j + 1]) for i in range(len(a)) for j in range(i, len(a))))


def _b_unique(inp):
    s = inp.strip()
    return str(max(j - i for i in range(len(s)) for j in range(i + 1, len(s) + 1) if len(set(s[i:j])) == j - i))


def _b_merge(inp):
    d = list(map(int, inp.split()))
    iv = [[d[1 + 2 * i], d[2 + 2 * i]] for i in range(d[0])]
    changed = True
    while changed:
        changed = False
        for i in range(len(iv)):
            for j in range(i + 1, len(iv)):
                a, b = iv[i], iv[j]
                if a[0] <= b[1] and b[0] <= a[1]:
                    iv[i] = [min(a[0], b[0]), max(a[1], b[1])]
                    iv.pop(j)
                    changed = True
                    break
            if changed:
                break
    iv.sort()
    return "\n".join([str(len(iv))] + [f"{a} {b}" for a, b in iv])


def _b_islands(inp):
    t = inp.split()
    r, c = int(t[0]), int(t[1])
    g = t[2:2 + r]
    label = {}
    for i in range(r):
        for j in range(c):
            if g[i][j] == "#":
                label[(i, j)] = (i, j)
    changed = True
    while changed:                                  # repeated relabelling to the smallest neighbour label
        changed = False
        for (i, j), l in list(label.items()):
            for k in ((i + 1, j), (i - 1, j), (i, j + 1), (i, j - 1)):
                if k in label and label[k] < label[(i, j)]:
                    label[(i, j)] = label[k]
                    changed = True
    return str(len(set(label.values())))


def _b_lis(inp):
    d = list(map(int, inp.split()))
    a = d[1:1 + d[0]]
    best = [1] * len(a)
    for i in range(len(a)):
        for j in range(i):
            if a[j] < a[i]:
                best[i] = max(best[i], best[j] + 1)
    return str(max(best))


def _b_dijkstra(inp):
    d = list(map(int, inp.split()))
    n, m = d[0], d[1]
    INF = float("inf")
    dist = [INF] * (n + 1)
    dist[1] = 0
    edges = [d[2 + 3 * i: 5 + 3 * i] for i in range(m)]
    for _ in range(n):                              # Bellman-Ford
        for u, v, w in edges:
            dist[v] = min(dist[v], dist[u] + w)
            dist[u] = min(dist[u], dist[v] + w)
    return str(dist[n] if dist[n] < INF else -1)


_META = {
    "pair-sum": (["hashing", "arrays"], 10, _b_pair_sum),
    "valid-brackets": (["stack", "strings"], 10, _b_brackets),
    "max-subarray": (["dynamic programming", "arrays"], 12, _b_max_sub),
    "longest-unique": (["sliding window", "strings"], 20, _b_unique),
    "merge-intervals": (["sorting", "intervals"], 20, _b_merge),
    "count-islands": (["bfs", "grids"], 20, _b_islands),
    "lis": (["dynamic programming", "binary search"], 30, _b_lis),
    "shortest-path": (["graphs", "dijkstra"], 30, _b_dijkstra),
}
for _k, (_tags, _min, _brute) in _META.items():
    PROBLEMS[_k].update(tags=_tags, minutes=_min, brute=_brute)

from .bank import EXTRA  # noqa: E402

PROBLEMS.update(EXTRA)
LEVELS = ("Easy", "Medium", "Hard")
# stable order for listing: by difficulty, then title
PROBLEMS = dict(sorted(PROBLEMS.items(), key=lambda kv: (LEVELS.index(kv[1]["difficulty"]), kv[1]["title"])))
DUEL_POOL = {lvl: [k for k, v in PROBLEMS.items() if v["difficulty"] == lvl] for lvl in LEVELS}

for _p in PROBLEMS.values():
    _p["samples"] = [(i, _p["ref"](i)) for i, _ in _p["samples"]]


def summary(pid):
    p = PROBLEMS[pid]
    return {"id": pid, "title": p["title"], "difficulty": p["difficulty"], "tags": p["tags"], "minutes": p["minutes"]}


CACHE_DIR = None        # set by the app: generated tests are kept on disk so restarts are instant


def _fingerprint(p):
    import hashlib
    import inspect
    src = inspect.getsource(p["gen"]) + inspect.getsource(p["ref"]) + repr(p["samples"])
    return hashlib.sha256(src.encode()).hexdigest()[:16]


@lru_cache(maxsize=12)            # ~4 MB per problem: keep the busy ones in memory, the rest on disk
def tests_for(pid):
    """Samples (visible) + 12 hidden tests, deterministic per problem."""
    p = PROBLEMS[pid]
    path = None
    if CACHE_DIR:
        import json
        import os
        path = os.path.join(CACHE_DIR, f"{pid}-{_fingerprint(p)}.json")
        try:
            with open(path) as f:
                return tuple(tuple(t) for t in json.load(f))
        except (OSError, ValueError):
            pass
    tests = _generate(pid, p)
    if path:
        os.makedirs(CACHE_DIR, exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w") as f:
            json.dump(tests, f)
        os.replace(tmp, path)
    return tests


def _generate(pid, p):
    rng = random.Random(sum(map(ord, pid)) * 7919)
    tests = [(i, o, False) for i, o in p["samples"]]
    for size in ["small"] * 6 + ["medium"] * 4 + ["large"] * 2:
        inp = p["gen"](rng, size)
        tests.append((inp, p["ref"](inp), True))
    return tuple(tests)


def public(pid):
    p = PROBLEMS[pid]
    return {"id": pid, "title": p["title"], "difficulty": p["difficulty"], "tags": p["tags"], "minutes": p["minutes"],
            "statement": p["statement"],
            "input": p["input"], "output": p["output"], "constraints": p["constraints"],
            "samples": [{"input": i, "output": o} for i, o in p["samples"]], "hint_count": len(p["hints"]),
            "starters": STARTERS, "time_s": p["time_s"]}
