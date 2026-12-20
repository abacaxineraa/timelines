#!/usr/bin/env python3
"""Extract every labelled bar (polity / period / ruler / event) from the Excel-derived
JSONL dumps and convert its column span to calendar years.

usage: python3 01_extract_bars.py INPUT_DIR [OUT_CSV]
INPUT_DIR must contain text.jsonl and rectangles.jsonl (layout.json optional).
Works for any workbook exported with the same layout: year labels in row 4,
section headers in column B (uppercase), bars = text cells inside coloured rectangles.
"""
import json, csv, re, sys, bisect, collections, os

indir = sys.argv[1] if len(sys.argv) > 1 else "."
out   = sys.argv[2] if len(sys.argv) > 2 else "data/bars.csv"
YEAR_ROW = 4

T = [json.loads(l) for l in open(os.path.join(indir, "text.jsonl"), encoding="utf-8")]
R = [json.loads(l) for l in open(os.path.join(indir, "rectangles.jsonl"), encoding="utf-8")]

# ---- column -> year (piecewise linear through the numeric labels in row 4) -------------
anch = sorted((d["col"], int(d["text"])) for d in T
              if d["row"] == YEAR_ROW and re.fullmatch(r"-?\d+", d["text"].strip()))
cols = [c for c, _ in anch]
def col2year(c):
    i = bisect.bisect_right(cols, c)
    if i == 0:   (c0, y0), (c1, y1) = anch[0], anch[1]
    elif i == len(anch): (c0, y0), (c1, y1) = anch[-2], anch[-1]
    else:        (c0, y0), (c1, y1) = anch[i-1], anch[i]
    return y0 + (c - c0) * (y1 - y0) / (c1 - c0)

# ---- sections (uppercase headers in column B, e.g. "EGYPT") ------------------------------
secs = sorted((d["row"], d["text"].replace("\n", " ").strip()) for d in T
              if d["col"] == 2 and d["row"] > 10 and d["text"].strip().isupper())
srows = [r for r, _ in secs]
def section(row):
    i = bisect.bisect_right(srows, row) - 1
    return secs[i][1] if i >= 0 else ""

# ---- rectangles by row --------------------------------------------------------------------
byrow = collections.defaultdict(list)
for r in R:
    for y in range(r["y"], r["y"] + r["height"]):
        byrow[y].append(r)
def rect_for(row, col):
    best = None
    for r in byrow.get(row, []):
        if r["x"] <= col < r["x"] + r["width"] and (best is None or r["width"] > best["width"]):
            best = r
    return best

rows = collections.defaultdict(list)
for d in T:
    if d["col"] >= 16 and d["row"] > 10:
        rows[d["row"]].append(d)

with open(out, "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["section", "row", "name", "col_start", "col_end", "start_year", "end_year", "color"])
    for row in sorted(rows):
        items = sorted(rows[row], key=lambda d: d["col"])
        for i, d in enumerate(items):
            name = re.sub(r"\s+", " ", d["text"].replace("\xa0", " ").replace("\u200b", " ")).strip()
            if len(name) < 3 or name in ("ì",) or name.startswith("←"):
                continue
            rc = rect_for(row, d["col"])
            if rc is None:
                continue
            start = d["col"]
            end = rc["x"] + rc["width"]
            if i + 1 < len(items):
                end = min(end, items[i + 1]["col"])
            if end <= start:
                end = start + 1
            w.writerow([section(row), row, name, start, end,
                        round(col2year(start)), round(col2year(end)), rc["color"]])
print("wrote", out)
