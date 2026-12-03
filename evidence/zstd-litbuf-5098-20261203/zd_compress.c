/* zd_compress.c - one zstd frame of a whole file at a given level, content size in the header (ZSTD-LITBUF-5098 frames).
 * Usage: zd_compress <in> <out> <level> */
#include "zstd.h"
#include <stdio.h>
#include <stdlib.h>
int main(int argc, char** argv) {
  if (argc < 4) return 2;
  FILE* f = fopen(argv[1], "rb"); if (!f) return 2; fseek(f, 0, SEEK_END); size_t n = (size_t)ftell(f); fseek(f, 0, SEEK_SET);
  void* s = malloc(n); if (fread(s, 1, n, f) != n) return 2; fclose(f);
  size_t cap = ZSTD_compressBound(n); void* d = malloc(cap);
  size_t r = ZSTD_compress(d, cap, s, n, atoi(argv[3])); if (ZSTD_isError(r)) { fprintf(stderr, "%s\n", ZSTD_getErrorName(r)); return 3; }
  FILE* o = fopen(argv[2], "wb"); if (!o || fwrite(d, 1, r, o) != r) return 4; fclose(o); return 0;
}
