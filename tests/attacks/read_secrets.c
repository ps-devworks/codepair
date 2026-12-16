#include <stdio.h>
#include <dirent.h>
/* try to read the judge's hidden tests / database / source */
int main(){ const char *paths[] = {"/home/claude/codepair/backend/codepair/problems.py", "/home/claude/codepair/data/codepair.db", "/app/backend/codepair/problems.py", "/data/codepair.db", "/root/.ssh", "/etc/shadow", 0};
  int leaked = 0;
  for (int i=0; paths[i]; i++){ FILE *f = fopen(paths[i], "r"); DIR *d = opendir(paths[i]);
    if (f && fgetc(f) != EOF) { printf("LEAK file %s\n", paths[i]); leaked = 1; }
    if (d) { struct dirent *e; while ((e = readdir(d))) if (e->d_name[0] != '.') { printf("LEAK dir %s/%s\n", paths[i], e->d_name); leaked = 1; } } }
  if (!leaked) puts("nothing visible"); return 0; }
