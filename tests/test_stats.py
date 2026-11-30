import itertools
import numpy as np
from scipy import stats as sps
from phaselock import stats as S


def test_circ_metrics_hand():
    m = S.circ_metrics(np.radians([10, -10, 100, 350]))  # 350 deg == -10
    assert np.isclose(m["mean_abs_deg"], (10 + 10 + 100 + 10) / 4)
    assert np.isclose(m["rmse_deg"], np.sqrt((100 * 3 + 10000) / 4))
    assert np.isclose(m["wrong_half_rate"], 0.25)
    assert np.isclose(m["bias_deg"], np.degrees(np.angle(np.mean(np.exp(1j * np.radians([10, -10, 100, -10]))))))


def test_hl_matches_bruteforce():
    d = np.array([1.0, 2.0, -0.5, 3.0, 0.7])
    w = sorted((a + b) / 2 for a, b in itertools.combinations_with_replacement(d, 2))
    assert np.isclose(S.hodges_lehmann(d), np.median(w))


def test_signed_rank_cdf_exact():
    cdf = S._signed_rank_cdf(3)  # T+ in 0..6 counts 1,1,1,2,1,1,1 over 8
    assert np.allclose(cdf, np.cumsum([1, 1, 1, 2, 1, 1, 1]) / 8)


def test_lcb_consistent_with_wilcoxon():
    rng = np.random.default_rng(3)
    for shift in (0.0, 0.3, 0.6, 1.0):
        for _ in range(30):
            d = rng.normal(shift, 1.0, 40)
            _, p = S.wilcoxon_greater(d)
            assert (S.hl_lower_bound(d) > 0) == (p < S.ALPHA)


def test_wilcoxon_matches_scipy_and_hl_inside_bounds():
    d = np.random.default_rng(1).normal(0.5, 1, 40)
    assert S.wilcoxon_greater(d)[1] == sps.wilcoxon(d, alternative="greater").pvalue
    assert S.hl_lower_bound(d) <= S.hodges_lehmann(d) <= S.hl_upper_bound(d)


def test_holm_hand():
    adj, rej = S.holm([0.01, 0.04, 0.03], alpha=0.05)  # sorted .01,.03,.04 -> .03,.06,.06
    assert np.allclose(adj, [0.03, 0.06, 0.06]) and list(rej) == [True, False, False]


def test_bca_and_mde():
    d = np.random.default_rng(2).normal(2, 1, 40)
    lo, hi = S.bca_median_ci(d, n_resamples=999)
    assert lo < np.median(d) < hi
    assert np.isclose(S.mde(5.0), (sps.norm.ppf(0.975) + sps.norm.ppf(0.8)) * 5 / np.sqrt(40 * 3 / np.pi))


def test_flags():
    f = S.result_flag
    assert f(0.001, 6, 12) == "WIN" and f(0.01, 2, 9) == "SMALL_WIN"
    assert f(0.4, -3, 3) == "TIE" and f(0.9, -20, -8) == "LOSS"
    assert f(0.2, -2, 12) == "INCONCLUSIVE"
    # SPEC v0.4 §9.2: LOSS takes precedence over TIE when both hold (founder decision 2026-11-29)
    assert f(0.99, -4.75, -2.46) == "LOSS" and f(0.5, -4, 0.0) == "TIE"


def test_lcb_hand_case_and_small_n_equivalence():
    # Gate 3 juror finding: the bound was the (c+2)-th Walsh average. n=5, alpha=0.05: c=0 -> LCB = smallest Walsh avg.
    d = np.array([-0.1, 1, 2, 3, 4])
    assert S.hl_lower_bound(d, 0.05) == -0.1
    from scipy.stats import wilcoxon
    rng = np.random.default_rng(0)
    for n in (5, 6, 8, 10, 15):
        for _ in range(400):
            d = rng.normal(0.6, 1, n) + rng.normal(0, 1e-6, n)
            p = wilcoxon(d, alternative="greater", method="exact").pvalue
            for a in (0.025, 0.05):
                assert (S.hl_lower_bound(d, a) > 0) == (p <= a)
