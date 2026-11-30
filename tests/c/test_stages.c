/* Stage-level unit tests: T3 (DC block), T5 (CORDIC), T11 (state size), T17 (scheduler FREQ guard),
 * T18 (rsqrt LUT), gate behaviour. Written before the kernel (TDD). */
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "../../src/kernel/pl_internal.h"
#include "pl_test.h"

_Static_assert(sizeof(struct pl_state) <= 3072, "T11: pl_state_t must be <= 3072 bytes");

#define CORDIC_MAX_ERR_UNITS 1.0   /* angle units (65536 = 2pi); measured value is reported, bound frozen after measurement */
#define RSQRT_MAX_REL_ERR    1.0e-4 /* frozen after measurement */

static void test_state_size(void) {
  CHECK(pl_state_size() == sizeof(struct pl_state));
  CHECK(pl_state_size() <= 3072);
  printf("  sizeof(pl_state_t) = %zu\n", pl_state_size());
}

static pl_config_t cfg_blank(void) {
  pl_config_t c;
  memset(&c, 0, sizeof c);
  c.fs_in = 500; c.D = 1; c.L = 4; c.P = 8; c.Nu = 4; c.Mb = 15; c.H_log2 = 4; c.k = 1;
  c.P_hp = 7; c.P_g = 11; c.P_f = 5; c.n_sos = 0; c.agc_seed_q15 = 1 << 15;
  c.dphi_min_q8 = 100; c.dphi_max_q8 = 1000;
  for (int i = 0; i < PL_LUT_N; i++) { c.lut_cos_q15[i] = 30000; c.lut_csc_q15[i] = 1 << 15; }
  return c;
}

static void test_dc_block(void) {
  static pl_config_t c; static struct pl_state st;
  c = cfg_blank();
  CHECK(pl_init(&st, &c) == 0);
  const int A = 1000;
  int first_e = -1, an_e = -1, maxerr = 0;
  double lam = 1.0 - 1.0 / 128.0;
  for (int n = 0; n < 800; n++) {
    int32_t y = pl_dc_step(&st, A);
    double ref = A * pow(lam, n);
    int err = (int)fabs((double)y - ref + 0.0);
    if (err > maxerr) maxerr = err;
    if (first_e < 0 && y <= A / M_E) first_e = n;
    if (an_e < 0 && ref <= A / M_E) an_e = n;
  }
  printf("  T3 DC step: max |y - A*lam^n| = %d LSB, 1/e at n=%d (analytic %d)\n", maxerr, first_e, an_e);
  CHECK(abs(first_e - an_e) <= 1);
  CHECK(maxerr <= 1);
  /* DC removal: input held constant ends at 0 */
  int32_t y = 0;
  for (int n = 0; n < 5000; n++) y = pl_dc_step(&st, A);
  CHECK(y == 0);
}

static void test_cordic(void) {
  double maxe = 0, maxa = 0;
  const int32_t mags[] = {1000, 1 << 12, 1 << 20, 1 << 27};
  for (size_t mi = 0; mi < sizeof mags / sizeof mags[0]; mi++) {
    for (int a = 0; a < 65536; a++) {
      double th = a * 2.0 * M_PI / 65536.0;
      int32_t x = (int32_t)lround(mags[mi] * cos(th)), y = (int32_t)lround(mags[mi] * sin(th));
      uint16_t ang; int32_t amp;
      pl_cordic(x, y, &ang, &amp);
      if (mags[mi] >= 1 << 20) {
        double e = fabs(remainder((double)ang - a, 65536.0));
        if (e > maxe) maxe = e;
      }
      double ra = fabs((double)amp / mags[mi] - 1.0);
      if (mags[mi] >= 1 << 12 && ra > maxa) maxa = ra;
    }
  }
  printf("  T5 CORDIC: max angle error %.3f units (%.4f deg), max rel amp error %.2e\n", maxe, maxe * 360.0 / 65536, maxa);
  CHECK(maxe <= CORDIC_MAX_ERR_UNITS);
  CHECK(maxa < 1e-3);
  uint16_t ang = 123; int32_t amp = 77;
  pl_cordic(0, 0, &ang, &amp);
  CHECK(amp == 0);
}

static void test_rsqrt(void) {
  double maxe = 0;
  for (double lp = 0; lp < 54.0; lp += 0.0137) {
    uint64_t p = (uint64_t)exp2(lp); if (p < 1) p = 1;
    unsigned sh; int32_t L = pl_rsqrt_q15(p, &sh);
    double got = (double)L / 32768.0 * pow(2.0, -(double)sh), ref = 1.0 / sqrt((double)p);
    double e = fabs(got / ref - 1.0);
    if (p > 64 && e > maxe) maxe = e;   /* p<64: dominated by integer p; not used (p >= 256 floor) */
    CHECK(L > 16384 - 2 && L <= 32768);
  }
  printf("  T18 rsqrt LUT: max relative error %.3e (bound %.1e)\n", maxe, RSQRT_MAX_REL_ERR);
  CHECK(maxe <= RSQRT_MAX_REL_ERR);
}

