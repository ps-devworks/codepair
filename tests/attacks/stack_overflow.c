int f(int n){ volatile char pad[1024]; pad[0] = n; return f(n + 1) + pad[0]; }
int main(){ return f(0); }
