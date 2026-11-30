"""Per-subject metrics and across-subject statistics (SPEC §9). Sign convention for paired differences:
d = metric(comparator) - metric(ours), so d > 0 means OURS is better (lower error)."""
import numpy as np
from scipy import stats as sps

ALPHA = 0.025
SESOI_DEG = 5.0


# ---------- per-subject circular metrics (input: signed circular error, radians, at actuation) ----------
def circ_metrics(err):
    err = np.angle(np.exp(1j * np.asarray(err, float)))
    err = err[np.isfinite(err)]
    R = np.abs(np.mean(np.exp(1j * err)))
    return {"n": int(len(err)),
            "mean_abs_deg": float(np.degrees(np.mean(np.abs(err)))),
            "rmse_deg": float(np.degrees(np.sqrt(np.mean(err ** 2)))),
            "bias_deg": float(np.degrees(np.angle(np.mean(np.exp(1j * err))))),
            "sd_deg": float(np.degrees(np.sqrt(-2 * np.log(min(max(R, 1e-300), 1.0))))),  # circular SD
            "wrong_half_rate": float(np.mean(np.abs(err) > np.pi / 2))}


# ---------- Wilcoxon / Hodges-Lehmann ----------
def wilcoxon_greater(d):
    """One-sided Wilcoxon signed-rank test, H1: median(d) > 0."""
    d = np.asarray(d, float)
    r = sps.wilcoxon(d, alternative="greater", zero_method="wilcox")
    return float(r.statistic), float(r.pvalue)


def walsh_averages(d):
    d = np.asarray(d, float)
    i, j = np.triu_indices(len(d))
    return np.sort((d[i] + d[j]) / 2)


def hodges_lehmann(d):
    return float(np.median(walsh_averages(d)))


def _signed_rank_cdf(n):
    """P(T+ <= c) for c = 0..n(n+1)/2 under H0 (exact, DP)."""
    m = n * (n + 1) // 2
    cnt = np.zeros(m + 1)
    cnt[0] = 1.0
    for k in range(1, n + 1):
        cnt[k:] = cnt[k:] + cnt[:m + 1 - k].copy()
    return np.cumsum(cnt) / 2.0 ** n


def hl_lower_bound(d, alpha=ALPHA):
    """One-sided (1-alpha) Wilcoxon-consistent lower confidence bound for the HL location:
    the (c+1)-th smallest Walsh average, c = largest integer with P(T+ <= c) <= alpha.
    LCB > 0 <=> the one-sided signed-rank test (no zeros/ties) rejects at alpha."""
    w = walsh_averages(d)
    cdf = _signed_rank_cdf(len(d))
    ok = np.where(cdf <= alpha)[0]
    if len(ok) == 0:
        return -np.inf
    return float(w[ok[-1]])  # (c+1)-th smallest = 0-based index c (Gate 3 juror fix)


def hl_upper_bound(d, alpha=ALPHA):
    return -hl_lower_bound(-np.asarray(d, float), alpha)


def holm(pvals, alpha=ALPHA):
    """Holm step-down. Returns (adjusted p-values, reject flags) in input order."""
    p = np.asarray(pvals, float)
    order = np.argsort(p)
    m = len(p)
    adj = np.empty(m)
    run = 0.0
    for rank, i in enumerate(order):
        run = max(run, (m - rank) * p[i])
        adj[i] = min(run, 1.0)
    return adj, adj < alpha


def bca_median_ci(d, seed=20261129, level=0.95, n_resamples=9999):
    """Descriptive BCa bootstrap CI of the median (scipy.stats.bootstrap)."""
    r = sps.bootstrap((np.asarray(d, float),), np.median, confidence_level=level, method="BCa",
                      n_resamples=n_resamples, random_state=np.random.default_rng(seed))
    return float(r.confidence_interval.low), float(r.confidence_interval.high)


def mde(sd_diff, n=40, alpha=ALPHA, power=0.8):
    """Minimum detectable shift for a one-sided Wilcoxon signed-rank test, from the DEV paired SD.
    Normal approximation with asymptotic relative efficiency 3/pi (exact under normal data); an approximation, labelled as such."""
    z = sps.norm.ppf(1 - alpha) + sps.norm.ppf(power)
    return float(z * sd_diff / np.sqrt(n * 3 / np.pi))


def paired_summary(d, alpha=ALPHA):
    d = np.asarray(d, float)
    stat, p = wilcoxon_greater(d)
    return {"n": len(d), "W": stat, "p": p, "hl": hodges_lehmann(d),
            "lcb": hl_lower_bound(d, alpha), "ucb": hl_upper_bound(d, alpha)}


def result_flag(p, lcb, ucb, sesoi=SESOI_DEG, alpha=ALPHA):
    """SPEC v0.4 §9.2 flag. Order: WIN/SMALL_WIN, then LOSS (takes precedence over TIE), then TIE, then INCONCLUSIVE.
    Passing = p < alpha and LCB > 0."""
    if p < alpha and lcb > 0:
        return "WIN" if lcb >= sesoi else "SMALL_WIN"
    if ucb < 0:
        return "LOSS"
    if lcb >= -sesoi and ucb <= sesoi:
        return "TIE"
    return "INCONCLUSIVE"
