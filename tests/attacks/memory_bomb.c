#include <stdlib.h>
#include <string.h>
int main(){ for(;;){ char *p = malloc(1<<24); if(!p) return 3; memset(p, 7, 1<<24); } }
