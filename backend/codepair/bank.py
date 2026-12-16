"""The extended problem bank (33 problems on top of the original 8).

Every problem has:
  ref    the trusted, efficient reference solution (input text -> output text)
  brute  an obviously-correct slow solution; tests check ref == brute on
         hundreds of small random inputs, so a bug in a reference is caught
         before it can mark a correct submission wrong
  gen    gen(rng, size) -> input text, size in small / medium / large; large
         inputs are sized so only the intended complexity passes in time
"""
import heapq
from bisect import bisect_left
from collections import Counter, OrderedDict, deque
from itertools import combinations

MOD = 10 ** 9 + 7


def ints(s):
    return list(map(int, s.split()))


def n_for(rng, size, small=8, medium=300, large=200_000):
    return {"small": rng.randint(1, small), "medium": rng.randint(small + 1, medium), "large": large}[size]


def arr_line(a):
    return " ".join(map(str, a))


# ====================================================================== EASY
def second_largest(inp):
    d = ints(inp)
    v = sorted(set(d[1:1 + d[0]]))
    return str(v[-2]) if len(v) > 1 else "NONE"


def second_largest_brute(inp):
    d = ints(inp)
    a = d[1:1 + d[0]]
    m = max(a)
    rest = [x for x in a if x != m]
    return str(max(rest)) if rest else "NONE"


def g_second_largest(rng, size):
    n = n_for(rng, size)
    hi = 5 if size == "small" else 10 ** 9
    a = [rng.randint(-hi, hi) for _ in range(n)]
    if rng.random() < 0.15:
        a = [a[0]] * n
    return f"{n}\n{arr_line(a)}\n"


def range_sum(inp):
    d = ints(inp)
    n, q = d[0], d[1]
    pre = [0]
    for x in d[2:2 + n]:
        pre.append(pre[-1] + x)
    out, p = [], 2 + n
    for _ in range(q):
        l, r = d[p], d[p + 1]
        p += 2
        out.append(pre[r] - pre[l - 1])
    return "\n".join(map(str, out))


def range_sum_brute(inp):
    d = ints(inp)
    n, q = d[0], d[1]
    a = d[2:2 + n]
    qs = d[2 + n:]
    return "\n".join(str(sum(a[qs[2 * i] - 1:qs[2 * i + 1]])) for i in range(q))


def g_range_sum(rng, size):
    n = n_for(rng, size)
    q = n_for(rng, size)
    a = [rng.randint(-10 ** 9, 10 ** 9) for _ in range(n)]
    qs = []
    for _ in range(q):
        l = rng.randint(1, n)
        qs.append(f"{l} {rng.randint(l, n)}")
    return f"{n} {q}\n{arr_line(a)}\n" + "\n".join(qs) + "\n"


def anagram(inp):
    s, t = (inp.split() + ["", ""])[:2]
    return "YES" if Counter(s) == Counter(t) else "NO"


def anagram_brute(inp):
    s, t = (inp.split() + ["", ""])[:2]
    return "YES" if sorted(s) == sorted(t) else "NO"


def g_anagram(rng, size):
    n = n_for(rng, size)
    alpha = "abcdefghijklmnopqrstuvwxyz"[:rng.choice([2, 4, 26])]
    s = [rng.choice(alpha) for _ in range(n)]
    t = s[:]
    rng.shuffle(t)
    r = rng.random()
    if r < 0.3:
        t[rng.randrange(n)] = rng.choice(alpha)
    elif r < 0.4:
        t.append(rng.choice(alpha))
    return "".join(s) + "\n" + "".join(t) + "\n"


def majority(inp):
    d = ints(inp)
    n, a = d[0], d[1:1 + d[0]]
    cand, cnt = None, 0
    for x in a:
        if cnt == 0:
            cand = x
        cnt += 1 if x == cand else -1
    return str(cand) if a.count(cand) * 2 > n else "-1"


def majority_brute(inp):
    d = ints(inp)
    n, a = d[0], d[1:1 + d[0]]
    for x in set(a):
        if a.count(x) * 2 > n:
            return str(x)
    return "-1"


def g_majority(rng, size):
    n = n_for(rng, size)
    hi = 3 if size == "small" else 10 ** 9
    a = [rng.randint(0, hi) for _ in range(n)]
    if rng.random() < 0.6:
        m = rng.randint(0, hi)
        k = n // 2 + (1 if rng.random() < 0.8 else 0)
        for i in rng.sample(range(n), k):
            a[i] = m
    return f"{n}\n{arr_line(a)}\n"


def rotate(inp):
    d = ints(inp)
    n, k = d[0], d[1] % d[0]
    a = d[2:2 + n]
    return arr_line(a[n - k:] + a[:n - k])


def rotate_brute(inp):
    d = ints(inp)
    n, k = d[0], d[1]
    a = d[2:2 + n]
    for _ in range(k % n):
        a = [a[-1]] + a[:-1]
    return arr_line(a)


def g_rotate(rng, size):
    n = n_for(rng, size)
    k = rng.randint(0, 20) if size == "small" else rng.randint(0, 10 ** 9)
    return f"{n} {k}\n{arr_line(rng.randint(-1000, 1000) for _ in range(n))}\n"


def palindrome(inp):
    s = [c.lower() for c in inp if c.isascii() and c.isalnum()]
    return "YES" if s == s[::-1] else "NO"


def palindrome_brute(inp):
    s = "".join(c.lower() for c in inp if c.isascii() and c.isalnum())
    return "YES" if all(s[i] == s[len(s) - 1 - i] for i in range(len(s))) else "NO"


