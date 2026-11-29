/* S2 DC block and S3 DF-I biquad cascade. Signals are Q15 units, saturated to +-(2^15-1) and counted. */
#include "pl_internal.h"

/* y = x - x1 + (1 - 2^-P_hp) y1. y1 state carries 8 extra fractional bits (Q8) so the decay has no dead band
 * (floor shift, y1 - floor(y1/2^P) strictly decreases |y1| toward 0). Output rounds half up. */
int32_t pl_dc_step(pl_state_t *st, int32_t u) {
  int64_t yq = ((int64_t)u - st->dc_x1) * 256 + st->dc_y1 - asr(st->dc_y1, st->cfg->P_hp);
  st->dc_x1 = u;
  yq = sat_sym(yq, (int64_t)PL_SIG_LIM * 256);
  st->dc_y1 = (int32_t)yq;
  return (int32_t)asr_round(yq, 8);
}

/* y = (b0 x + b1 x1 + b2 x2 - a1 y1 - a2 y2) >> 30, coefficients Q2.30, int64 accumulator, DF-I.
 * Section states and section-to-section signals carry PL_BQ_FRAC (8) extra fractional bits (Q15+8, stored in int32,
 * saturated at +-(2^15-1)*2^8). Integer-LSB state turned the 0.29 LSB rounding error into 5-7 LSB rms through the narrow
 * band-pass poles (noise gain of 1/A about 20): 1% of the in-band amplitude, which alone fails T9. Only the final
 * cascade output is rounded (half up) to the integer Q15 signal. Accumulator bound: sum|coeff| (<= 2^33) * 2^23 < 2^56. */
int32_t pl_bq_step(pl_state_t *st, int32_t y) {
  const pl_config_t *c = st->cfg;
  int64_t v = (int64_t)y * ((int64_t)1 << PL_BQ_FRAC);
  const int64_t lim = (int64_t)PL_SIG_LIM << PL_BQ_FRAC;
  for (unsigned i = 0; i < c->n_sos; i++) {
    pl_bq_t *s = &st->bq[i];
    const int32_t *k = c->sos_q30[i];
    int64_t acc = (int64_t)k[0] * v + (int64_t)k[1] * s->x1 + (int64_t)k[2] * s->x2
                - (int64_t)k[3] * s->y1 - (int64_t)k[4] * s->y2;
    unsigned b = bitlen64(acc);
    if (b > st->probe.max_bits_bq_acc) st->probe.max_bits_bq_acc = (uint8_t)b;
    int64_t out = asr_round(acc, 30);
    if (out > lim || out < -lim) { st->probe.n_u_sat++; out = sat_sym(out, lim); }
    s->x2 = s->x1; s->x1 = (int32_t)v;
    s->y2 = s->y1; s->y1 = (int32_t)out;
    v = out;
  }
  return (int32_t)asr_round(v, PL_BQ_FRAC);
}
