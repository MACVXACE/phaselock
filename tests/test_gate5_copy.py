"""Gate 5 copy checks: banned wording in audience-facing text, and the one-pager table equals the held-out results."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
G5 = ROOT / "docs" / "gate5"
BANNED = [r"\bfirst\b", r"\bbeats?\b", r"state of the art", r"calibrated abstention", r"low-power", r"mcu-ready"]


def audience_lines():
    """Text an audience reads or hears: the whole one-pager, the spoken column of the demo script,
    the standard sentences and the draft messages (quoted lines) of the briefs."""
    out = [("ONE_PAGER", l) for l in (G5 / "ONE_PAGER.md").read_text().splitlines()]
    for l in (G5 / "DEMO_CHOREOGRAPHY.md").read_text().splitlines():
        if re.match(r"\| \d+–\d+ \|", l):
            out.append(("DEMO", l.split("|")[4]))
    for l in (G5 / "OUTREACH_BRIEFS.md").read_text().splitlines():
        if l.startswith(">") or l.startswith("**Loss sentence") or l.startswith("**Offer") or l.startswith("**Limit"):
            out.append(("BRIEFS", l))
    return out


def test_no_banned_words_in_audience_text():
    lines = audience_lines()
    assert len(lines) > 40
    bad = [(f, l) for f, l in lines for p in BANNED if re.search(p, l, re.I)]
    assert bad == []


def test_sleep_only_in_a_limitation():
    bad = [(f, l) for f, l in audience_lines() if re.search(r"sleep", l, re.I) and not re.search(r"awake", l, re.I)]
    assert bad == []


def test_one_pager_table_matches_results():
    lb = json.loads((ROOT / "web" / "data" / "benchmark.json").read_text())["leaderboard"]["d10_s0"]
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


def test_osf_citations_carry_erratum_status():
    for f in ("ONE_PAGER.md", "OUTREACH_BRIEFS.md"):
        t = (G5 / f).read_text()
        assert "pending" in t and "4r79m" in t
