---
version: 1
slug: "web-index-html"
primary_target: "web/index.html"
related_targets: ["web/css/style.css","web/js/main.js"]
---

# Surface: PHASELOCK workbench (`web/index.html`)

Mode: **Operate**, a live instrument presented to a room. Code-led (no image generation in this session).

- **Audience and job:** Demo Day room (investors, neurotech founders, electrophysiology researchers) reads the result in 3 s from a projector; reviewers audit any number up close; the presenter drives the replay by keyboard.
- **Proof and content:** held-out 7-method leaderboard (PHASELOCK 5 of 7), H1a and H1b LOSS, matched-yield gating brackets 40.0° → 31.8° → 25.8°, a live WASM replay of sub-36. All from `web/data/*.json`, which are frozen and read-only.
- **Constraints:** one viewport with zero clipping at 1440×900 and 1280×720; IBM Plex only, bundled; no network; tests in `tests/web/` keep every numeric and disclosure assertion.

## Direction contract

THESIS: A calibrated clinical instrument. The verdict, a 5 of 7 rank and LOSS / LOSS, sits on a bright Braun-grade chassis beside one recessed obsidian well where the kernel's signals run live. It refuses the black console wall of panels and the dashboard of equal cards.

OWN-WORLD: Alabaster ground #F5F4EF, white instrument plates #FFFFFF with warm hairlines #E2E0D8 and a soft offset shadow, carbon ink #14171A. One recessed well #0C1016 with an inner bezel and a graticule. Signal Vermilion #E04F3E means PHASELOCK, Precision Cobalt #2563EB the baseline, Clinical Teal #0D9488 gating gain and intervals, Warm Slate #64748B metadata. Plex Sans for words, Plex Mono only for figures.

STORY: The visitor sees EEG moving and triggers firing, reads that the authors' method placed 5th of 7 and lost both registered tests, and opens the audit drawer to check any number.

FIRST VIEWPORT: 1-row header (title, REPLAYED badge, OSF tag, Audit & Provenance button). Left ~58%: the well holds the scope over the raster and a timeline, with a control bar below. Right ~42%: the leaderboard as dot-on-axis rows with tie brackets; a split card with the live polar rose in a small well beside the gating meter; then the H1a / H1b verdict strip.

FORM: pinned whole by the brief. seed: none (pinned): "Swiss Clinical Electrophysiology Workbench", "Lab Chassis", "Recessed Live Signal Viewport", "Left Column (~58%)… Right Column (~42%)". Signature move: trigger fires ring out of the raster at the playhead and land as wedges in the rose.

FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance

## Open decisions
- Gate 5 demo choreography (`docs/gate5/DEMO_CHOREOGRAPHY.md`) is now out of date (header hashes, scroll keys, port). Founder decided to leave it and have the stale lines listed.
