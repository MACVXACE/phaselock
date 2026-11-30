/* Prints offsetof() of the pl_gate_t / pl_out_t fields that web/js/core.js writes or reads, from the real C header (not ctypes). */
#include <stddef.h>
#include <stdio.h>
#include "phaselock.h"
int main(void) {
  printf("{\"sizeof\":{\"gate\":%zu,\"out\":%zu},\"gate\":{\"mode\":%zu,\"phi_target\":%zu,\"refractory_frac_q8\":%zu,\"dphi_min_q8\":%zu,"
         "\"dphi_max_q8\":%zu,\"theta_tol\":%zu,\"aci_alpha_q16\":%zu},\"out\":{\"flags\":%zu,\"phase_act\":%zu,\"amp_q15\":%zu,\"dphi_q8\":%zu}}\n",
         sizeof(pl_gate_t), sizeof(pl_out_t), offsetof(pl_gate_t, mode), offsetof(pl_gate_t, phi_target), offsetof(pl_gate_t, refractory_frac_q8),
         offsetof(pl_gate_t, dphi_min_q8), offsetof(pl_gate_t, dphi_max_q8), offsetof(pl_gate_t, theta_tol), offsetof(pl_gate_t, aci_alpha_q16),
         offsetof(pl_out_t, flags), offsetof(pl_out_t, phase_act), offsetof(pl_out_t, amp_q15), offsetof(pl_out_t, dphi_q8));
  return 0;
}
