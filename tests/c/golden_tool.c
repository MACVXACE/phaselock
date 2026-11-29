/* golden_tool cfg.bin in.bin out.bin : runs the kernel over raw int32 input, writes the canonical packed
 * little-endian output stream (flags u16, phase u16, offset i16, amp i32, dphi i32, score i32 = 18 B/sample). */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "../../src/kernel/phaselock.h"

static void put(unsigned char *b, int64_t v, int n) { for (int i = 0; i < n; i++) b[i] = (unsigned char)((uint64_t)v >> (8 * i)); }

int main(int argc, char **argv) {
  if (argc != 4) return 2;
  static pl_config_t cfg;
  FILE *f = fopen(argv[1], "rb");
  if (!f || fread(&cfg, 1, sizeof cfg, f) != sizeof cfg || fgetc(f) != EOF) { fprintf(stderr, "bad cfg\n"); return 2; }
  fclose(f);
  f = fopen(argv[2], "rb"); if (!f) return 2;
  fseek(f, 0, SEEK_END); long nb = ftell(f); fseek(f, 0, SEEK_SET);
  size_t n = (size_t)nb / 4;
  int32_t *x = malloc(n * 4); pl_out_t *o = malloc(n * sizeof *o);
  if (fread(x, 4, n, f) != n) return 2;
  fclose(f);
  pl_state_t *st = malloc(pl_state_size());
  if (pl_init(st, &cfg) != 0) return 3;
  pl_process_block(st, x, o, n);
  unsigned char *buf = malloc(n * 18);
  for (size_t i = 0; i < n; i++) {
    unsigned char *b = buf + 18 * i;
    put(b, o[i].flags, 2); put(b + 2, o[i].phase_act, 2); put(b + 4, o[i].fire_offset, 2);
    put(b + 6, o[i].amp_q15, 4); put(b + 10, o[i].dphi_q8, 4); put(b + 14, o[i].score_q15, 4);
  }
  f = fopen(argv[3], "wb"); fwrite(buf, 18, n, f); fclose(f);
  return 0;
}
