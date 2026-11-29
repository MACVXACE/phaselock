"""run_confirm.py: frozen-field consistency assertion, gatekeeping logic, lock behaviour. No data is loaded."""
import copy
import json
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "benchmarks"))
import run_confirm as RC  # noqa: E402

CFG = json.loads((ROOT / "benchmarks/configs/frozen.json").read_text())

FIELDS = ["d_act_s", "d_cmp_samples", "sigma_act_s", "fs", "cal_session", "score_session", "channel", "gt_margin_s",
          "tracker_P_f", "gate.refractory_frac_q8"]


def test_frozen_consistent_with_code():
    t = RC.check_frozen_consistency(CFG)
    assert set(FIELDS) <= set(t)


@pytest.mark.parametrize("field", FIELDS)
def test_frozen_mismatch_fails_loudly(field):
    cfg = copy.deepcopy(CFG)
    node, parts = cfg, field.split(".")
    for p in parts[:-1]:
        node = node[p]
    v = node[parts[-1]]
    node[parts[-1]] = v + "x" if isinstance(v, str) else v + 1
    with pytest.raises(AssertionError, match=field.replace(".", r"\.")):
        RC.check_frozen_consistency(cfg)


def test_unknown_method_set_fails():
    cfg = copy.deepcopy(CFG)
    del cfg["methods"]["ETP"]
    with pytest.raises(AssertionError):
        RC.check_frozen_consistency(cfg)


def S(p, lcb, ucb, hl=1.0, sesoi=5.0):
    return dict(n=40, W=1.0, p=p, hl=hl, lcb=lcb, ucb=ucb, sesoi=sesoi, mean_diff=hl, sd_diff=1.0, n_positive=30)


PASS, FAIL = S(0.001, 2.0, 6.0), S(0.4, -1.0, 3.0)


def sec(**over):
    d = {k: S(0.001, 2.0, 6.0) for k in ("H2", "H4", "H5", "H6_GT1", "H6_GT3", "H6_GT4")}
    d.update(over)
    return d


def test_h1a_fail_gates_h2_h4_h6_but_not_h5():
    g = RC.apply_gatekeeping(FAIL, PASS, sec())
    for k in ("H2", "H4", "H6_GT1", "H6_GT3", "H6_GT4"):
        assert g[k]["tested"] is False and g[k]["status"] == RC.NOT_TESTED and g[k]["flag"] is None and g[k]["passed"] is None
        assert g[k]["p"] == 0.001 and "descriptive_flag" in g[k]       # numbers still reported
    assert g["H5"]["tested"] is True and g["H5"]["passed"] is True


def test_h1b_fail_gates_h5_only():
    g = RC.apply_gatekeeping(PASS, FAIL, sec())
    assert g["H5"]["status"] == RC.NOT_TESTED and g["H5"]["flag"] is None
    for k in ("H2", "H4", "H6_GT1", "H6_GT3", "H6_GT4"):
        assert g[k]["tested"] is True and g[k]["passed"] is True


def test_pass_needs_p_and_positive_lcb():
    assert RC.passes(S(0.01, 0.1, 3)) and not RC.passes(S(0.03, 0.1, 3)) and not RC.passes(S(0.01, -0.1, 3))
    assert not RC.passes(S(0.025, 1, 3))  # strict p < alpha


def test_holm_within_family_at_parent_alpha():
    # H2 p=0.02, H4 p=0.02: Holm m=2 -> adj 0.04 > 0.025 -> neither passes though raw p < 0.025
    g = RC.apply_gatekeeping(PASS, PASS, sec(H2=S(0.02, 1.0, 5.0), H4=S(0.02, 1.0, 5.0)))
    assert g["H2"]["holm_adj_p"] == pytest.approx(0.04) and g["H2"]["passed"] is False
    # H2 p=0.005 -> adj 0.01 passes; H4 p=0.02 -> adj 0.02 passes
    g = RC.apply_gatekeeping(PASS, PASS, sec(H2=S(0.005, 1.0, 5.0), H4=S(0.02, 1.0, 5.0)))
    assert g["H2"]["holm_adj_p"] == pytest.approx(0.01) and g["H4"]["holm_adj_p"] == pytest.approx(0.02)
    assert g["H2"]["passed"] and g["H4"]["passed"]
    assert g["H2"]["holm_m3_adj_p"] >= g["H2"]["holm_adj_p"]            # conservative variant never smaller
    # H6: Holm over 3
    g = RC.apply_gatekeeping(PASS, PASS, sec(H6_GT1=S(0.01, 1, 5), H6_GT3=S(0.01, 1, 5), H6_GT4=S(0.01, 1, 5)))
    assert all(g[k]["holm_adj_p"] == pytest.approx(0.03) and g[k]["passed"] is False for k in ("H6_GT1", "H6_GT3", "H6_GT4"))
    # positive LCB still required
    g = RC.apply_gatekeeping(PASS, PASS, sec(H5=S(0.001, -0.5, 5)))
    assert g["H5"]["passed"] is False


def test_loss_flag_on_primary_dev_like_numbers():
    s = RC.summarize(np.full(20, -3.85) + np.linspace(-1, 1, 20), RC.SESOI_DEG)
    assert s["flag"] == "LOSS" and s["hl"] < 0


def test_all_zero_differences_do_not_crash():
    s = RC.summarize(np.zeros(10), 5.0)
    assert s["p"] == 1.0 and s["flag"] == "TIE"


def test_fill_rules():
    v, n = RC.fill([1.0, np.nan], 90.0)
    assert list(v) == [1.0, 90.0] and n == 1


def test_confirm_lock_refuses_without_osf_id():
    import run_eval as RE
    with pytest.raises(SystemExit):
        RC.main(["--unlock-test"])
    with pytest.raises(SystemExit):
        RC.main(["--unlock-test", "--osf-id", "BAD"])
    assert RE.check_unlock(False, "") is False
