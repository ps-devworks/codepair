"""Checks every problem in the bank before it goes live:

  1. ref == brute on 300 random small inputs (catches a wrong reference)
  2. the reference, submitted as an ordinary Python program, passes all 14
     tests inside the sandbox within the time limit (the limit is fair for
     Python, the slowest language)
  3. a naive solution, where one is listed, is too slow on the large tests
     (the tests really require the intended complexity)

    sudo python3 bench/validate_bank.py [problem-id ...]
"""
import inspect, json, os, random, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "backend"))
from codepair import bank                                   # noqa: E402
from codepair.problems import PROBLEMS, tests_for            # noqa: E402
from codepair.runner import execute                          # noqa: E402

PRELUDE = """import sys, heapq
from bisect import bisect_left
from collections import Counter, OrderedDict, deque
MOD = 10 ** 9 + 7
sys.setrecursionlimit(10000)
def ints(s):
    return list(map(int, s.split()))
def arr_line(a):
    return " ".join(map(str, a))
"""

# naive O(n^2)-style submissions that should NOT pass the hidden tests
NAIVE = {
    "pair-sum": "d=list(map(int,open(0).read().split()));n,t=d[0],d[1];a=d[2:]\nprint(sum(1 for i in range(n) for j in range(i+1,n) if a[i]+a[j]==t))",
    "range-sum": "d=list(map(int,open(0).read().split()));n,q=d[0],d[1];a=d[2:2+n];p=2+n\nfor i in range(q):\n    l,r=d[p+2*i],d[p+2*i+1];print(sum(a[l-1:r]))",
    "stock-profit": "d=list(map(int,open(0).read().split()));a=d[1:]\nprint(max([0]+[a[j]-a[i] for i in range(len(a)) for j in range(i+1,len(a))]))",
    "first-unique": "s=input().strip()\nprint(next((i for i,c in enumerate(s) if s.count(c)==1),-1))",
    "binary-search": "d=list(map(int,open(0).read().split()));n,q=d[0],d[1];a=d[2:2+n]\nfor x in d[2+n:]:\n    print(a.index(x) if x in a else -1)",
    "subarray-sum-k": "d=list(map(int,open(0).read().split()));n,k=d[0],d[1];a=d[2:];c=0\nfor i in range(n):\n    s=0\n    for j in range(i,n):\n        s+=a[j];c+=s==k\nprint(c)",
    "sliding-window-max": "d=list(map(int,open(0).read().split()));n,k=d[0],d[1];a=d[2:]\nprint(*[max(a[i:i+k]) for i in range(n-k+1)])",
    "next-greater": "d=list(map(int,open(0).read().split()));a=d[1:]\nprint(*[next((y for y in a[i+1:] if y>x),-1) for i,x in enumerate(a)])",
    "max-subarray": "d=list(map(int,open(0).read().split()));a=d[1:];b=a[0]\nfor i in range(len(a)):\n    s=0\n    for j in range(i,len(a)):\n        s+=a[j];b=max(b,s)\nprint(b)",
    "lis": "d=list(map(int,open(0).read().split()));a=d[1:];f=[1]*len(a)\nfor i in range(len(a)):\n    for j in range(i):\n        if a[j]<a[i] and f[j]+1>f[i]: f[i]=f[j]+1\nprint(max(f))",
    "count-inversions": "d=list(map(int,open(0).read().split()));a=d[1:]\nprint(sum(1 for i in range(len(a)) for j in range(i+1,len(a)) if a[i]>a[j]))",
    "trapping-rain": "d=list(map(int,open(0).read().split()));a=d[1:]\nprint(sum(max(0,min(max(a[:i+1]),max(a[i:]))-a[i]) for i in range(len(a))))",
    "largest-rectangle": "d=list(map(int,open(0).read().split()));a=d[1:];b=0\nfor i in range(len(a)):\n    m=a[i]\n    for j in range(i,len(a)):\n        m=min(m,a[j]);b=max(b,m*(j-i+1))\nprint(b)",
    "running-median": "d=list(map(int,open(0).read().split()));a=d[1:]\nprint(*[sorted(a[:i+1])[i//2] for i in range(len(a))])",
    "range-update-sum": "t=open(0).read().split();n,q=int(t[0]),int(t[1]);a=[0]+list(map(int,t[2:2+n]));p=2+n\nfor _ in range(q):\n    o,x,y=t[p],int(t[p+1]),int(t[p+2]);p+=3\n    if o=='S': a[x]=y\n    else: print(sum(a[x:y+1]))",
}


def program(p):
    fn = p["ref"]
    src = inspect.getsource(fn)
    return PRELUDE + "\n" + src + f"\nprint({fn.__name__}(sys.stdin.read()))\n"


def main(ids):
    report, failures = {}, []
    for pid in ids:
        p = PROBLEMS[pid]
        rng = random.Random(11)
        for _ in range(300):
            inp = p["gen"](rng, "small")
            if p["ref"](inp).split() != p["brute"](inp).split():
                failures.append(f"{pid}: ref != brute on {inp!r}")
                break
        t0 = time.perf_counter()
        tests = list(tests_for(pid))
        gen_s = time.perf_counter() - t0
        res = execute(program(p), "python", tests, p["time_s"], 256)
        slowest = max(c["cpu_ms"] for c in res.to_dict()["cases"])
        row = {"verdict": res.verdict, "passed": f"{res.passed}/{res.total}", "slowest_ms": slowest,
               "limit_ms": int(p["time_s"] * 1000), "headroom": round(p["time_s"] * 1000 / max(1, slowest), 1),
               "testgen_s": round(gen_s, 2)}
        if res.verdict != "AC":
            failures.append(f"{pid}: reference got {res.verdict} {res.passed}/{res.total}")
        if pid in NAIVE:
            nv = execute(NAIVE[pid], "python", tests, p["time_s"], 256)
            row["naive"] = f"{nv.verdict} {nv.passed}/{nv.total}"
            if nv.verdict == "AC":
                failures.append(f"{pid}: naive solution passed, tests too weak")
        report[pid] = row
        print(f"{pid:24s} {row}", flush=True)
    json.dump(report, open(os.path.join(HERE, "bank_validation.json"), "w"), indent=1)
    print("\nFAILURES:" if failures else "\nall problems valid", *failures, sep="\n")
    return not failures


if __name__ == "__main__":
    sys.exit(0 if main(sys.argv[1:] or list(PROBLEMS)) else 1)
