/* Host latency microbenchmark of the SAME kernel sources that go into libphaselock. HOST timing only.
 * usage: bench_kernel cfg.bin  -> JSON on stdout. Fixed seed; 10 s wall-clock warm-up; >= 1e6 timed samples. */
#include <mach/mach_time.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "../src/kernel/phaselock.h"

#define NS 1000000
#define BLK 5      /* 10 ms at 500 Hz */

static uint64_t rs = 88172645463325252ull;
static uint64_t xr(void) { rs ^= rs << 13; rs ^= rs >> 7; rs ^= rs << 17; return rs; }
static double gauss(void) {
  double u1 = ((double)(xr() >> 11) + 0.5) / 9007199254740992.0, u2 = ((double)(xr() >> 11) + 0.5) / 9007199254740992.0;
  return sqrt(-2.0 * log(u1)) * cos(2.0 * M_PI * u2);
}
static int cmpu(const void *a, const void *b) { double x = *(const double *)a, y = *(const double *)b; return (x > y) - (x < y); }

static void report(const char *name, double *us, size_t n, int last) {
  qsort(us, n, sizeof *us, cmpu);
  printf("  \"%s\": {\"n\": %zu, \"p50_us\": %.4f, \"p95_us\": %.4f, \"p99_us\": %.4f, \"max_us\": %.4f}%s\n", name, n,
         us[n / 2], us[(size_t)(0.95 * (double)n)], us[(size_t)(0.99 * (double)n)], us[n - 1], last ? "" : ",");
}

int main(int argc, char **argv) {
  if (argc != 2) return 2;
  static pl_config_t cfg;
  FILE *f = fopen(argv[1], "rb");
  if (!f || fread(&cfg, 1, sizeof cfg, f) != sizeof cfg) return 2;
  fclose(f);
  mach_timebase_info_data_t tb; mach_timebase_info(&tb);
  const double tick_us = (double)tb.numer / (double)tb.denom / 1000.0;
  const size_t M = 1 << 16;   /* input ring of pre-generated samples */
  int32_t *x = malloc(M * 4);
  for (size_t i = 0; i < M; i++) x[i] = (int32_t)lround(900.0 * cos(2 * M_PI * 10.0 * (double)i / 500.0) + 300.0 * gauss());
  static pl_out_t out[BLK];
  void *st = malloc(pl_state_size());
  if (pl_init(st, &cfg) != 0) return 3;
  /* warm-up: 10 s wall clock */
  uint64_t t0 = mach_absolute_time(); size_t idx = 0; volatile int32_t sink = 0;
  while ((double)(mach_absolute_time() - t0) * tick_us < 10e6)
    for (int j = 0; j < 1000; j++) { pl_out_t o = pl_process_sample(st, x[idx++ & (M - 1)]); sink += o.amp_q15; }
  double *us = malloc(NS * sizeof *us);
  pl_reset(st); idx = 0;
  for (size_t i = 0; i < NS; i++) {
    uint64_t a = mach_absolute_time(); pl_out_t o = pl_process_sample(st, x[idx++ & (M - 1)]); uint64_t b = mach_absolute_time();
    sink += o.amp_q15; us[i] = (double)(b - a) * tick_us;
  }
  printf("{\n");
  printf("  \"label\": \"host timing: MacBook Air Apple M2 (NOT MCU)\",\n  \"timer_tick_us\": %.4f,\n  \"sizeof_pl_state_t\": %zu,\n", tick_us, pl_state_size());
  printf("  \"cfg\": {\"fs_in\": %d, \"D\": %d, \"L\": %d, \"P\": %d, \"Nu\": %d, \"Mb\": %d, \"k\": %d, \"n_sos\": %d},\n", cfg.fs_in, cfg.D, cfg.L, cfg.P, cfg.Nu, cfg.Mb, cfg.k, cfg.n_sos);
  report("per_sample", us, NS, 0);
  pl_reset(st); idx = 0;
  size_t nb = NS / BLK;
  for (size_t i = 0; i < nb; i++) {
    int32_t blk[BLK]; for (int j = 0; j < BLK; j++) blk[j] = x[idx++ & (M - 1)];
    uint64_t a = mach_absolute_time(); pl_process_block(st, blk, out, BLK); uint64_t b = mach_absolute_time();
    sink += out[0].amp_q15; us[i] = (double)(b - a) * tick_us;
  }
  report("per_10ms_block_5_samples", us, nb, 1);
  printf("}\n");
  return (int)(sink & 0) ;
}
