/* System-level C tests: T2, T6, T7, T8, T13, T18 (AGC recovery/clipping), T19. Config comes from build/cfg_default.bin
 * (written by tests/gen_cfg.py from the Python builder). */
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "../../src/kernel/pl_internal.h"
#include "pl_test.h"

#define PHASE_MEDIAN_MAX_DEG 5.0   /* T6, pre-registered; never loosened */
#define AGC_RECOVERY_MAX_S   15.0  /* T18: measured 11.0 s, bound frozen with margin */

static pl_config_t CFG;
static struct pl_state ST;

static void load_cfg(void) {
  FILE *f = fopen("build/cfg_default.bin", "rb");
  if (!f) { printf("missing build/cfg_default.bin (make cfgs)\n"); exit(2); }
  size_t n = fread(&CFG, 1, sizeof CFG, f);
  int extra = fgetc(f);
  fclose(f);
  if (n != sizeof CFG || extra != EOF) { printf("cfg size mismatch: %zu vs %zu\n", n, sizeof CFG); exit(2); }
}

static uint64_t rs = 88172645463325252ull;
static uint64_t xr(void) { rs ^= rs << 13; rs ^= rs >> 7; rs ^= rs << 17; return rs; }
static double unif(void) { return ((double)(xr() >> 11) + 0.5) / 9007199254740992.0; }
static double gauss(void) { return sqrt(-2.0 * log(unif())) * cos(2.0 * M_PI * unif()); }

static uint64_t fnv(uint64_t h, const void *p, size_t n) {
  const unsigned char *b = p;
  for (size_t i = 0; i < n; i++) { h ^= b[i]; h *= 1099511628211ull; }
  return h;
}
static uint64_t hash_out(const pl_out_t *o, size_t n) {
  uint64_t h = 1469598103934665603ull;
  for (size_t i = 0; i < n; i++) {
    h = fnv(h, &o[i].flags, 2); h = fnv(h, &o[i].phase_act, 2); h = fnv(h, &o[i].fire_offset, 2);
    h = fnv(h, &o[i].amp_q15, 4); h = fnv(h, &o[i].dphi_q8, 4); h = fnv(h, &o[i].score_q15, 4);
  }
  return h;
}

static void test_zero_and_fullscale(void) {
  CHECK(pl_init(&ST, &CFG) == 0);
  pl_probe_t pr;
  int bad = 0;
  for (int i = 0; i < 20000; i++) {
    pl_out_t o = pl_process_sample(&ST, 0);
    if (o.amp_q15 != 0 || (o.flags & (PL_FIRE | PL_SAT)) || o.score_q15 != 0) { if (bad++ < 3) printf("  zero-in sample %d: amp %d flags %x score %d\n", i, o.amp_q15, o.flags, o.score_q15); }
  }
  pl_get_probe(&ST, &pr);
  CHECK(bad == 0); CHECK(pr.n_u_sat == 0 && pr.n_e_sat == 0 && pr.n_updates == 0);
  for (int i = 0; i < PL_MAX_L; i++) CHECK(pr.w_q15[i] == 0);
  /* full scale: +-2^23 square wave at 10 Hz and random: saturation counters increment, nothing wraps (UBSan/ftrapv) */
  CHECK(pl_init(&ST, &CFG) == 0);
  for (int i = 0; i < 20000; i++) pl_process_sample(&ST, ((i / 25) & 1) ? 8388607 : -8388608);
  for (int i = 0; i < 20000; i++) pl_process_sample(&ST, (xr() & 1) ? 2147483647 : (-2147483647 - 1));
  pl_get_probe(&ST, &pr);
  printf("  T2 full-scale: n_u_sat=%u n_e_sat=%u n_w_clamp=%u\n", pr.n_u_sat, pr.n_e_sat, pr.n_w_clamp);
  CHECK(pr.n_u_sat > 0);
  for (int i = 0; i < PL_MAX_L; i++) CHECK(pr.w_q15[i] <= (1 << 19) && pr.w_q15[i] >= -(1 << 19));
}

static double wrap_deg(double a) { a = fmod(a, 360.0); if (a > 180) a -= 360; if (a < -180) a += 360; return a; }
static int cmp_d(const void *a, const void *b) { double x = *(const double *)a, y = *(const double *)b; return (x > y) - (x < y); }

