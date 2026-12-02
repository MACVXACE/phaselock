# PHASELOCK Workbench — DESIGN v0.4 (Visual Overhaul, 2026-11-30)

## v0.4 Visual Overhaul: Swiss clinical electrophysiology workbench

**Status.** Founder brief, 2026-11-30. v0.4 **supersedes** the dark-console look of v0.3–v0.3.2 below: the visual rules in §1.4 (the bans on gradients and drop shadows), the type sizes in §2, the colour tokens in §3, the layout in §4, the visual specs in §5 and the control sizes in §6. Everything else in v0.3 stays in force, unchanged and verbatim below:
- principles 1–3 and 5–8 (leaderboard first, provenance classes, no fake values, colour never alone, losing outcome designed in, rule-chosen replay subject, precomputed baselines);
- the banned wording (W-4);
- the keyboard map;
- the data rules;
- the §9–§11 changelog that the Gate 4 and Gate 5 audits cite.

Product context: `PRODUCT.md`. The surface brief and direction contract are in `.impeccable/surfaces/web-index-html.md`.

### 0.1 Direction

A calibrated clinical instrument, not a debug console. The page has two layers:
- **Lab chassis.** A light alabaster ground with white instrument plates, readable on a bright projector.
- **Recessed live-signal viewport.** One dark obsidian well that holds only the live signals: the scope, the trigger raster and the polar rose.

References:
- Dieter Rams / Braun medical hardware: plates, hairlines, tactile keys, one screen recessed into the face.
- Nature / Distill interactive figures: dot-on-axis leaderboard, labelled brackets, numbers set in type rather than boxes.

It refuses:
- the black wall of equal panels;
- the dashboard of equal cards;
- sci-fi neon and glow.

**Signature move.** Each trigger fires a ring at the playhead in the raster. The same triggers land as wedges in the polar rose, and the newest wedge flashes.

### 0.2 Tokens (`web/css/style.css :root`)

Contrast is computed with the WCAG 2.x relative-luminance formula, the same script as Gate 2.

| Token | Value | Use | Contrast |
|---|---|---|---|
| `--canvas` | `#F5F4EF` | alabaster ground | — |
| `--plate` | `#FFFFFF` | instrument plates | — |
| `--plate-2` | `#FAF9F6` | control deck, table header | — |
| `--hair` / `--hair-2` | `#E2E0D8` / `#D6D3C9` | warm hairlines, decorative only | — |
| `--ctl-border` | `#8F8B80` | boundary of every interactive control | 3.40:1 on plate (WCAG 1.4.11) |
| `--ink` | `#14171A` | carbon ink: titles, verdicts, figures | 17.99:1 on plate |
| `--ink-2` | `#3A4452` | secondary text | 9.87:1 |
| `--slate` | `#64748B` | metadata on plates only | 4.76:1 on plate |
| `--slate-ink` | `#526075` | small metadata anywhere on the chassis | 5.80:1 on alabaster |
| `--vermilion` | `#E04F3E` | **PHASELOCK** (OURS), graphics | 3.92:1 on plate |
| `--vermilion-ink` | `#B5382A` | PHASELOCK text on the chassis | 5.89:1 |
| `--cobalt` | `#2563EB` | **active baseline** (selected lane, e.g. c-ecHT) | 5.17:1 on plate |
| `--teal` / `--teal-ink` | `#0D9488` / `#0F766E` | **gating gain and intervals** (graphics / text) | 3.74 / 5.47:1 |
| `--well` / `--well-2` | `#0C1016` / `#121821` | recessed obsidian well (radial shade) | — |
| `--well-grid` / `--well-grid-2` | `#1A222D` / `#263040` | graticule, minor / major | decorative |
| `--well-ink` / `--well-muted` | `#DCE2EA` / `#8A96A8` | text in the well | 13+ / 6.36:1 on well |
| `--trace-raw` | `#9AA5B4` | raw EEG trace | 7.64:1 on well |
| `--vermilion-well` | `#EE5A48` | PL trace, PL fires, rose wedges | 5.62:1 on well |
| `--cobalt-well` | `#5B8DEF` | baseline fires, rose outline | 5.90:1 on well |

**Colour roles:**
- Each hue carries one meaning: vermilion is PHASELOCK, cobalt is the selected baseline, teal is gating gain or an interval.
- Ink carries verdicts. The LOSS flag is carbon, not red, so the loss reads as a fact rather than an alarm.
- On the dark well, vermilion and cobalt use luminance-lifted tints of the same hue (`*-well`), so they pass on both grounds.

**Colour is never the only encoding:**
- Baseline fires are dashed; PL fires are solid.
- Baseline rose bins are a dashed outline; PL bins are filled.
- The baseline leaderboard dot is hollow; PHASELOCK's is larger and filled, on a tinted row with an OURS tag.

**Depth:**
- Plates: `0 1px 3px` plus `0 10px 28px -16px` shadow (soft, offset).
- Well: inset bezel shadow, with a 1 px highlight outside.
- No glow and no gradient text.

### 0.3 Typography

IBM Plex Sans and IBM Plex Mono, 400/500/600, bundled in `web/fonts/` (SIL OFL 1.1). No network requests.

- **Plex Sans** carries words, headings, controls, and the large figures: the rank numeral, verdict figures and gating figures.
- **Plex Mono** (`tabular-nums slashed-zero`) is used only for clocks, readouts, numeric table columns, hashes and canvas tick labels.
- **Laptop (1440 × 900):**
  - h1 17; panel titles 15; body and table 14; notes 13; tags and control labels 12 (uppercase, +0.06em).
  - Rank 50; verdict 34; gating figures 25.
- **Projector (height ≤ 800, e.g. 1280 × 720):**
  - Rank 42; verdict 25; gating figures 20.
  - Table 13; notes 13; tags 12.
- **Floor:** 12 px everywhere, including canvas labels and the deck's key hints. The only exception is the `tot` subscript of D<sub>tot</sub> (9 px).
  - The v0.3 rule of 14 px on the projector is **superseded**: the brief requires one viewport with zero clipping at 1280 × 720.
  - The projector read is carried by the 42 px rank, the 25 px verdict figures and the well. Prose that needs 14 px lives in the audit drawer.

### 0.4 Layout (one viewport, no scroll, at 1440 × 900 and 1280 × 720)

