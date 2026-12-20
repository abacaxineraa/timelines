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

## Version 2: more polities + the grey split

New data source: **Cliopatria** (Seshat Global History Databank; Reba et al. 2025, *Scientific Data* 12, doi:10.1038/s41597-025-04516-9; CC BY 4.0) – polygons of ~1,600 polities, 3400 BCE–2024 CE, from github.com/Seshat-Global-History-Databank/cliopatria. Its areas independently agree with the curated table (e.g. Achaemenid 5.55 M km² @ -500, Roman Empire 3.55 M @ -25).

| step | script | output |
|---|---|---|
| 5 | `05_cliopatria_state_land.py parse / union` | `data/cliopatria_props.csv` (every polygon record) and `data/cliopatria_state_land.csv`: for each sample year the **true union area of all state polygons** (overlaps removed, EPSG:6933) = land under any recorded state. Needs `pip install shapely pyproj`. |
| 6 | `06_select_extra_polities.py` | `data/lineages_extra.csv`, `data/area_keyframes_extra.csv` – 89 more polities (≥0.5 M km², or ≥0.15 for named priorities such as Maya, Indus, Greek city-states, Korean states, Ethiopia, Iberian kingdoms, Siberian khanates) that Cliopatria **and** the workbook both name. Entities already covered by a curated lineage, modern states (covered by aggregates), regime duplicates and false name matches are excluded (see `EXCLUDE`, `BLOCK`, `ALIAS` in the script). New entities are zeroed after 1850. |
| 4 | `04_make_svg.py --with-extra --normalize land3` | share of all land split into: named entities / **other recorded states** (= Cliopatria union − named entities shown) / **stateless land** (= all land − union). |

Caveats: Cliopatria polygons can include some coastal water (union is capped at land); "stateless" means *no polity polygon recorded*, which includes pastoral, tribal and loosely controlled land; where my curated areas exceed Cliopatria's union (≈ 1700, 1806-1882, a few ancient periods) the "other states" band is clamped to zero.
