#!/usr/bin/env python3
"""
Smooth every county column in every CSV under an input directory.

The first column (typically year/date) is preserved. All subsequent columns
are smoothed independently with a centered moving average.

Usage:
    ./src/smooth.py ./input ./output
    ./src/smooth.py ./input ./output --window 7
"""

import argparse
import csv
import html
import math
from pathlib import Path


def as_number(value):
    """Return a float for numeric cells; return None for headers/missing text."""
    cleaned = html.unescape(value.strip())
    # Some source exports prefix numeric values with an asterisk.
    if cleaned.startswith("*"):
        cleaned = cleaned[1:].strip()
    if not cleaned:
        return None
    try:
        number = float(cleaned)
    except ValueError:
        return None
    return number if math.isfinite(number) else None


def smooth_column(values, window):
    """Centered moving average, ignoring missing/non-numeric cells."""
    radius = window // 2
    result = []
    for i, original in enumerate(values):
        if original is None:
            result.append(None)
            continue
        start = max(0, i - radius)
        end = min(len(values), i + radius + 1)
        neighbors = [v for v in values[start:end] if v is not None]
        result.append(sum(neighbors) / len(neighbors) if neighbors else None)
    return result


def process_csv(source, destination, window):
    with source.open("r", newline="", encoding="utf-8-sig") as handle:
        rows = list(csv.reader(handle))

    if not rows:
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text("", encoding="utf-8")
        return

    width = max(len(row) for row in rows)
    # Pad short rows so each column can be processed independently.
    rows = [row + [""] * (width - len(row)) for row in rows]

    # Column zero is the independent variable (e.g. year), not a county.
    for col in range(1, width):
        parsed = [as_number(row[col]) for row in rows]
        numeric_indices = [i for i, value in enumerate(parsed) if value is not None]

        # Leave a column untouched if it contains no numeric data.
        if not numeric_indices:
            continue

        # Keep headers and other text cells unchanged; smooth numeric runs
        # across the row sequence, while missing cells remain missing.
        smoothed = smooth_column(parsed, window)
        for i, value in enumerate(smoothed):
            if parsed[i] is not None and value is not None:
                rows[i][col] = f"{value:.10g}"

    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(
        description="Apply a centered moving average to every numeric CSV column except column 1."
    )
    parser.add_argument("input_dir", type=Path)
    parser.add_argument("output_dir", type=Path)
    parser.add_argument(
        "--window", type=int, default=5,
        help="moving-average window in rows (default: 5; use an odd number for a symmetric window)",
    )
    args = parser.parse_args()

    if args.window < 1:
        parser.error("--window must be at least 1")
    if not args.input_dir.is_dir():
        parser.error(f"input directory does not exist: {args.input_dir}")

    files = sorted(
        path for path in args.input_dir.rglob("*.csv")
        if args.output_dir.resolve() not in path.resolve().parents
    )
    if not files:
        parser.error(f"no CSV files found in {args.input_dir}")

    for source in files:
        relative = source.relative_to(args.input_dir)
        destination = args.output_dir / relative
        process_csv(source, destination, args.window)
        print(f"{source} -> {destination}")

    print(f"Processed {len(files)} CSV file(s) using a {args.window}-row window.")


if __name__ == "__main__":
    main()