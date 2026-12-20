# Civilizations by territorial area over time

**Pipeline** (`./run_all.sh /folder/with/text.jsonl+rectangles.jsonl`; Python 3 standard library only)

| step | script | output |
|---|---|---|
| 1 | `01_extract_bars.py` | `data/bars.csv` – all ~18 000 labelled bars of the workbook with start/end year. Column→year uses the piecewise-linear axis defined by the 107 year labels in row 4 (2 years/column for most of history). Works for any workbook exported in the same layout. |
| 2 | `02_build_area_table.py` | `data/lineages.csv`, `data/area_keyframes.csv` – 79 entity lineages, area keyframes (million km²), source and confidence per entity. **Edit the `D` list to change any estimate.** |
| 3 | `03_check_workbook_coverage.py` | `data/workbook_coverage.csv` – workbook bars that name each entity (every one of the 79 has ≥ 1). |
| 4 | `04_make_svg.py` | SVG + `*_series.csv` (the plotted numbers per year). Options: `--mode stacked|overlay`, `--xscale linear|stretched`, `--start/--end`, `--ref 113`, `--ymax`. |

**Choices**
* Y = territory in million km², fixed scale; reference = 113 M km² (human-modified land, 84 % of non-Antarctic land). A dotted line marks all non-Antarctic land (134.7 M km²): colonial-era empires exceed 113 because they controlled tundra, desert and ice.
* Succession: successor bands ramp up while predecessors ramp down (no double counting). Contemporaries are separate bands (stacked) or translucent (overlay).
* `stretched` time axis gives recent centuries more width (segment breaks marked in red); `linear` is the faithful one.
* Areas are *control* estimates (Taagepera's definition), not claims. Confidence H/M/L is carried into the legend and the SVG tooltips.
* Known gaps: many small polities, non-modelled land (white space), modern states are aggregated by region, Nazi-era Germany and Mongol/Xiongnu extents are rough.

**Share-of-total views** (`--normalize modelled|land`)
* `modelled`: each date divided by the sum of modelled entities → 100 % filled, no blank space. Early dates are dominated by whatever little is modelled (Egypt ≈ 100 % in 3000 BC), so read it as relative share only.
* `land`: each date divided by all non-Antarctic land (134.74 M km²); the former blank space becomes an explicit grey “other polities, stateless & unmodelled” band.
