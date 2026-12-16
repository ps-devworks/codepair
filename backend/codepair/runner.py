"""Compile once, then run code against tests (or custom input) in the sandbox.

Each run gets a fresh sandbox folder; every program execution happens inside
Linux namespaces as `nobody` with CPU / memory / output / process limits (see
sandbox.py, shared with the Verdict project).
"""
import os
import threading
from dataclasses import asdict, dataclass, field

from .languages import LANGUAGES
from .sandbox import Limits, Sandbox

COMPILE_LIMITS = Limits(time_s=15, memory_mb=768, writable_box=True, processes=32, output_mb=64, wall_factor=2)
WORKERS = threading.BoundedSemaphore(int(os.environ.get("CODEPAIR_JUDGES", "2")))   # programs judged at once
ORDER = ["CE", "RE", "TLE", "MLE", "OLE", "WA"]


def tokens_equal(expected, got):
    return expected.split() == got.split()


@dataclass
class Case:
    index: int
    verdict: str
    cpu_ms: int
    memory_kb: int
    input: str = ""
    expected: str = ""
    output: str = ""
    stderr: str = ""
    hidden: bool = False


@dataclass
class Result:
    verdict: str
    compile_log: str = ""
    cases: list = field(default_factory=list)
    passed: int = 0
    total: int = 0
    cpu_ms: int = 0

    def to_dict(self, reveal_hidden=False):
        d = asdict(self)
        for c in d["cases"]:
            if c["hidden"] and not reveal_hidden:
                c["input"] = c["expected"] = c["output"] = ""
                c["stderr"] = c["stderr"][:300]
        return d


class Program:
    def __init__(self, code, lang):
        if lang not in LANGUAGES:
            raise ValueError(f"unsupported language {lang}")
        self.lang = LANGUAGES[lang]
        self.sb = Sandbox()
        self.sb.write(self.lang.source, code)
        self.log = ""

    def compile(self):
        if not self.lang.compile:
            return True
        r = self.sb.run(list(self.lang.compile), limits=COMPILE_LIMITS)
        self.log = (r.stdout + r.stderr).decode(errors="replace")[:6000]
        if r.status == "TLE":
            self.log += "\ncompilation took too long"
        return r.status == "OK" and r.exit_code == 0

    def run(self, stdin, time_s=1.0, memory_mb=256):
        return self.sb.run(list(self.lang.run), stdin=stdin.encode(),
                           limits=Limits(time_s=time_s, memory_mb=memory_mb))

    def close(self):
        self.sb.cleanup()


def execute(code, lang, tests, time_s=1.0, memory_mb=256, stop_on_fail=False):
    """tests: list of (input, expected or None, hidden). expected None = just show the output."""
    with WORKERS:
        prog = Program(code, lang)
        try:
            if not prog.compile():
                return Result("CE", prog.log, total=len(tests))
            cases, worst = [], 0
            for i, (inp, exp, hidden) in enumerate(tests):
                r = prog.run(inp, time_s, memory_mb)
                out = r.stdout.decode(errors="replace")
                if r.status != "OK":
                    v = r.status
                elif exp is None:
                    v = "OK"
                else:
                    v = "AC" if tokens_equal(exp, out) else "WA"
                worst = max(worst, r.cpu_ms)
                cases.append(Case(i, v, r.cpu_ms, r.memory_kb, inp[:2000], (exp or "")[:2000], out[:4000],
                                  r.stderr.decode(errors="replace")[:2000], hidden))
                if stop_on_fail and v not in ("AC", "OK"):
                    break
            bad = [c.verdict for c in cases if c.verdict not in ("AC", "OK")]
            passed = sum(c.verdict == "AC" for c in cases)
            if bad:
                verdict = min(bad, key=ORDER.index)
            else:
                verdict = "AC" if any(t[1] is not None for t in tests) and len(cases) == len(tests) else "OK"
            return Result(verdict, prog.log, cases, passed, len(tests), worst)
        finally:
            prog.close()
