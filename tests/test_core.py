"""Sandbox containment, CRDT replay exactness, plagiarism detection, insights, Elo."""
import os, random, re
import pytest
from codepair.runner import Program, execute
from codepair.crdt import Doc
from codepair import plagiarism as P, insights as I
from codepair.problems import PROBLEMS, tests_for as cases_for

HERE = os.path.dirname(os.path.abspath(__file__))


def attack(name):
    lang = "python" if name.endswith(".py") else "c"
    p = Program(open(os.path.join(HERE, "attacks", name)).read(), lang)
    try:
        if not p.compile():
            return "CE", ""
        r = p.run("", 1.0, 256)
        return r.status, r.stdout.decode(errors="replace")
    finally:
        p.close()


@pytest.mark.parametrize("name, status, must_not_contain", [
    ("network.c", "OK", "CONNECTED"), ("python_internet.py", "OK", "CONNECTED"),
    ("read_secrets.c", "OK", "LEAK"), ("privilege_escalation.c", "OK", "YES"),
    ("delete_files.py", "OK", "/"), ("fd_exhaustion.c", "OK", "-"),
    ("memory_bomb.c", "MLE", ""), ("output_flood.c", "OLE", "-"), ("infinite_loop.c", "TLE", ""),
    ("stack_overflow.c", "RE", ""), ("compile_bomb.c", "CE", ""), ("fork_bomb.c", "TLE", ""),
    ("disk_filler.c", "OK", "wrote"),
])
def test_attack_is_contained(name, status, must_not_contain):
    st, out = attack(name)
    assert st == status
    if must_not_contain:
        assert must_not_contain not in out.replace("deleted: nothing", "")


def test_problem_bank_is_consistent():
    for pid, p in PROBLEMS.items():
        ts = cases_for(pid)
        assert len(ts) == 14 and all(o.strip() for _, o, _ in ts)
        assert [t[2] for t in ts[:2]] == [False, False] and all(t[2] for t in ts[2:])


def test_c_and_cpp_solutions_judge_correctly():
    c = "#include <stdio.h>\nint main(){int n;scanf(\"%d\",&n);long long b=-1e18,c=0;for(int i=0;i<n;i++){long long x;scanf(\"%lld\",&x);c=c+x>x?c+x:x;if(c>b)b=c;}printf(\"%lld\\n\",b);}"
    cpp = "#include <bits/stdc++.h>\nint main(){int n;std::cin>>n;long long b=LLONG_MIN,c=0;while(n--){long long x;std::cin>>x;c=std::max(x,c+x);b=std::max(b,c);}std::cout<<b<<\"\\n\";}"
    for code, lang in ((c, "c"), (cpp, "cpp")):
        r = execute(code, lang, list(cases_for("max-subarray")))
        assert r.verdict == "AC" and r.passed == 14


def test_replay_rebuilds_every_intermediate_state():
    rng = random.Random(3)
    a, b = Doc("u1.a"), Doc("u2.b")
    log, states = [], []
    for step in range(400):
        d = rng.choice([a, b])
        n = d.visible_len()
        ops = d.local_insert(rng.randint(0, n), rng.choice(["x", "for i in range(n):\n", "    "])) if rng.random() < 0.7 or not n \
            else d.local_delete(rng.randrange(n), rng.randint(1, 3))
        other = b if d is a else a
        for op in ops:
            other.apply(op)
        log += ops
        states.append((len(log), a.text()))
    for k, text in states[::37]:
        r = Doc("replay")
        for op in log[:k]:
            r.apply(op)
        assert r.text() == text


BRACKETS = "s = input().strip()\nstack = []\npairs = {')': '(', ']': '[', '}': '{'}\nok = True\nfor ch in s:\n    if ch in '([{':\n        stack.append(ch)\n    elif not stack or stack.pop() != pairs[ch]:\n        ok = False\n        break\nprint('YES' if ok and not stack else 'NO')\n"
OTHER = "import sys\nline = sys.stdin.readline().strip()\nopening, closing = '([{', ')]}'\nbuf = []\nvalid = True\nfor c in line:\n    k = opening.find(c)\n    if k >= 0:\n        buf.append(k)\n    else:\n        j = closing.index(c)\n        if buf and buf[-1] == j:\n            buf.pop()\n        else:\n            valid = False\n            break\nif buf:\n    valid = False\nprint('YES' if valid else 'NO')\n"


def test_similarity_sees_through_disguises():
    disguised = "# totally original\n" + re.sub(r"\bstack\b", "st", re.sub(r"\bpairs\b", "closer", re.sub(r"\bok\b", "fine", BRACKETS))).replace("\n", "\n\n")
    assert P.similarity(BRACKETS, disguised)[0] >= 0.9
    assert P.similarity(BRACKETS, OTHER)[0] < 0.45
    rep = P.report([{"id": 1, "user": "a", "code": BRACKETS}, {"id": 2, "user": "b", "code": disguised},
                    {"id": 3, "user": "c", "code": OTHER}], threshold=0.45)
    assert [(p["a"], p["b"]) for p in rep] == [(1, 2)] and rep[0]["ranges"]


def test_insights_find_pauses_pastes_and_first_pass():
    ops = [{"ts": 100 + i * 0.3, "t": "ins", "site": "u2.a"} for i in range(30)]
    ops += [{"ts": 200 + i * 0.001, "t": "ins", "site": "u2.a"} for i in range(80)]      # pasted at 200s
    runs = [{"ts": 150, "kind": "run", "verdict": "WA", "passed": 1, "total": 2},
            {"ts": 260, "kind": "submit", "verdict": "AC", "passed": 14, "total": 14}]
    ins = I.analyse(ops, runs, 90, 300, "u2.")
    assert ins["first_keystroke_s"] == 10 and ins["first_run_s"] == 60 and ins["first_pass_s"] == 170
    assert ins["pastes"] == [{"at_s": 110, "chars": 80}]
    assert ins["pauses"] and ins["pauses"][0]["length_s"] >= 45


def test_elo():
    a, b = I.elo(1200, 1200, 1.0, 0, 0)
    assert a == 1220 and b == 1180
    a2, _ = I.elo(1600, 1200, 1.0, 50, 0)                # an expected win moves little
    assert a2 - 1600 < 3
