/* S1 AGC: EWMA of x^2 (Q8 extra bits; each sample's x^2 is capped at 16 p so a rail event cannot park p for minutes), gain = 2^15/sqrt(p) via CLZ + 64-entry Q15 rsqrt LUT with linear interpolation.
 * Target: u RMS = 2^11 (16x headroom below 2^15). Gain state Q20 in int64, updated every PL_AGC_BG samples,
 * relative slew 2^-PL_AGC_SLEW per update, frozen while blanking. Rounding: half up. */
#include "pl_internal.h"

/* rsqrt(1 + i/64) in Q15, i = 0..63. The 65th point (m = 2) is the constant RS_END. */
static const int32_t RSQRT_LUT[64] = {
  32768, 32515, 32268, 32026, 31790, 31558, 31332, 31111,
  30894, 30682, 30474, 30270, 30070, 29874, 29682, 29494,
  29309, 29127, 28949, 28774, 28602, 28434, 28268, 28105,
  27945, 27787, 27632, 27480, 27330, 27183, 27038, 26895,
  26755, 26617, 26481, 26346, 26214, 26084, 25956, 25830,
  25705, 25583, 25462, 25342, 25225, 25109, 24994, 24882,
  24770, 24660, 24552, 24445, 24339, 24235, 24132, 24031,
  23930, 23831, 23733, 23637, 23541, 23447, 23354, 23262
};
#define RS_END 23170   /* 2^15/sqrt(2) */
#define INV_SQRT2_Q15 23170

int32_t pl_rsqrt_q15(uint64_t p, unsigned *sh) {
  if (p == 0) p = 1;
  unsigned n = 63u - (unsigned)__builtin_clzll(p);          /* floor(log2 p) */
  /* mantissa m in [1,2) as Q32 fraction bits: frac = (p << (32 - n)) or p >> (n - 32), 32 fractional bits */
  uint64_t frac = (n >= 32) ? (p >> (n - 32)) : (p << (32 - n));
  frac &= 0xFFFFFFFFull;
  unsigned idx = (unsigned)(frac >> 26);                     /* top 6 bits */
  int64_t lo = RSQRT_LUT[idx];
  int64_t hi = (idx == 63u) ? RS_END : RSQRT_LUT[idx + 1u];
  int64_t t = (int64_t)((frac >> 6) & 0xFFFFFull);           /* 20-bit interpolation fraction */
  int64_t L = lo + asr_round((hi - lo) * t, 20);
  if (n & 1u) L = asr_round(L * INV_SQRT2_Q15, 15);
  *sh = n >> 1;
  return (int32_t)L;
}

int32_t pl_agc_step(pl_state_t *st, int32_t x) {
  const pl_config_t *c = st->cfg;
  int64_t xs = sat_sym(x, PL_X_LIM);
  if (st->blank_cnt == 0) {
    int64_t xx8 = (xs * xs) << 8;                            /* < 2^54 */
    if (xx8 > 16 * st->agc_p) xx8 = 16 * st->agc_p;          /* bounded growth: x^2 contributes at most 16 p (4 sigma) */
    st->agc_p += asr_round(xx8 - st->agc_p, c->P_g);
    if (++st->agc_cnt >= PL_AGC_BG) {
      st->agc_cnt = 0;
      int64_t p = st->agc_p < PL_P_FLOOR ? PL_P_FLOOR : st->agc_p;
      unsigned sh; int64_t L = pl_rsqrt_q15((uint64_t)p, &sh);
      /* target gain Q20 = L * 2^-sh  (g_real = L/2^15 * 2^15 * 2^-sh) */
      int64_t tgt = (sh <= PL_GAIN_FRAC) ? (L << (PL_GAIN_FRAC - sh)) : asr_round(L, sh - PL_GAIN_FRAC);
      int64_t step = asr(st->agc_g, PL_AGC_SLEW);
      if (step < 1) step = 1;
      if (tgt > st->agc_g + step) tgt = st->agc_g + step;
      if (tgt < st->agc_g - step) tgt = st->agc_g - step;
      st->agc_g = tgt;
    }
  }
  int64_t u = asr_round(xs * st->agc_g, PL_GAIN_FRAC);        /* |xs*g| < 2^23 * 2^31 */
  if (u > PL_SIG_LIM || u < -PL_SIG_LIM) { st->probe.n_u_sat++; u = sat_sym(u, PL_SIG_LIM); }
  return (int32_t)u;
}
