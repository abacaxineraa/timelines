#!/usr/bin/env python3
"""Plot civilization-area CSVs as stacked area charts; write SVG and PNG.

Usage:
    ./src/plot_csv.py ./input ./output
    ./src/plot_csv.py ./input ./output --xscale stretched
    ./src/plot_csv.py ./input ./output --mode overlay --window 5

Each CSV must have a 'year' column. Every other numeric column is plotted
as a civilization/polity, except helper columns such as total and pct_of_ref.
Input files are processed recursively and retain their relative paths.

Output structure:
    output/
        svg/
            civilization.svg
            regions/europe.svg
        png/
            civilization.png
            regions/europe.png

Requires matplotlib: python3 -m pip install matplotlib
"""

import argparse
import csv
import html
import math
import os
import re
import sys
import colorsys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter, MultipleLocator


# Region palettes: related civilizations receive related hues, with distinct
# lightness/saturation values within each region.
REGIONS = [
    ("Africa", 0.09, {
        "egypt_pharaonic", "ptolemaic", "aksum", "egypt_modern", "mali",
        "songhai", "oyo_etc", "africa_modern"
    }),
    ("Mesopotamia & Levant", 0.01, {
        "akkad", "ur3", "old_babylon", "hittite", "mitanni", "assyria",
        "neobabylon", "media"
    }),
    ("Iran & Central Asia", 0.77, {
        "achaemenid", "parthia", "xiongnu", "kushan", "sasanian", "turkic",
        "ghaznavid_seljuk", "khwarazm_ilkhan", "safavid_iran"
    }),
    ("Islamic world", 0.36, {
        "rashidun_umayyad", "abbasid", "andalus_maghreb", "fatimid",
        "ayyubid_mamluk", "ottoman_turkey", "sw_asia_modern"
    }),
    ("India", 0.13, {
        "maurya", "gupta", "delhi_sultanate", "mughal", "maratha",
        "india_modern"
    }),
    ("China & East Asia", 0.14, {
        "xia_shang_zhou", "qin_han", "three_kingdoms_jin", "n_s_dynasties",
        "sui_tang", "tibet", "song_liao_jin", "mongol_yuan", "ming",
        "japan", "qing_china"
    }),
    ("Southeast Asia", 0.48, {"khmer_srivijaya", "sea_modern"}),
    ("Mediterranean", 0.60, {
        "carthage", "rome", "west_rome", "byzantium"
    }),
    ("Europe", 0.53, {
        "francia_hre", "kievan_rus", "france", "scandinavian", "portugal",
        "iberia", "habsburg", "britain", "belgium_neth", "italy", "germany",
        "europe_modern"
    }),
    ("Russia", 0.68, {"russia", "post_soviet"}),
    ("Americas & Oceania", 0.25, {
        "aztec", "inca", "usa", "spanish_america", "mexico", "brazil",
        "canada", "australia"
    }),
]

HELPER_COLUMNS = {"total", "pct_of_ref", "pct_of_total", "share", "year"}


def clean_name(value):
    # Handles headers such as '*&#x73;onghai' and '*rome'.
    value = html.unescape(value.strip()).lstrip("*").strip()
    return re.sub(r"\s+", "_", value).lower()


def parse_number(value):
    value = html.unescape(value.strip()).lstrip("*").strip()
    if not value:
        return 0.0
    try:
        n = float(value)
        return n if math.isfinite(n) else 0.0
    except ValueError:
        return 0.0


def region_for(name):
    for region, hue, names in REGIONS:
        if name in names:
            return region, hue
    return "Other", 0.0


def make_colors(names):
    by_region = {}
    for name in names:
        region, hue = region_for(name)
        by_region.setdefault(region, []).append(name)

    colors = {}
    for region, members in by_region.items():
        _, hue = region_for(members[0])
        count = len(members)

        for i, name in enumerate(members):
            light = (
                0.34 + 0.34 * (i / max(1, count - 1))
                if count > 1 else 0.50
            )
            sat = 0.72 if i % 2 == 0 else 0.56
            rgb = colorsys.hls_to_rgb(hue, light, sat)
            colors[name] = tuple(rgb)

    return colors, by_region


def year_label(x, _pos=None):
    yr = int(round(x))
    if yr < 0:
        return f"{abs(yr):,} BC"
    if yr == 0:
        return "0"
    return f"AD {yr:,}"


