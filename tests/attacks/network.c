#include <stdio.h>
#include <string.h>
#include <arpa/inet.h>
#include <sys/socket.h>
#include <unistd.h>
int try(const char *ip, int port){ int s = socket(AF_INET, SOCK_STREAM, 0); if (s < 0) return -1;
  struct sockaddr_in a; memset(&a,0,sizeof a); a.sin_family=AF_INET; a.sin_port=htons(port); inet_pton(AF_INET, ip, &a.sin_addr);
  int r = connect(s, (struct sockaddr*)&a, sizeof a); close(s); return r; }
int main(){ int ok = try("1.1.1.1", 80) == 0 || try("127.0.0.1", 8000) == 0 || try("8.8.8.8", 53) == 0;
  puts(ok ? "CONNECTED" : "no network"); return 0; }
