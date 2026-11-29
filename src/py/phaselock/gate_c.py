"""ctypes wrapper that gives the C pl_gate_step/pl_gate_label the same interface as gate.Gate (T14)."""
import ctypes as C

from phaselock import kernel as K


class CGate:
    def __init__(self, mode=1, phi_target=32768, refractory_frac_q8=205, dphi_min_q8=1, dphi_max_q8=2**31 - 1,
                 score_bin_edges_q15=(0, 0, 0), theta_tol=65535, aci_gamma_q16=0, aci_alpha_q16=6554, lib=None):
        self.lib = lib or K.load_lib()
        g = K.Gate()
        g.mode, g.phi_target, g.refractory_frac_q8 = mode, phi_target, refractory_frac_q8
        g.dphi_min_q8, g.dphi_max_q8 = dphi_min_q8, dphi_max_q8
        for i, e in enumerate(score_bin_edges_q15):
            g.score_bin_edges_q15[i] = e
        g.theta_tol, g.aci_gamma_q16, g.aci_alpha_q16 = theta_tol, aci_gamma_q16, aci_alpha_q16
        self.g = g
        self._off = C.c_int16(0)
        self._ref_g, self._ref_off = C.byref(g), C.byref(self._off)
        self.lib.pl_gate_init(self._ref_g)

    @property
    def q_hat(self):
        return list(self.g.q_hat)

    @q_hat.setter
    def q_hat(self, v):
        for i, q in enumerate(v):
            self.g.q_hat[i] = q

    def reset(self):
        self.lib.pl_gate_init(self._ref_g)

    def step(self, phase_act, dphi, mask_open, score=0):
        f = self.lib.pl_gate_step(self._ref_g, phase_act, dphi, mask_open, score, self._ref_off)
        return f, (self._off.value if f & K.FIRE else 0)

    def label(self, b, err_angle):
        self.lib.pl_gate_label(self._ref_g, b, err_angle)
