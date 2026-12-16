#include <stdio.h>
#include <fcntl.h>
int main(){ int n = 0; while (open("/dev/null", O_RDONLY) >= 0) n++; printf("opened %d files then refused\n", n); return 0; }
