# Historical Atlas Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add curated historical-event layers, date-specific polity names, and a print-focused atlas with self-contained SVG export while preserving the existing explorer.

**Architecture:** Keep `explorer.py` as the offline HTML builder and `explorer.html` as the interactive app. Add validated CSV-backed event and period-name data, embed it in the generated page, render optional event labels in the Canvas explorer, and create the vector atlas SVG in the browser from the same historical data and selected export options.

**Tech Stack:** Python 3 standard library, generated self-contained HTML/CSS/JavaScript, browser Canvas and SVG DOM/Blob APIs, browser verification; no runtime network requests or new runtime dependencies.

**Spec:** [2026-12-21-historical-atlas-design.md](../specs/2026-12-21-historical-atlas-design.md)

## Global Constraints

- Keep the generated explorer usable offline; do not add a runtime service or external font request.
- Existing chart selection, zoom, orientation, palette persistence, and PNG export behavior must remain intact.
- Do not reproduce the reference artwork's exact layout, wording, or distinctive composition.
- Use redistributable, offline-available fonts similar to a Bodoni-style display face and a condensed sans face; do not bundle proprietary font files.
- Do not silently correct or invent historical dates or regional assignments that are not supported by the source data.

## Review Focus

- A regional source section with no supported broad-group mapping must not be assigned to a guessed region; test the explicit map and global/unspecified fallback in Task 1.
- Duplicate source entries must not appear twice when multiple event layers are enabled; test deduplication and retained provenance in Task 1.
- Period-name start/end boundaries and overlapping concurrent polities must return the correct names; test half-open intervals and multiple active names in Task 1.
- Event-layer toggles must default off, remain independent, and leave the existing chart, palette, and PNG behavior intact; verify in Task 3.
- SVG output must be valid, vector-based, selectable as text, and honor date range, palette, event layers, text orientation, and dimensions without silent label loss; verify in Task 4.

---

### Task 1: Curate and validate atlas source data

**Files:**
- Create: `data/csv_data/event_region_groups.csv`
- Create: `data/csv_data/events.csv`
- Create: `data/csv_data/period_names.csv`
- Create: `src/smoothing/atlas_data.py`
- Test: `tests/test_atlas_data.py`

**Interfaces:**
- Consumes: `data/csv_data/bars.csv`, `data/csv_data/lineages.csv`, `data/csv_data/lineages_extra.csv`, and source references in `data/initially_extracted/text.jsonl`.
- Produces: `AtlasData(events: tuple[Event, ...], period_names: tuple[PeriodName, ...])`; `load_atlas_data(data_dir: Path) -> AtlasData`; `names_at(lineage_id: str, year: float, base_label: str, periods: Sequence[PeriodName]) -> tuple[str, ...]`.
- `event_region_groups.csv` columns: `source_section,region_group`. `events.csv` columns: `id,layer,label,start_year,end_year,source_sections,source_cells`; multiple references use semicolon separators. Valid layers are `regional`, `wars_and_battles`, and `other`; valid groups are the 11 historical groups or `global`.
- `Event` contains `id`, `label`, `start_year`, `end_year`, `layer`, `region_group`, and source section/cell references.
- `PeriodName` contains `lineage_id`, `label`, a half-open `[start_year, end_year)` interval, and source references. Multiple names may be active concurrently for aggregated lineages.

- [x] **Step 1: Write failing tests for data validation and date selection**

Add tests named `test_event_layers_and_groups_are_valid`, `test_unmapped_source_section_stays_global`, `test_duplicate_event_keeps_one_record_and_all_sources`, `test_period_names_use_half_open_boundaries`, and `test_concurrent_period_names_are_returned_together`. Include representative Russia expectations: Russian Empire at 1800, Soviet Union at 1950, and Russian Federation at 2000.

- [x] **Step 2: Run the focused tests and confirm they fail**

Run: `python -m unittest discover -s tests -p 'test_atlas_data.py' -v`
Expected: FAIL because the atlas data loader and data files do not exist.

- [x] **Step 3: Add the reviewable maps and curated records**

Map every geographic source section to one of the 11 existing historical groups in `event_region_groups.csv`; map non-geographic sections to `global`. Populate `events.csv` only with clearly dated, reviewable event records from the three approved layers. Deduplicate identical events while retaining every source reference. Populate `period_names.csv` for every composite lineage that combines distinct polities or regimes; keep true same-period aliases together and leave concurrent polities as separate active names.

