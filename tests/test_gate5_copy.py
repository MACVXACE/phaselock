"""Gate 5 copy checks (revised after the final jury): banned wording anywhere in the three documents except the lines that
list the banned words; 'sleep' only inside an awake-data limitation; every citation of the registration carries the erratum
status; the one-pager table equals the held-out results; every degree figure equals a value in the results files."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
G5 = ROOT / "docs" / "gate5"
DOCS = ("ONE_PAGER.md", "DEMO_CHOREOGRAPHY.md", "OUTREACH_BRIEFS.md")
BANNED = [r"\bfirst\b", r"\bbeats?\b", r"state of the art", r"calibrated abstention", r"low-power", r"mcu-ready", r"real-time",
          r"leakage-locked", r"the same way", r"perfect gate",
          r"\b\d+(\.\d+)?\s?(mW|µW|uW|mJ|µJ|nJ|MHz|kHz clock|cycles?)\b", r"[$€£]\s?\d"]
RULE_LINE = re.compile(r"Banned:|Never say:")
bench = json.loads((ROOT / "web" / "data" / "benchmark.json").read_text())
HC = json.loads((ROOT / "benchmarks" / "results" / "20261130T020530Z_edd623b_80db4f10_stats_recompute" / "hypotheses_corrected.json").read_text())
PW = json.loads((ROOT / "benchmarks" / "results" / "20261130T080826Z_09b3d91_80db4f10_pairwise_recompute" / "pairwise_corrected.json").read_text())


def lines():
    for f in DOCS:
        for l in (G5 / f).read_text().splitlines():
            yield f, l


def test_no_banned_words_outside_the_rule_lines():
    bad = [(f, p, l) for f, l in lines() if not RULE_LINE.search(l) for p in BANNED if re.search(p, l, re.I)]
    assert bad == []


def test_sleep_only_in_an_awake_limitation():
    bad = [(f, l) for f, l in lines() if re.search(r"sleep", l, re.I) and not (re.search(r"awake", l, re.I) or l.startswith("#") or RULE_LINE.search(l))]
    assert bad == []


def test_every_registration_citation_carries_the_erratum_status():
    for f in DOCS:
        for sent in re.split(r"(?<=[.!?])\s+", (G5 / f).read_text()):
            if "4r79m" in sent:
                assert "erratum" in sent, (f, sent[:120])


def test_one_pager_table_matches_results():
    lb = bench["leaderboard"]["d10_s0"]
    rows = [l for l in (G5 / "ONE_PAGER.md").read_text().splitlines() if re.match(r"\| \d \|", l)]
    assert len(rows) == 7
    order = sorted(lb, key=lambda m: lb[m]["mean_abs_deg"])
    for i, row in enumerate(rows):
        cells = [c.strip() for c in row.strip("|").split("|")]
        assert int(cells[0]) == i + 1
        name = order[i]
        assert cells[1].split(" (")[0] == name
        assert cells[2] == f"{lb[name]['mean_abs_deg']:.2f}°"
        assert cells[3] == f"{lb[name]['yield']:.3f}"


def allowed_degree_strings():
    d, lb = bench["derived"], bench["leaderboard"]["d10_s0"]
    h1a, pw = HC["H1a"], PW["c-ecHT vs Burg-AR"]
    vals = {}
    for m, r in lb.items():
        vals[f"{r['mean_abs_deg']:.2f}"] = f"mean {m}"
    for k in ("amp_gate_vs_random_deg", "oracle_headroom_deg", "top3_spread_deg", "jitter_cost_10ms_deg_min",
              "jitter_cost_10ms_deg_max", "latency_cost_0_to_20ms_deg_min", "latency_cost_0_to_20ms_deg_max"):
        vals[f"{d[k]:.1f}"] = k
    vals[f"{-h1a['hl']:.1f}"] = "H1a HL"
    vals[f"{-h1a['mean_diff']:.1f}"] = "H1a mean diff"
    vals[f"{-h1a['ucb']:.1f}"] = "H1a bound"
    vals[f"{-h1a['lcb']:.1f}"] = "H1a bound"
    vals[f"{abs(pw['hl']):.2f}"] = "c-ecHT vs Burg-AR HL"
    vals[f"{abs(pw['lcb']):.2f}"] = "c-ecHT vs Burg-AR bound"
    vals[f"{abs(pw['ucb']):.2f}"] = "c-ecHT vs Burg-AR bound"
    vals[f"{d['latency_cost_0_to_20ms_deg_min'] / 20:.1f}"] = "latency per ms min"
    vals[f"{d['latency_cost_0_to_20ms_deg_max'] / 20:.2f}"] = "latency per ms max"
    vals["8"] = "amp gate, spoken"; vals["4"] = "latency min, spoken"; vals["7"] = "latency max, spoken"
    vals["0"] = "0 ms"
    return vals


def test_every_degree_figure_traces_to_a_results_value():
    ok = allowed_degree_strings()
    nums = re.compile(r"(\d+(?:\.\d+)?)(?:\s?–\s?(\d+(?:\.\d+)?))?\s?°|(\d+(?:\.\d+)?)(?: to |–)(\d+(?:\.\d+)?) degrees|(\d+(?:\.\d+)?) degrees")
    bad = []
    for f, l in lines():
        for m in nums.finditer(l):
            for g in m.groups():
                if g is not None and g not in ok:
                    bad.append((f, g, l[:100]))
    assert bad == []
    assert abs(bench["derived"]["amp_gate_vs_random_deg"] - 8) < 0.5
    assert round(bench["derived"]["latency_cost_0_to_20ms_deg_min"]) == 4 and round(bench["derived"]["latency_cost_0_to_20ms_deg_max"]) == 7


def test_spoken_script_fits_sixty_seconds():
    rows = [l.split("|")[4] for l in (G5 / "DEMO_CHOREOGRAPHY.md").read_text().splitlines() if re.match(r"\| \d+–\d+ \|", l)]
    assert len(rows) == 5 and sum(len(r.split()) for r in rows) <= 150


def test_access_log_snapshot_matches_the_claims():
    s = json.loads((ROOT / "docs" / "ACCESS_LOG_SNAPSHOT.json").read_text())
    assert s["test_rows_by_git_sha_action"] == {"16f3b59/demo_export": 2, "914502c/demo_export": 2, "bf4a88f/download": 240,
                                                "bf4a88f/load_reduced": 160, "bf4a88f/open_raw": 80}
    assert s["lemon_rows"] == 0 and s["test_subjects"] == 40
