/* Integer helpers. Every right shift of a signed value goes through asr()/asr_round().
 * Rounding mode everywhere: round half up (toward +inf) via asr_round(). Saturation is symmetric. */
#ifndef PL_ARITH_H
#define PL_ARITH_H
#include <stdint.h>

/* Arithmetic shift right, defined for negative values without relying on implementation-defined >>. */
static inline int64_t asr(int64_t v, unsigned s) {
  if (s == 0) return v;
  if (s > 62) s = 62;
  return (v >= 0) ? (v >> s) : -(((-(v + 1)) >> s) + 1);
}
/* Round half up: floor((v + 2^(s-1)) / 2^s). Caller guarantees v + 2^(s-1) does not overflow. */
static inline int64_t asr_round(int64_t v, unsigned s) {
  if (s == 0) return v;
  return asr(v + ((int64_t)1 << (s - 1)), s);
}
/* Saturate to +-lim (symmetric, lim > 0). */
static inline int64_t sat_sym(int64_t v, int64_t lim) {
  return v > lim ? lim : (v < -lim ? -lim : v);
}
static inline int64_t iabs64(int64_t v) { return v < 0 ? -v : v; }
/* Number of bits of |v|: |v| < 2^bits. 0 for v == 0. */
static inline unsigned bitlen64(int64_t v) {
  uint64_t m = (uint64_t)iabs64(v);
  return m ? 64u - (unsigned)__builtin_clzll(m) : 0u;
}
#endif
