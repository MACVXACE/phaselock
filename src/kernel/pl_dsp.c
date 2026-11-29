/* S2 DC block and S3 DF-I biquad cascade. Signals are Q15 units, saturated to +-(2^15-1) and counted. */
#include "pl_internal.h"

static int32_t sat_sig(pl_state_t *st, int64_t v) {
  if (v > PL_SIG_LIM || v < -PL_SIG_LIM) { st->probe.n_u_sat++; v = sat_sym(v, PL_SIG_LIM); }
  return (int32_t)v;
}

/* y = x - x1 + (1 - 2^-P_hp) y1. y1 state carries 8 extra fractional bits (Q8) so the decay has no dead band
 * (floor shift, y1 - floor(y1/2^P) strictly decreases |y1| toward 0). Output rounds half up. */
int32_t pl_dc_step(pl_state_t *st, int32_t u) {
  int64_t yq = ((int64_t)u - st->dc_x1) * 256 + st->dc_y1 - asr(st->dc_y1, st->cfg->P_hp);
  st->dc_x1 = u;
  yq = sat_sym(yq, (int64_t)PL_SIG_LIM * 256);
  st->dc_y1 = (int32_t)yq;
  return (int32_t)asr_round(yq, 8);
}

/* y = (b0 x + b1 x1 + b2 x2 - a1 y1 - a2 y2) >> 30, coefficients Q2.30, int64 accumulator, DF-I. */
int32_t pl_bq_step(pl_state_t *st, int32_t y) {
  const pl_config_t *c = st->cfg;
  int64_t v = y;
  for (unsigned i = 0; i < c->n_sos; i++) {
    pl_bq_t *s = &st->bq[i];
    const int32_t *k = c->sos_q30[i];
    int64_t acc = (int64_t)k[0] * v + (int64_t)k[1] * s->x1 + (int64_t)k[2] * s->x2
                - (int64_t)k[3] * s->y1 - (int64_t)k[4] * s->y2;
    unsigned b = bitlen64(acc);
    if (b > st->probe.max_bits_bq_acc) st->probe.max_bits_bq_acc = (uint8_t)b;
    int32_t out = sat_sig(st, asr_round(acc, 30));
    s->x2 = s->x1; s->x1 = (int32_t)v;
    s->y2 = s->y1; s->y1 = out;
    v = out;
  }
  return (int32_t)v;
}