def g_palindrome(rng, size):
    n = n_for(rng, size)
    half = [rng.choice("abcAB12") for _ in range(max(1, n // 2))]
    core = half + ([rng.choice("xy")] if rng.random() < 0.5 else []) + [c.swapcase() if rng.random() < 0.3 else c for c in reversed(half)]
    if rng.random() < 0.4:
        core[rng.randrange(len(core))] = rng.choice("abz9")
    out = []
    for c in core:
        out.append(c)
        if rng.random() < 0.2:
            out.append(rng.choice(" ,.!?"))
    return "".join(out).strip() or "a"


def missing(inp):
    d = ints(inp)
    n = d[0]
    return str(n * (n + 1) // 2 - sum(d[1:1 + n]))


def missing_brute(inp):
    d = ints(inp)
    s = set(d[1:1 + d[0]])
    return str(next(i for i in range(d[0] + 1) if i not in s))


def g_missing(rng, size):
    n = n_for(rng, size)
    a = list(range(n + 1))
    a.pop(rng.randrange(n + 1))
    rng.shuffle(a)
    return f"{n}\n{arr_line(a)}\n"


def stock(inp):
    d = ints(inp)
    lo, best = None, 0
    for p in d[1:1 + d[0]]:
        if lo is not None:
            best = max(best, p - lo)
        lo = p if lo is None else min(lo, p)
    return str(best)


def stock_brute(inp):
    d = ints(inp)
    a = d[1:1 + d[0]]
    return str(max([0] + [a[j] - a[i] for i in range(len(a)) for j in range(i + 1, len(a))]))


def g_stock(rng, size):
    n = n_for(rng, size)
    a = [rng.randint(1, 10 ** 4) for _ in range(n)]
    if rng.random() < 0.2:
        a.sort(reverse=True)
    return f"{n}\n{arr_line(a)}\n"


def first_unique(inp):
    s = inp.strip()
    c = Counter(s)
    return str(next((i for i, ch in enumerate(s) if c[ch] == 1), -1))


def first_unique_brute(inp):
    s = inp.strip()
    for i, ch in enumerate(s):
        if s.count(ch) == 1:
            return str(i)
    return "-1"


def g_first_unique(rng, size):
    n = n_for(rng, size)
    alpha = "abcdefghijklmnopqrstuvwxyz"[:rng.choice([3, 10, 26])]
    s = [rng.choice(alpha) for _ in range(n)]
    if size == "large" and rng.random() < 0.5:
        s = s + s
        s.insert(rng.randrange(len(s)), "z" if "z" not in alpha else "a")
    return "".join(s) + "\n"


def first_index(inp):
    d = ints(inp)
    n, q = d[0], d[1]
    a = d[2:2 + n]
    out = []
    for x in d[2 + n:2 + n + q]:
        i = bisect_left(a, x)
        out.append(i if i < n and a[i] == x else -1)
    return "\n".join(map(str, out))


def first_index_brute(inp):
    d = ints(inp)
    n, q = d[0], d[1]
    a = d[2:2 + n]
    return "\n".join(str(a.index(x) if x in a else -1) for x in d[2 + n:2 + n + q])


def g_first_index(rng, size):
    n = n_for(rng, size)
    q = n_for(rng, size)
    hi = 10 if size == "small" else 10 ** 9 if rng.random() < 0.5 else n
    a = sorted(rng.randint(0, hi) for _ in range(n))
    qs = [rng.choice(a) if rng.random() < 0.6 else rng.randint(0, hi) for _ in range(q)]
    return f"{n} {q}\n{arr_line(a)}\n{arr_line(qs)}\n"


def merge_sorted(inp):
    d = ints(inp)
    n, m = d[0], d[1]
    a, b = d[2:2 + n], d[2 + n:2 + n + m]
    i = j = 0
    out = []
    while i < n and j < m:
        if a[i] <= b[j]:
            out.append(a[i]); i += 1
        else:
            out.append(b[j]); j += 1
    return arr_line(out + a[i:] + b[j:])


def merge_sorted_brute(inp):
    d = ints(inp)
    n, m = d[0], d[1]
    return arr_line(sorted(d[2:2 + n + m]))


def g_merge_sorted(rng, size):
    n, m = n_for(rng, size), n_for(rng, size)
    hi = 10 if size == "small" else 10 ** 9
    a = sorted(rng.randint(-hi, hi) for _ in range(n))
    b = sorted(rng.randint(-hi, hi) for _ in range(m))
    return f"{n} {m}\n{arr_line(a)}\n{arr_line(b)}\n"


# ====================================================================== MEDIUM
def subarray_k(inp):
    d = ints(inp)
    n, k = d[0], d[1]
    seen, pre, cnt = {0: 1}, 0, 0
    for x in d[2:2 + n]:
        pre += x
        cnt += seen.get(pre - k, 0)
        seen[pre] = seen.get(pre, 0) + 1
    return str(cnt)


def subarray_k_brute(inp):
    d = ints(inp)
    n, k = d[0], d[1]
    a = d[2:2 + n]
    return str(sum(1 for i in range(n) for j in range(i, n) if sum(a[i:j + 1]) == k))


def g_subarray_k(rng, size):
    n = n_for(rng, size)
    hi = 3 if size != "large" else 10
    a = [rng.randint(-hi, hi) for _ in range(n)]
    i = rng.randrange(n)
    k = sum(a[i:rng.randint(i + 1, n)]) if rng.random() < 0.8 else rng.randint(-5, 5)
    return f"{n} {k}\n{arr_line(a)}\n"


def top_k(inp):
    d = ints(inp)
    n, k = d[0], d[1]
    c = Counter(d[2:2 + n])
    return arr_line(v for v, _ in sorted(c.items(), key=lambda t: (-t[1], t[0]))[:k])


def top_k_brute(inp):
    d = ints(inp)
    n, k = d[0], d[1]
    a = d[2:2 + n]
    vals = sorted(set(a))
    out = []
    for _ in range(k):
        best = max(vals, key=lambda v: (a.count(v), -v))
        out.append(best)
        vals.remove(best)
    return arr_line(out)


def g_top_k(rng, size):
    n = n_for(rng, size)
    hi = 5 if size == "small" else rng.choice([50, 10 ** 9 if size == "large" else 1000])
    a = [rng.randint(-hi, hi) for _ in range(n)]
    k = rng.randint(1, len(set(a)))
    return f"{n} {k}\n{arr_line(a)}\n"


def anagram_groups(inp):
    d = inp.split()
    c = Counter("".join(sorted(w)) for w in d[1:1 + int(d[0])])
    return f"{len(c)} {max(c.values())}"


def anagram_groups_brute(inp):
    d = inp.split()
    words = d[1:1 + int(d[0])]
    groups = []
    for w in words:
        for g in groups:
            if sorted(g[0]) == sorted(w):
                g.append(w)
                break
        else:
            groups.append([w])
    return f"{len(groups)} {max(map(len, groups))}"


def g_anagram_groups(rng, size):
    n = n_for(rng, size, medium=300, large=100_000)
    L = rng.randint(1, 4) if size == "small" else rng.randint(3, 10)
    alpha = "abcde" if size == "small" else "abcdefghijklmnopqrstuvwxyz"
    base = ["".join(rng.choice(alpha) for _ in range(L)) for _ in range(max(1, n // rng.choice([1, 3, 10])))]
    words = []
    for _ in range(n):
        w = list(rng.choice(base))
        rng.shuffle(w)
        words.append("".join(w))
    return f"{n}\n" + "\n".join(words) + "\n"


def window_max(inp):
    d = ints(inp)
    n, k = d[0], d[1]
    a = d[2:2 + n]
    dq, out = deque(), []
    for i, x in enumerate(a):
        while dq and a[dq[-1]] <= x:
            dq.pop()
        dq.append(i)
        if dq[0] <= i - k:
            dq.popleft()
        if i >= k - 1:
            out.append(a[dq[0]])
    return arr_line(out)


def window_max_brute(inp):
    d = ints(inp)
    n, k = d[0], d[1]
    a = d[2:2 + n]
    return arr_line(max(a[i:i + k]) for i in range(n - k + 1))


def g_window_max(rng, size):
    n = n_for(rng, size)
    k = rng.randint(1, n) if size != "large" else rng.choice([1000, n // 2])
    a = [rng.randint(-10 ** 4, 10 ** 4) for _ in range(n)]
    if size == "large" and rng.random() < 0.5:
        a.sort(reverse=True)
    return f"{n} {k}\n{arr_line(a)}\n"


def coin_change(inp):
    d = ints(inp)
    n, amt = d[0], d[1]
    coins = d[2:2 + n]
    INF = amt + 1
    dp = [0] + [INF] * amt
    for c in coins:
        for v in range(c, amt + 1):
            if dp[v - c] + 1 < dp[v]:
                dp[v] = dp[v - c] + 1
    return str(dp[amt] if dp[amt] <= amt else -1)


def coin_change_brute(inp):
    d = ints(inp)
    n, amt = d[0], d[1]
    coins = d[2:2 + n]
    seen, frontier, steps = {0}, [0], 0
    while frontier:
        if amt in seen:
            return str(steps)
        steps += 1
        nxt = []
        for v in frontier:
            for c in coins:
                if v + c <= amt and v + c not in seen:
                    seen.add(v + c)
                    nxt.append(v + c)
        frontier = nxt
    return str(steps if amt in seen else -1)


def g_coin_change(rng, size):
    n = rng.randint(1, 4) if size == "small" else rng.randint(3, 20)
    amt = {"small": rng.randint(0, 30), "medium": rng.randint(30, 2000), "large": 10_000}[size]
    coins = sorted(set(rng.randint(2 if rng.random() < 0.4 else 1, 60 if size != "small" else 12) for _ in range(n)))
    return f"{len(coins)} {amt}\n{arr_line(coins)}\n"


def grid_paths(inp):
    t = inp.split()
    r, c = int(t[0]), int(t[1])
    g = t[2:2 + r]
    row = [0] * c
    for i in range(r):
        gi = g[i]
        for j in range(c):
            if gi[j] == "#":
                row[j] = 0
            elif i == 0 and j == 0:
                row[j] = 1
            elif j:
                row[j] = (row[j] + row[j - 1]) % MOD
    return str(row[c - 1])


def grid_paths_brute(inp):
    t = inp.split()
    r, c = int(t[0]), int(t[1])
    g = t[2:2 + r]

    def go(i, j):
        if i >= r or j >= c or g[i][j] == "#":
            return 0
        if (i, j) == (r - 1, c - 1):
            return 1
        return go(i + 1, j) + go(i, j + 1)
    return str(go(0, 0) % MOD)


def g_grid_paths(rng, size):
    r, c = {"small": (rng.randint(1, 5), rng.randint(1, 5)), "medium": (rng.randint(6, 60), rng.randint(6, 60)),
            "large": (1000, 1000)}[size]
    p = rng.choice([0.0, 0.1, 0.25])
    rows = ["".join("#" if rng.random() < p else "." for _ in range(c)) for _ in range(r)]
    return f"{r} {c}\n" + "\n".join(rows) + "\n"


def next_greater(inp):
    d = ints(inp)
    n, a = d[0], d[1:1 + d[0]]
    out, st = [-1] * n, []
    for i, x in enumerate(a):
        while st and a[st[-1]] < x:
            out[st.pop()] = x
        st.append(i)
    return arr_line(out)


def next_greater_brute(inp):
    d = ints(inp)
    a = d[1:1 + d[0]]
    return arr_line(next((y for y in a[i + 1:] if y > x), -1) for i, x in enumerate(a))


def g_next_greater(rng, size):
    n = n_for(rng, size)
    a = [rng.randint(0, 10 if size == "small" else 10 ** 9) for _ in range(n)]
    if size == "large" and rng.random() < 0.5:
        a.sort(reverse=True)
    return f"{n}\n{arr_line(a)}\n"


def rotting(inp):
    t = inp.split()
    r, c = int(t[0]), int(t[1])
    g = [list(x) for x in t[2:2 + r]]
    q, fresh = deque(), 0
    for i in range(r):
        for j in range(c):
            if g[i][j] == "x":
                q.append((i, j, 0))
            elif g[i][j] == "o":
                fresh += 1
    best = 0
    while q:
        i, j, m = q.popleft()
        best = max(best, m)
        for a, b in ((i + 1, j), (i - 1, j), (i, j + 1), (i, j - 1)):
            if 0 <= a < r and 0 <= b < c and g[a][b] == "o":
                g[a][b] = "x"
                fresh -= 1
                q.append((a, b, m + 1))
    return str(best if fresh == 0 else -1)


def rotting_brute(inp):
    t = inp.split()
    r, c = int(t[0]), int(t[1])
    g = [list(x) for x in t[2:2 + r]]
    m = 0
    while True:
        new = [(i, j) for i in range(r) for j in range(c) if g[i][j] == "o" and any(
            0 <= a < r and 0 <= b < c and g[a][b] == "x" for a, b in ((i + 1, j), (i - 1, j), (i, j + 1), (i, j - 1)))]
        if not new:
            break
        for i, j in new:
            g[i][j] = "x"
        m += 1
    return str(-1 if any("o" in row for row in g) else m)


def g_rotting(rng, size):
    r, c = {"small": (rng.randint(1, 5), rng.randint(1, 5)), "medium": (rng.randint(6, 50), rng.randint(6, 50)),
            "large": (700, 700)}[size]
    pe, px = rng.choice([(0.05, 0.01), (0.2, 0.05), (0.0, 0.001)])
    rows = ["".join("." if (x := rng.random()) < pe else "x" if x < pe + px else "o" for _ in range(c)) for _ in range(r)]
    return f"{r} {c}\n" + "\n".join(rows) + "\n"


def course_order(inp):
    d = ints(inp)
    n, m = d[0], d[1]
    adj = [[] for _ in range(n + 1)]
    indeg = [0] * (n + 1)
    for i in range(m):
        a, b = d[2 + 2 * i], d[3 + 2 * i]
        adj[a].append(b)
        indeg[b] += 1
    h = [v for v in range(1, n + 1) if indeg[v] == 0]
    heapq.heapify(h)
    out = []
    while h:
        v = heapq.heappop(h)
        out.append(v)
        for w in adj[v]:
            indeg[w] -= 1
            if indeg[w] == 0:
                heapq.heappush(h, w)
    return arr_line(out) if len(out) == n else "IMPOSSIBLE"


def course_order_brute(inp):
    d = ints(inp)
    n, m = d[0], d[1]
    edges = [(d[2 + 2 * i], d[3 + 2 * i]) for i in range(m)]
    done, out = set(), []
    while len(out) < n:
        ready = [v for v in range(1, n + 1) if v not in done and all(a in done for a, b in edges if b == v)]
        if not ready:
            return "IMPOSSIBLE"
        done.add(ready[0])
        out.append(ready[0])
    return arr_line(out)


def g_course_order(rng, size):
    n = n_for(rng, size, small=6, medium=200, large=100_000)
    m = {"small": rng.randint(0, 8), "medium": rng.randint(n // 2, 3 * n), "large": 200_000}[size]
    perm = list(range(1, n + 1))
    rng.shuffle(perm)
    edges = []
    for _ in range(m):
        i, j = sorted(rng.sample(range(n), 2)) if n > 1 else (0, 0)
        if i != j:
            edges.append((perm[i], perm[j]))
    if edges and rng.random() < 0.3:
        a, b = rng.choice(edges)
        edges.append((b, a))
    return f"{n} {len(edges)}\n" + "\n".join(f"{a} {b}" for a, b in edges) + "\n"


def edit_distance(inp):
    t = inp.split("\n")
    a, b = t[0].strip(), t[1].strip()
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i] + [0] * len(b)
        for j, cb in enumerate(b, 1):
            cur[j] = prev[j - 1] if ca == cb else 1 + min(prev[j - 1], prev[j], cur[j - 1])
        prev = cur
    return str(prev[-1])


def edit_distance_brute(inp):
    t = inp.split("\n")
    a, b = t[0].strip(), t[1].strip()

    def go(i, j):
        if i == len(a):
            return len(b) - j
        if j == len(b):
            return len(a) - i
        if a[i] == b[j]:
            return go(i + 1, j + 1)
        return 1 + min(go(i + 1, j + 1), go(i + 1, j), go(i, j + 1))
    return str(go(0, 0))


def g_edit_distance(rng, size):
    L = {"small": rng.randint(1, 6), "medium": rng.randint(10, 200), "large": 1000}[size]
    alpha = "ab" if size == "small" else "abcdefghij"
    a = [rng.choice(alpha) for _ in range(L)]
    b = a[:]
    for _ in range(rng.randint(0, max(1, L // 3))):
        k = rng.random()
        if k < 0.33 and b:
            b.pop(rng.randrange(len(b)))
        elif k < 0.66:
            b.insert(rng.randint(0, len(b)), rng.choice(alpha))
        elif b:
            b[rng.randrange(len(b))] = rng.choice(alpha)
    b = b or [rng.choice(alpha)]
    return "".join(a) + "\n" + "".join(b) + "\n"


def robber(inp):
    d = ints(inp)
    take, skip = 0, 0
    for x in d[1:1 + d[0]]:
        take, skip = skip + x, max(take, skip)
    return str(max(take, skip))


def robber_brute(inp):
    d = ints(inp)
    a = d[1:1 + d[0]]
    best = 0
    for mask in range(1 << len(a)):
        if mask & (mask >> 1) == 0:
            best = max(best, sum(a[i] for i in range(len(a)) if mask >> i & 1))
    return str(best)


def g_robber(rng, size):
    n = n_for(rng, size, small=12)
    return f"{n}\n{arr_line(rng.randint(0, 10 ** 4) for _ in range(n))}\n"


def dsu_queries(inp):
    t = inp.split()
    n, q = int(t[0]), int(t[1])
    parent = list(range(n + 1))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    out, p = [], 2
    for _ in range(q):
        op, a, b = t[p], int(t[p + 1]), int(t[p + 2])
        p += 3
        ra, rb = find(a), find(b)
        if op == "U":
            parent[ra] = rb
        else:
            out.append("YES" if ra == rb else "NO")
    return "\n".join(out)


def dsu_queries_brute(inp):
    t = inp.split()
    n, q = int(t[0]), int(t[1])
    adj = {i: set() for i in range(1, n + 1)}
    out, p = [], 2
    for _ in range(q):
        op, a, b = t[p], int(t[p + 1]), int(t[p + 2])
        p += 3
        if op == "U":
            adj[a].add(b); adj[b].add(a)
        else:
            seen, st = {a}, [a]
            while st:
                for w in adj[st.pop()]:
                    if w not in seen:
                        seen.add(w); st.append(w)
            out.append("YES" if b in seen else "NO")
    return "\n".join(out)


def g_dsu_queries(rng, size):
    n = n_for(rng, size, small=6)
    q = n_for(rng, size)
    lines = []
    for i in range(q):
        op = "U" if rng.random() < 0.5 else "Q"
        lines.append(f"{op} {rng.randint(1, n)} {rng.randint(1, n)}")
    if not any(x[0] == "Q" for x in lines):
        lines.append(f"Q 1 {n}")
    return f"{n} {len(lines)}\n" + "\n".join(lines) + "\n"


def meeting_rooms(inp):
    d = ints(inp)
    n = d[0]
    ev = []
    for i in range(n):
        ev.append((d[1 + 2 * i], 1))
        ev.append((d[2 + 2 * i], -1))
    ev.sort(key=lambda e: (e[0], e[1]))
    cur = best = 0
    for _, k in ev:
        cur += k
        best = max(best, cur)
    return str(best)


def meeting_rooms_brute(inp):
    d = ints(inp)
    iv = [(d[1 + 2 * i], d[2 + 2 * i]) for i in range(d[0])]
    pts = {s for s, _ in iv}
    return str(max(sum(1 for s, e in iv if s <= t < e) for t in pts))


def g_meeting_rooms(rng, size):
    n = n_for(rng, size, large=100_000)
    hi = 20 if size == "small" else 10 ** 9
    iv = []
    for _ in range(n):
        s = rng.randint(0, hi - 1)
        iv.append((s, rng.randint(s + 1, min(hi, s + max(2, hi // max(2, n // 4))))))
    return f"{n}\n" + "\n".join(f"{s} {e}" for s, e in iv) + "\n"


def longest_run(inp):
    d = ints(inp)
    s = set(d[1:1 + d[0]])
    best = 0
    for x in s:
        if x - 1 not in s:
            y = x
            while y + 1 in s:
                y += 1
            best = max(best, y - x + 1)
    return str(best)


def longest_run_brute(inp):
    d = ints(inp)
    v = sorted(set(d[1:1 + d[0]]))
    best = cur = 1
    for i in range(1, len(v)):
        cur = cur + 1 if v[i] == v[i - 1] + 1 else 1
        best = max(best, cur)
    return str(best)


def g_longest_run(rng, size):
    n = n_for(rng, size)
    hi = 10 if size == "small" else rng.choice([n, 10 ** 9])
    a = [rng.randint(-hi, hi) for _ in range(n)]
    if size == "large" and rng.random() < 0.5:
        a = list(range(n))
        rng.shuffle(a)
    return f"{n}\n{arr_line(a)}\n"


# ====================================================================== HARD
def rain(inp):
    d = ints(inp)
    a = d[1:1 + d[0]]
    l, r = 0, len(a) - 1
    lm = rm = water = 0
    while l < r:
        if a[l] < a[r]:
            lm = max(lm, a[l]); water += lm - a[l]; l += 1
        else:
            rm = max(rm, a[r]); water += rm - a[r]; r -= 1
    return str(water)


def rain_brute(inp):
    d = ints(inp)
    a = d[1:1 + d[0]]
    return str(sum(max(0, min(max(a[:i + 1]), max(a[i:])) - a[i]) for i in range(len(a))))


def g_rain(rng, size):
    n = n_for(rng, size)
    a = [rng.randint(0, 5 if size == "small" else 10 ** 4) for _ in range(n)]
    return f"{n}\n{arr_line(a)}\n"


def histogram(inp):
    d = ints(inp)
    a = d[1:1 + d[0]] + [0]
    st, best = [], 0
    for i, h in enumerate(a):
        start = i
        while st and st[-1][1] >= h:
            j, hh = st.pop()
            best = max(best, hh * (i - j))
            start = j
        st.append((start, h))
    return str(best)


def histogram_brute(inp):
    d = ints(inp)
    a = d[1:1 + d[0]]
    best = 0
    for i in range(len(a)):
        m = a[i]
        for j in range(i, len(a)):
            m = min(m, a[j])
            best = max(best, m * (j - i + 1))
    return str(best)


def g_histogram(rng, size):
    n = n_for(rng, size)
    a = [rng.randint(0, 6 if size == "small" else 10 ** 9) for _ in range(n)]
    if size == "large" and rng.random() < 0.5:
        a.sort()
    return f"{n}\n{arr_line(a)}\n"


def running_median(inp):
    d = ints(inp)
    lo, hi, out = [], [], []          # lo: max-heap (negated), hi: min-heap
    for x in d[1:1 + d[0]]:
        if lo and x > -lo[0]:
            heapq.heappush(hi, x)
        else:
            heapq.heappush(lo, -x)
        if len(lo) > len(hi) + 1:
            heapq.heappush(hi, -heapq.heappop(lo))
        elif len(hi) > len(lo):
            heapq.heappush(lo, -heapq.heappop(hi))
        out.append(-lo[0])
    return arr_line(out)


def running_median_brute(inp):
    d = ints(inp)
    a = d[1:1 + d[0]]
    return arr_line(sorted(a[:i + 1])[i // 2] for i in range(len(a)))


def g_running_median(rng, size):
    n = n_for(rng, size)
    a = [rng.randint(-10 if size == "small" else -10 ** 9, 10 if size == "small" else 10 ** 9) for _ in range(n)]
    return f"{n}\n{arr_line(a)}\n"


def mst(inp):
    d = ints(inp)
    n, m = d[0], d[1]
    edges = sorted((d[4 + 3 * i], d[2 + 3 * i], d[3 + 3 * i]) for i in range(m))
    parent = list(range(n + 1))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    total, used = 0, 0
    for w, u, v in edges:
        ru, rv = find(u), find(v)
        if ru != rv:
            parent[ru] = rv
            total += w
            used += 1
    return str(total if used == n - 1 else -1)


def mst_brute(inp):
    d = ints(inp)
    n, m = d[0], d[1]
    edges = [(d[2 + 3 * i], d[3 + 3 * i], d[4 + 3 * i]) for i in range(m)]
    best = None
    for combo in combinations(edges, n - 1):
        parent = list(range(n + 1))

        def find(x):
            while parent[x] != x:
                x = parent[x]
            return x
        ok = True
        for u, v, _ in combo:
            ru, rv = find(u), find(v)
            if ru == rv:
                ok = False
                break
            parent[ru] = rv
        if ok:
            w = sum(e[2] for e in combo)
            best = w if best is None else min(best, w)
    return str(best if best is not None else -1) if n > 1 else "0"


def g_mst(rng, size):
    n = {"small": rng.randint(1, 5), "medium": rng.randint(10, 200), "large": 100_000}[size]
    m = {"small": rng.randint(0, 7), "medium": rng.randint(n - 1, 4 * n), "large": 200_000}[size]
    edges = []
    if size != "small" or rng.random() < 0.7:
        for i in range(2, n + 1):
            edges.append((rng.randint(1, i - 1), i, rng.randint(1, 10 ** 4)))
    while len(edges) < m:
        edges.append((rng.randint(1, n), rng.randint(1, n), rng.randint(1, 10 ** 4)))
    if size == "small":
        edges = edges[:m]
    rng.shuffle(edges)
    return f"{n} {len(edges)}\n" + "\n".join(f"{u} {v} {w}" for u, v, w in edges) + "\n"


def fenwick(inp):
    t = inp.split()
    n, q = int(t[0]), int(t[1])
    a = [0] + [int(x) for x in t[2:2 + n]]
    tree = [0] * (n + 1)
    for i in range(1, n + 1):
        tree[i] += a[i]
        j = i + (i & -i)
        if j <= n:
            tree[j] += tree[i]

    def pref(i):
        s = 0
        while i:
            s += tree[i]
            i -= i & -i
        return s
    out, p = [], 2 + n
    for _ in range(q):
        op, x, y = t[p], int(t[p + 1]), int(t[p + 2])
        p += 3
        if op == "S":
            delta, a[x] = y - a[x], y
            while x <= n:
                tree[x] += delta
                x += x & -x
        else:
            out.append(pref(y) - pref(x - 1))
    return "\n".join(map(str, out))


def fenwick_brute(inp):
    t = inp.split()
    n, q = int(t[0]), int(t[1])
    a = [0] + [int(x) for x in t[2:2 + n]]
    out, p = [], 2 + n
    for _ in range(q):
        op, x, y = t[p], int(t[p + 1]), int(t[p + 2])
        p += 3
        if op == "S":
            a[x] = y
        else:
            out.append(sum(a[x:y + 1]))
    return "\n".join(map(str, out))


def g_fenwick(rng, size):
    n = n_for(rng, size, large=100_000)
    q = n_for(rng, size, large=100_000)
    a = [rng.randint(-10 ** 9, 10 ** 9) for _ in range(n)]
    lines = []
    for _ in range(q):
        if rng.random() < 0.5:
            lines.append(f"S {rng.randint(1, n)} {rng.randint(-10 ** 9, 10 ** 9)}")
        else:
            l = rng.randint(1, n)
            lines.append(f"Q {l} {rng.randint(l, n)}")
    lines.append(f"Q 1 {n}")
    return f"{n} {len(lines)}\n{arr_line(a)}\n" + "\n".join(lines) + "\n"


def inversions(inp):
    d = ints(inp)
    a = d[1:1 + d[0]]

    def sort(xs):
        if len(xs) <= 1:
            return xs, 0
        mid = len(xs) // 2
        l, cl = sort(xs[:mid])
        r, cr = sort(xs[mid:])
        out, i, j, c = [], 0, 0, cl + cr
        while i < len(l) and j < len(r):
            if l[i] <= r[j]:
                out.append(l[i]); i += 1
            else:
                out.append(r[j]); j += 1
                c += len(l) - i
        out += l[i:]
        out += r[j:]
        return out, c
    return str(sort(a)[1])


def inversions_brute(inp):
    d = ints(inp)
    a = d[1:1 + d[0]]
    return str(sum(1 for i in range(len(a)) for j in range(i + 1, len(a)) if a[i] > a[j]))


def g_inversions(rng, size):
    n = n_for(rng, size, large=100_000)
    a = [rng.randint(1, 5 if size == "small" else 10 ** 9) for _ in range(n)]
    if size == "large" and rng.random() < 0.5:
        a.sort(reverse=True)
    return f"{n}\n{arr_line(a)}\n"


def lru(inp):
    t = inp.split()
    cap, q = int(t[0]), int(t[1])
    cache, out, p = OrderedDict(), [], 2
    for _ in range(q):
        if t[p] == "GET":
            k = t[p + 1]
            p += 2
            if k in cache:
                cache.move_to_end(k)
                out.append(cache[k])
            else:
                out.append("-1")
        else:
            k, v = t[p + 1], t[p + 2]
            p += 3
            cache[k] = v
            cache.move_to_end(k)
            if len(cache) > cap:
                cache.popitem(last=False)
    return "\n".join(out)


def lru_brute(inp):
    t = inp.split()
    cap, q = int(t[0]), int(t[1])
    items, out, p = [], [], 2          # list of [key, value], most recent last
    for _ in range(q):
        if t[p] == "GET":
            k = t[p + 1]
            p += 2
            hit = [it for it in items if it[0] == k]
            if hit:
                items.remove(hit[0]); items.append(hit[0])
                out.append(hit[0][1])
            else:
                out.append("-1")
        else:
            k, v = t[p + 1], t[p + 2]
            p += 3
            items = [it for it in items if it[0] != k] + [[k, v]]
            if len(items) > cap:
                items.pop(0)
    return "\n".join(out)


def g_lru(rng, size):
    cap = rng.randint(1, 3) if size == "small" else rng.choice([1, 10, 1000, 50_000])
    q = n_for(rng, size, small=12)
    keys = rng.randint(2, 6) if size == "small" else rng.choice([20, 2000, 100_000])
    lines = []
    for _ in range(q):
        if rng.random() < 0.5:
            lines.append(f"GET {rng.randint(1, keys)}")
        else:
            lines.append(f"PUT {rng.randint(1, keys)} {rng.randint(0, 10 ** 9)}")
    if not any(x.startswith("GET") for x in lines):
        lines.append("GET 1")
    return f"{cap} {len(lines)}\n" + "\n".join(lines) + "\n"


def word_break(inp):
    t = inp.split()
    s, m = t[0], int(t[1])
    words = set(t[2:2 + m])
    L = max(map(len, words))
    ways = [1] + [0] * len(s)
    for i in range(1, len(s) + 1):
        tot = 0
        for k in range(max(0, i - L), i):
            if ways[k] and s[k:i] in words:
                tot += ways[k]
        ways[i] = tot % MOD
    return str(ways[-1])


def word_break_brute(inp):
    t = inp.split()
    s, m = t[0], int(t[1])
    words = set(t[2:2 + m])

    def go(i):
        if i == len(s):
            return 1
        return sum(go(j) for j in range(i + 1, len(s) + 1) if s[i:j] in words)
    return str(go(0) % MOD)


def g_word_break(rng, size):
    alpha = "ab" if size != "medium" else "abc"
    m = rng.randint(1, 5) if size == "small" else rng.randint(5, 200)
    maxlen = 3 if size == "small" else 12
    words = sorted({"".join(rng.choice(alpha) for _ in range(rng.randint(1, maxlen))) for _ in range(m)})
    n = {"small": rng.randint(1, 12), "medium": rng.randint(50, 500), "large": 100_000}[size]
    parts, cur = [], 0
    while cur < n:
        w = rng.choice(words)
        parts.append(w)
        cur += len(w)
    s = "".join(parts)[:n] if rng.random() < 0.3 else "".join(parts)
    return f"{s}\n{len(words)}\n" + "\n".join(words) + "\n"


# ====================================================================== metadata
def P(title, difficulty, tags, minutes, ref, brute, gen, statement, input, output, constraints, samples, hints, time_s=2.0):
    return dict(title=title, difficulty=difficulty, tags=tags, minutes=minutes, ref=ref, brute=brute, gen=gen,
                statement=statement, input=input, output=output, constraints=constraints,
                samples=[(s, None) for s in samples], hints=hints, time_s=time_s)


EXTRA = {
    # ------------------------------------------------------------ easy
    "second-largest": P(
        "Second Largest", "Easy", ["arrays"], 8, second_largest, second_largest_brute, g_second_largest,
        "Print the second largest **distinct** value in the array, or `NONE` if every value is the same.",
        "First line: `n`. Second line: `n` integers.", "The value or `NONE`.", "1 ≤ n ≤ 200 000 · |a[i]| ≤ 10⁹",
        ["5\n3 9 9 4 1\n", "3\n7 7 7\n"],
        ["Sorting works but costs O(n log n). Can you do one pass?",
         "Track the largest and second largest values seen so far.",
         "Ignore a value equal to the current largest; otherwise update best/second carefully. Print NONE if second was never set."]),
    "range-sum": P(
        "Range Sum Queries", "Easy", ["prefix sums"], 10, range_sum, range_sum_brute, g_range_sum,
        "Answer `q` queries: the sum of `a[l..r]` (1-indexed, inclusive).",
        "First line: `n q`. Second line: `n` integers. Then `q` lines `l r`.", "One sum per line.",
        "1 ≤ n, q ≤ 200 000 · |a[i]| ≤ 10⁹ (sums need 64 bits)",
        ["5 3\n1 2 3 4 5\n1 5\n2 3\n4 4\n", "1 1\n-7\n1 1\n"],
        ["Summing each range directly is O(n·q): up to 4·10¹⁰ steps.",
         "Precompute something once so every query is O(1).",
         "pre[i] = a[1] + … + a[i]; the answer is pre[r] − pre[l−1]."]),
    "anagram-check": P(
        "Anagram Check", "Easy", ["strings", "hashing"], 6, anagram, anagram_brute, g_anagram,
        "Are the two strings anagrams of each other (same letters, same counts)? Print `YES` or `NO`.",
        "Two lines, one lowercase string each.", "`YES` or `NO`.", "1 ≤ length ≤ 200 000",
        ["listen\nsilent\n", "abc\nabd\n"],
        ["Different lengths can't be anagrams.", "Count how often each letter appears.",
         "26 counters: +1 for the first string, −1 for the second; all must end at 0."]),
    "majority-element": P(
        "Majority Element", "Easy", ["arrays", "voting"], 10, majority, majority_brute, g_majority,
        "Print the value that appears **more than n/2 times**, or `-1` if there is none.",
        "First line: `n`. Second line: `n` integers.", "The value or `-1`.", "1 ≤ n ≤ 200 000 · 0 ≤ a[i] ≤ 10⁹",
        ["7\n2 2 1 1 2 2 3\n", "4\n1 2 1 2\n"],
        ["A hash map of counts works in O(n) time and O(n) memory.",
         "Boyer–Moore voting finds the only possible candidate with O(1) memory.",
         "Pair off different values: the majority survives. Then count the candidate once more to confirm."]),
    "rotate-array": P(
        "Rotate Array", "Easy", ["arrays"], 8, rotate, rotate_brute, g_rotate,
        "Rotate the array to the right by `k` steps and print it.",
        "First line: `n k`. Second line: `n` integers.", "The rotated array.", "1 ≤ n ≤ 200 000 · 0 ≤ k ≤ 10⁹",
        ["5 2\n1 2 3 4 5\n", "3 4\n7 8 9\n"],
        ["Rotating one step at a time is O(n·k), and k can be 10⁹.",
         "Rotating by n changes nothing, so only k mod n matters.",
         "The answer is the last k mod n elements followed by the rest."]),
    "valid-palindrome": P(
        "Valid Palindrome", "Easy", ["strings", "two pointers"], 6, palindrome, palindrome_brute, g_palindrome,
        "Ignoring case and every character that isn't a letter or digit, does the line read the same both ways?",
        "One line of text.", "`YES` or `NO`.", "1 ≤ length ≤ 200 000",
        ["A man, a plan, a canal: Panama\n", "race a car\n"],
        ["Clean the string first, or skip unwanted characters as you go.",
         "Two pointers: one from each end.",
         "Move each pointer past non-alphanumerics, compare lowercase characters, then step inwards."]),
    "missing-number": P(
        "Missing Number", "Easy", ["math"], 5, missing, missing_brute, g_missing,
        "The array holds `n` distinct numbers from `0..n`, so exactly one is missing. Find it.",
        "First line: `n`. Second line: `n` integers.", "The missing number.", "1 ≤ n ≤ 200 000",
        ["3\n3 0 1\n", "1\n0\n"],
        ["You know what the full set 0..n adds up to.", "0 + 1 + … + n = n(n+1)/2.",
         "Subtract the array's sum from that total (or XOR everything)."]),
    "stock-profit": P(
        "Best Time to Buy and Sell", "Easy", ["arrays", "greedy"], 8, stock, stock_brute, g_stock,
        "Prices for `n` days. Buy once, then sell once on a **later** day. Print the maximum profit (0 if you can't make any).",
        "First line: `n`. Second line: `n` prices.", "The maximum profit.", "1 ≤ n ≤ 200 000 · 1 ≤ price ≤ 10⁴",
        ["6\n7 1 5 3 6 4\n", "4\n7 6 4 3\n"],
        ["Trying every buy/sell pair is O(n²).", "For a sell day, the best buy day is the cheapest day before it.",
         "Walk once, keeping the minimum price so far; best = max(best, price − min)."]),
    "first-unique": P(
        "First Unique Character", "Easy", ["strings", "hashing"], 6, first_unique, first_unique_brute, g_first_unique,
        "Print the 0-based index of the first character that appears exactly once, or `-1`.",
        "One lowercase string.", "The index or `-1`.", "1 ≤ length ≤ 400 001",
        ["leetcode\n", "aabb\n"],
        ["Calling count() for each character is O(n²).", "Count every character in one pass first.",
         "Second pass: return the first index whose count is 1."]),
    "binary-search": P(
        "First Occurrence", "Easy", ["binary search"], 10, first_index, first_index_brute, g_first_index,
        "A sorted array and `q` queries. For each query `x`, print the 0-based index of the **first** `x`, or `-1`.",
        "First line: `n q`. Second line: `n` sorted integers. Third line: `q` queries.", "One answer per line.",
        "1 ≤ n, q ≤ 200 000 · 0 ≤ values ≤ 10⁹",
        ["6 3\n1 2 2 2 5 9\n2 9 3\n", "1 1\n4\n4\n"],
        ["A linear scan per query is O(n·q).", "The array is sorted: halve the range each step.",
         "Find the leftmost position with a[i] ≥ x (lower bound), then check a[i] == x."]),
    "merge-sorted": P(
        "Merge Two Sorted Arrays", "Easy", ["two pointers"], 8, merge_sorted, merge_sorted_brute, g_merge_sorted,
        "Merge two sorted arrays into one sorted array.",
        "First line: `n m`. Then a line of `n` sorted integers and a line of `m` sorted integers.", "The merged array.",
        "1 ≤ n, m ≤ 200 000 · |values| ≤ 10⁹",
        ["3 3\n1 4 7\n2 3 9\n", "1 2\n5\n1 5\n"],
        ["Both inputs are already sorted, so you don't need a full sort.", "Look at the front of each array.",
         "Two pointers: always take the smaller front element; append whatever is left at the end."]),
    # ------------------------------------------------------------ medium
    "subarray-sum-k": P(
        "Subarray Sum Equals K", "Medium", ["prefix sums", "hashing"], 15, subarray_k, subarray_k_brute, g_subarray_k,
        "Count the contiguous subarrays whose sum is exactly `k`. Values can be negative.",
        "First line: `n k`. Second line: `n` integers.", "The count.", "1 ≤ n ≤ 200 000 · |a[i]| ≤ 10",
        ["3 2\n1 1 1\n", "5 0\n1 -1 1 -1 0\n"],
        ["Negatives rule out a sliding window. Think prefix sums.",
         "sum(a[i..j]) = pre[j] − pre[i−1], so you want earlier prefixes equal to pre[j] − k.",
         "Keep a map prefix → how many times seen, starting with {0: 1}."]),
    "top-k-frequent": P(
        "Top K Frequent", "Medium", ["hashing", "sorting"], 15, top_k, top_k_brute, g_top_k,
        "Print the `k` most frequent values, most frequent first; break ties by the smaller value.",
        "First line: `n k`. Second line: `n` integers.", "`k` values on one line.",
        "1 ≤ n ≤ 200 000 · k ≤ number of distinct values",
        ["6 2\n1 1 1 2 2 3\n", "5 3\n4 4 5 5 6\n"],
        ["Count first.", "Then order the distinct values by (−count, value).",
         "Sorting the distinct values is O(d log d); a heap of size k or bucket sort also works."]),
    "anagram-groups": P(
        "Group Anagrams", "Medium", ["hashing", "strings"], 15, anagram_groups, anagram_groups_brute, g_anagram_groups,
        "Group the words that are anagrams of each other. Print the number of groups and the size of the largest group.",
        "First line: `n`. Then `n` lowercase words.", "Two numbers: `groups largest`.", "1 ≤ n ≤ 100 000 · word length ≤ 10",
        ["6\neat\ntea\ntan\nate\nnat\nbat\n", "1\na\n"],
        ["Comparing every pair is O(n²).", "Anagrams share a canonical form.",
         "Use the sorted letters (or the letter counts) as a hash-map key."]),
    "sliding-window-max": P(
        "Sliding Window Maximum", "Medium", ["deque", "monotonic"], 20, window_max, window_max_brute, g_window_max,
        "Print the maximum of every window of `k` consecutive elements.",
        "First line: `n k`. Second line: `n` integers.", "`n − k + 1` values on one line.", "1 ≤ k ≤ n ≤ 200 000",
        ["8 3\n1 3 -1 -3 5 3 6 7\n", "1 1\n5\n"],
        ["max() of every window is O(n·k).", "An element smaller than a newer one can never be a window max again.",
         "Keep a deque of indices with decreasing values; drop the front once it leaves the window."]),
    "coin-change": P(
        "Coin Change", "Medium", ["dynamic programming"], 20, coin_change, coin_change_brute, g_coin_change,
        "Using unlimited coins of the given values, what is the fewest number of coins that make exactly `amount`? Print `-1` if impossible.",
        "First line: `n amount`. Second line: `n` coin values.", "The fewest coins or `-1`.",
        "1 ≤ n ≤ 20 · 0 ≤ amount ≤ 10 000 · 1 ≤ coin ≤ 60",
        ["3 11\n1 2 5\n", "1 3\n2\n"],
        ["Greedy (largest coin first) fails, e.g. coins 1 3 4 and amount 6.",
         "dp[v] = fewest coins for value v.", "dp[0] = 0; dp[v] = 1 + min(dp[v − c]) over coins c ≤ v."],
        time_s=3.0),
    "grid-paths": P(
        "Grid Paths", "Medium", ["dynamic programming", "grids"], 20, grid_paths, grid_paths_brute, g_grid_paths,
        "Moving only right or down, count the paths from the top-left to the bottom-right cell that avoid `#`. Print it modulo 1 000 000 007.",
        "First line: `r c`. Then `r` lines of `c` characters (`.` or `#`).", "The count mod 1 000 000 007.",
        "1 ≤ r, c ≤ 1000",
        ["3 3\n...\n.#.\n...\n", "2 2\n.#\n#.\n"],
        ["Recursion explores exponentially many paths.", "Paths into a cell = paths into the cell above + the cell to its left.",
         "Fill row by row; a single array of length c is enough. Blocked cells (including the start) are 0."],
        time_s=3.0),
    "next-greater": P(
        "Next Greater Element", "Medium", ["stack", "monotonic"], 15, next_greater, next_greater_brute, g_next_greater,
        "For each element, print the first value to its right that is strictly greater, or `-1`.",
        "First line: `n`. Second line: `n` integers.", "`n` values on one line.", "1 ≤ n ≤ 200 000",
        ["4\n2 1 2 4\n", "3\n3 2 1\n"],
        ["Scanning right from every element is O(n²) on a decreasing array.",
         "Elements still waiting for their answer form a decreasing sequence.",
         "Keep a stack of indices; each new value pops (and answers) every smaller value on top."]),
    "rotting-oranges": P(
        "Rotting Oranges", "Medium", ["bfs", "grids"], 20, rotting, rotting_brute, g_rotting,
        "Each minute, rotten oranges `x` rot their fresh neighbours `o` (up, down, left, right); `.` is empty. "
        "How many minutes until no fresh orange is left? Print `-1` if that never happens.",
        "First line: `r c`. Then `r` lines of `c` characters.", "Minutes or `-1`.", "1 ≤ r, c ≤ 700",
        ["3 3\nxoo\noo.\n.oo\n", "1 3\nx.o\n"],
        ["Simulating minute by minute rescans the grid each time: O((rc)²).",
         "This is a shortest-distance question from many starting cells at once.",
         "Multi-source BFS: put every rotten orange in the queue at minute 0."],
        time_s=3.0),
    "course-order": P(
        "Course Order", "Medium", ["graphs", "topological sort"], 20, course_order, course_order_brute, g_course_order,
        "`n` courses and `m` rules `a b` (take `a` before `b`). Print an order that respects every rule, choosing the smallest available course each time "
        "(the lexicographically smallest order), or `IMPOSSIBLE` if the rules have a cycle.",
        "First line: `n m`. Then `m` lines `a b`.", "The order or `IMPOSSIBLE`.", "1 ≤ n ≤ 100 000 · 0 ≤ m ≤ 200 000",
        ["4 3\n1 2\n3 2\n2 4\n", "2 2\n1 2\n2 1\n"],
        ["A course is available when all its prerequisites are done (in-degree 0).",
         "Kahn's algorithm, but you must always pick the smallest available course.",
         "Use a min-heap for available courses; if fewer than n get taken, there's a cycle."]),
    "edit-distance": P(
        "Edit Distance", "Medium", ["dynamic programming", "strings"], 25, edit_distance, edit_distance_brute, g_edit_distance,
        "The fewest insertions, deletions and replacements of single characters that turn the first string into the second.",
        "Two lines, one lowercase string each.", "The distance.", "1 ≤ lengths ≤ 1000",
        ["horse\nros\n", "abc\nabc\n"],
        ["Look at the last characters of both strings.",
         "dp[i][j] = distance between the first i chars of A and the first j chars of B.",
         "Equal chars: dp[i−1][j−1]. Otherwise 1 + min(replace, delete, insert). Keep two rows."],
        time_s=3.0),
    "house-robber": P(
        "House Robber", "Medium", ["dynamic programming"], 12, robber, robber_brute, g_robber,
        "Pick values from the array, never two **adjacent** ones, to make the largest total.",
        "First line: `n`. Second line: `n` non-negative integers.", "The largest total.", "1 ≤ n ≤ 200 000 · 0 ≤ a[i] ≤ 10⁴",
        ["4\n1 2 3 1\n", "5\n2 7 9 3 1\n"],
        ["Trying every subset is 2ⁿ.", "At each house you either take it (and skipped the previous) or skip it.",
         "take = skip_prev + a[i]; skip = max(take_prev, skip_prev)."]),
    "connectivity-queries": P(
        "Connectivity Queries", "Medium", ["union-find", "graphs"], 20, dsu_queries, dsu_queries_brute, g_dsu_queries,
        "Start with `n` separate nodes. Process `q` operations: `U a b` connects `a` and `b`; `Q a b` asks whether they are connected (`YES`/`NO`).",
        "First line: `n q`. Then `q` lines.", "One answer per `Q`, each on its own line.", "1 ≤ n, q ≤ 200 000",
        ["4 5\nQ 1 2\nU 1 2\nU 2 3\nQ 1 3\nQ 1 4\n", "1 1\nQ 1 1\n"],
        ["A graph search per query is too slow.", "You only ever merge groups: union-find (disjoint sets).",
         "Each node points to a parent; the root names the group. Use path compression."]),
    "meeting-rooms": P(
        "Meeting Rooms", "Medium", ["sorting", "sweep line"], 15, meeting_rooms, meeting_rooms_brute, g_meeting_rooms,
        "Meetings run from `s` to `e` (a meeting ending at `t` frees its room for one starting at `t`). How many rooms are needed?",
        "First line: `n`. Then `n` lines `s e`.", "The number of rooms.", "1 ≤ n ≤ 100 000 · 0 ≤ s < e ≤ 10⁹",
        ["3\n0 30\n5 10\n15 20\n", "2\n1 5\n5 9\n"],
        ["The answer is the most meetings running at the same moment.",
         "Turn each meeting into a start event (+1) and an end event (−1).",
         "Sort events by time, ends before starts at equal times, and track the running total."]),
    "longest-consecutive": P(
        "Longest Consecutive Run", "Medium", ["hashing"], 15, longest_run, longest_run_brute, g_longest_run,
        "Find the length of the longest run of consecutive integers (like 4 5 6 7) that all appear in the array, in any order.",
        "First line: `n`. Second line: `n` integers.", "The length.", "1 ≤ n ≤ 200 000 · |a[i]| ≤ 10⁹",
        ["6\n100 4 200 1 3 2\n", "3\n5 5 5\n"],
        ["Sorting gives O(n log n). O(n) is possible.", "Put everything in a set.",
         "Only start counting from x when x − 1 is not in the set; then walk x + 1, x + 2, …"]),
    # ------------------------------------------------------------ hard
    "trapping-rain": P(
        "Trapping Rain Water", "Hard", ["two pointers", "arrays"], 25, rain, rain_brute, g_rain,
        "Bars of the given heights stand side by side (width 1). How much rain water is trapped between them?",
        "First line: `n`. Second line: `n` heights.", "The trapped water.", "1 ≤ n ≤ 200 000 · 0 ≤ h ≤ 10⁴",
        ["12\n0 1 0 2 1 0 1 3 2 1 2 1\n", "3\n3 0 3\n"],
        ["Water above bar i = min(tallest on the left, tallest on the right) − h[i].",
         "Precomputing left and right maxima gives O(n) time and memory.",
         "Two pointers: move the side with the lower wall; its water is decided by its own running max."]),
    "largest-rectangle": P(
        "Largest Rectangle in Histogram", "Hard", ["stack", "monotonic"], 30, histogram, histogram_brute, g_histogram,
        "Find the area of the largest rectangle that fits under the histogram (bars of width 1).",
        "First line: `n`. Second line: `n` heights.", "The area.", "1 ≤ n ≤ 200 000 · 0 ≤ h ≤ 10⁹ (64-bit area)",
        ["6\n2 1 5 6 2 3\n", "2\n4 4\n"],
        ["For each bar, the best rectangle of exactly its height stretches until a shorter bar on each side.",
         "Finding those boundaries naively is O(n²).",
         "Keep a stack of increasing heights; when a shorter bar arrives, pop and compute each popped bar's rectangle."]),
    "running-median": P(
        "Running Median", "Hard", ["heaps"], 25, running_median, running_median_brute, g_running_median,
        "Numbers arrive one at a time. After each one, print the median so far (for an even count, the **lower** of the two middle values).",
        "First line: `n`. Second line: `n` integers.", "`n` medians on one line.", "1 ≤ n ≤ 200 000 · |a[i]| ≤ 10⁹",
        ["5\n5 15 1 3 8\n", "2\n2 1\n"],
        ["Re-sorting after each number is O(n² log n).", "Split the numbers into a lower half and an upper half.",
         "A max-heap for the lower half and a min-heap for the upper; rebalance so sizes differ by at most 1."]),
    "minimum-spanning-tree": P(
        "Minimum Spanning Tree", "Hard", ["graphs", "union-find", "greedy"], 30, mst, mst_brute, g_mst,
        "Connect all `n` nodes using edges from the list with the smallest total weight. Print that weight, or `-1` if the graph can't be connected.",
        "First line: `n m`. Then `m` lines `u v w`.", "The total weight or `-1`.",
        "1 ≤ n ≤ 100 000 · 0 ≤ m ≤ 200 000 · 1 ≤ w ≤ 10⁴",
        ["4 5\n1 2 1\n2 3 4\n1 3 3\n3 4 2\n2 4 5\n", "3 1\n1 2 7\n"],
        ["Greedy works: the cheapest edge that doesn't form a cycle is always safe (Kruskal).",
         "Sort edges by weight.", "Use union-find to skip edges whose ends are already connected; you need exactly n − 1 edges."]),
    "range-update-sum": P(
        "Point Update, Range Sum", "Hard", ["fenwick tree", "segment tree"], 30, fenwick, fenwick_brute, g_fenwick,
        "Process `q` operations on the array: `S i v` sets `a[i] = v`; `Q l r` prints `a[l] + … + a[r]` (1-indexed).",
        "First line: `n q`. Second line: `n` integers. Then `q` lines.", "One sum per `Q`, each on its own line.",
        "1 ≤ n, q ≤ 100 000 · |values| ≤ 10⁹ (64-bit sums)",
        ["5 4\n1 2 3 4 5\nQ 1 5\nS 3 10\nQ 2 4\nQ 3 3\n", "1 2\n4\nS 1 -4\nQ 1 1\n"],
        ["Prefix sums break as soon as values change.", "You need O(log n) for both updates and queries.",
         "A Fenwick tree (binary indexed tree) or a segment tree: update with the change v − a[i]."],
        time_s=3.0),
    "count-inversions": P(
        "Count Inversions", "Hard", ["divide and conquer", "sorting"], 30, inversions, inversions_brute, g_inversions,
        "Count the pairs `i < j` with `a[i] > a[j]`.",
        "First line: `n`. Second line: `n` integers.", "The count (64-bit).", "1 ≤ n ≤ 100 000 · 1 ≤ a[i] ≤ 10⁹",
        ["5\n2 4 1 3 5\n", "3\n3 2 1\n"],
        ["Checking all pairs is O(n²) = 10¹⁰ here.", "Merge sort compares elements across the two halves anyway.",
         "When you take from the right half, every remaining element of the left half forms an inversion with it."],
        time_s=3.0),
    "lru-cache": P(
        "LRU Cache", "Hard", ["design", "hashing", "linked list"], 30, lru, lru_brute, g_lru,
        "Simulate a cache of capacity `cap`. `PUT k v` stores a value (and counts as a use); `GET k` prints the value (and counts as a use) or `-1`. "
        "When a `PUT` overflows the cache, evict the **least recently used** key.",
        "First line: `cap q`. Then `q` lines.", "One line per `GET`.", "1 ≤ cap ≤ 100 000 · 1 ≤ q ≤ 200 000",
        ["2 7\nPUT 1 10\nPUT 2 20\nGET 1\nPUT 3 30\nGET 2\nGET 3\nGET 1\n", "1 3\nPUT 5 1\nPUT 5 2\nGET 5\n"],
        ["Scanning a list to find the oldest key is O(cap) per operation.",
         "You need O(1) lookup and O(1) 'move to most recent'.",
         "A hash map from key to a node in a doubly linked list ordered by use (or an ordered dict)."]),
    "word-break-count": P(
        "Word Break Count", "Hard", ["dynamic programming", "strings"], 30, word_break, word_break_brute, g_word_break,
        "In how many ways can the string be split into dictionary words (each word usable any number of times)? Print the count modulo 1 000 000 007.",
        "First line: the string. Second line: `m`. Then `m` words.", "The count mod 1 000 000 007.",
        "1 ≤ length ≤ 100 000 · 1 ≤ m ≤ 200 · word length ≤ 12",
        ["catsanddog\n5\ncat\ncats\nand\nsand\ndog\n", "aaa\n2\na\naa\n"],
        ["Recursion branches at every word boundary: exponential.",
         "ways[i] = number of ways to split the first i characters.",
         "ways[i] = Σ ways[i − len(w)] for words w that end exactly at i. Only look back up to the longest word."],
        time_s=3.0),
}