- [x] **Step 4: Implement `load_atlas_data` and `names_at`**

In `src/smoothing/atlas_data.py`, use frozen dataclasses and the standard-library `csv` module. Reject invalid layers, missing source references, reversed intervals, duplicate IDs, and unknown lineage IDs. Derive each event's broad group from `event_region_groups.csv`; unknown or conflicting source-section mappings resolve to `global`. Sort output deterministically by group, year, and label; return all active period names in that order, falling back to `base_label` only when no period-name record applies.

- [ ] **Step 5: Run data tests and commit**

Run: `python -m unittest discover -s tests -p 'test_atlas_data.py' -v`
Expected: PASS, including validation against the checked-in curated data.

```bash
git add data/csv_data/event_region_groups.csv data/csv_data/events.csv data/csv_data/period_names.csv src/smoothing/atlas_data.py tests/test_atlas_data.py
git commit -m "add curated historical atlas data"
```

### Task 2: Embed atlas metadata in the offline explorer

**Files:**
- Modify: `src/smoothing/explorer.py`
- Modify: `src/smoothing/explorer.html`
- Test: `tests/test_explorer_build.py`

**Interfaces:**
- Consumes: `load_atlas_data(data_dir) -> AtlasData` from Task 1.
- Produces: the existing serialized explorer payload with one additional final object: `{"events": [...], "periodNames": [...]}`. Keep the existing payload positions unchanged.
- Exposes: `build_explorer(target: Path = ROOT / "output/explorer.html") -> Path` so the builder test can generate into a temporary directory.

- [x] **Step 1: Write a failing generated-page test**

Add `test_explorer_embeds_atlas_metadata_offline`, calling `build_explorer(tmp_path / "explorer.html")` and asserting the embedded payload contains curated event records, period-name records, and no external font requests.

- [x] **Step 2: Run the focused test and confirm it fails**

Run: `python -m unittest discover -s tests -p 'test_explorer_build.py' -v`
Expected: FAIL because the builder currently embeds only chart and modern-country data.

- [x] **Step 3: Add atlas metadata to the payload**

Load `AtlasData` from `explorer.py`, append its JSON-safe representation to the existing payload, and update the destructuring in `explorer.html`. Escape `<` as the existing builder does. Do not change generated output paths or existing payload fields.

- [x] **Step 4: Run build and payload tests**

Run: `python -m unittest discover -s tests -v`
Expected: PASS; `python src/smoothing/explorer.py` writes `output/explorer.html`.

- [ ] **Step 5: Commit**

```bash
git add src/smoothing/explorer.py src/smoothing/explorer.html tests/test_explorer_build.py
git commit -m "embed atlas metadata in explorer"
```

### Task 3: Add optional event layers and time-specific labels

**Files:**
- Modify: `src/smoothing/explorer.html`

**Interfaces:**
- Consumes: `atlas.events`, `atlas.periodNames`, existing `historyGroups`, `state`, `drawArea()`, and the current Canvas text-measurement helpers.
- Produces: `state.eventLayers` with independent boolean keys `regional`, `warsAndBattles`, and `other`; default all to `false`. Add accessible controls and an event-details list for labels that do not fit at the current zoom.
- Adds: `namesAt(lineageId: string, year: number, baseLabel: string) -> string[]` in the embedded JavaScript. Show event controls only for the historical territory view; do not imply event mapping for modern-country or population views.

- [ ] **Step 1: Add independent event-layer state and controls**

Add three labeled checkboxes and update `defaults()`, `render()`, and the existing localStorage state so layers start off and persist like other explorer preferences. Toggling one layer must not alter the other two.

- [ ] **Step 2: Render date-specific polity and event labels**

Use `namesAt` against the embedded period-name intervals instead of a slash-composite label. Place enabled event labels in their mapped broad group, inside the group's area envelope and clear of area boundaries and other labels. Reuse measured text and deterministic placement rules. Put labels that cannot fit into a date-sorted, keyboard-accessible event-details list with source section and date. Verify duplicate source events appear only once with overlapping layers enabled. Never overlap or clip labels.

- [ ] **Step 3: Verify the interactive explorer in a browser**