```
┌ HEADER 60 (44 on the projector) ── mark · title · REPLAYED · OPEN-LOOP EEG · [PAUSED|8×] · Pre-registered · OSF 4r79m · erratum 1 pending ── Sources · ? · Audit & Provenance ┐
├ LEFT 58% (56% on the projector): instrument plate ────────────┬ RIGHT 42% (44%) ───────────────────────────────────────────┤
│ Live EEG scope · LIVE REPLAY · sub-36 · S3   Dtot · SAT · t     │ PHASELOCK: 5 of 7 │ Held-out leaderboard · BENCHMARK · σ 0|3 │
│ ┌ recessed well ─────────────────────────────────────────────┐ │ 7 rows: # · method (OURS, †) · dot on 20–45° axis · err ·   │
│ │ RAW EEG (60%), PL kernel alpha estimate, dotted sinusoid    │ │ yield · wrong-half %; TIE brackets 1–2, 4–5 (primary cell)  │
│ │ trigger raster: PL / baseline lanes, pulse rings            │ ├ split plate ─────────────────────────────────────────────┤
│ │ hover reason · legend                                       │ │ Phase rose (circular well) │ Gating gain 40.0 → 31.8 → 25.8 │
│ └─────────────────────────────────────────────────────────────┘ │ live n, |err|, held-out    │ gain · headroom · top-3 spread  │
│ ⟲ 0:28 ───●──────────────────── 5:00                           ├ verdict strip ───────────────────────────────────────────┤
│ PLAYBACK  SPEED 1×|8×  LATENCY 0|10|20 ms  GATE  BASELINE ▾      │ H1a LOSS 4.2° worse (HL) · 4.7° worse (mean) │ H1b LOSS 1.2 pp │
└─────────────────────────────────────────────────────────────────┴───────────────────────────────────────────────────────────┘
```

Below 1060 px wide, or in portrait, the columns stack and the page scrolls.

### 0.5 Components

- **Scope** (canvas at `devicePixelRatio`):
  - 2 s sweep, as in v0.3 §5. Raw EEG on top (60%); below it the PL kernel alpha estimate, reconstructed from kernel amplitude × cos(phase).
  - Ahead of the cursor: a dotted sinusoid at the tracked frequency, labelled on the canvas "not the AR forecast".
  - Graticule: 100 ms minor, 500 ms major, and 20 ms calibration ticks on the edges and centre lines.
  - **Raw lane, display only:** a centred 1 s moving mean is removed, and the full-scale is the 99th percentile of the centred trace. The kernel input is unchanged, and the canvas label says "1 s mean removed for display". Without this, the recording's offset pinned the trace to the top of the band.
  - **Bands:** raw 45%, PHASELOCK estimate 55% (the thing under test leads).
  - **PHASELOCK scale:** each latency lane has its own amplitude reference, the 99.9th percentile of that lane's kernel amplitude so far. A shared running mean clipped the 0 ms lane.
  - If a peak still exceeds the band, a "PEAKS CLIPPED FOR DISPLAY (NOT KERNEL SAT)" chip appears, so display clipping is never mistaken for kernel saturation.
  - Canvas lane labels read PHASELOCK, not PL. The well's disclaimers ("Dotted: sinusoid at the tracked frequency, not the AR forecast", "Peaks clipped for display (not kernel SAT)") are sentence case in the muted ink, so the signal leads.
  - A "Starting the kernel…" line shows in the well until the first live frame.
  - Playhead: a hairline with a cap marker. The previous sweep stays at 70% opacity.
  - A µV scale bar replaces a y-axis.
- **Trigger raster:**
  - Same time axis as the scope. Lanes: PL, live, solid ticks; the selected baseline, precomputed, dashed ticks.
  - Abstain while the gate is closed: a thin muted bar.
  - Hover or focus shows the reason bitmask in the well footer.
  - Signature: every fire that crosses the playhead emits a ring for 720 ms (ease-out). Never shown on a seek or under reduced motion.
- **Leaderboard:**
  - A DOM `<table>`, so semantics and tests are preserved. The rank numeral reads "PHASELOCK: 5 of 7".
  - Each row: a dot on a fixed 20–45° axis. Dots only, no bars from a truncated origin.
  - Numeric columns are Mono. The PHASELOCK row is tinted vermilion with a larger dot and an OURS tag. The baseline row is cobalt with a hollow dot.
  - A latency or σ change re-ranks with a FLIP animation: rows slide to their new rank and dots slide along the axis.
  - **TIE brackets** (teal) mark adjacent ranks whose descriptive pairwise 95% interval spans zero:
    - read from `web/data/pairwise.json`, a byte-identical copy of `benchmarks/results/20261130T080826Z_09b3d91_80db4f10_pairwise_recompute/pairwise_corrected.json` (tested);
    - drawn only at the primary cell (10 ms, σ 0); elsewhere the note says why there are none.
- **Phase rose:**
  - A canvas that draws its own circular well.
  - A new PHASELOCK trigger flashes its wedge and leaves a vermilion spark on the rim. This completes the signature move with the raster rings.
  - The wedge radius is the disc minus 9 px, with only ticks at the rim. The card title carries a second line, "top = trough".
  - In the two-column layout the title and caption sit top-left over the canvas and the disc sits top-right, so the disc takes the card's full height (about 155 px at 1440 × 900 and 115 px at 1280 × 720, up from 112 and 76). Below 1061 px, or on a portrait screen, the title is a row above a centred disc.
  - Below 70 px radius the rose aggregates to 30° bins (still area ∝ count, the top bin centred on the trough), keeps two rings and 30° ticks, fills PHASELOCK at 75%, shows the baseline by its median tick only, and marks the trough with a caret.
  - The card's LIVE mark flashes vermilion when a PHASELOCK trigger lands, linking the raster ring and the rose.
  - The held-out column is always sub-36's row at 10 ms with the shared gate. Off that cell (other latency, or gate off) its header reads "held-out, 10 ms", its values recede to slate, and "live so far" shortens to "live", so live and held-out figures from different cells are never set side by side unlabelled. The "live so far" tooltip names the selected cell and says it matches the held-out column only at 10 ms with the shared gate; the drawer's held-out rows say "(10 ms, shared gate)".
  - In the mini-table the held-out column is the stable figure (ink, 600) and the live "so far" column is secondary (slate ink), so an early, unsettled live mean is never read as the result.
  - The live mini-table shows n, "live so far" error and sub-36's held-out error at both sizes, under one single-line header whose key column is headed by the subject ("sub-36"). The table sits under the rose. Checked on this build at 8×, 10 ms, shared gate: by 293 s the live errors read 36.8° (PHASELOCK) and 32.4° (c-ecHT) against held-out 36.9° and 32.7°. It is built once per baseline and only its numbers update, so keyboard focus and text selection survive playback (the drawer's live-stats table works the same way).
  - Area ∝ count. PL wedges are filled vermilion; the baseline is a dashed cobalt outline; circular-median ticks for both. The mini-table's baseline key follows what the rose draws: a dashed outline swatch, or a dashed tick when the rose shows only the median tick.
  - The counts morph (τ ≈ 110 ms) when latency, gate or baseline changes. A bin that just received a PL trigger flashes.
  - Mini-table: as above (the held-out column is shown at both sizes; this supersedes the earlier "drawer only at ≤ 800 px").
