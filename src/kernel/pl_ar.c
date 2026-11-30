/* S5 leading-element ridge DCD-RLS AR(L), S6 forecast + FCAST_UNSTABLE guard, S7 two-sample quadrature,
 * S8/S9 phase + frequency tracker, band-pass phase compensation, residual advance.
 * Formats: y,u,w Q15 (w int32, |w| <= H = 2^(15+H_log2)); R,r int64 Q30 (r holds the DCD residual);
 * e Q15 saturated +-2^24; forecasts and quadrature Q(15+PL_FC_FRAC) saturated +-2^20 (integer units); amp_q15 rounded back to Q15.
 * Rounding: asr_round (half up) for value conversions; floor asr for the forgetting terms R - (R>>P). */
#include "pl_internal.h"

static void note_bits(uint8_t *m, int64_t v) {
  unsigned b = bitlen64(v);
  if (b > *m) *m = (uint8_t)b;
}

/* t * d with d = 2^q (Q15 step): Q30 * Q15 -> Q45, >>15 back to Q30 */
static int64_t scale_step(int64_t t, int q) {
  return (q >= 15) ? (t * ((int64_t)1 << (q - 15))) : asr(t, (unsigned)(15 - q));
}

static void dcd_solve(pl_state_t *st) {
  const pl_config_t *c = st->cfg;
  const unsigned L = c->L;
  const int64_t delta = c->delta_q30;
  const int64_t Hq = (int64_t)1 << (15 + c->H_log2);
  unsigned updates = 0;
  for (int b = 1; b <= (int)c->Mb && updates < c->Nu; b++) {
    const int q = 15 + (int)c->H_log2 - b;
    while (updates < c->Nu) {
      unsigned p = 0; int64_t best = -1;
      for (unsigned i = 0; i < L; i++) { int64_t a = iabs64(st->r[i]); if (a > best) { best = a; p = i; } }
      int64_t rpp = st->R[p][p] + delta;
      int64_t thr = (q >= 16) ? (rpp * ((int64_t)1 << (q - 16))) : asr(rpp, (unsigned)(16 - q));  /* (d/2)*Reff_pp in Q30 */
      if (best <= thr) break;
      const int pos = st->r[p] > 0;
      int64_t nw = (int64_t)st->w[p] + (pos ? ((int64_t)1 << q) : -((int64_t)1 << q));
      if (nw > Hq || nw < -Hq) { st->probe.n_w_clamp++; break; }
      st->w[p] = (int32_t)nw;
      note_bits(&st->probe.max_bits_w, nw);
      for (unsigned i = 0; i < L; i++) {
        int64_t t = scale_step(st->R[i][p] + ((i == p) ? delta : 0), q);
        st->r[i] -= pos ? t : -t;
      }
      updates++; st->probe.n_updates++;
    }
  }
}

int pl_lut_index(const pl_state_t *st, int32_t dphi_q8) {
  int64_t idx = asr_round(((int64_t)dphi_q8 - st->cfg->dphi_min_q8) * st->idx_mul, 24);
  return (int)(idx < 0 ? 0 : (idx > PL_LUT_N - 1 ? PL_LUT_N - 1 : idx));
}

static unsigned ewma_shift(const pl_config_t *c) { return c->P_g > 4 ? (unsigned)c->P_g - 4u : 1u; }

