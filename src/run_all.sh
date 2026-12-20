#!/usr/bin/env bash
# Reproduce everything from the four workbook dumps.   usage: bash run_all.sh /path/to/folder_with_jsonl_files
# Needs Python 3.8+. Steps 05-06 additionally need:  pip install shapely pyproj   (and internet once, to fetch Cliopatria ~47 MB)
# Optional: pip install cairosvg   (PNG previews)
set -euo pipefail
IN="${1:-.}"; cd "$(dirname "$0")"; mkdir -p data out
python3 01_extract_bars.py "$IN" data/bars.csv                 # every labelled bar of the workbook -> start/end years
python3 02_build_area_table.py                                 # curated area keyframes (79 entities) + sources
python3 05_cliopatria_state_land.py parse                      # download Cliopatria (Seshat) polygons, cache attributes
python3 05_cliopatria_state_land.py union 280                  # true union of all state polygons per year -> land under states
python3 06_select_extra_polities.py 0.5                        # extra polities present in BOTH Cliopatria and the workbook
python3 03_check_workbook_coverage.py 10 > /dev/null           # audit: each entity is named in the workbook

T="Territory held by the world's civilizations and empires over time"
# ---- A. curated 79 entities only (first version)
python3 04_make_svg.py --xscale linear    --out out/civilizations_area_linear_time.svg
python3 04_make_svg.py --xscale stretched --out out/civilizations_area_stretched_time.svg
python3 04_make_svg.py --xscale stretched --mode overlay --ymax 40 --title "Territory held by each civilization (overlapping, not stacked)" --out out/civilizations_area_overlay_stretched_time.svg
python3 04_make_svg.py --xscale stretched --normalize modelled --title "Share of modelled territory held by each civilization" --out out/share_of_modelled_stretched_time.svg
python3 04_make_svg.py --xscale stretched --normalize land --title "Share of all land held by each civilization (grey = other / unmodelled)" --out out/share_of_land_stretched_time.svg
# ---- B. extended: + 89 polities from Cliopatria that the workbook also names
python3 04_make_svg.py --with-extra --xscale stretched --title "$T (extended: 168 entities)" --out out/extended_area_stretched_time.svg
python3 04_make_svg.py --with-extra --xscale stretched --normalize modelled --title "Share of modelled territory (extended: 168 entities)" --out out/extended_share_of_modelled_stretched_time.svg
python3 04_make_svg.py --with-extra --xscale stretched --normalize land --title "Share of all land (extended; grey = other / stateless / unmodelled)" --out out/extended_share_of_land_stretched_time.svg
# ---- C. extended + grey split into 'other states' and 'stateless land'
python3 04_make_svg.py --with-extra --xscale stretched --normalize land3 --title "Share of all land: named civilizations, other states, and stateless land" --out out/share_of_land_split_stretched_time.svg
python3 04_make_svg.py --with-extra --xscale linear    --normalize land3 --title "Share of all land: named civilizations, other states, and stateless land (linear time)" --out out/share_of_land_split_linear_time.svg
