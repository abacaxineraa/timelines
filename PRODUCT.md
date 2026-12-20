# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

The author, for personal exploration and research: comparing how large civilizations, empires and modern countries were across history.

## Product Purpose

Atlas of civilizations is an interactive explorer of modelled territory and population over time. Success means comparing the relative size of civilizations across periods at a glance.

## Operating Context

Built by `python src/smoothing/explorer.py` from the CSVs in `data/csv_data/`, then opened directly as `output/explorer.html` (file or local server, including VS Code's integrated browser). Charts can be exported as PNG.

## Capabilities and Constraints

- Must work offline as a single self-contained HTML file; no runtime network dependencies (fonts and data are embedded at build time).
- Datasets: historical lineages, history + modern countries (blend 1960–1980), modern countries 1960–2024; territory and population views; historical population snapshots (1500–1900).
- Interactions: drag to zoom, period presets, linear/log time axis, smoothing, share-of-selection mode, region selection, search, solo, rename; preferences persist in localStorage.
- Interface language: English and Spanish both required; whether as a toggle or a single chosen language is undecided.
- Terminology: "territory" means modelled control area (Taagepera's definition), not claims; "share" divides by the selected total, not a world total.

## Evidence on Hand

- Territory model: curated lineages plus Cliopatria (Seshat; CC BY 4.0) polities.
- Modern series: World Bank WDI population and surface area.
- State counts: Correlates of War state system membership (1816–2024).
- Population snapshots: Wikipedia country population tables, 1500–1900.

## Product Principles

- Sources and modelling caveats stay visible next to the chart; estimates are never presented as exact borders.
- The chart is the product; controls serve comparison and recede otherwise.
- Offline and self-contained over convenience.