void pl_ar_step(pl_state_t *st, int32_t yin, uint16_t *flags) {
  const pl_config_t *c = st->cfg;
  const unsigned L = c->L, P = c->P, K = c->k;
  const int blank = st->blank_cnt > 0;
  pl_probe_t *pr = &st->probe;
  *flags = 0;

  int64_t acc = 0;
  for (unsigned i = 0; i < L; i++) acc += (int64_t)st->w[i] * st->hist[i];
  int64_t pred = asr_round(acc, 15);
  int64_t y;
  const unsigned pw = ewma_shift(c);

  if (blank) {
    y = sat_sym(pred, PL_SIG_LIM);               /* forecast replaces input; RLS frozen (R, r, w untouched) */
  } else {
    y = yin;
    int64_t e = y - pred;
    if (e > PL_E_LIM || e < -PL_E_LIM) { pr->n_e_sat++; *flags |= PL_SAT; e = sat_sym(e, PL_E_LIM); }
    /* R: shift the diagonal (bit-identical to the full outer-product recursion), recompute row/col 0 */
    for (unsigned i = L - 1; i >= 1; i--)
      for (unsigned j = L - 1; j >= 1; j--) st->R[i][j] = st->R[i - 1][j - 1];
    for (unsigned j = 0; j < L; j++) {
      int64_t v = st->R[0][j] - asr(st->R[0][j], P) + (int64_t)st->hist[0] * st->hist[j];
      st->R[0][j] = v; st->R[j][0] = v;
      note_bits(&pr->max_bits_R, v);
    }
    const int64_t dp = asr(c->delta_q30, P);
    for (unsigned i = 0; i < L; i++) {
      int64_t eu = e * st->hist[i];
      int64_t rid = dp * st->w[i];
      note_bits(&pr->max_bits_eu, eu);
      note_bits(&pr->max_bits_ridge, rid);
      st->r[i] = st->r[i] - asr(st->r[i], P) + eu - asr_round(rid, 15);
      note_bits(&pr->max_bits_r, st->r[i]);
    }
    dcd_solve(st);
    st->abs_ewma += asr_round(((int64_t)iabs64(y) << 8) - st->abs_ewma, pw);
    st->ee += asr_round(((e * e) << 8) - st->ee, pw);
    st->yy += asr_round(((y * y) << 8) - st->yy, pw);
  }
  for (unsigned i = L - 1; i >= 1; i--) st->hist[i] = st->hist[i - 1];
  st->hist[0] = (int32_t)y;

  /* reliability statistic s = EWMA(e^2)/EWMA(y^2), Q15, capped at 2^30 */
  {
    int64_t ee = st->ee, yy = st->yy;
    unsigned bl = bitlen64(yy);
    if (bl > 32) { ee = asr(ee, bl - 32); yy = asr(yy, bl - 32); }
    if (yy <= 0) st->score_q15 = 0;
    else if (ee >= (yy << 15)) st->score_q15 = 1 << 30;
    else st->score_q15 = (int32_t)((ee << 15) / yy);
  }

  /* S6 forecast, Q(15+PL_FC_FRAC): z[0..L-1] = y(m-L+1..m), z[L+j-1] = yhat(m+j). Rounding the forecast to the integer LSB
   * put 0.3 LSB of noise on yhat, which the quadrature (1/sin(omega) ~ 4 at 250 Hz) turns into ~1 LSB on Q: 0.2-0.3 deg at the
   * ~300 LSB band-limited EEG amplitude. */
  int32_t z[PL_MAX_L + PL_MAX_K];
  for (unsigned t = 0; t < L; t++) z[t] = (int32_t)((int64_t)st->hist[L - 1 - t] * ((int64_t)1 << PL_FC_FRAC));
  int64_t mx = 0;
  int unstable = 0;
  for (unsigned j = 1; j <= K; j++) {
    int64_t a = 0;
    for (unsigned i = 1; i <= L; i++) a += (int64_t)st->w[i - 1] * z[L + j - 1 - i];
    note_bits(&pr->max_bits_fc, a);
    int64_t v = asr_round(a, 15);
    if (v > ((int64_t)PL_FC_LIM << PL_FC_FRAC) || v < -((int64_t)PL_FC_LIM << PL_FC_FRAC)) {
      v = sat_sym(v, (int64_t)PL_FC_LIM << PL_FC_FRAC); unstable = 1; *flags |= PL_SAT;
    }
    z[L + j - 1] = (int32_t)v;
    if (iabs64(v) > mx) mx = iabs64(v);
  }
  if (unstable || (mx << 8) > ((4 * st->abs_ewma) << PL_FC_FRAC)) { *flags |= PL_ABS_FCAST; return; }

  /* S7 quadrature at the tracked frequency */
  const int idx = pl_lut_index(st, st->dphi_q8);
  const int64_t yk = z[L + K - 1], ykm1 = z[L + K - 2];
  note_bits(&pr->max_bits_qcos, yk * c->lut_cos_q15[idx]);
  int64_t num = asr_round(yk * c->lut_cos_q15[idx], 15) - ykm1;
  note_bits(&pr->max_bits_qcsc, num * c->lut_csc_q15[idx]);
  int64_t Qv = sat_sym(asr_round(num * c->lut_csc_q15[idx], 15), (int64_t)1 << 30);
  /* y = A cos(th): Q = -A sin(th), so the analytic signal is (I, -Q) */
  uint16_t phi = st->phi; int32_t amp = 0;
  pl_cordic((int32_t)yk, (int32_t)-Qv, &phi, &amp);
  st->amp_q15 = (int32_t)asr_round(amp, PL_FC_FRAC);

  /* S9 frequency tracker (per input sample, Q8); holds while the analytic vector is zero */
  if (st->have_phase && (yk != 0 || Qv != 0)) {
    int32_t diff = (int16_t)(uint16_t)(phi - st->phi);
    unsigned ds = c->D == 4 ? 2u : (c->D == 2 ? 1u : 0u);
    int64_t tgt = asr((int64_t)diff * 256, ds);
    st->dphi_q8 += (int32_t)asr_round(tgt - st->dphi_q8, c->P_f);
  }
  st->have_phase = 1;
  st->phi = phi;
  int64_t pa = (int64_t)phi + c->lut_bp_phase[idx] + asr_round((int64_t)st->dphi_q8 * c->residual_advance_samples_q8, 16);
  st->phase_act = (uint16_t)((uint64_t)pa & 0xFFFFu);
}
