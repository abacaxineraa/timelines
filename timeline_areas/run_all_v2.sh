#!/usr/bin/env bash
# Reproduce everything from the four workbook dumps.   usage: ./run_all.sh /path/to/folder_with_jsonl_files
# Needs only Python 3.8+ (standard library). Optional: `pip install cairosvg` for PNG previews.
set -euo pipefail
IN="${1:-.}"; cd "$(dirname "$0")"; mkdir -p data out
python3 01_extract_bars.py "$IN" data/bars.csv          # every labelled bar -> start/end years (audit file)
python3 02_build_area_table.py                          # curated area keyframes + sources (edit this to refine)
python3 03_check_workbook_coverage.py 10                # proves each entity is named in the workbook
python3 04_make_svg.py --xscale linear    --out out/civilizations_area_linear_time.svg
python3 04_make_svg.py --xscale stretched --out out/civilizations_area_stretched_time.svg
python3 04_make_svg.py --xscale stretched --mode overlay --ymax 40 \
        --title "Territory held by each civilization (overlapping, not stacked)" \
        --out out/civilizations_area_overlay_stretched_time.svg
# --- share-of-total views
python3 04_make_svg.py --xscale stretched --normalize modelled \
        --title "Share of modelled territory held by each civilization" --out out/share_of_modelled_stretched_time.svg
python3 04_make_svg.py --xscale stretched --normalize land \
        --title "Share of all land held by each civilization (grey = other / unmodelled)" --out out/share_of_land_stretched_time.svg
