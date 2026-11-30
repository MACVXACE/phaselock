"""Pure-Python INTEGER mirror of the C kernel (test-only, never benchmarked): the same fixed-point arithmetic, statement by
statement, with Python ints (arbitrary precision, so any C overflow would show up as a mismatch against the kernel's -ftrapv-clean
output). Used to show that the kernel's non-convergent DCD-RLS decision flips are deterministic integer behaviour, not a defect
(SPEC 3.4 / A3, audit F-4): the mirror must reproduce the C output stream and probe counters BIT-EXACTLY.
Lookup tables (rsqrt, atan) are parsed from the C sources so they cannot drift. Blanking (pl_notify_fire) is not mirrored."""
import re
from pathlib import Path

import numpy as np
from phaselock import kernel as K

SRC = Path(K.ROOT) / "src" / "kernel"
SIG, XLIM, ELIM, FCLIM, FCF, BQF, GF = 32767, 8388607, 16777216, 1 << 20, 8, 8, 20


def _tab(path, name):
    txt = (SRC / path).read_text()
    body = re.search(name + r"\[\d+\]\s*=\s*\{(.*?)\}", txt, re.S).group(1)
    return [int(v) for v in re.findall(r"-?\d+", body)]


RSQRT = _tab("pl_agc.c", "RSQRT_LUT")
ATAN = _tab("pl_cordic.c", "ATAN_TAB")
assert len(RSQRT) == 64 and len(ATAN) == 16
RS_END, INV_SQRT2, INV_K = 23170, 23170, 39797


def asr(v, s):
    return v >> s                      # Python >> on ints is floor (arithmetic shift)


def asr_r(v, s):
    return v if s == 0 else (v + (1 << (s - 1))) >> s


def sat(v, lim):
    return lim if v > lim else (-lim if v < -lim else v)


def cdiv(a, b):                        # C integer division (truncates toward zero)
    q = abs(a) // abs(b)
    return q if (a >= 0) == (b >= 0) else -q


def rsqrt(p):
    p = max(p, 1)
    n = p.bit_length() - 1
    frac = ((p >> (n - 32)) if n >= 32 else (p << (32 - n))) & 0xFFFFFFFF
    idx = frac >> 26
    lo = RSQRT[idx]
    hi = RS_END if idx == 63 else RSQRT[idx + 1]
    t = (frac >> 6) & 0xFFFFF
    L = lo + asr_r((hi - lo) * t, 20)
    if n & 1:
        L = asr_r(L * INV_SQRT2, 15)
    return L, n >> 1


def cordic(x, y, ang):
    mx = max(abs(x), abs(y))
    if mx == 0:
        return ang, 0
    sh = (32 - mx.bit_length()) - 4
    if sh >= 0:
        xn, yn = x << sh, y << sh
    else:
        xn, yn = asr_r(x, -sh), asr_r(y, -sh)
    z = 0
    if xn < 0:
        t = xn
        if yn >= 0:
            xn, yn, z = yn, -t, 16384 * 16
        else:
            xn, yn, z = -yn, t, -16384 * 16
    for i in range(16):
        xs, ys = xn >> i, yn >> i
        if yn >= 0:
            xn, yn, z = xn + ys, yn - xs, z + ATAN[i]
        else:
            xn, yn, z = xn - ys, yn + xs, z - ATAN[i]
    a = asr_r(xn * INV_K, 16)
    return asr_r(z, 4) & 0xFFFF, (asr_r(a, sh) if sh >= 0 else a << -sh)


