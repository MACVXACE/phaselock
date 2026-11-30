/* Kernel lifecycle and per-sample driver. All state lives in the caller-provided pl_state_t. */
#include <string.h>
#include "pl_internal.h"

size_t pl_state_size(void) { return sizeof(struct pl_state); }

static void state_reset(pl_state_t *st, const pl_config_t *c) {
  memset(st, 0, sizeof *st);
  st->cfg = c;
  int64_t s = c->agc_seed_q15;
  st->agc_g = s << (PL_GAIN_FRAC - 15);                       /* seed gain Q15 -> Q20 */
  int64_t p = ((int64_t)1 << 60) / (s * s);                   /* p = (2^15/g)^2, g = seed/2^15 */
  st->agc_p = p < PL_P_FLOOR ? PL_P_FLOOR : p;
  st->dphi_q8 = (int32_t)(((int64_t)c->dphi_min_q8 + c->dphi_max_q8) / 2);
  st->idx_mul = ((int64_t)255 << 24) / ((int64_t)c->dphi_max_q8 - c->dphi_min_q8);
}

int pl_init(pl_state_t *st, const pl_config_t *c) {
  if (!st || !c) return -1;
  if (c->fs_in < 500) return -2;
  if (c->D != 1 && c->D != 2 && c->D != 4) return -3;
  if (c->L < 1 || c->L > PL_MAX_L) return -4;
  if (c->P < 1 || c->P > 13) return -5;
  if (c->Nu < 1 || c->Mb < 1 || c->H_log2 > 4 || c->Mb > 15 + c->H_log2) return -6;
  if (c->k < 1 || c->k > PL_MAX_K) return -7;
  if (c->n_sos > PL_MAX_SOS) return -8;
  if (c->P_hp < 1 || c->P_hp > 15 || c->P_g < 1 || c->P_g > 24 || c->P_f < 1 || c->P_f > 15) return -9;
  if (c->agc_seed_q15 <= 0 || c->delta_q30 < 0) return -10;
  if (c->dphi_min_q8 <= 0 || c->dphi_max_q8 <= c->dphi_min_q8) return -11;
  /* SPEC 3.3 biquad accumulator assertion: |acc| <= sum|coeff| * state limit < 2^56, state limit = (2^15-1) * 2^PL_BQ_FRAC */
  for (unsigned i = 0; i < c->n_sos; i++) {
    int64_t sum = 0;
    for (unsigned j = 0; j < 5; j++) sum += iabs64(c->sos_q30[i][j]);          /* <= 5 * 2^31: no overflow */
    if (sum > (((int64_t)1 << 56) - 1) / ((int64_t)PL_SIG_LIM << PL_BQ_FRAC)) return -12;
  }
  state_reset(st, c);
  return 0;
}

void pl_reset(pl_state_t *st) { state_reset(st, st->cfg); }

void pl_notify_fire(pl_state_t *st) { st->blank_cnt = st->cfg->blank_samples; }

pl_out_t pl_process_sample(pl_state_t *st, int32_t x) {
  const pl_config_t *c = st->cfg;
  const uint32_t sat0 = st->probe.n_u_sat;
  st->n_in++;
  int32_t u = pl_agc_step(st, x);
  int32_t y = pl_bq_step(st, pl_dc_step(st, u));
  if (++st->dec_cnt >= c->D) {
    st->dec_cnt = 0; st->ar_age = 0; st->have_ar = 1;
    pl_ar_step(st, y, &st->flags_ar);
  } else if (st->have_ar && st->ar_age < 255) {
    st->ar_age++;
  }
  if (st->blank_cnt > 0) st->blank_cnt--;
  pl_out_t o;
  memset(&o, 0, sizeof o);
  o.flags = (uint16_t)(st->flags_ar & (PL_ABS_FCAST | PL_SAT));
  if (st->n_in <= c->warmup_samples) o.flags |= PL_ABS_WARMUP;
  if (st->probe.n_u_sat != sat0) o.flags |= PL_SAT;
  o.phase_act = (uint16_t)(((uint64_t)st->phase_act + (uint64_t)asr_round((int64_t)st->dphi_q8 * st->ar_age, 8)) & 0xFFFFu);
  o.amp_q15 = st->amp_q15;
  o.dphi_q8 = st->dphi_q8;
  o.score_q15 = st->score_q15;
  return o;
}

size_t pl_process_block(pl_state_t *st, const int32_t *x, pl_out_t *out, size_t n) {
  for (size_t i = 0; i < n; i++) out[i] = pl_process_sample(st, x[i]);
  return n;
}

void pl_get_probe(const pl_state_t *st, pl_probe_t *p) {
  *p = st->probe;
  for (unsigned i = 0; i < PL_MAX_L; i++) p->w_q15[i] = st->w[i];
}
