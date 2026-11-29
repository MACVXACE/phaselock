/* S8 CORDIC vectoring, 16 iterations. Inputs are CLZ-normalised so max(|x|,|y|) lies in [2^27, 2^28),
 * which keeps 16 iterations of x + (y>>i) within int32 (growth K = 1.6468 -> < 2^29). Angle: uint16 (65536 = 2pi), accumulated with 4 extra fractional bits.
 * Amplitude is divided by K (x 39797 / 2^16) and the normalisation shift is undone. */
#include "pl_internal.h"

static const int32_t ATAN_TAB[16] = { 131072, 77376, 40884, 20753, 10417, 5213, 2607, 1304, 652, 326, 163, 81, 41, 20, 10, 5 };  /* angle units * 16 */
#define CORDIC_INV_K_Q16 39797   /* 1/1.64676 * 2^16 */

void pl_cordic(int32_t x, int32_t y, uint16_t *ang, int32_t *amp) {
  int64_t mx = iabs64(x) > iabs64(y) ? iabs64(x) : iabs64(y);
  if (mx == 0) { *amp = 0; return; }                          /* *ang left unchanged: phase holds */
  int lz = __builtin_clz((uint32_t)mx);                          /* mx < 2^31 by caller contract */
  int sh = lz - 4;                                               /* put the MSB at bit 27 */
  int32_t xn, yn;
  if (sh >= 0) { xn = (int32_t)((int64_t)x * ((int64_t)1 << sh)); yn = (int32_t)((int64_t)y * ((int64_t)1 << sh)); }
  else { xn = (int32_t)asr_round(x, (unsigned)-sh); yn = (int32_t)asr_round(y, (unsigned)-sh); }
  int32_t z = 0;
  if (xn < 0) {                                                  /* pre-rotate by +-90 deg into the right half plane */
    int32_t t = xn;
    if (yn >= 0) { xn = yn; yn = -t; z = 16384 * 16; }
    else         { xn = -yn; yn = t; z = -16384 * 16; }
  }
  for (unsigned i = 0; i < 16; i++) {
    int32_t xs = (int32_t)asr(xn, i), ys = (int32_t)asr(yn, i);
    if (yn >= 0) { xn += ys; yn -= xs; z += ATAN_TAB[i]; }
    else         { xn -= ys; yn += xs; z -= ATAN_TAB[i]; }
  }
  *ang = (uint16_t)((uint32_t)asr_round(z, 4) & 0xFFFFu);
  int64_t a = asr_round((int64_t)xn * CORDIC_INV_K_Q16, 16);
  *amp = (int32_t)((sh >= 0) ? asr_round(a, (unsigned)sh) : (a << -sh));
}