- **Gating gain meter:** shows the PHASELOCK lane at matched yield ≈ 0.34.
  - Three figures: random 40.0° → amplitude gate 31.8° → oracle 25.8°.
  - One degree scale below them: solid teal for the 8.2° gain, hatched teal for the 6.0° headroom, and an ink bar for the 2.1° top-3 spread at the same scale.
  - The subtitle breaks before "matched yield", never leaving a dangling separator, and ends "lower is better" so the falling figures read as improvement.
  - One footnote, no export jargon. At 1440 × 900 it reads "Every method shares this gate. Gain and headroom both exceed the top-3 spread."; on the projector only the first sentence shows, so the room never reads the gate's gain as PHASELOCK's own (the comparison is drawn by the scale). Off the registered cell the shared-gate sentence stays at both sizes; only the takeaway yields to the two-line leaderboard note. The takeaway is rendered only when both numbers exceed the spread (test-asserted).
  - "Oracle: a gate that knows the true future amplitude."
  - The unmatched yield cost and the per-method dot pairs are in the drawer.
- **Verdict strip:**
  - Two plates. The heading is "H1a **LOSS**", at 22 px (17 px on the projector), so the verdict reads from the room.
  - The right of the head reads "Pre-registered test / vs c-ecHT" (H1b: "own vs shared gate").
  - H1a and H1b are terms whose tooltips quote the SPEC §9.2 hypotheses.
  - The header pill reads "Pre-registered · OSF 4r79m · erratum 1 pending". Below 1400 px wide, "Pre-registered" drops from the pill and remains in the verdict heads; the erratum status always stays.
  - Large figures (rank, verdicts, gating) are Plex Sans with tabular figures.
  - **Off the registered cell** (`body.offcell`): each verdict head reads "Pre-registered, 10 ms", the gating subtitle always names "10 ms, σ 0", and the rank label offers "Registered cell `0`". So a 0 ms leaderboard is never read against 10 ms panels without a label.
  - **Header states:** one state badge at a time (PAUSED, else 8×). While one shows, "Pre-registered" drops from the pill; the erratum status stays. The title never shrinks (`flex: none`) and is checked unclipped in every play, pause and speed combination at both sizes.
  - **Rank block:** an OURS tag sits under "PHASELOCK:".
  - "worse" is set in ink, not vermilion: vermilion means PHASELOCK only. A SAT FAULT also renders as a carbon flag. Signs are in words (founder decision, 2026-11-30); never a bare signed number.
  - H1a: "4.2° worse" (Hodges–Lehmann) and "4.7° worse" (mean difference), the named 95% interval (one-sided 97.5% bounds), and "PHASELOCK better on 1 of 40 subjects".
  - H1b: "1.2 pp worse, more wrong-half-cycle pulses, own gate", plus its scope (forehead proxy channel, matched S1 count) and the named interval.
  - H1b's k of N and the own/shared S3 yield are in the full statement in the drawer.
- **Audit & Provenance drawer:** a **non-modal** `<dialog>` sliding in from the **left**, `min(760px, 56vw)` wide.
  - It sits below the header and exactly over the live column (`--left-frac` 0.58, or 0.56 on the projector). The header (title, REPLAYED, erratum) and the audited right column (leaderboard, gating, verdicts) stay visible and usable beside it, so Sources hover works while reading the drawer (critique passes 1 to 3).
  - Focus moves to Close. Esc, `D` or Close shuts it; focus returns to the opener for keyboard users, or to the page for pointer users.
  - Shortcuts keep working while it is open.
  - The section chips mark the section in view (`aria-current`).

  Section chips:
  - Runs: registration with the full erratum status; run IDs; full git, config and kernel hashes; c-ecHT commit; replay; HOST timing. Plus the citation line.
  - Hypotheses: the full H1a / H1b statements.
  - Notes: footnotes, latency and jitter cost, tie definition.
  - Gating: dot pairs for every method, the notes and the table.
  - Latency: the D<sub>tot</sub> budget, including "CMP 1 sample (convention)".
  - Live stats: n, |err|, bias, SD and the held-out row.
  - Per subject: paired strip and table.
  - Sources: every `data-source` on the page and its origin.

  The drawer is in the DOM at all times for reviewers and tests. `D` opens it at the per-subject data. Every run ID and hash is shown in full, with a Copy button.
- **Sources mode** (`S`, or Sources in the header): every `[data-metric]` gets a dashed teal outline. Hovering a number shows its `data-source` and its origin, using the export's own mapping: `per_subject.csv`, `always_reported.json`, `hypotheses_corrected.json`, `frozen.json`, `pairwise_corrected.json`, or "computed now in this browser" (`sourceOrigin`, tested).
  - Keyboard path: while Sources is on, every number on the main view takes focus and shows the same tooltip.
  - The drawer's Sources section lists every main-view number with panel, label, value, source and origin (`sourceList`).
