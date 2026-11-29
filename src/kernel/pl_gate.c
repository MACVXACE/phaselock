/* Shared gate + scheduler (S10/S11/S12 refractory). Used by PHASELOCK and every baseline phase stream.
 * Input phase_act is already compensated to the actuation instant for a trigger issued at THIS input sample.
 * The target is crossed within the next sample iff 0 < delta <= dphi, delta = (phi* - phase_act) mod 2^16. */
#include "pl_internal.h"

#define SSF_MAX 0x7FFFFFFFu

void pl_gate_init(pl_gate_t *g) {
  g->prev_phase = 0;
  g->samples_since_fire = SSF_MAX;   /* not refractory at start */
  g->primed = 0;
}

static unsigned score_bin(const pl_gate_t *g, int32_t s) {
  unsigned b = 0;
  for (unsigned i = 0; i < PL_ACI_BINS - 1; i++) if (s >= g->score_bin_edges_q15[i]) b = i + 1;
  return b;
}

uint16_t pl_gate_step(pl_gate_t *g, uint16_t phase_act, int32_t dphi_q8, uint8_t mask_open,
                      int32_t score_q15, int16_t *fire_offset) {
  if (g->samples_since_fire < SSF_MAX) g->samples_since_fire++;
  g->prev_phase = phase_act; g->primed = 1;
  /* FREQ_COLLAPSE / out-of-band guard first: it also guarantees dphi > 0 before any divide (G2-HW-6) */
  if (dphi_q8 < g->dphi_min_q8 || dphi_q8 > g->dphi_max_q8 || dphi_q8 <= 0) return PL_ABS_FREQ;
  /* refractory: elapsed angle ss*dphi/256 < frac/256 * 65536  <=>  ss*dphi < frac * 65536 (no divide) */
  if ((uint64_t)g->samples_since_fire * (uint64_t)dphi_q8 < (uint64_t)g->refractory_frac_q8 * 65536u)
    return PL_ABS_REFRACTORY;
  if (g->mode == PL_GATE_SHARED) {
    if (!mask_open) return PL_ABS_GATE;
  } else if (g->mode == PL_GATE_OWN) {
    if (g->q_hat[score_bin(g, score_q15)] > g->theta_tol) return PL_ABS_GATE;
  }
  int64_t delta_q8 = (int64_t)((uint16_t)(g->phi_target - phase_act)) * 256;
  if (delta_q8 <= 0 || delta_q8 > dphi_q8) return PL_ABS_NOCROSS;
  /* one integer divide, per candidate only: offset = round(delta / dphi) in input samples */
  *fire_offset = (int16_t)((2 * delta_q8 + dphi_q8) / (2 * (int64_t)dphi_q8));
  g->samples_since_fire = 0;
  return PL_FIRE;
}

/* Mondrian ACI: q <- q + gamma*(1[eps > q] - alpha), Q16 gamma/alpha, q saturated to [0, 65535]. */
void pl_gate_label(pl_gate_t *g, uint8_t bin, uint16_t err_angle) {
  if (bin >= PL_ACI_BINS) return;
  int64_t q = g->q_hat[bin];
  int64_t up = (int64_t)g->aci_gamma_q16 * (65536 - (int64_t)g->aci_alpha_q16);
  int64_t dn = (int64_t)g->aci_gamma_q16 * (int64_t)g->aci_alpha_q16;
  q += (err_angle > g->q_hat[bin]) ? asr_round(up, 16) : -asr_round(dn, 16);
  g->q_hat[bin] = (uint16_t)sat_sym(q < 0 ? 0 : q, 65535);
}