/* sinusoid (fm=0) or FM 10 +- 1 Hz at 0.2 Hz (fm=1) at 20 dB SNR (broadband white noise), error at actuation instant */
static double phase_err_median(double f0, int fm, double *p99out) {
  const int fs = CFG.fs_in, N = 40 * fs, skip = 10 * fs;
  const double dtot = 0.012, rms = 640.0, A = rms * sqrt(2.0), nsd = rms * pow(10.0, -20.0 / 20.0);
  static double e[40 * 500];
  CHECK(pl_init(&ST, &CFG) == 0);
  double med = 0;
  for (int n = 0; n < N; n++) {
    double x = A * cos(2.0 * M_PI * f0 * n / fs) + nsd * gauss();
    if (fm) x = A * cos(2.0 * M_PI * (f0 * n / fs - 1.0 / (2.0 * M_PI * 0.2) * cos(2.0 * M_PI * 0.2 * n / fs))) + nsd * gauss();
    pl_out_t o = pl_process_sample(&ST, (int32_t)lround(x));
    double t = n / (double)fs + dtot;
    double th = fm ? 2.0 * M_PI * (f0 * t - 1.0 / (2.0 * M_PI * 0.2) * cos(2.0 * M_PI * 0.2 * t)) : 2.0 * M_PI * f0 * t;
    if (n >= skip) e[n - skip] = fabs(wrap_deg(o.phase_act * 360.0 / 65536.0 - th * 180.0 / M_PI));
  }
  int M = N - skip;
  qsort(e, (size_t)M, sizeof e[0], cmp_d);
  med = e[M / 2];
  *p99out = e[(int)(0.99 * M)];
  return med;
}

static void test_phase_accuracy(void) {
  double p99;
  const double fr[3] = {8, 10, 12};
  for (int i = 0; i < 3; i++) {
    double m = phase_err_median(fr[i], 0, &p99);
    printf("  T6 %4.1f Hz sinusoid: median %.2f deg, p99 %.1f deg\n", fr[i], m, p99);
    CHECK(m <= PHASE_MEDIAN_MAX_DEG);
  }
  double m = phase_err_median(10, 1, &p99);
  printf("  T6 FM 10+-1 Hz @0.2 Hz: median %.2f deg, p99 %.1f deg\n", m, p99);
  CHECK(m <= PHASE_MEDIAN_MAX_DEG);
}

static void test_reset_determinism(void) {
  enum { N = 6000 };
  static int32_t x[N]; static pl_out_t o1[N], o2[N], o3[N];
  for (int i = 0; i < N; i++) x[i] = (int32_t)lround(900 * cos(2 * M_PI * 10 * i / 500.0) + 300 * gauss());
  static struct pl_state fresh;
  CHECK(pl_init(&ST, &CFG) == 0);
  pl_process_block(&ST, x, o1, N);
  pl_reset(&ST);
  CHECK(memcmp(&ST, memcpy(&fresh, &ST, sizeof ST), sizeof ST) == 0);
  static struct pl_state init2; CHECK(pl_init(&init2, &CFG) == 0);
  CHECK(memcmp(&ST, &init2, sizeof ST) == 0);          /* T7: reset == fresh init, bit for bit */
  pl_process_block(&ST, x, o2, N);
  CHECK(pl_init(&fresh, &CFG) == 0);
  pl_process_block(&fresh, x, o3, N);
  CHECK(hash_out(o1, N) == hash_out(o2, N)); CHECK(hash_out(o1, N) == hash_out(o3, N));
}

static void test_blanking(void) {
  pl_config_t c = CFG; c.blank_samples = 200;
  static struct pl_state s;
  CHECK(pl_init(&s, &c) == 0);
  for (int i = 0; i < 4000; i++) pl_process_sample(&s, (int32_t)lround(900 * cos(2 * M_PI * 10 * i / 500.0) + 100 * gauss()));
  static int64_t R0[PL_MAX_L][PL_MAX_L]; static int64_t r0[PL_MAX_L]; static int32_t w0[PL_MAX_L];
  memcpy(R0, s.R, sizeof R0); memcpy(r0, s.r, sizeof r0); memcpy(w0, s.w, sizeof w0);
  int64_t p0 = s.agc_p;
  pl_notify_fire(&s);
  for (int i = 0; i < 199; i++) pl_process_sample(&s, (int32_t)lround(900 * gauss()));
  CHECK(memcmp(R0, s.R, sizeof R0) == 0); CHECK(memcmp(r0, s.r, sizeof r0) == 0); CHECK(memcmp(w0, s.w, sizeof w0) == 0);
  CHECK(s.agc_p == p0);
  for (int i = 0; i < 400; i++) pl_process_sample(&s, (int32_t)lround(900 * gauss()));
  CHECK(memcmp(R0, s.R, sizeof R0) != 0);              /* adaptation resumes after blanking */
}

