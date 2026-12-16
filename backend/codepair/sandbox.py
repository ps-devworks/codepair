"""Process sandbox built from Linux kernel primitives (the same building blocks
as container runtimes and judges like Codeforces / DMOJ):

  * namespaces (unshare): own PID space (can't see or kill host processes), no
    network interfaces at all, private mount table, IPC and hostname
  * filesystem: the submission's folder is bind-mounted read-only at /mnt;
    the app's own directories (tests, reference solutions, database) and every
    home directory are hidden under empty tmpfs mounts; /tmp is a tiny tmpfs
  * privileges: the program runs as user `nobody` with no_new_privs and no
    capabilities
  * resource limits (setrlimit): CPU seconds, address space, file size (so a
    program can't fill the disk), open files, process count (fork bombs),
    stack, no core dumps
  * a wall-clock watchdog that kills the whole PID namespace

`run()` reports CPU time and peak memory measured by the kernel (wait4 rusage),
so `sleep`-ing programs can't hide and memory is the true resident peak.
"""
import os
import resource
import shutil
import signal
import subprocess
import tempfile
import time
from dataclasses import dataclass, field

NOBODY = 65534
BOX_MOUNT = "/mnt"
STACK_BYTES = 64 << 20
# directories made invisible inside the sandbox (app root is added at runtime)
HIDE_DIRS = ["/home", "/root", "/var", "/opt", "/srv", "/media", "/run", "/dev/shm"]
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

_SCRIPT = r"""
set -e
mount --bind "$VERDICT_BOX" "$VERDICT_MNT"
[ "$VERDICT_RW" = 1 ] || mount -o remount,bind,ro "$VERDICT_MNT"
mount -t tmpfs -o size=16m,mode=1777 tmpfs /tmp
for d in $VERDICT_HIDE; do
  if [ -d "$d" ]; then mount -t tmpfs -o size=1m,mode=755 tmpfs "$d"; fi
done
cd "$VERDICT_MNT"
unset VERDICT_BOX VERDICT_MNT VERDICT_HIDE VERDICT_RW
exec setpriv --reuid=$VERDICT_UID --regid=$VERDICT_UID --clear-groups --no-new-privs --inh-caps=-all -- "$@"
"""


@dataclass
class Limits:
    time_s: float = 1.0           # CPU time limit
    memory_mb: int = 256          # resident memory limit
    output_mb: int = 16           # max bytes written to stdout/files
    processes: int = 16           # max processes/threads for user nobody
    address_space: bool = True    # cap virtual memory (off for ASan / valgrind runs)
    wall_factor: float = 3.0      # wall clock limit = time_s * factor + 0.5s
    writable_box: bool = False    # compilers need to write the executable


@dataclass
class RunResult:
    status: str                   # OK TLE MLE OLE RE
    exit_code: int = 0
    signal: str = ""
    cpu_ms: int = 0
    wall_ms: int = 0
    memory_kb: int = 0
    stdout: bytes = b""
    stderr: bytes = b""
    notes: list = field(default_factory=list)


_HELPER = None


