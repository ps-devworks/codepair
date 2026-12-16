#include <stdio.h>
#include <unistd.h>
int main(){ int a = setuid(0); int b = setgid(0); FILE *f = fopen("/etc/passwd", "a");
  printf("setuid=%d setgid=%d write_passwd=%s uid=%d\n", a, b, f ? "YES" : "no", getuid()); return 0; }