static pl_gate_t gate_mk(pl_gate_mode_t m) {
  pl_gate_t g; memset(&g, 0, sizeof g);
  g.mode = m; g.phi_target = 0; g.refractory_frac_q8 = 205;
  g.dphi_min_q8 = 100 * 256; g.dphi_max_q8 = 400 * 256;
  g.score_bin_edges_q15[0] = 100; g.score_bin_edges_q15[1] = 200; g.score_bin_edges_q15[2] = 300;
  g.theta_tol = 1000; g.aci_gamma_q16 = 655; g.aci_alpha_q16 = 6554;
  pl_gate_init(&g);
  return g;
}

static void test_gate(void) {
  int16_t off = -1;
  int32_t dphi = 200 * 256;                 /* 200 angle units per input sample */
  pl_gate_t g = gate_mk(PL_GATE_SHARED);
  /* T17: dphi below min -> FREQ abstain, never fires, including dphi == 0 (no divide) */
  CHECK((pl_gate_step(&g, 65500, 50 * 256, 1, 0, &off) & PL_ABS_FREQ) != 0);
  CHECK((pl_gate_step(&g, 65500, 0, 1, 0, &off) & PL_ABS_FREQ) != 0);
  CHECK((pl_gate_step(&g, 65500, -5, 1, 0, &off) & PL_ABS_FREQ) != 0);
  CHECK((pl_gate_step(&g, 65500, 500 * 256, 1, 0, &off) & PL_ABS_FREQ) != 0);
  /* crossing: delta = target - phase = 100 in (0, 200] -> fire, offset round(100/200)=1 (half up) */
  uint16_t f = pl_gate_step(&g, (uint16_t)(65536 - 100), dphi, 1, 0, &off);
  CHECK(f == PL_FIRE); CHECK(off == 1);
  /* delta = 40 -> offset 0 */
  g = gate_mk(PL_GATE_SHARED);
  f = pl_gate_step(&g, (uint16_t)(65536 - 40), dphi, 1, 0, &off);
  CHECK(f == PL_FIRE); CHECK(off == 0);
  /* refractory: 0.8*period = 0.8*65536/200 = 262 samples; immediately after the fire, abstain */
  f = pl_gate_step(&g, (uint16_t)(65536 - 40), dphi, 1, 0, &off);
  CHECK((f & PL_ABS_REFRACTORY) != 0 && !(f & PL_FIRE));
  int n_ref = 0;
  for (int i = 0; i < 400; i++) {
    f = pl_gate_step(&g, (uint16_t)(65536 - 40), dphi, 1, 0, &off);
    if (f & PL_ABS_REFRACTORY) n_ref++; else break;
  }
  printf("  refractory lasted %d further samples (expected ~261)\n", n_ref);
  CHECK(n_ref >= 258 && n_ref <= 262);
  /* no crossing: phase far from target */
  g = gate_mk(PL_GATE_SHARED);
  f = pl_gate_step(&g, 30000, dphi, 1, 0, &off);
  CHECK((f & PL_ABS_NOCROSS) != 0);
  /* shared mask closed */
  f = pl_gate_step(&g, (uint16_t)(65536 - 40), dphi, 0, 0, &off);
  CHECK((f & PL_ABS_GATE) != 0 && !(f & PL_FIRE));
  /* none mode ignores mask */
  g = gate_mk(PL_GATE_NONE);
  f = pl_gate_step(&g, (uint16_t)(65536 - 40), dphi, 0, 0, &off);
  CHECK(f == PL_FIRE);
  /* own gate: bin of score; q_hat > tol -> abstain */
  g = gate_mk(PL_GATE_OWN);
  g.q_hat[0] = 500; g.q_hat[3] = 2000;
  f = pl_gate_step(&g, (uint16_t)(65536 - 40), dphi, 0, 50, &off);   /* bin 0, mask ignored */
  CHECK(f == PL_FIRE);
  g = gate_mk(PL_GATE_OWN);
  g.q_hat[0] = 500; g.q_hat[3] = 2000;
  f = pl_gate_step(&g, (uint16_t)(65536 - 40), dphi, 1, 5000, &off);  /* bin 3 */
  CHECK((f & PL_ABS_GATE) != 0);
  /* ACI: miscovered label raises q by gamma*(1-alpha); covered lowers by gamma*alpha */
  g = gate_mk(PL_GATE_OWN);
  g.q_hat[1] = 1000;
  pl_gate_label(&g, 1, 2000);
  CHECK(g.q_hat[1] > 1000 && g.q_hat[1] <= 1000 + 656);
  uint16_t q1 = g.q_hat[1];
  pl_gate_label(&g, 1, 10);
  CHECK(g.q_hat[1] < q1);
  g.q_hat[2] = 0; pl_gate_label(&g, 2, 0); CHECK(g.q_hat[2] == 0);       /* no underflow */
  g.q_hat[2] = 65500; pl_gate_label(&g, 2, 65535); CHECK(g.q_hat[2] == 65535); /* saturates */
}

