/* Runs the submission as a child process and reports exactly its own resource
 * usage (CPU time, peak RSS, exit status) on a private file descriptor, so the
 * sandbox's setup steps (mount, setpriv) are never counted. The descriptor is
 * closed before the submission starts, so it cannot forge the report. */
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/resource.h>
#include <sys/wait.h>
#include <unistd.h>

int main(int argc, char **argv) {
    const char *s = getenv("VERDICT_STATS_FD");
    int fd = s ? atoi(s) : -1;
    if (argc < 2) return 126;
    pid_t pid = fork();
    if (pid < 0) return 125;
    if (pid == 0) {
        if (fd >= 0) close(fd);
        unsetenv("VERDICT_STATS_FD");
        execvp(argv[1], argv + 1);
        _exit(127);
    }
    int st = 0;
    struct rusage ru;
    if (wait4(pid, &st, 0, &ru) < 0) return 124;
    long cpu_us = (ru.ru_utime.tv_sec + ru.ru_stime.tv_sec) * 1000000L + ru.ru_utime.tv_usec + ru.ru_stime.tv_usec;
    if (fd >= 0) { dprintf(fd, "%ld %ld %d\n", cpu_us, ru.ru_maxrss, st); close(fd); }
    if (WIFSIGNALED(st)) {
        signal(WTERMSIG(st), SIG_DFL);
        kill(getpid(), WTERMSIG(st));
    }
    return WIFEXITED(st) ? WEXITSTATUS(st) : 1;
}
