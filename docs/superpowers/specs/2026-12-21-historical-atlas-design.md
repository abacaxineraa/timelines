# Historical atlas design

## Intent

Extend the civilization timeline into a two-view atlas: retain the interactive explorer for research, and add a distinct print-focused view that can be exported as a crisp, editable SVG. Historical events and period-specific polity names should make the timeline more informative without obscuring its regional bands.

## Goals

- Preserve the current explorer's datasets, navigation, palette, and PNG export.
- Add optional event labels to the explorer, with separate controls for regional events, wars and battles, and other events.
- Add a print atlas with scalable SVG export, a warm paper background, clear title/legend/time hierarchy, and an independent visual style.
- Organize the print atlas into the existing 11 broad historical groups. Place regional events only in a supported group; keep events without reliable regional placement in a separate global/unspecified lane rather than guessing.
- Replace composite lineage names such as “Russia / USSR / Russian Federation” with labels appropriate to each historical period.
- Let users choose horizontal or vertical label text independently of the timeline's time-axis orientation.
- Use redistributable, offline-available fonts similar to a Bodoni-style display face and a condensed sans face; do not bundle proprietary font files.

## Non-goals

- Reproducing the reference artwork's exact layout, wording, or distinctive composition.
- Changing the existing area estimates, lineage model, or modern-country reconstruction.
- Exporting PDF or palette-data formats.
- Silently correcting or inventing historical dates or regional assignments that are not supported by the source data.

## Approaches

- Add event annotations to the existing explorer only. This is the smallest change, but does not provide the distinct print composition or vector export requested.
- Keep the explorer and add its optional event layers, alongside a separate print-first atlas and SVG export. **Selected.** It preserves the research workflow while allowing the poster to optimize for legibility.
- Replace the explorer with a static poster. Rejected because it loses the existing interactive exploration and PNG workflow.

## Design

### Explorer

Keep the current self-contained offline HTML and Canvas chart. Add an Events control with independently switchable Regional events, Wars and Battles, and Other events layers; all layers are off initially so existing views remain unchanged. The existing palette selection applies to the atlas as well as current chart output.

Event labels use their source date and broad region group. Place text inside the corresponding group band, away from band boundaries and other labels. When the current zoom cannot fit a label, preserve the event in the selectable event list/hover details rather than drawing overlapping or clipped text. Text direction is an explicit horizontal/vertical control.

### Print atlas and SVG

Add a print-focused view reachable from the explorer. On opening, it inherits the explorer's date range and palette; its print controls then remain independent until the user returns to the explorer. It uses the same territory series, ordered by the 11 broad groups already used by the historical lineages. The atlas has a restrained beige paper field, high-contrast ink, a strong serif title, condensed annotation text, clear BCE/CE ticks, and a compact legend. Its composition must be original rather than a close recreation of the reference.

Export SVG as vector paths and text, not a rasterized Canvas screenshot. Include the selected palette, title styling, label direction, date range, and event-layer choices. Keep text as SVG text and embed only fonts whose licenses permit redistribution; use suitable open-licensed substitutes for the requested proprietary faces.

Use the same deterministic label-placement rules as the explorer, with enough spacing to avoid event/polity label collisions and chart-boundary collisions. If the chosen size and layers cannot fit every label legibly, report the crowded labels and let the user adjust the range, layers, text direction, or print dimensions; do not silently overlap or discard them.

### Data and historical naming

The existing extraction maps source columns to years and records labeled bars with their section and row. It yields about 18,000 labeled bars across 42 sections; the original text JSONL has no explicit event-type field. Build a curated, reviewable event set from the Wars and Battles and Other Events sections and regional sections. Include clearly dated events with supported categories and broad-group placements; exclude ambiguous labels and period-style entries that are not discrete events. Keep the source cell/row, section, date, label, primary layer, and mapped broad group with each event so assignments can be audited. If the same event occurs in multiple sections, use one displayed record and retain all source references.

Map geographic source sections to the 11 broad groups with an explicit, reviewable mapping. Events whose location cannot be supported remain global/unspecified. For composite lineages, use dated names from the source bars and an explicit period-name mapping where needed; title transitions must be tied to dates rather than concatenated into one label. For example, Russia's empire, Soviet, and Russian Federation labels should appear in their respective periods.

Apply date-specific display names to every composite lineage that combines distinct historical polities or regimes. Keep aliases together only when they are names for the same polity in the same period. Store explicit date intervals and preserve source references for the chosen names.

The source timeline uses a two-year-per-column grid for most of its span, so displayed event dates retain that source precision. Preserve source text and flag unresolved date/name conflicts instead of silently asserting false precision.

## Constraints and validation

- Keep the generated explorer usable offline; do not add a runtime service or external font request.
- Existing chart selection, zoom, orientation, palette persistence, and PNG export behavior must remain intact.
- Verify that SVG exports are well-formed, contain vector geometry and selectable text, honor all event-layer and text-direction controls, and remain legible at the configured print dimensions.
- Verify representative event placement across broad groups, unknown-region handling, and period-specific labels around the Russian Empire/USSR/Russian Federation transitions.
- Add focused tests for event-to-year/group mapping, time-specific title selection, and collision handling; run the smallest relevant test/build commands, then the full suite if available.

## Implementation calls left to the builder

- Choose the simplest format for the reviewable event and period-name tables that fits the existing data pipeline.
- Select exact open-licensed fonts and confirm their redistribution terms before bundling.
- Choose poster dimension defaults and the concrete deterministic collision-layout algorithm; expose crowded-label feedback in the export UI.
