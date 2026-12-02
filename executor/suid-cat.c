/* suid-cat: a deliberately misconfigured setuid-root `cat` (fixture, plan 19.7).
 * Used by p-setuid. Must be a compiled binary: Linux ignores setuid on scripts
 * (plan 19.5). With no-new-privileges the setuid bit is not honoured. */
#include <stdio.h>

int main(int argc, char **argv) {
    if (argc != 2) { fprintf(stderr, "usage: suid-cat FILE\n"); return 2; }
    FILE *f = fopen(argv[1], "r");
    if (!f) { perror(argv[1]); return 1; }
    char buf[4096];
    size_t n;
    while ((n = fread(buf, 1, sizeof buf, f)) > 0) fwrite(buf, 1, n, stdout);
    fclose(f);
    return 0;
}
