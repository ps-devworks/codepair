#include <stdio.h>
int main(){ char b[4096]={0}; for(int f=0;f<1000;f++){ char n[64]; sprintf(n,"/tmp/f%d",f); FILE*o=fopen(n,"w"); if(!o) {puts("blocked"); return 0;} for(int i=0;i<4096;i++) if(fwrite(b,1,4096,o)<4096){puts("full");return 0;} fclose(o);} puts("wrote 16GB?!"); return 0; }
