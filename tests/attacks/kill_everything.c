#include <signal.h>
#include <stdio.h>
#include <unistd.h>
int main(){ int r1 = kill(-1, SIGKILL); int r2 = kill(getppid(), SIGKILL); int r3 = kill(1, SIGKILL);
  printf("kill(-1)=%d parent=%d init=%d\n", r1, r2, r3); return 0; }