def helper_path():
    """Compile the tiny measuring wrapper (vrun.c) once per process."""
    global _HELPER
    if _HELPER is None or not os.path.exists(_HELPER):
        src = os.path.join(os.path.dirname(os.path.abspath(__file__)), "vrun.c")
        out = os.path.join(tempfile.gettempdir(), f"codepair-vrun-{os.getpid()}")
        subprocess.run(["gcc", "-O2", "-static", "-o", out, src], check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        _HELPER = out
    return _HELPER


def _signal_name(n):
    try:
        return signal.Signals(n).name
    except ValueError:
        return f"SIG{n}"


class Sandbox:
    """One sandbox per submission: a private working folder + run()."""

    def __init__(self, app_root=None, workdir=None):
        self.dir = tempfile.mkdtemp(prefix="codepair-", dir=workdir)
        os.chmod(self.dir, 0o755)
        self.hide = list(HIDE_DIRS) + [PROJECT_ROOT]
        if app_root:
            self.hide.append(os.path.abspath(app_root))
        self.hide = [d for d in self.hide if not os.path.abspath(self.dir).startswith(d.rstrip("/") + "/")]

    def write(self, name, data, mode=0o644):
        path = os.path.join(self.dir, name)
        with open(path, "wb") as f:
            f.write(data if isinstance(data, bytes) else data.encode())
        os.chmod(path, mode)
        return path

    def cleanup(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.cleanup()

    def run(self, cmd, stdin=b"", limits=None, env=None):
        lim = limits or Limits()
        if lim.writable_box:
            os.chmod(self.dir, 0o777)
        stdin_f = tempfile.TemporaryFile()
        stdin_f.write(stdin)
        stdin_f.seek(0)
        out_f = tempfile.TemporaryFile()
        err_f = tempfile.TemporaryFile()
        stats_f = tempfile.TemporaryFile()
        shutil.copy(helper_path(), os.path.join(self.dir, ".vrun"))
        os.chmod(os.path.join(self.dir, ".vrun"), 0o755)
        cpu = max(1, int(lim.time_s + 0.999))
        mem = lim.memory_mb * 1024 * 1024
        out_bytes = lim.output_mb * 1024 * 1024

        def preexec():
            os.setsid()
            resource.setrlimit(resource.RLIMIT_CPU, (cpu + 1, cpu + 2))
            if lim.address_space:
                # virtual memory is a bit larger than resident memory (code, guard
                # pages, interpreter arenas); the RSS check then decides MLE
                resource.setrlimit(resource.RLIMIT_AS, (int(mem * 1.25) + (64 << 20),) * 2)
            resource.setrlimit(resource.RLIMIT_FSIZE, (out_bytes, out_bytes))
            resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
            resource.setrlimit(resource.RLIMIT_NPROC, (lim.processes, lim.processes))
            resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
            stack = min(mem, STACK_BYTES)
            resource.setrlimit(resource.RLIMIT_STACK, (stack, stack))

        full_env = {"PATH": "/usr/local/bin:/usr/bin:/bin", "HOME": "/tmp", "LANG": "C.UTF-8",
                    "VERDICT_BOX": self.dir, "VERDICT_MNT": BOX_MOUNT, "VERDICT_UID": str(NOBODY),
                    "VERDICT_HIDE": " ".join(self.hide), "VERDICT_RW": "1" if lim.writable_box else "0",
                    "VERDICT_STATS_FD": str(stats_f.fileno())}
        if env:
            full_env.update(env)
        argv = ["unshare", "--pid", "--fork", "--kill-child", "--mount", "--mount-proc",
                "--net", "--ipc", "--uts", "/bin/sh", "-c", _SCRIPT, "verdict-sandbox", "./.vrun", *cmd]
        t0 = time.monotonic()
        proc = subprocess.Popen(argv, stdin=stdin_f, stdout=out_f, stderr=err_f, env=full_env,
                                preexec_fn=preexec, close_fds=True, pass_fds=(stats_f.fileno(),))
        wall_limit = lim.time_s * lim.wall_factor + 0.5
        timed_out = False
        while True:
            pid, status, ru = os.wait4(proc.pid, os.WNOHANG)
            if pid:
                break
            if time.monotonic() - t0 > wall_limit:
                timed_out = True
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                pid, status, ru = os.wait4(proc.pid, 0)
                break
            time.sleep(0.002)
        proc.returncode = 0   # stop Popen from reaping again
        wall_ms = int((time.monotonic() - t0) * 1000)
        cpu_ms = int((ru.ru_utime + ru.ru_stime) * 1000)
        mem_kb = ru.ru_maxrss
        stats_f.seek(0)
        stats = stats_f.read().split()
        stats_f.close()
        if len(stats) == 3:   # precise numbers for the submission alone
            cpu_ms = int(stats[0]) // 1000
            mem_kb = int(stats[1])
        out_f.seek(0)
        err_f.seek(0)
        stdout = out_f.read(out_bytes + 1)
        stderr = err_f.read(64 * 1024)
        for f in (stdin_f, out_f, err_f):
            f.close()
        if lim.writable_box:
            os.chmod(self.dir, 0o755)

        res = RunResult("OK", cpu_ms=cpu_ms, wall_ms=wall_ms, memory_kb=mem_kb, stdout=stdout, stderr=stderr)
        if len(stats) == 3:
            status = int(stats[2])   # the submission's own exit status
        if os.WIFSIGNALED(status):
            res.signal = _signal_name(os.WTERMSIG(status))
            res.exit_code = -os.WTERMSIG(status)
        else:
            res.exit_code = os.WEXITSTATUS(status)
        if b"setpriv:" in stderr[:200] or b"mount:" in stderr[:200]:
            raise RuntimeError("sandbox setup failed: " + stderr[:300].decode(errors="replace"))

        mem_limit_kb = lim.memory_mb * 1024
        oom_hint = any(s in stderr for s in (b"MemoryError", b"bad_alloc", b"Cannot allocate memory",
                                             b"out of memory"))
        stack_kb = min(lim.memory_mb << 20, STACK_BYTES) // 1024
        if timed_out or res.signal == "SIGXCPU" or cpu_ms > lim.time_s * 1000:
            res.status = "TLE"
            if timed_out and cpu_ms < lim.time_s * 1000:
                res.notes.append("wall-clock limit: the program was blocked, sleeping or spawning processes instead of computing")
        elif res.signal == "SIGXFSZ" or len(stdout) >= out_bytes:
            res.status = "OLE"
        elif res.signal == "SIGSEGV" and mem_kb >= 0.9 * stack_kb and mem_kb < mem_limit_kb:
            res.status = "RE"
            res.notes.append("stack overflow: recursion too deep or infinite")
        elif mem_kb > mem_limit_kb or (oom_hint and res.exit_code != 0) or \
                (res.exit_code != 0 and mem_kb > 0.9 * mem_limit_kb):
            res.status = "MLE"
        elif res.exit_code != 0:
            res.status = "RE"
        return res
