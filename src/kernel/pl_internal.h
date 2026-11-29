/* Internal state and stage functions. Not part of the public contract; tests include it. */
#ifndef PL_INTERNAL_H
#define PL_INTERNAL_H
#include "phaselock.h"
#include "pl_arith.h"

#define PL_SIG_LIM   32767      /* |u| < 2^15 entering the AR stage (G2-HW-1) */
#define PL_X_LIM     8388607    /* input saturation, 2^23 - 1 */
#define PL_E_LIM     16777216   /* |e| <= 2^24 */
#define PL_GAIN_FRAC 20         /* AGC gain state: Q20 in int64 */
#define PL_AGC_BG    32         /* gain update interval, input samples */
#define PL_AGC_SLEW  4          /* per update relative slew 2^-4 */
#define PL_P_FLOOR   256        /* AGC power floor (p is x^2 scaled by 2^8) */
#define PL_FC_LIM    (1 << 20)  /* forecast saturation */
#define PL_FC_FRAC   8         /* extra fractional bits on forecast samples and the quadrature (S6/S7) */
#define PL_BQ_FRAC   8         /* extra fractional bits in biquad states / inter-section signals */

typedef struct { int32_t x1, x2, y1, y2; } pl_bq_t;

struct pl_state {
  const pl_config_t *cfg;          /* must outlive the state */
  /* S1 AGC: p = EWMA(x^2) in Q8 (int64); gain Q20 (int64) */
  int64_t  agc_p, agc_g;
  uint32_t agc_cnt;
  /* S2 DC block: x1 Q0 (AGC out, Q15 units), y1 in Q8 extra bits */
  int32_t  dc_x1, dc_y1;
  /* S3 */
  pl_bq_t  bq[PL_MAX_SOS];
  /* S4 */
  uint8_t  dec_cnt, ar_age, have_phase, have_ar;
  /* S5/S6 */
  int64_t  R[PL_MAX_L][PL_MAX_L];  /* Q30 */
  int64_t  r[PL_MAX_L];            /* Q30 residual */
  int32_t  w[PL_MAX_L];            /* Q15 */
  int32_t  hist[PL_MAX_L];         /* hist[0] = y(m-1), Q15 */
  int64_t  abs_ewma;               /* |y| * 2^8, fast EWMA */
  int64_t  ee, yy;                 /* EWMA(e^2), EWMA(y^2), Q8 extra */
  /* S7-S9 */
  int64_t  idx_mul;                /* Q24: 255/(dphi_max-dphi_min); Q16 left ~6 significant bits (range ~2.7e5) */
  int32_t  dphi_q8;                /* per input sample */
  int32_t  amp_q15, score_q15;
  uint16_t phi, phase_act;         /* last AR-step phase (fcast) and compensated phase_act */
  uint16_t flags_ar;
  /* control */
  uint32_t n_in;
  uint16_t blank_cnt;
  pl_probe_t probe;
};

/* stage functions, exposed for unit tests */
/* pl_agc.c: 1/sqrt(p) = (L/2^15) * 2^-sh for p >= 1; returns L in (2^14, 2^15]. */
int32_t pl_rsqrt_q15(uint64_t p, unsigned *sh);
int32_t pl_agc_step(pl_state_t *st, int32_t x);          /* returns u in Q15 units, saturated */
/* pl_dsp.c */
int32_t pl_dc_step(pl_state_t *st, int32_t u);
int32_t pl_bq_step(pl_state_t *st, int32_t y);
/* pl_cordic.c: vectoring; angle uint16 (65536 = 2pi), amp = |(x,y)| in input units */
void    pl_cordic(int32_t x, int32_t y, uint16_t *ang, int32_t *amp);
/* pl_ar.c: LUT row for a tracked dphi (Q8 per input sample): nearest of PL_LUT_N bins over [dphi_min, dphi_max], clamped */
int     pl_lut_index(const pl_state_t *st, int32_t dphi_q8);
/* pl_ar.c: one AR-rate step with new decimated sample y; fills st outputs */
void    pl_ar_step(pl_state_t *st, int32_t y, uint16_t *flags);
#endif