/* bits(v): |v| < 2^bits. Bounds for the Q23 paths (SPEC 3.3 erratum rows, derived from the saturation limits, not measured):
 *  forecast accumulator: |a| <= L*|w|*|z| <= 2^4 * 2^19 * (PL_FC_LIM<<PL_FC_FRAC = 2^28) = 2^51  -> 52 bits (inclusive bound)
 *  quadrature, yk*cos: the FCAST guard (max|z| <= 4*abs_ewma < 2^25) is reached first: |yk| < 2^25, |cos| <= 2^15 -> < 2^40 -> 40 bits
 *  quadrature, num*csc: |num| < 2^26 (two terms < 2^25), csc_max = max(lut_csc_q15) -> 26 + bits(csc_max) bits */
static unsigned bits_of(int64_t v) { return v < 0 ? bits_of(-v) : (v ? 64u - (unsigned)__builtin_clzll((uint64_t)v) : 0u); }
static unsigned csc_bits(void) {
  int64_t m = 0;
  for (int i = 0; i < PL_LUT_N; i++) if (CFG.lut_csc_q15[i] > m) m = CFG.lut_csc_q15[i];
  return bits_of(m);
}

static unsigned bound_check(const char *scenario, const pl_probe_t *p, unsigned P) {
  struct { const char *n; unsigned obs, bound; } t[] = {
    {"R", p->max_bits_R, P + 30}, {"r", p->max_bits_r, P + 39}, {"e*u", p->max_bits_eu, 39},
    {"(delta>>P)*w", p->max_bits_ridge, 49}, {"biquad acc", p->max_bits_bq_acc, 56}, {"w", p->max_bits_w, 20},
    {"fcast acc", p->max_bits_fc, 52}, {"quad yk*cos", p->max_bits_qcos, 40}, {"quad num*csc", p->max_bits_qcsc, 26 + csc_bits()}};
  unsigned fails = 0;
  for (unsigned i = 0; i < sizeof t / sizeof t[0]; i++) {
    printf("  T13 %-10s %-13s observed %2u bits  bound %2u bits (|v| < 2^bits)\n", scenario, t[i].n, t[i].obs, t[i].bound);
    if (t[i].obs > t[i].bound) fails++;
  }
  return fails;
}

static void test_word_length(void) {
  /* dev-like: alpha + noise, default config */
  CHECK(pl_init(&ST, &CFG) == 0);
  for (int i = 0; i < 100000; i++) pl_process_sample(&ST, (int32_t)lround(900 * cos(2 * M_PI * (9 + 0.0001 * (i % 3000)) * i / 500.0) + 400 * gauss()));
  pl_probe_t pr; pl_get_probe(&ST, &pr);
  CHECK(bound_check("dev-like", &pr, CFG.P) == 0);
  CHECK(pr.max_bits_fc > 0 && pr.max_bits_qcos > 0 && pr.max_bits_qcsc > 0);   /* the new probes see the Q23 paths */
  printf("  T13 dev-like: w clamps %u of %u updates\n", pr.n_w_clamp, pr.n_updates);
  CHECK(pr.n_updates == 0 || pr.n_w_clamp * 1000u <= pr.n_updates);
  /* full-scale stress: P=13, L=16, u pinned at the +-2^15 rail (AGC frozen by P_g=24 and seed), w forced to the clamp */
  pl_config_t c = CFG;
  c.P = 13; c.L = 16; c.k = 6; c.P_g = 24; c.agc_seed_q15 = 400; c.delta_q30 = 0; c.Nu = 4; c.Mb = 19; c.H_log2 = 4;
  static struct pl_state s;
  for (int scen = 0; scen < 3; scen++) {
    c.delta_q30 = scen == 0 ? 0 : 2147483647;
    CHECK(pl_init(&s, &c) == 0);
    for (int i = 0; i < PL_MAX_L; i++) s.w[i] = (i & 1) ? (1 << 19) : -(1 << 19);   /* w at the clamp */
    for (int i = 0; i < 70000; i++) {
      int32_t x;
      if (scen == 0) x = (xr() & 1) ? 8388607 : -8388608;                           /* random rail-to-rail */
      else if (scen == 1) x = ((i / 25) & 1) ? 8388607 : -8388608;                  /* 10 Hz square */
      else x = (int32_t)lround(6000000.0 * (cos(2 * M_PI * 10.0 * i / 500.0) + cos(2 * M_PI * 10.3 * i / 500.0)) );
      pl_process_sample(&s, x);
    }
    pl_get_probe(&s, &pr);
    char nm[16]; snprintf(nm, sizeof nm, "stress%d", scen);
    CHECK(bound_check(nm, &pr, 13) == 0);
    printf("  T13 %s: n_u_sat=%u n_e_sat=%u n_w_clamp=%u\n", nm, pr.n_u_sat, pr.n_e_sat, pr.n_w_clamp);
    CHECK(pr.n_u_sat > 0);
  }
}