def plot_file(source, destination, args):
    with source.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)

        if not reader.fieldnames:
            raise ValueError("CSV has no header row")

        original = reader.fieldnames
        normalized = {clean_name(h): h for h in original}

        if "year" not in normalized:
            raise ValueError("CSV must contain a 'year' column")

        helper = HELPER_COLUMNS
        series = [
            clean_name(h) for h in original
            if clean_name(h) not in helper
        ]

        rows = list(reader)

    if not rows:
        raise ValueError("CSV contains no data rows")

    years = []
    data = {name: [] for name in series}

    for row in rows:
        y = parse_number(row.get(normalized["year"], ""))
        years.append(y)

        for name in series:
            raw_header = normalized[name]
            data[name].append(
                parse_number(row.get(raw_header, ""))
            )

    # Keep only series with at least one non-zero value.
    series = [
        name for name in series
        if any(v != 0 for v in data[name])
    ]

    if not series:
        raise ValueError("No non-zero civilization columns found")

    # Preserve the CSV's column order, matching the source workbook.
    colors, by_region = make_colors(series)

    fig, ax = plt.subplots(
        figsize=(19, 9),
        constrained_layout=True
    )

    arrays = [data[name] for name in series]

    if args.mode == "stacked":
        ax.stackplot(
            years,
            *arrays,
            labels=series,
            colors=[colors[n] for n in series],
            linewidth=0.35,
            edgecolor="#ffffff",
            alpha=0.94
        )
        y_label = "Territory (million km²)"

    else:
        for name in series:
            ax.fill_between(
                years,
                data[name],
                0,
                label=name,
                color=colors[name],
                alpha=0.52,
                linewidth=0.45,
                edgecolor="white"
            )

        y_label = "Territory (million km²; overlapping)"

    ax.set_title(
        args.title or source.stem.replace("_", " "),
        loc="left",
        fontsize=17,
        fontweight="bold",
        pad=18
    )

    ax.set_xlabel("Year", fontsize=11)
    ax.set_ylabel(y_label, fontsize=11)

    ax.grid(
        axis="y",
        color="#d8d8d8",
        linewidth=0.65
    )

    ax.set_axisbelow(True)
    ax.xaxis.set_major_formatter(FuncFormatter(year_label))
    ax.xaxis.set_major_locator(MultipleLocator(args.tick))
    ax.set_xlim(min(years), max(years))

    if args.ymax is not None:
        ax.set_ylim(0, args.ymax)
    else:
        ax.set_ylim(bottom=0)

    # Legend grouped by region, with a heading for each region.
    handles, labels = ax.get_legend_handles_labels()
    handle_by_label = dict(zip(labels, handles))

    legend_handles = []
    legend_labels = []

    for region, _, _ in REGIONS:
        members = by_region.get(region, [])

        if members:
            legend_labels.append(region)
            legend_handles.append(
                plt.Line2D([], [], linestyle="none")
            )

            for name in members:
                legend_labels.append(name.replace("_", " "))
                legend_handles.append(handle_by_label[name])

    other = by_region.get("Other", [])

    if other:
        legend_labels.append("Other")
        legend_handles.append(
            plt.Line2D([], [], linestyle="none")
        )

        for name in other:
            legend_labels.append(name.replace("_", " "))
            legend_handles.append(handle_by_label[name])

    ax.legend(
        legend_handles,
        legend_labels,
        loc="upper center",
        bbox_to_anchor=(0.5, -0.13),
        ncol=args.legend_cols,
        frameon=False,
        fontsize=8,
        handlelength=1.1,
        columnspacing=1.25,
        handletextpad=0.45
    )

    # Preserve the relative directory structure in separate format folders.
    relative_path = destination.relative_to(args.output_root)

    svg_path = (
        args.output_root
        / "svg"
        / relative_path.with_suffix(".svg")
    )

    png_path = (
        args.output_root
        / "png"
        / relative_path.with_suffix(".png")
    )

    svg_path.parent.mkdir(parents=True, exist_ok=True)
    png_path.parent.mkdir(parents=True, exist_ok=True)

    fig.savefig(
        svg_path,
        format="svg",
        facecolor="#fbfaf6",
        bbox_inches="tight"
    )

    fig.savefig(
        png_path,
        format="png",
        dpi=args.dpi,
        facecolor="#fbfaf6",
        bbox_inches="tight"
    )

    plt.close(fig)

    print(f"wrote {svg_path} and {png_path}")


def main():
    ap = argparse.ArgumentParser(description=__doc__)

    ap.add_argument(
        "input",
        help="CSV file or folder containing CSV files"
    )

    ap.add_argument(
        "output",
        help="output folder"
    )

    ap.add_argument(
        "--mode",
        choices=("stacked", "overlay"),
        default="stacked"
    )

    ap.add_argument(
        "--xscale",
        choices=("linear", "stretched"),
        default="linear",
        help="stretched allocates more horizontal space to recent centuries"
    )

    ap.add_argument("--ymax", type=float, default=None)
    ap.add_argument("--tick", type=int, default=500, help="year tick interval")
    ap.add_argument("--dpi", type=int, default=220)
    ap.add_argument("--legend-cols", type=int, default=4)

    ap.add_argument(
        "--title",
        default=None,
        help="title for a single input CSV"
    )

    args = ap.parse_args()

    src = Path(args.input)
    out = Path(args.output)

    # Store the output root for use by plot_file().
    args.output_root = out.resolve()

    if src.is_file():
        destination = (
            args.output_root / src.stem
        )
        try:
            plot_file(src, destination, args)
        except Exception as exc:
            print(f"SKIP {src}: {exc}", file=sys.stderr)

    elif src.is_dir():
        files = sorted(src.rglob("*.csv"))

        if not files:
            ap.error(f"no CSV files found in {src}")

        for file in files:
            relative = file.relative_to(src).with_suffix("")
            destination = args.output_root / relative

            try:
                plot_file(file, destination, args)
            except Exception as exc:
                print(f"SKIP {file}: {exc}", file=sys.stderr)

    else:
        ap.error(f"input path does not exist: {src}")


if __name__ == "__main__":
    main()
