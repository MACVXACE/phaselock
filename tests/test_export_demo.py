"""Gate 4 export: replay-subject rule (DESIGN §1.7) and leaderboard cross-checks. No data is read."""
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "benchmarks"))
sys.path.insert(0, str(ROOT / "src" / "py"))
import export_demo as E  # noqa: E402


def _rows(d):
    out = []
    for i, v in enumerate(d):
        s = f"sub-{i + 1:02d}"
        out.append(dict(subject=s, channel="primary", cell="primary", method="c-ecHT", mean_abs_deg=str(30.0 + v)))
        out.append(dict(subject=s, channel="primary", cell="primary", method="PHASELOCK", mean_abs_deg="30.0"))
    return out


def test_median_rule_even_n_picks_lower_ranked_middle():
    d = list(range(40))[::-1]                     # d_i = 39..0, subjects shuffled in id order
    chosen, info = E.choose_replay_subject(_rows(d))
    assert info["chosen_rank_1based"] == 20 and info["n"] == 40
    assert np.isclose(info["chosen_d_deg"], 19.0) and np.isclose(info["other_middle"]["d_deg"], 20.0)
    assert chosen == "sub-21"                      # d = 19 sits at index 20 of the reversed list


def test_median_rule_odd_n_and_tie_break_by_subject_id():
    chosen, info = E.choose_replay_subject(_rows([5, 5, 5]))
    assert info["chosen_rank_1based"] == 2 and chosen == "sub-02"


def test_rule_on_the_real_results_is_stable():
    rows = E.read_rows()
    c1, i1 = E.choose_replay_subject(rows)
    c2, _ = E.choose_replay_subject(rows)
    assert c1 == c2 and i1["n"] == 40 and i1["chosen_rank_1based"] == 20
    assert i1["chosen_d_deg"] <= i1["other_middle"]["d_deg"]


def test_benchmark_json_matches_always_reported():
    """build_benchmark asserts every leaderboard number against always_reported.json; PHASELOCK must be one row at its measured rank."""
    rows = E.read_rows()
    _, info = E.choose_replay_subject(rows)
    b = E.build_benchmark(rows, info)
    lb = b["leaderboard"]["d10_s0"]
    order = sorted(b["methods"], key=lambda m: lb[m]["mean_abs_deg"])
    assert order.index("PHASELOCK") + 1 == 5
    assert b["hypotheses"]["H1a"]["hl"] < 0 and b["hypotheses"]["H1a"]["flag"] == "LOSS"
    assert abs(b["hypotheses"]["H1a"]["lcb"] - (-5.03162870231284)) < 1e-12      # corrected bound, not the off-by-one original