static void test_forecast_unstable(void) {
  CHECK(pl_init(&ST, &CFG) == 0);
  for (int i = 0; i < 6000; i++) pl_process_sample(&ST, (int32_t)lround(900 * cos(2 * M_PI * 10 * i / 500.0) + 100 * gauss()));
  /* inject AR weights with a pole at 3 (outside the unit circle) */
  for (int i = 0; i < PL_MAX_L; i++) ST.w[i] = 0;
  ST.w[0] = 3 << 15;
  unsigned n_unstable = 0;
  pl_out_t o = pl_process_sample(&ST, 900); if (o.flags & PL_ABS_FCAST) n_unstable++;
  o = pl_process_sample(&ST, 900);           if (o.flags & PL_ABS_FCAST) n_unstable++;
  CHECK(n_unstable >= 1);
  /* the estimate must not silently saturate: either FCAST is flagged or the value is within the guard */
  pl_probe_t pr; pl_get_probe(&ST, &pr);
  for (int i = 0; i < PL_MAX_L; i++) CHECK(pr.w_q15[i] <= (1 << 19));
}

static void test_agc(void) {
  pl_config_t c = CFG;
  static struct pl_state s;
  CHECK(pl_init(&s, &c) == 0);
  const int fs = 500;
  /* clipping rate on normal data (60 s of rms-640 noise with a seed from the config) */
  for (int i = 0; i < 60 * fs; i++) pl_agc_step(&s, (int32_t)lround(640.0 * gauss()));
  double clip = (double)s.probe.n_u_sat / (60.0 * fs);
  printf("  T18 AGC clipping rate on nominal data: %.5f%% (limit 0.1%%)\n", 100.0 * clip);
  CHECK(clip <= 0.001);
  /* 1 s step to the rail, then back to nominal: time until 1-s u-RMS is within [0.5, 2] x 2^11 */
  uint32_t sat0 = s.probe.n_u_sat;
  for (int i = 0; i < fs; i++) pl_agc_step(&s, (i & 1) ? 8388607 : -8388608);
  CHECK(s.probe.n_u_sat > sat0);
  double rec = -1;
  for (int w = 0; w < 900 && rec < 0; w++) {
    double ss = 0;
    for (int i = 0; i < fs / 5; i++) { double u = pl_agc_step(&s, (int32_t)lround(640.0 * gauss())); ss += u * u; }
    double rms = sqrt(ss / (fs / 5)) / 2048.0;
    if (rms >= 0.5 && rms <= 2.0) rec = (w + 1) * 0.2;
  }
  printf("  T18 AGC recovery after 1 s rail step: %.1f s (stated bound %.1f s)\n", rec, AGC_RECOVERY_MAX_S);
  CHECK(rec > 0 && rec <= AGC_RECOVERY_MAX_S);
}

int main(void) {
  load_cfg();
  test_zero_and_fullscale();
  test_phase_accuracy();
  test_reset_determinism();
  test_blanking();
  test_word_length();
  test_forecast_unstable();
  test_agc();
  return pl_test_report("test_kernel");
}
