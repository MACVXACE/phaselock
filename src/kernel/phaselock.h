/* PHASELOCK kernel: public C11 API, the contract between kernel, bindings and harness.
 * Spec: SPEC.md v0.4 §3–§5, §7.3–§7.4. Per-sample path: integer only, no heap, no float.
 * Fixed-point conventions:
 *   Qn    = signed value scaled by 2^n.
 *   angle = uint16 binary angle; 65536 = 2*pi. Unsigned wrap is the circular wrap.
 *   dphi  = int32 angular increment per INPUT sample, in angle units << 8 (Q8 fractional angle).
 */
#ifndef PHASELOCK_H
#define PHASELOCK_H
#include <stdint.h>
#include <stddef.h>

#define PL_MAX_L      16   /* L_max = 16 (SPEC §5, G2-HW-3) */
#define PL_MAX_K      16   /* forecast horizon in AR steps */
#define PL_MAX_SOS    4    /* band-pass biquad sections */
#define PL_LUT_N      256  /* frequency LUTs over 6..14 Hz */
#define PL_ACI_BINS   4

/* ---- output flags / abstain reasons (bitmask) ---- */
enum {
  PL_FIRE           = 1u << 0,
  PL_ABS_WARMUP     = 1u << 1,
  PL_ABS_GATE       = 1u << 2,  /* shared mask closed, or own-gate q_hat > tol */
  PL_ABS_FREQ       = 1u << 3,  /* FREQ_COLLAPSE / out of band (G2-HW-6) */
  PL_ABS_FCAST      = 1u << 4,  /* FCAST_UNSTABLE (G2-HW-9) */
  PL_ABS_REFRACTORY = 1u << 5,
  PL_ABS_NOCROSS    = 1u << 6,  /* target not crossed within this step */
  PL_SAT            = 1u << 7   /* a saturation occurred this sample (diagnostic) */
};

typedef enum { PL_GATE_NONE = 0, PL_GATE_SHARED = 1, PL_GATE_OWN = 2 } pl_gate_mode_t;

/* ---- configuration (all derived offline in Python; validated by pl_init) ---- */
typedef struct {
  int32_t  fs_in;           /* input rate, Hz (>= 500) */
  uint8_t  D;               /* decimation to AR rate: 1, 2 or 4 */
  uint8_t  L;               /* AR order, <= PL_MAX_L */
  uint8_t  P;               /* forgetting exponent: lambda = 1 - 2^-P */
  uint8_t  Nu, Mb;          /* DCD: max updates, bit levels */
  uint8_t  H_log2;          /* |w| <= 2^H_log2 (Q15 units: 2^(15+H_log2)) */
  uint8_t  k;               /* forecast horizon (AR steps) <= PL_MAX_K */
  uint8_t  P_hp, P_g, P_f;  /* DC block, AGC, freq-tracker EWMA exponents */
  uint8_t  n_sos;           /* band-pass sections <= PL_MAX_SOS */
  int32_t  sos_q30[PL_MAX_SOS][5]; /* b0 b1 b2 a1 a2 in Q2.30 */
  int32_t  delta_q30;       /* ridge delta, from calibration only, frozen (G2-HW-2) */
  int32_t  agc_seed_q15;    /* initial gain from calibration segment */
  /* LUTs indexed by frequency bin over [f_lo, f_hi] = [6, 14] Hz, PL_LUT_N bins */
  int16_t  lut_cos_q15[PL_LUT_N];      /* cos(omega_hat) at AR rate */
  int32_t  lut_csc_q15[PL_LUT_N];      /* 1/sin(omega_hat) at AR rate, Q15 (may exceed 2^15) */
  int16_t  lut_bp_phase[PL_LUT_N];     /* -angle(H_bp(f)) to ADD back, angle units (§3.2) */
  int32_t  dphi_min_q8, dphi_max_q8;   /* in-band limits (6..14 Hz) */
  int32_t  residual_advance_samples_q8;/* D_tot - k*T_ar - tau_comp, in input samples Q8 (§4) */
  uint16_t phi_target;      /* target phase at actuation, angle units (pi = 32768) */
  uint16_t refractory_frac_q8; /* refractory = frac * period; 0.8 -> 205 */
  uint16_t blank_samples;   /* simulated post-trigger blanking (S12) */
  uint32_t warmup_samples;
} pl_config_t;

