/* Host latency microbenchmark of the SAME kernel sources that go into libphaselock. HOST timing only.
 * usage: bench_kernel cfg.bin            synthetic input (10 Hz + Gaussian, xorshift64 seed below), 1e6 timed samples
 *        bench_kernel --real manifest    real dev EEG: manifest lines "cfg.bin in.i32" (one per subject, run in order, pl_init per
 *                                        segment); every sample of every segment is timed (SPEC 10: >= 1e6 samples)
 * Output JSON on stdout. 10 s wall-clock warm-up on the first segment, then timed passes:
 *   per_sample            pl_process_sample, one mach_absolute_time pair per call
 *   per_10ms_block_*      pl_process_block over 5 samples (10 ms at 500 Hz); "incl_gate" adds 5 pl_gate_step calls
 *   gate_step_per_call    pl_gate_step timed per call (resolution = one timer tick, so p50 is quantised)
 *   gate_step_batched     pl_gate_step timed over batches of 1000 calls, reported per call (sub-tick resolution) */
#include <mach/mach_time.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "../src/kernel/phaselock.h"

#define NS_SYNTH 1000000
#define BLK 5      /* 10 ms at 500 Hz */
#define GB 1000    /* gate batch size */
#define MAXSEG 64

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

static int load_cfg(const char *path, pl_config_t *cfg) {
  FILE *f = fopen(path, "rb");
  if (!f || fread(cfg, 1, sizeof *cfg, f) != sizeof *cfg || fgetc(f) != EOF) { fprintf(stderr, "bad cfg %s\n", path); return -1; }
  fclose(f);
  return 0;
}

static pl_config_t cfgs[MAXSEG];
static int32_t *segx[MAXSEG];
static size_t segn[MAXSEG];