- **The benchmark renders before, and without, the live replay.** If the replay files fail, the well says "Live replay unavailable. The benchmark results above are unaffected." The live-only controls go inert; latency, σ, the drawer, help and Sources keep working.
- **URL state:** `?d=`, `?sigma=`, `?gate=off`, `?base=`, `?speed=`, `?sources=1` and `?audit=<section>` reproduce a view (defaults omitted; `history.replaceState` on every change). `?autoplay=0` opens paused.
- **Status toast:** reset, Shift+G, Sources and the arrow-key hint show as a 14 px ink toast over the bottom of the live well, where no number sits. With the drawer open it moves into the drawer head, between the title and Close (13 px), so it never covers audited rows. Its place is recomputed whenever the drawer opens or closes and on resize, so a toast raised in one state never lingers over the other. It never covers the headline, readouts, verdicts or Close (checked at both sizes), and it is a polite live region.
- **Replay failure, one consistent state:**
  - The header badge reads "LIVE REPLAY UNAVAILABLE"; kernel SAT and t read "—" (SAT starts as "—" until the kernel's first frame in every case).
  - The well names the missing file, offers Reload and names the next step ("run make web-data and serve web/ again"); the rose says "No live triggers".
  - Every live label agrees with the badge: the scope head reads "REPLAY UNAVAILABLE" and the rose "NO REPLAY", each with a hollow (not running) dot.
  - The live-only groups are disabled and dimmed. Latency, σ, the drawer, help and Sources keep working.
- **Teal is reserved** for gating gain, intervals and TIE marks. SAT OK is ink, and the Sources outline is a neutral dashed ink-2.
- **Sources marks:** a lens, not a blanket. Inline numbers take a dashed underline; only the large figures (rank, verdict, gating, boxed at cap height) and the leaderboard cells take a dashed box, so no mark crosses a neighbouring glyph or label.
- **Sources focus:** the focused number takes a 2.5 px solid ink ring on a plate-2 fill, distinct from the dashed outlines of the others; the boxes end before the unit that follows.
- **One name:** the main view, help and tooltips say "PHASELOCK", never "PL" (the code keeps PL internally). The drawer's per-number list is the "Per number" chip, so "Sources" names only the mode.
- **Glossary:** "Hodges–Lehmann" (pp is defined in its line) keeps the projector rows from crowding.
- **Pulse rings** are cleared when latency, gate or baseline changes, never circle a lane chip, and never outlive their fire tick: a ring is dropped once the sweep wraps past its sample (at 8× a sweep is shorter than the 720 ms ring).
- **Help → D** closes the help and opens the drawer at per-subject data.
- **Gate off:** the body carries `gateoff`; the well legend drops its "gate closed" key and the rose's held-out column names its cell.
- **Per-number list stays live:** while the drawer is open its live rows (replay time, live triggers, live so far, SAT) track the main view, and the list is rebuilt when the rose's rows appear.
- **Per-number list** (drawer "Per number"): grouped by data-source in the order the main view lists them; each group states its source and origin once, then panel, number and value per row (test-asserted: one group per source, origin once, every value listed). Origin paths break only after "/".
- **Per-subject strip:** sub-36's column is shaded and labelled "sub-36 (replayed)", matching the REPLAYED tag in the per-subject table, so the live replay traces to its own dot among the 40.
- **Rose sparks** sit on the bin the rose draws (30° bins at projector size), one per bin. The "Phase rose" title is a term: its tooltip says what a wedge is (area ∝ count, top = trough, filled vs dashed).
- **Drawer sticky table headers** pin at the drawer body's padding edge, so no row shows above them.
- **Rose canvas sizing:** the canvas takes its grid area (no `height: 100%` on top of its margins), so the disc clears the stats header by ≥ 3 px in every state (checked).
- **Raw lane scale is stated:** the raw band's full scale is the 99.9th percentile of the centred signal (rare peaks beyond it are cut for display), and the channel caption says so with the number: "Oz – mean(TP9, TP10) · 1 s mean removed · clipped at ±46 µV for display". The PHASELOCK lane keeps its conditional "Peaks clipped for display (not kernel SAT)".
- **`?t=seconds`** starts the replay later in the session. The rose still accumulates every trigger from the start of scoring, so `?t=285` shows the live means at the held-out row within seconds (measured: 37.0°/36.8° and 32.4°/32.5° against 36.9° and 32.7°). This is the presenter's path to the convergence proof.
- **Status toast over the well** is a light plate (white, ink text, `--ctl-border` hairline), so it reads at a glance on the obsidian ground; in the drawer head it stays ink.
- **Selected baseline row:** the name is ink with a dashed cobalt key (blue text would read as a link); the hollow cobalt dot marks it on the axis. In Sources mode the leaderboard numbers take the inline dashed underline, so only the rank, verdict and gating figures are boxed.
- **Replay failure:** the well legend is hidden, since no lanes are drawn.
- **Live progress hairline:** at 10 ms with the shared gate, a 2 px slate hairline under each live value grows with the triggers replayed so far against the held-out row's count (n_fired, from the export), so an early, unsettled live mean reads as partial. Off that cell there is no hairline.
- **Gating figures:** the amplitude gate (the one in use) is the heavy figure; random and oracle, its brackets, are set at 500 in ink-2.
- **Well labels:** at projector width the estimate band reads "PHASELOCK ESTIMATE", so it never repeats the trigger lane's "PHASELOCK". With the gate off the legend ends "Gate off" (in place of the gate-closed key) and no chip covers a lane.
- **Paused:** the LIVE marks turn hollow while paused, as in the failure state.
- **Strip legend** is HTML under the SVG, so it never scales below 12 px.
- **Drawer and focus:** while the drawer is open the live column it covers is `inert`, so nothing hidden behind it takes focus (shortcut keys still work); key 1 closes the drawer and focuses the scope.
- **Controls:** ghost keys (Restart, Sources, Help) take the `--ctl-border` boundary like every control (≥ 3:1).
- **Bias in words:** the drawer's live-stats bias reads "2.6° before the trough" / "16.8° after the trough", never a signed number.
- **Header below 1400 px with a state badge:** the button icons yield and the labels stay ("Sources", "Audit & Provenance").
- **Terms:** the glossary adds "S1, S3, channel" (S1 calibrates, S3 a month later is scored; Oz referenced to mean(TP9, TP10)); at 1280 × 720 the glossary rows take 3 px gaps at 1.32 leading so the help still fits without scrolling.
- **Ties in text:** each tied row carries a visually hidden "tied with rank N (descriptive)", because the bracket SVG is aria-hidden.
- **Header below 1400 px:** Sources keeps its label and its S hint; the Audit button drops its D hint (in its tooltip and the help). While a PAUSED or 8× badge needs the room, the S hint and both button icons yield and the labels stay. The Audit button inverts (white with an ink border) while the drawer is open.
- **No mid-token breaks:** "ties: 10 ms, σ 0 only" never wraps inside itself, and the per-number origin paths break only after a "/".
- **Key hints:** Sources (S) and Audit & Provenance (D) carry their keys at ≥ 1400 px; Restart carries R. The Audit button toggles the drawer and reports `aria-expanded`.
- **Off the registered cell,** the leaderboard note ends "ties: 10 ms, σ 0 only", so missing TIE brackets are never read as "no ties".
- **Method provenance:** hovering a leaderboard row shows where that method's code comes from (README table: official code at a commit, meegkit, paper reimplementation, or ports not validated against the originals). The Terms glossary lists the same.
- **Drawer tables** are in held-out rank order. The per-number source list never splits a value; panel and label read in words (e.g. "PHASELOCK rank", "OSF registration"). The drawer gating chart marks the PHASELOCK row. The verdict flags are 20 px on the projector.
- **Drawer gating chart:** its label margin is sized from the longest label, so "PHASELOCK (OURS)" is never clipped; the legend reads "dotted lines = random and oracle gates on the PHASELOCK lane, matched yield".
- **Gating table naming:** the gating table's difference column is named "All-open − shared" with "yield not matched" in the caption, so it is never confused with the 8.2° matched-yield gain on the main view.
- **Terms:** D<sub>tot</sub>, kernel SAT, latency, gate, err, yield, wrong-half % and the rose's "held-out" carry a dotted underline and a tooltip. The keyboard help ends with a Terms glossary.
- **States:**
  - A PAUSED badge appears in the header, with a PAUSED chip in the scope.
  - "GATE OFF · ALL-OPEN" shows in the raster.
  - Transient status lines (Shift+G, reset, Sources) appear in the well footer and the polite live region.
  - On load failure the page names the file and offers Retry. On worker failure it offers Reload and states that the benchmark numbers are unaffected.
- **Leaderboard note by cell:**
  - 10 ms, σ 0: the TIE and † legend.
  - 0 ms: "PHASELOCK alone gets worse; every method was tuned at 10 ms".
  - 20 ms: the six-baseline latency cost.
  - σ 3: the jitter cost.
  - Off the registered cell, the rank label offers "Registered cell `0`".
- **Control deck:** tactile keys, each with a `--ctl-border` boundary.
  - Play/Pause, speed 1× | 8×, latency 0 | 10 | 20 ms (with D<sub>tot</sub> in the scope head), gate Shared | Off ("live lanes"), and a native baseline `<select>`.
  - Restart sits beside the timeline.
  - 4× was removed: the brief lists 1× / 8×.
  - Group labels show their keys at ≥ 1400 px wide (`Space`, `F`, `[` `]`, `G`, `B`).
  - New keys: `0` returns to the registered cell (10 ms, σ 0, shared gate, c-ecHT, 1×); `J` toggles σ; `F` toggles speed; `S` toggles Sources. Caps Lock `G` still toggles the gate.
  - A pointer click leaves no button focused, and a pointer pick in the baseline `<select>` blurs it, so Space is always play/pause.
  - Terms are focusable (`tabindex=0`); their tooltip is linked by `aria-describedby`.
  - Copy falls back to selecting the value when the clipboard is refused.
  - The keyboard help is grouped into Playback, Benchmark cell and lanes, and Inspect, with the Terms glossary beside it. Its button shows a "?" glyph, and `?` also closes it.
  - The † grid-edge mark, "oracle", "headroom", "matched yield", the title and the σ switch are focusable terms.
  - In the drawer, the per-subject strip uses circles only (filled = PHASELOCK, open = baseline), so a square always means "shared gate".
  - On the projector, the gating card's one-line oracle definition gives way to the "oracle" and "headroom" tooltips and the glossary.

### 0.6 Motion

The data moves. Beyond that, motion only marks a change of state:
- **Pulse rings:** 720 ms.
- **Leaderboard FLIP:** 520 ms.
- **Rank numeral tick:** 420 ms.
- **Crossfades:** raster and scope, 280 ms, on a gate, latency or baseline change.
- **Rose morph:** τ ≈ 110 ms.
- **Drawer slide:** 320 ms.

Easing is `cubic-bezier(0.22, 1, 0.36, 1)` throughout. `prefers-reduced-motion` stops all of these and the sweep; the scope then redraws in 1 s pages, as in v0.3.

**Autoplay.** The replay starts on load at 1×, 20 s after `valid_start`, and loops. `?autoplay=0` opens paused. Measured: the first live frame lands 110–160 ms after navigation start on a warm localhost load (headless Chromium, MacBook Air M2; HOST). The cold first load was about 1.5 s.

### 0.7 Data and tests

**Nothing the UI reads was changed.** No change to the C kernel, the Python pipeline, any benchmark result, `benchmark.json`, `replay.*` or `build.json`.

**One new shipped data file:** `web/data/pairwise.json`, a verbatim copy, checked byte for byte.

**Web tests:**
- All 43 Gate 4/5 web tests pass unchanged; none was weakened.
- `tests/web/v04.test.mjs` adds 8 tests:
  - the pairwise copy;
  - tie derivation (primary cell only);
  - verdict wording (signs in words, HL vs mean, named interval);
  - gating-meter numbers;
  - erratum status in the header tag and the drawer;
  - sources for every new metric;
  - leaderboard row marks;
  - autoplay by default and drawer sections.

### 0.8 Deviations from the brief (founder decisions in this session)

1. The verdict strip reads "4.2° worse (Hodges–Lehmann) · 4.7° worse (mean)" and "1.2 pp worse", not "−4.2° median / −4.7° mean". This keeps the jury rule of signs in words, and labels 4.2 as the HL estimate.
2. Tie marks come from the verbatim `pairwise.json` copy, at the primary cell only.
3. The header no longer shows hashes or run IDs; they are in the drawer. `docs/gate5/DEMO_CHOREOGRAPHY.md` steps that point at them are out of date, and the founder chose to leave that file unedited.

---

# PHASELOCK Workbench — DESIGN v0.3 (Gate 4; v0.3 = benchmark-first after the pre-registered LOSS, founder decision W-5 2026-11-30, §9)

**What it is.** The workbench is a single-screen precision instrument for an **open, pre-registered benchmark of seven causal alpha-phase triggering methods**. It replays real recorded EEG through the compiled WASM kernel (PHASELOCK, the only compiled method) beside precomputed baseline lanes, and shows, honestly, where each method fires. PHASELOCK ranked **5 of 7** on the held-out test (OSF osf.io/4r79m); the UI says so first.

**Sources for this design:**
- `cxo-design-director` report: information architecture, demo script, chart and interaction rules.
- `ui-ux-pro-max` v2.15.0 database queries (typography, chart, and a dense design-system preset).
- Orchestrator contrast computations (WCAG 2.x relative-luminance formula, script in the Gate 2 audit).

**What was rejected from `ui-ux-pro-max`.** Its `--design-system` preset returned a landing-page pattern ("Minimal Single Column, large CTA"), an orange primary colour (`#EA580C`) and scroll-reveal GSAP motion. None of these fit a dense real-time instrument, so none are used. From that tool we kept only:
- its typography data (the "Dashboard Data" mono + sans pairing class);
- its chart rules (Canvas for streaming traces, line style in addition to colour, a pause control, a data-table fallback).

---

## 1. Principles (zero-slop rules)

1. **The leaderboard is the headline.** All seven methods, ranked by held-out mean circular trigger-phase error in the primary cell, each with its **realised** yield and wrong-half-cycle rate (yield is reported, not matched — SPEC §7.3). PHASELOCK is one row, at its measured rank, never highlighted above its rank. Directly under it: the pre-registered H1a and H1b results, **with the sign stated in words** ("PHASELOCK 4.2° worse than c-ecHT, 95% interval (one-sided 97.5% bounds) 3.5° to 5.0° worse"), never a bare signed number that could read as an improvement.
2. **Provenance is always on screen.** There are two data classes, and they are never blurred:
   - `BENCHMARK · held-out · N subjects` feeds the leaderboard, the H1a/H1b lines and the gating-effect panel. It is read from `benchmarks/results/<run_id>/` at build time, never typed.
   - `LIVE REPLAY · subject S · session` feeds the scope, raster and rose. It is computed live by WASM.

   A single-subject replay is never presented as the headline.
3. **No fake values.**
   - Any numeric field with no data shows `—`.
   - No mock generators exist in the shipped path.
   - All timing is labelled `HOST`.
   - There is no MCU, cycle or power number anywhere in the UI (SPEC §0).
4. **The only motion is the data.**
   - No decorative animation, no gradients, no glow, no phosphor persistence, no emoji, no drop shadows.
   - `prefers-reduced-motion` stops the sweep. The scope then redraws in 1 s pages.
5. **Colour never carries meaning alone.** Ours vs baseline is also encoded by line style, by a direct label at the line end, and by fill vs outline.
6. **The losing outcome is designed in.** The headline template is chosen by build-time flags read from the results file (SPEC §9.2):
   - H1a: `WIN` / `SMALL_WIN` / `TIE` / `LOSS` / `INCONCLUSIVE`
   - H1b: the same five values

   The flags are never set by hand (§7). `[G2-VC-5]`
   **Banned wording (founder decision W-4):** "calibrated abstention", "first", "beats", "state of the art". The own conformal gate lost (H1b); it may appear only labelled with that result.
7. **The replay subject is chosen by rule, not by eye.** It is the test subject whose H1a paired difference is the median `[G2-R2-15]`.
8. **Baseline lanes are precomputed.** Baselines are Python, so their per-sample outputs are computed ahead of time for the replay subject at each latency step. The UI says so, in a "baseline precomputed" footer `[G2-R2-15]`.

---

## 2. Typography

| Role | Family | Size / line-height | Weight | Features |
|---|---|---|---|---|
| UI label | IBM Plex Sans | 12/16, uppercase, +0.04em | 500 | — |
| Body / help | IBM Plex Sans | 14/20 | 400 | — |
| Panel title | IBM Plex Sans | 13/16, uppercase, +0.06em | 600 | — |
| Data (all numerals, units, axes) | IBM Plex Mono | 14/20 | 400 | `font-variant-numeric: tabular-nums slashed-zero` |
| Headline numeral | IBM Plex Mono | 48/56 (laptop), 56/64 (projector) | 500 | `tabular-nums` |
| Axis ticks | IBM Plex Mono | 12/16 | 400 | `tabular-nums` |

**Why IBM Plex Sans + Mono.** This was the Design Director's first choice and matches the ui-ux-pro-max "mono for data, sans for labels" pairing class.
- One superfamily gives matched x-height and metrics, so a label and its value sit on the same baseline.
- The fonts read as engineered instrument type rather than a developer-tool look.
- Licence is SIL OFL, served from Google Fonts.

**Fallbacks:**
1. **Inter + JetBrains Mono.** Most legible at 14 px on a projector, but less distinctive.
2. **Fira Sans + Fira Code.** This is ui-ux-pro-max's result #1. Fira Code's programming ligatures must be disabled with `font-variant-ligatures: none`, because a `->` or `>=` ligature would misrender telemetry.

**Gate 4 checks:**
- The zero glyph is distinguishable from O, using the `zero` feature where supported. This must be confirmed in a playwright screenshot; the Plex Mono zero style is `[UNVERIFIED]`.
- Tabular figures don't jitter in a 60 Hz updating counter (pixel-diff test).

**Floor sizes:**
- Minimum on-screen text is 12 px on the laptop and 14 px on the projector.
- No body text below 14 px.

---

## 3. Colour tokens

Contrast is measured, not estimated, against `--surface #12161B` (with `--bg` / `--surface-raised` in parentheses). WCAG AA requires 4.5:1 for text and 3:1 for non-text graphics.

```css
:root {
  /* surfaces */
  --bg:               #0B0E12;
  --surface:          #12161B;   /* panels */
  --surface-raised:   #1A2028;   /* leaderboard, focused panel */
  --grid:             #2A323C;   /* 1.40:1 — decorative only; never the sole boundary of a control */
  --border:           #2A323C;   /* 1.40:1 — decorative separators only */
  --border-control:   #8B96A1;   /* 6.03:1 — boundaries of interactive controls (WCAG 1.4.11) */
  /* text */
  --text:             #DDE3E9;   /* 14.04:1 (14.96 / 12.67) */
  --text-muted:       #8B96A1;   /*  6.03:1 (6.42 / 5.44) */
  --text-faint:       #5E6873;   /*  3.20:1 — non-text only (tick marks); NOT allowed on surface-raised (2.89) */
  /* traces */
  --trace-ours:       #6FC3D4;   /*  9.02:1  solid 2px, label "PL" */
  --trace-baseline:   #B4BDC6;   /*  9.54:1  dashed 1.5px [6 4], label "cECHT" (or active baseline) */
  --trace-raw:        #6B7682;   /*  3.93:1  1px, raw input — deliberately recessive */
  --trace-forecast:   #6FC3D4;   /*  dotted 1.5px [2 3] ahead of cursor */
  /* state */
  --ok:               #7FC99A;   /*  9.27:1  coverage within tolerance */
  --warn:             #E0A33A;   /*  8.19:1  realised yield off target >5 pp, low alpha SNR */
  --fault:            #F07178;   /*  6.35:1  kernel saturation / clamp counters non-zero */
  /* spacing (4px base, dense) */
  --s1: 4px; --s2: 8px; --s3: 12px; --s4: 16px; --s6: 24px; --s8: 32px;
  --radius: 2px;  /* instruments have corners */
  --stroke-hair: 1px;
}
```

`--trace-ours` and `--trace-baseline` are deliberately close in luminance. That forces the encoding onto line style and labels rather than colour, which also suits colour-vision-deficient viewers.

---

## 4. Layout

Fixed 12-column grid with an 8 px baseline.

### 4.1 Laptop, 1440 × 900 (16 px gutters)

```
┌ HEADER 40px ─────────────────────────────────────────────────────────────────────┐
│ PHASELOCK BENCHMARK ▌REPLAYED OPEN-LOOP EEG▐  ds004148 · sub-xx · S3 · Oz        │
│ fs 500 Hz · kernel sha256 wasm/src · OSF 4r79m · HOST timing                     │
├ LEFT 8/12 ─────────────────────────────────────────┬ RIGHT 4/12 ─────────────────┤
│ SCOPE ~380px  2 s sweep, raw / BP / sinusoid       │ LEADERBOARD ~240px (7 rows)  │
│                                                    │  # method  err°  yield  WH%  │
│                                                    │  H1a LOSS: PL 4.2° worse [CI]│
│                                                    │  H1b LOSS · BENCHMARK · 40   │
├────────────────────────────────────────────────────┤ PHASE ROSE ~220px sq        │
│ TRIGGER RASTER 2 × 56px  PL / selected baseline    │  (LIVE REPLAY · sub-xx)      │
├────────────────────────────────────────────────────┤ GATING EFFECT ~120px        │
│ SCRUB 24px                                         │  open vs shared, per method  │
├ BOTTOM BAR 64px ───────────────────────────────────┴─────────────────────────────┤
│ LATENCY BUDGET  [AA|DC|BP|HOLD|CMP 1 sample (convention)|ACT◀slider▶]  D_tot xx ms · gate SHARED │
│ · ▶ 1× · ? help                                                                  │
└──────────────────────────────────────────────────────────────────────────────────┘
```

### 4.2 Projector, 1280 × 720

- Same grid.
- The raster shrinks to 2 × 40 px.
- The per-subject paired-dot strip and the data table go behind the `D` key.
- Minimum text is 14 px and the headline is 56 px.
- No faint tokens are used for text.

**What the VP reads, in order:**
1. leaderboard (with H1a/H1b result lines)
2. gating effect
3. scope and rose

---

## 5. Components and chart specs

| Component | Rendering | Spec |
|---|---|---|
| **Scope** | Canvas 2D | **Time base:** fixed 2 s sweep (v0.3; 10 s drew ~100 alpha cycles as a solid band) with a 2-px erase bar, not a scroll, so the eye can judge phase against stable pixels. **Traces:** raw, then band-passed, then a dotted sinusoid at the tracked frequency ahead of the cursor (labelled as such: it is not the AR forecast). **Decimation:** per-pixel-column min/max. At 500 Hz × 10 s / ~950 px that is ~5 samples per column, ~2 k vertices per trace; Canvas 2D holds 60 fps without WebGL (to verify, §8). When samples per pixel drop below 1, raw samples are drawn as 2-px markers, never smoothed. **Grid:** 100 ms minor and 1 s major in `--grid`. **Scale:** a µV scale bar instead of a y-axis. |
| **Trigger raster** | Canvas 2D, scope time axis | **Marks:** FIRE is a 100%-height tick; ABSTAIN is a 40% hollow tick on the same lane; no data is blank. **Lanes:** one each for PL and baseline, labelled with text. **Hover / focus:** shows the reason bitmask (amplitude, score, frequency, refractory). |
| **Phase rose** | SVG, updated at ≤ 10 Hz | **Bins:** 10°. **Area ∝ count**, i.e. radius = √count. **Encoding:** PL as a solid fill at 35% opacity of `--trace-ours`, baseline as a 1.5 px dashed outline. **Overlays:** a circular-median tick and a circular-SD arc per method. A table beside the rose prints, per method, live n, mean |error| (the leaderboard metric), bias and SD, and the replay subject's held-out `per_subject.csv` row (mean |error|, n fired; D_act 10 ms, shared gate) beside the live values. Live statistics are grey, and carry "(<20)", when n < 20. **Orientation:** 0° (target = trough π, re-zeroed) at 12 o'clock. **Caption:** "{subject} only. 0° = trough. Grey: n < 20. Row = per_subject.csv at 10 ms, shared gate" under a LIVE REPLAY data-class tag. Autoplay (`?autoplay=1`) starts 20 s after `valid_start` (triggers are scored from `valid_start`, so starting exactly there leaves n = 0 for about a second; the pre-roll shows a populated rose from the opening frame). |
| **Leaderboard** | DOM `<table>` | **Rows:** the 7 methods sorted by held-out mean circular absolute error (primary cell, GT2, shared mask), each with realised yield and wrong-half rate, from `always_reported.json` / `per_subject.csv`. **D_act selector** {0, 10, 20} ms re-sorts from the benchmark latency sweep; beside it, data-metrics for the six-baseline 0 to 20 ms error cost ("yield not matched") and the σ 3 ms jitter cost at 10 ms, read from `derived` in the export. PHASELOCK is excluded from the latency range: it alone gets worse at 0 ms, all methods were tuned at 10 ms, cause not investigated (footnote, shown only when the data show it). **Under the table:** H1a and H1b lines in words with HL, the 95% interval (one-sided 97.5% bounds) and flag, and "PHASELOCK better on {k} of {N} subjects". The H1b line states its scope (forehead proxy channel, matched S1 trigger count) and the own vs shared S3 yield. **Footnotes:** "Burg-AR: reimplementation from paper text"; "c-ecHT: official code, commit 75cc65b"; "Most methods, PHASELOCK included, sit at tuning-grid edges; direction of any bias unknown" (a dagger on each row whose `frozen.json` edge list is non-empty); "No stimulation artifact or blanking simulated". **Title and tags:** method-neutral title "Causal alpha-trough trigger benchmark · 7 methods"; PHASELOCK carries the tag OURS; the headline numeral reads "PHASELOCK: 5 of 7". **Footer:** results-file path, run ids, config hash, OSF ID; the header shows the WASM sha256 and a hash of `src/kernel/*` (a git SHA is not shown: it is one commit behind by construction). **No data:** `—`. |
| **Gating effect** | SVG dot-pair | Per method: error with the gate all-open vs the shared amplitude gate (benchmark), joined by a line; random and oracle gate brackets for PHASELOCK as labelled dotted lines. Words beside the chart, every number read from `derived` / `brackets` / `gating`: (1) the yield cost ("gating lowers error by a–b° but also cuts yield (c-ecHT 0.74 → 0.40)", unmatched); (2) the bracket labels "PHASELOCK · matched yield ≈0.34: random 40.0° / amplitude gate 31.8° / oracle 25.8°" with "Oracle = gate knowing the true future amplitude"; (3) the matched-yield statement: the amplitude gate is 8.2° better than chance, 6.0° oracle headroom, both larger than the 2.1° spread among the top three estimators; (4) a legend: open circle = all-open, filled square = shared gate, dotted line = bracket at matched yield. Tick labels are 12 px on the laptop and 14 px on the projector. Only numbers present in the results file. |
| **Latency budget bar** | DOM + SVG | **Segments:** one per D_tot term (SPEC §4), each labelled with its ms value. Only ACT is user-set. **Slider behaviour:** snaps to whole sample periods and applies identically to all methods. Each D_act lane keeps its own kernel state and is caught up to the play head; 1 s checkpoints serve scrub and restart; nothing is interpolated. The CMP segment is the scoring convention of one input sample, not a measurement. **Jitter σ_act:** its own stepper, {0, 3} ms (the benchmark cells that exist). |
| **Paired-dot strip** (`D`) | SVG | One dot per subject: ours vs baseline joined by a line, with a box overlay. No pie charts, no bare means. |
| **Data table** (`D`) | DOM `<table>` | Accessible fallback for every chart: per-subject values, keyboard navigable. |

**Replay engine.**
- The WASM kernel runs in a Web Worker and replays at wall-clock rate in 10 ms blocks.
- `pl_out_t` arrays reach the main thread as transferables at ~60 Hz, and drawing uses the latest cursor in `requestAnimationFrame`.
- Fast modes are labelled `4× REPLAY` / `8× REPLAY`.
- State checkpoints every 1 s make scrubbing deterministic.

---

## 6. Interaction and accessibility

**Keyboard:**

| Key | Action |
|---|---|
| `Space` | Play / pause |
| `←` / `→` | ±1 s (paused) |
| `,` / `.` | ±1 sample |
| `[` / `]` | Latency ± one sample period (2 ms at 500 Hz; `Shift` for ±10 ms). Steps snap to the precomputed baseline grid `[G2-HW-15]`. |
| `G` | Gate: SHARED / OFF, applied to every lane identically. (OWN only behind `Shift+G`, labelled "own gate — H1b LOSS".) |
| `B` | Cycle the baseline lane through the six baselines (default: c-ecHT, the H1a comparator) |
| `D` | Data table and strip |
| `1`–`4` | Focus a panel |
| `R` | Restart |
| `?` | Help overlay |

**Controls and focus:**
- Every control also has a visible ≥ 44 × 44 px target bordered with `--border-control`.
- The focus ring is 2 px `--text` with a 2 px offset and is never removed.

**Screen readers:**
- A polite `aria-live` region announces the headline value when it changes, at most once per 5 s.
- Each chart has an `aria-label` summary plus the table fallback.

**Contrast:** all text tokens are ≥ 4.5:1 on the surfaces where they are allowed (§3), and all meaning-bearing graphics are ≥ 3:1.

---

## 7. 60-second Demo Day script

All `{…}` values are read from the results file at build time (`derived` in `benchmark.json`: `gating_yield_ratio_min/max`, `amp_gate_vs_random_deg`, `oracle_headroom_deg`, `top3_spread_deg`, `latency_cost_0_to_20ms_deg_min/max`). This is the `LOSS`/`LOSS` branch, the measured outcome.

| t (s) | On screen | Spoken | Lands |
|---|---|---|---|
| 0–8 | Scope sweeping, REPLAYED badge | "Real recorded EEG, replayed through a compiled fixed-point C kernel in the browser. Open-loop — no brain in the loop, and we say so on screen." | Credibility |
| 8–18 | Raster fills, both lanes | "Each method fires when it predicts the alpha trough. They all share one amplitude gate, so they all stay silent on the same low-alpha stretches." | Shared gate |
| 18–30 | Leaderboard | "We pre-registered seven methods on OSF, tuned each on 20 people and tested once on 40 others. The open-source calibrated ecHT and a Burg-AR reimplementation came out on top. Our kernel came fifth." | Rank 5 of 7 |
| 30–42 | Gating-effect panel | "Gating also costs yield: it cuts how often a method fires to {r_min}–{r_max} of the open rate, so we compare at matched yield. There, a plain amplitude gate is {a}° better than random firing, an oracle that knew the true future amplitude would gain {o}° more, and the top three estimators differ by only {e}°." | Gating vs estimator, at matched yield |
| 42–52 | Latency selector 0 → 20 ms | "Latency costs the six baselines {l_min}–{l_max}° of error from 0 to 20 ms, yield not matched. Our own kernel alone got worse at 0 ms, and we have not investigated why." | Latency |
| 52–60 | Leaderboard + H1a/H1b lines, provenance footer | Final line (below). | Honest result |

**Final line (`LOSS`/`LOSS`):** "Our estimator trails calibrated ecHT by {d}° and a reimplemented Burg-AR, and our own conformal gate did not beat a plain amplitude gate. We pre-registered that outcome and published it. What we ship is the benchmark and a bit-exact fixed-point kernel."

**Other branches** stay flag-driven (never hand-set) and use the v0.2 lines (git `f0cb10f`) with "calibrated" removed from the H1b sentence.

Never use "first". No coverage claim appears anywhere unless shown beside the H1b result and the fired-trigger miscoverage distribution, worst subjects included `[G2-VC-10, G3-VC]`. The replay subject is still the test subject whose H1a paired difference is the median (§1.7).

---

## 8. Gate 4 QA checklist (playwright + impeccable)

1. Screenshots at 1440 × 900 and 1280 × 720, with zero console errors.
2. Sustained ≥ 60 fps for 60 s at 1× replay on a MacBook Air, measured with the Performance API and logged. Also report the 8× result.
3. A pixel-diff of the headline counter over 100 updates shows no horizontal jitter (tabular figures).
4. Contrast audit: `impeccable audit` plus a computed contrast check on rendered tokens.
5. Keyboard-only run-through of the full script; the focus ring stays visible at every step.
6. The REPLAYED badge and provenance footers are present in every screenshot.
7. No number renders without a source. A DOM test asserts that every `[data-metric]` element has a `data-source` attribute pointing at a results file.
8. `prefers-reduced-motion` stops the sweep.
9. `/impeccable critique` and `/impeccable polish` pass. Their findings are recorded in the Gate 4 audit.
10. The leaderboard order, every number and both H1 lines match `always_reported.json` / `hypotheses_corrected.json` (DOM test).
11. A DOM text scan finds none of the banned words of §1.6.

---

## 9. v0.3 changes (Gate 4, 2026-11-30)

The held-out run lost H1a and H1b (`docs/EXTERNAL_AUDIT_GATE_3.md`). Per the jury and founder decision W-5:
- The headline is a seven-method leaderboard. It replaces PHASELOCK-vs-c-ecHT only, "at matched yield", which contradicted SPEC §7.3.
- H1a/H1b signs are stated in words.
- The accuracy–coverage curve is replaced by a gating-effect panel; the coverage toggle is removed (W-4).
- The abstention beat is re-scripted as a shared gate, not a PHASELOCK virtue.
- The LOSS line names Burg-AR and the H1b loss.

## 10. v0.3.1 changes (Gate 4 jury fix list, 2026-11-30)
- Gating panel: yield cost in the caption, brackets labelled at matched yield, oracle defined, legend, matched-yield statement (§5, §7).
- Latency range computed over the six baselines only; PHASELOCK reported separately; "tuned at 10 ms" footnote removed; σ 3 ms jitter cost shown; σ 1 ms stop removed (§5).
- Grid-edge footnote and per-row dagger from `frozen.json`; "No stimulation artifact or blanking simulated" on screen.
- H1b scope and own/shared S3 yield on its line; intervals named "95% interval (one-sided 97.5% bounds)".
- Rose: mean |error|, held-out row values, grey below n = 20, autoplay pre-roll.
- CMP segment relabelled as the one-sample scoring convention; method-neutral title; OURS tag; kernel hashes instead of a git SHA.
- Layout: the rose and gating panels moved to a full-width bottom row so no required text is clipped at 1440 × 900. At 1280 × 720 the 14 px text does not fit one screen, so the main area scrolls (no clipping).

## 11. v0.3.2 changes (Gate 4 founder decisions and design QA, 2026-11-30)
- IBM Plex Sans and Mono 400/500/600 are bundled (`web/fonts/`, SIL OFL 1.1); the fallback stack stays as the second choice (W4-5).
- §8.3: the live time counter has a fixed 7-character width, so its label does not move when a digit is added.
- §8.9 polish: the provenance footer is never overlapped (the main area scrolls instead below about 900 px of height); σ and method names keep their case under uppercase labels; gating bracket labels fit; rose rows read "live … so far" and "held-out …" (`docs/gate4/qa/QA_LOG.md`).