/* ---- per-sample kernel output ---- */
typedef struct {
  uint16_t flags;           /* PL_* bitmask */
  uint16_t phase_act;       /* predicted phase at actuation instant, angle units */
  int16_t  fire_offset;     /* input samples from now until actuation-trigger, valid if PL_FIRE */
  int16_t  _pad;
  int32_t  amp_q15;         /* CORDIC amplitude */
  int32_t  dphi_q8;         /* tracked phase increment per input sample */
  int32_t  score_q15;       /* s = EWMA(e^2)/EWMA(y^2), reliability statistic */
} pl_out_t;

/* ---- diagnostics probe (T13 word-length probe, clamp counters) ---- */
typedef struct {
  uint8_t  max_bits_R, max_bits_r, max_bits_eu, max_bits_ridge, max_bits_bq_acc, max_bits_w;
  uint8_t  max_bits_fc, max_bits_qcos, max_bits_qcsc;   /* forecast accumulator; quadrature yk*cos and num*csc products */
  uint32_t n_w_clamp, n_e_sat, n_u_sat, n_updates;
  int32_t  w_q15[PL_MAX_L];
} pl_probe_t;

/* ---- gate: the SAME function is used for PHASELOCK and every baseline (SPEC §7.2-3) ---- */
typedef struct {
  pl_gate_mode_t mode;
  uint16_t phi_target;
  uint16_t refractory_frac_q8;
  int32_t  dphi_min_q8, dphi_max_q8;
  /* own gate (Mondrian ACI, §7.3) */
  int32_t  score_bin_edges_q15[PL_ACI_BINS - 1];  /* from S1 */
  uint16_t q_hat[PL_ACI_BINS];                    /* half-width, angle units */
  uint16_t theta_tol;                             /* fire iff q_hat[bin] <= theta_tol */
  uint16_t aci_gamma_q16, aci_alpha_q16;
  /* state */
  uint16_t prev_phase;
  uint32_t samples_since_fire;
  uint8_t  primed;
} pl_gate_t;

#ifdef __cplusplus
extern "C" {
#endif

/* Kernel lifecycle. pl_state_t is opaque in size only via pl_state_size(); callers allocate statically. */
typedef struct pl_state pl_state_t;
size_t   pl_state_size(void);                                  /* == sizeof(pl_state_t), T11 */
int      pl_init(pl_state_t *st, const pl_config_t *cfg);      /* 0 ok, <0 invalid config (-12: biquad sum|coeff| breaks the 2^56 accumulator bound); no alloc */
void     pl_reset(pl_state_t *st);                             /* == fresh pl_init (T7) */
pl_out_t pl_process_sample(pl_state_t *st, int32_t x_q15);     /* estimator only; gate not applied */
size_t   pl_process_block(pl_state_t *st, const int32_t *x_q15, pl_out_t *out, size_t n);
void     pl_get_probe(const pl_state_t *st, pl_probe_t *probe);
void     pl_notify_fire(pl_state_t *st);                       /* starts blanking (S12) */

/* Gate + scheduler. Inputs are method-agnostic:
 *   phase_act: method's phase already compensated to the actuation instant (§4 rules)
 *   dphi_q8:   shared-tracker phase increment for that method's stream
 *   mask_open: shared-gate mask bit for this sample (byte-identical across methods, T14)
 *   score_q15: reliability statistic (own gate only; ignored otherwise)
 * Returns PL_FIRE or an abstain bitmask; *fire_offset set when firing. */
void     pl_gate_init(pl_gate_t *g);                          /* resets state, keeps params */
uint16_t pl_gate_step(pl_gate_t *g, uint16_t phase_act, int32_t dphi_q8,
                      uint8_t mask_open, int32_t score_q15, int16_t *fire_offset);
/* Delayed ACI label (§7.4): circular error of a past trigger in bin b, angle units. */
void     pl_gate_label(pl_gate_t *g, uint8_t bin, uint16_t err_angle);

#ifdef __cplusplus
}
#endif
#endif /* PHASELOCK_H */