Build with `python src/smoothing/explorer.py`. Verify each layer independently and in combination; check Russia at 1800, 1950, and 2000; confirm the details list retains crowded events; reload and check preferences; verify the existing chart and PNG export still work.

- [ ] **Step 4: Commit**

```bash
git add src/smoothing/explorer.html
git commit -m "add optional event layers to explorer"
```

### Task 4: Build the print atlas and vector SVG export

**Files:**
- Modify: `src/smoothing/explorer.html`
- Modify: `src/smoothing/explorer.py`
- Create: `src/smoothing/fonts/bodoni-moda-latin-wght.woff2`
- Create: `src/smoothing/fonts/roboto-condensed-latin-wght.woff2`
- Create: `src/smoothing/fonts/OFL-Bodoni-Moda.txt`
- Create: `src/smoothing/fonts/OFL-Roboto-Condensed.txt`

**Interfaces:**
- Consumes: Task 2's embedded metadata and Task 3's event/name data.
- Produces: `buildAtlasSvg(options: {startYear: number, endYear: number, widthMm: number, heightMm: number, palette: string, textOrientation: 'horizontal' | 'vertical', eventLayers: {regional: boolean, warsAndBattles: boolean, other: boolean}}) -> SVGSVGElement`; `downloadAtlasSvg(options) -> void`.
- Uses: all unsmoothed historical territory series in the historical dataset, not the explorer's currently hidden series or modern/population dataset; the current date range and palette are the initial print settings. Use a linear time axis for historically proportional spacing.

- [ ] **Step 1: Bundle licensed fonts for offline use**

Bundle Bodoni Moda for the title and Roboto Condensed for annotations, with their OFL license files. Confirm the downloaded font files and license texts match the redistribution terms. Embed the font data in the generated HTML and in the exported SVG; retain local CSS fallbacks.

- [ ] **Step 2: Add a print-focused atlas view and controls**

Add a distinct print view with the 11 broad groups, warm paper background, title/legend/BCE-CE axis, inherited date range and palette, independent layer controls, horizontal/vertical text, and custom dimensions. Default to a 914.4 × 609.6 mm landscape page with horizontal text; keep the three event layers off initially.

- [ ] **Step 3: Implement `buildAtlasSvg` and `downloadAtlasSvg`**

Generate SVG area geometry and labels from the same historical series and palette functions as the explorer. Use SVG `textContent` for labels, include accessible `<title>`/`<desc>` metadata, preserve event and period source text, and use deterministic collision placement. When selected content does not fit, report crowded labels and require the user to adjust range/layers/dimensions rather than silently dropping them.

- [ ] **Step 4: Verify the SVG export in a browser**

Build and open the offline page. Export SVGs with each layer, combinations of layers, both text directions, both palettes, a narrow date range, and the full timeline. Parse the downloads as XML and verify viewBox/dimensions, selected colors, date-specific labels, no external resource requests, and no label clipping/overlap.

- [ ] **Step 5: Commit**

```bash
git add src/smoothing/explorer.html src/smoothing/explorer.py src/smoothing/fonts
git commit -m "add print atlas SVG export"
```

### Task 5: Document and run end-to-end verification

**Files:**
- Modify: `README.md`

**Interfaces:**
- Consumes: completed explorer and SVG controls from Tasks 1–4.
- Produces: user instructions for event layers, historical-name coverage, font choices, SVG export options, and the source precision/curation limits.

- [ ] **Step 1: Document the new views and limits**

Explain how to toggle the three event layers, use the print atlas, set text orientation and print dimensions, and download SVG. Note that events are curated from the source workbook, unresolved locations remain global/unspecified, and dates retain the source's approximate two-year precision.

- [ ] **Step 2: Run all Python tests and rebuild**

Run: `python -m unittest discover -s tests -v`
Expected: PASS.

Run: `python src/smoothing/explorer.py`
Expected: writes `output/explorer.html` without network access.

- [ ] **Step 3: Complete interactive and export browser verification**

Verify the existing explorer and PNG behavior, event toggles and names, all print settings, generated SVG validity, font embedding/fallbacks, and representative crowded/full-range cases.

- [ ] **Step 4: Commit**

```bash
git add README.md
git commit -m "document historical atlas exports"
```