class IntMirror:
    def __init__(self, cfg):
        c = self.c = cfg
        assert c.blank_samples == 0
        s = c.agc_seed_q15
        self.agc_g = s << (GF - 15)
        self.agc_p = max((1 << 60) // (s * s), 256)
        self.agc_cnt = 0
        self.dc_x1 = self.dc_y1 = 0
        self.bq = [[0, 0, 0, 0] for _ in range(c.n_sos)]
        self.dec_cnt = self.ar_age = 0
        self.have_phase = self.have_ar = False
        L = c.L
        self.R = [[0] * L for _ in range(L)]; self.r = [0] * L; self.w = [0] * L; self.hist = [0] * L
        self.abs_ewma = self.ee = self.yy = 0
        self.idx_mul = (255 << 24) // (c.dphi_max_q8 - c.dphi_min_q8)
        self.dphi_q8 = (c.dphi_min_q8 + c.dphi_max_q8) // 2
        self.amp_q15 = self.score_q15 = 0
        self.phi = self.phase_act = 0
        self.flags_ar = 0
        self.n_in = 0
        self.n_u_sat = self.n_e_sat = self.n_w_clamp = self.n_updates = 0
        self.sos = [[int(c.sos_q30[i][j]) for j in range(5)] for i in range(c.n_sos)]
        self.lut_cos = list(c.lut_cos_q15); self.lut_csc = list(c.lut_csc_q15); self.lut_bp = list(c.lut_bp_phase)

    # S1
    def agc(self, x):
        c = self.c
        xs = sat(x, XLIM)
        xx8 = (xs * xs) << 8
        if xx8 > 16 * self.agc_p:
            xx8 = 16 * self.agc_p
        self.agc_p += asr_r(xx8 - self.agc_p, c.P_g)
        self.agc_cnt += 1
        if self.agc_cnt >= 32:
            self.agc_cnt = 0
            p = max(self.agc_p, 256)
            L, sh = rsqrt(p)
            tgt = (L << (GF - sh)) if sh <= GF else asr_r(L, sh - GF)
            step = max(asr(self.agc_g, 4), 1)
            tgt = min(tgt, self.agc_g + step)
            tgt = max(tgt, self.agc_g - step)
            self.agc_g = tgt
        u = asr_r(xs * self.agc_g, GF)
        if u > SIG or u < -SIG:
            self.n_u_sat += 1
            u = sat(u, SIG)
        return u

    # S2
    def dc(self, u):
        yq = (u - self.dc_x1) * 256 + self.dc_y1 - asr(self.dc_y1, self.c.P_hp)
        self.dc_x1 = u
        yq = sat(yq, SIG * 256)
        self.dc_y1 = yq
        return asr_r(yq, 8)

    # S3
    def biquad(self, y):
        v = y << BQF
        lim = SIG << BQF
        for i in range(self.c.n_sos):
            b0, b1, b2, a1, a2 = self.sos[i]
            x1, x2, y1, y2 = self.bq[i]
            acc = b0 * v + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2
            out = asr_r(acc, 30)
            if out > lim or out < -lim:
                self.n_u_sat += 1
                out = sat(out, lim)
            self.bq[i] = [v, x1, out, y1]
            v = out
        return asr_r(v, BQF)

    def lut_index(self, d):
        idx = asr_r((d - self.c.dphi_min_q8) * self.idx_mul, 24)
        return 0 if idx < 0 else (255 if idx > 255 else idx)

    def dcd(self):
        c = self.c
        L, delta = c.L, c.delta_q30
        Hq = 1 << (15 + c.H_log2)
        R, r, w = self.R, self.r, self.w
        updates = 0
        for b in range(1, c.Mb + 1):
            if updates >= c.Nu:
                break
            q = 15 + c.H_log2 - b
            while updates < c.Nu:
                p, best = 0, -1
                for i in range(L):
                    a = abs(r[i])
                    if a > best:
                        best, p = a, i
                rpp = R[p][p] + delta
                thr = rpp * (1 << (q - 16)) if q >= 16 else asr(rpp, 16 - q)
                if best <= thr:
                    break
                pos = r[p] > 0
                nw = w[p] + ((1 << q) if pos else -(1 << q))
                if nw > Hq or nw < -Hq:
                    self.n_w_clamp += 1
                    break
                w[p] = nw
                for i in range(L):
                    t = R[i][p] + (delta if i == p else 0)
                    t = t * (1 << (q - 15)) if q >= 15 else asr(t, 15 - q)
                    r[i] -= t if pos else -t
                updates += 1
                self.n_updates += 1

    def ar_step(self, yin):
        c = self.c
        L, P, K_ = c.L, c.P, c.k
        w, hist, R, r = self.w, self.hist, self.R, self.r
        pw = c.P_g - 4 if c.P_g > 4 else 1
        flags = 0
        pred = asr_r(sum(w[i] * hist[i] for i in range(L)), 15)
        y = yin
        e = y - pred
        if e > ELIM or e < -ELIM:
            self.n_e_sat += 1
            flags |= K.SAT
            e = sat(e, ELIM)
        for i in range(L - 1, 0, -1):
            for j in range(L - 1, 0, -1):
                R[i][j] = R[i - 1][j - 1]
        for j in range(L):
            v = R[0][j] - asr(R[0][j], P) + hist[0] * hist[j]
            R[0][j] = v; R[j][0] = v
        dp = asr(c.delta_q30, P)
        for i in range(L):
            r[i] = r[i] - asr(r[i], P) + e * hist[i] - asr_r(dp * w[i], 15)
        self.dcd()
        self.abs_ewma += asr_r((abs(y) << 8) - self.abs_ewma, pw)
        self.ee += asr_r(((e * e) << 8) - self.ee, pw)
        self.yy += asr_r(((y * y) << 8) - self.yy, pw)
        for i in range(L - 1, 0, -1):
            hist[i] = hist[i - 1]
        hist[0] = y
        ee, yy = self.ee, self.yy
        bl = yy.bit_length() if yy > 0 else (-yy).bit_length()
        if bl > 32:
            ee, yy = asr(ee, bl - 32), asr(yy, bl - 32)
        if yy <= 0:
            self.score_q15 = 0
        elif ee >= (yy << 15):
            self.score_q15 = 1 << 30
        else:
            self.score_q15 = cdiv(ee << 15, yy)
        z = [hist[L - 1 - t] << FCF for t in range(L)] + [0] * K_
        mx, unstable = 0, False
        big = FCLIM << FCF
        for j in range(1, K_ + 1):
            a = sum(w[i - 1] * z[L + j - 1 - i] for i in range(1, L + 1))
            v = asr_r(a, 15)
            if v > big or v < -big:
                v = sat(v, big); unstable = True; flags |= K.SAT
            z[L + j - 1] = v
            mx = max(mx, abs(v))
        if unstable or (mx << 8) > ((4 * self.abs_ewma) << FCF):
            flags |= K.ABS_FCAST
            self.flags_ar = flags
            return
        idx = self.lut_index(self.dphi_q8)
        yk, ykm1 = z[L + K_ - 1], z[L + K_ - 2]
        num = asr_r(yk * self.lut_cos[idx], 15) - ykm1
        Qv = sat(asr_r(num * self.lut_csc[idx], 15), 1 << 30)
        phi, amp = cordic(yk, -Qv, self.phi)
        self.amp_q15 = asr_r(amp, FCF)
        if self.have_phase and (yk != 0 or Qv != 0):
            d = (phi - self.phi) & 0xFFFF
            diff = d - 65536 if d >= 32768 else d
            ds = 2 if c.D == 4 else (1 if c.D == 2 else 0)
            tgt = asr(diff * 256, ds)
            self.dphi_q8 += asr_r(tgt - self.dphi_q8, c.P_f)
        self.have_phase = True
        self.phi = phi
        pa = phi + self.lut_bp[idx] + asr_r(self.dphi_q8 * c.residual_advance_samples_q8, 16)
        self.phase_act = pa & 0xFFFF
        self.flags_ar = flags

    def process(self, x):
        c = self.c
        n = len(x)
        out = np.zeros(n, dtype=K.OUT_DTYPE)
        for i in range(n):
            sat0 = self.n_u_sat
            self.n_in += 1
            y = self.biquad(self.dc(self.agc(int(x[i]))))
            self.dec_cnt += 1
            if self.dec_cnt >= c.D:
                self.dec_cnt = 0; self.ar_age = 0; self.have_ar = True
                self.ar_step(y)
            elif self.have_ar and self.ar_age < 255:
                self.ar_age += 1
            f = self.flags_ar & (K.ABS_FCAST | K.SAT)
            if self.n_in <= c.warmup_samples:
                f |= K.ABS_WARMUP
            if self.n_u_sat != sat0:
                f |= K.SAT
            out["flags"][i] = f
            out["phase_act"][i] = (self.phase_act + asr_r(self.dphi_q8 * self.ar_age, 8)) & 0xFFFF
            out["amp_q15"][i] = self.amp_q15
            out["dphi_q8"][i] = self.dphi_q8
            out["score_q15"][i] = self.score_q15
        return out

    def probe_counts(self):
        return dict(n_u_sat=self.n_u_sat, n_e_sat=self.n_e_sat, n_w_clamp=self.n_w_clamp, n_updates=self.n_updates)