int main(int argc, char **argv) {
  int nseg = 0, real = 0;
  if (argc == 2) {
    if (load_cfg(argv[1], &cfgs[0])) return 2;
    const size_t M = 1 << 16;   /* input ring of pre-generated samples */
    int32_t *ring = malloc(M * 4);
    for (size_t i = 0; i < M; i++) ring[i] = (int32_t)lround(900.0 * cos(2 * M_PI * 10.0 * (double)i / 500.0) + 300.0 * gauss());
    segx[0] = malloc(NS_SYNTH * 4); segn[0] = NS_SYNTH;
    for (size_t i = 0; i < NS_SYNTH; i++) segx[0][i] = ring[i & (M - 1)];
    nseg = 1;
  } else if (argc == 3 && !strcmp(argv[1], "--real")) {
    real = 1;
    FILE *m = fopen(argv[2], "r");
    char cp[1024], ip[1024];
    while (m && nseg < MAXSEG && fscanf(m, "%1023s %1023s", cp, ip) == 2) {
      if (load_cfg(cp, &cfgs[nseg])) return 2;
      FILE *f = fopen(ip, "rb"); if (!f) return 2;
      fseek(f, 0, SEEK_END); long nb = ftell(f); fseek(f, 0, SEEK_SET);
      segn[nseg] = (size_t)nb / 4; segx[nseg] = malloc((size_t)nb);
      if (fread(segx[nseg], 4, segn[nseg], f) != segn[nseg]) return 2;
      fclose(f); nseg++;
    }
    if (m) fclose(m);
    if (!nseg) return 2;
  } else return 2;
  size_t NS = 0, nblk_total = 0;
  for (int s = 0; s < nseg; s++) { NS += segn[s]; nblk_total += segn[s] / BLK; }

  mach_timebase_info_data_t tb; mach_timebase_info(&tb);
  const double tick_us = (double)tb.numer / (double)tb.denom / 1000.0;
  static pl_out_t out[BLK];
  void *st = malloc(pl_state_size());
  pl_gate_t gate;
  memset(&gate, 0, sizeof gate);
  gate.mode = PL_GATE_SHARED; gate.phi_target = cfgs[0].phi_target; gate.refractory_frac_q8 = cfgs[0].refractory_frac_q8;
  gate.dphi_min_q8 = cfgs[0].dphi_min_q8; gate.dphi_max_q8 = cfgs[0].dphi_max_q8;
  /* warm-up: 10 s wall clock on segment 0 */
  if (pl_init(st, &cfgs[0]) != 0) return 3;
  uint64_t t0 = mach_absolute_time(); size_t idx = 0; volatile int32_t sink = 0;
  while ((double)(mach_absolute_time() - t0) * tick_us < 10e6)
    for (int j = 0; j < 1000; j++) { pl_out_t o = pl_process_sample(st, segx[0][idx++ % segn[0]]); sink += o.amp_q15; }

  double *us = malloc(NS * sizeof *us), *gus = malloc(NS * sizeof *gus);
  uint16_t *ph = malloc(NS * 2); int32_t *dq = malloc(NS * 4); size_t *segstart = malloc((size_t)nseg * sizeof *segstart);
  size_t k = 0, fires = 0;
  int16_t off = 0;
  for (int s = 0; s < nseg; s++) {                     /* pass 1: per sample + per-call gate */
    segstart[s] = k;
    if (pl_init(st, &cfgs[s]) != 0) return 3;
    gate.dphi_min_q8 = cfgs[s].dphi_min_q8; gate.dphi_max_q8 = cfgs[s].dphi_max_q8; gate.phi_target = cfgs[s].phi_target;
    gate.refractory_frac_q8 = cfgs[s].refractory_frac_q8; pl_gate_init(&gate);
    for (size_t i = 0; i < segn[s]; i++, k++) {
      uint64_t a = mach_absolute_time(); pl_out_t o = pl_process_sample(st, segx[s][i]); uint64_t b = mach_absolute_time();
      uint16_t f = pl_gate_step(&gate, o.phase_act, o.dphi_q8, 1, o.score_q15, &off); uint64_t c = mach_absolute_time();
      fires += (f & PL_FIRE) != 0; sink += o.amp_q15;
      us[k] = (double)(b - a) * tick_us; gus[k] = (double)(c - b) * tick_us; ph[k] = o.phase_act; dq[k] = o.dphi_q8;
    }
  }
  printf("{\n");
  printf("  \"label\": \"host timing: MacBook Air Apple M2 (NOT MCU)\",\n  \"timer_tick_us\": %.4f,\n  \"sizeof_pl_state_t\": %zu,\n", tick_us, pl_state_size());
  printf("  \"input\": \"%s\", \"n_segments\": %d, \"n_samples\": %zu, \"n_fire_decisions\": %zu,\n", real ? "real dev EEG (ds004148 S1 primary, concatenated per subject, pl_init per subject)" : "synthetic 10 Hz + Gaussian", nseg, NS, fires);
  const pl_config_t *cfg = &cfgs[0];
  printf("  \"cfg\": {\"fs_in\": %d, \"D\": %d, \"L\": %d, \"P\": %d, \"Nu\": %d, \"Mb\": %d, \"k\": %d, \"n_sos\": %d},\n", cfg->fs_in, cfg->D, cfg->L, cfg->P, cfg->Nu, cfg->Mb, cfg->k, cfg->n_sos);
  report("per_sample", us, NS, 0);
  report("gate_step_per_call_tick_limited", gus, NS, 0);
  /* gate, batched: replay the recorded phase stream, 1000 calls per timed batch */
  size_t nb = 0;
  for (int s = 0; s < nseg; s++) {
    gate.dphi_min_q8 = cfgs[s].dphi_min_q8; gate.dphi_max_q8 = cfgs[s].dphi_max_q8; gate.phi_target = cfgs[s].phi_target;
    gate.refractory_frac_q8 = cfgs[s].refractory_frac_q8; pl_gate_init(&gate);
    for (size_t i = segstart[s]; i + GB <= segstart[s] + segn[s]; i += GB) {
      uint64_t a = mach_absolute_time();
      for (size_t j = 0; j < GB; j++) sink += pl_gate_step(&gate, ph[i + j], dq[i + j], 1, 0, &off);
      uint64_t b = mach_absolute_time();
      us[nb++] = (double)(b - a) * tick_us / GB;
    }
  }
  report("gate_step_batched_1000_per_call", us, nb, 0);
  /* pass 2: 10 ms blocks of 5 samples, with and without the 5 gate steps */
  double *bl = malloc(nblk_total * sizeof *bl), *blg = malloc(nblk_total * sizeof *blg);
  size_t kb = 0;
  for (int s = 0; s < nseg; s++) {
    if (pl_init(st, &cfgs[s]) != 0) return 3;
    gate.dphi_min_q8 = cfgs[s].dphi_min_q8; gate.dphi_max_q8 = cfgs[s].dphi_max_q8; gate.phi_target = cfgs[s].phi_target;
    gate.refractory_frac_q8 = cfgs[s].refractory_frac_q8; pl_gate_init(&gate);
    for (size_t i = 0; i + BLK <= segn[s]; i += BLK, kb++) {
      uint64_t a = mach_absolute_time(); pl_process_block(st, segx[s] + i, out, BLK); uint64_t b = mach_absolute_time();
      for (int j = 0; j < BLK; j++) sink += pl_gate_step(&gate, out[j].phase_act, out[j].dphi_q8, 1, out[j].score_q15, &off);
      uint64_t c = mach_absolute_time();
      sink += out[0].amp_q15; bl[kb] = (double)(b - a) * tick_us; blg[kb] = (double)(c - a) * tick_us;
    }
  }
  report("per_10ms_block_5_samples", bl, kb, 0);
  report("per_10ms_block_incl_gate", blg, kb, 1);
  printf("}\n");
  return (int)(sink & 0);
}