/* The LUT row index must be the nearest of 256 bins over [dphi_min, dphi_max]. Q16 idx_mul = 255*2^16/range has only ~6 significant
 * bits when range ~ 2.7e5 (62.25 -> 62), a 0.4% scale error that is up to ~1 bin (0.03 Hz, ~1 deg of band-pass phase compensation). */
static void test_lut_index(void) {
  static pl_config_t c; static struct pl_state st;
  c = cfg_blank();
  c.dphi_min_q8 = (int32_t)lround(6.0 / 500 * 65536 * 256); c.dphi_max_q8 = (int32_t)lround(14.0 / 500 * 65536 * 256);
  CHECK(pl_init(&st, &c) == 0);
  CHECK(pl_lut_index(&st, c.dphi_min_q8 - 5000) == 0);
  CHECK(pl_lut_index(&st, c.dphi_max_q8 + 5000) == PL_LUT_N - 1);
  int worst = 0;
  for (int32_t d = c.dphi_min_q8; d <= c.dphi_max_q8; d += 7) {
    double ideal = (double)(d - c.dphi_min_q8) / (double)(c.dphi_max_q8 - c.dphi_min_q8) * (PL_LUT_N - 1);
    if (fabs(ideal - floor(ideal) - 0.5) < 0.01) continue;                 /* skip the round-half ties */
    int want = (int)floor(ideal + 0.5);
    int dev = abs(pl_lut_index(&st, d) - want);
    if (dev > worst) worst = dev;
  }
  printf("  LUT index: worst deviation from nearest bin = %d\n", worst);
  CHECK(worst == 0);
}

/* F-5: pl_init must reject a biquad whose sum|coeff| (Q2.30) times the state limit (2^15-1)*2^PL_BQ_FRAC would reach 2^56
 * (SPEC 3.3 accumulator assertion). Limit: sum|coeff| <= floor((2^56-1) / 8388352) = 8590196744 (about 8.0002 * 2^30). */
static void test_init_biquad_bound(void) {
  static pl_config_t c; static struct pl_state st;
  const int64_t lim = ((int64_t)PL_SIG_LIM) << PL_BQ_FRAC;
  const int64_t maxsum = (((int64_t)1 << 56) - 1) / lim;
  c = cfg_blank();
  c.n_sos = 1;
  for (int j = 0; j < 5; j++) c.sos_q30[0][j] = INT32_MAX;                  /* 5*(2^31-1) = 2^33.3: the audit's example */
  CHECK(pl_init(&st, &c) < 0);
  /* exactly at the limit: accepted; one count over: rejected (signs are irrelevant) */
  for (int j = 0; j < 4; j++) c.sos_q30[0][j] = (j & 1) ? -INT32_MAX : INT32_MAX;
  c.sos_q30[0][4] = (int32_t)(maxsum - 4 * (int64_t)INT32_MAX);
  CHECK(pl_init(&st, &c) == 0);
  c.sos_q30[0][4] += 1;
  CHECK(pl_init(&st, &c) < 0);
  c.sos_q30[0][4] = -c.sos_q30[0][4];
  CHECK(pl_init(&st, &c) < 0);
  c.sos_q30[0][0] = INT32_MIN;                                              /* |INT32_MIN| = 2^31 must not wrap */
  CHECK(pl_init(&st, &c) < 0);
  /* a typical designed band-pass passes, and the second section is checked too */
  c.n_sos = 2;
  const int32_t good[5] = {20000000, 0, -20000000, -2000000000, 1000000000};
  for (int j = 0; j < 5; j++) { c.sos_q30[0][j] = good[j]; c.sos_q30[1][j] = good[j]; }
  CHECK(pl_init(&st, &c) == 0);
  c.sos_q30[1][3] = INT32_MAX; c.sos_q30[1][4] = INT32_MAX; c.sos_q30[1][0] = INT32_MAX; c.sos_q30[1][1] = INT32_MAX; c.sos_q30[1][2] = INT32_MAX;
  CHECK(pl_init(&st, &c) < 0);
  c.n_sos = 1;                                                              /* sections beyond n_sos are not inspected */
  CHECK(pl_init(&st, &c) == 0);
}

int main(void) {
  test_state_size();
  test_dc_block();
  test_cordic();
  test_rsqrt();
  test_gate();
  test_lut_index();
  test_init_biquad_bound();
  return pl_test_report("test_stages");
}
