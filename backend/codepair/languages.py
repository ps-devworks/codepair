"""Supported languages: how to compile (inside the sandbox) and how to run."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Language:
    key: str
    name: str
    source: str
    compile: tuple          # argv, or () when there is no compile step
    run: tuple
    sanitize: tuple = ()    # compile argv for the diagnostic (sanitizer) build
    debug: tuple = ()       # -O0 -g build for valgrind


C_FLAGS = ("-O2", "-std=gnu11", "-w")
CXX_FLAGS = ("-O2", "-std=gnu++17", "-w")
SAN = ("-g", "-O1", "-fno-omit-frame-pointer", "-fsanitize=address,undefined",
       "-fno-sanitize-recover=undefined", "-fsanitize=float-divide-by-zero")

LANGUAGES = {
    "c": Language("c", "C (gcc 13)", "main.c",
                  ("gcc", *C_FLAGS, "main.c", "-o", "prog", "-lm"), ("./prog",),
                  ("gcc", "-std=gnu11", "-w", *SAN, "main.c", "-o", "prog_san", "-lm"),
                  ("gcc", "-std=gnu11", "-w", "-g", "-O0", "main.c", "-o", "prog_dbg", "-lm")),
    "cpp": Language("cpp", "C++17 (g++ 13)", "main.cpp",
                    ("g++", *CXX_FLAGS, "main.cpp", "-o", "prog"), ("./prog",),
                    ("g++", "-std=gnu++17", "-w", *SAN, "main.cpp", "-o", "prog_san"),
                    ("g++", "-std=gnu++17", "-w", "-g", "-O0", "main.cpp", "-o", "prog_dbg")),
    "python": Language("python", "Python 3", "main.py",
                       ("python3", "-c", "import ast,sys; ast.parse(open('main.py').read(), 'main.py')"),
                       ("python3", "-S", "main.py")),
}
