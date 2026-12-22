#!/usr/bin/env python3
"""Render the civilization-area-over-time diagram as SVG (pure standard library).

usage: python3 04_make_svg.py [--mode stacked|overlay] [--start -3400] [--end 2024]
                              [--ref 113] [--step 2] [--out out/diagram.svg] [--title "..."]
Reads data/lineages.csv and data/area_keyframes.csv.
Y axis: territorial area in million km2, fixed 0..REF (default 113 = human-modified land).
stacked : bands piled on top of each other (a polity's area is counted once; successors replace predecessors)
overlay : translucent bands all drawn from zero, so contemporaries visibly overlap."""
import csv, argparse, colorsys, os, html, collections

ap = argparse.ArgumentParser()
ap.add_argument("--mode", default="stacked", choices=["stacked", "overlay"])
ap.add_argument("--start", type=float, default=-3400)
ap.add_argument("--end", type=float, default=2024)
ap.add_argument("--ref", type=float, default=113.0, help="reference area in million km2")
ap.add_argument("--ymax", type=float, default=140.0, help="top of the y axis (million km2)")
ap.add_argument("--land", type=float, default=134.74, help="non-Antarctic land area (million km2), drawn as a 2nd reference line")
ap.add_argument("--xscale", default="linear", choices=["linear", "stretched"], help="stretched = recent centuries get more width (non-linear time axis)")
ap.add_argument("--step", type=float, default=2.0, help="sampling step in years")
ap.add_argument("--out", default="out/diagram.svg")
ap.add_argument("--normalize", default="none", choices=["none","modelled","land","land3"],
    help="none = km2 | modelled = share of the summed modelled entities (no blank space) | "
         "land = share of all non-Antarctic land with an explicit grey residual band")
ap.add_argument("--with-extra", action="store_true", help="also load data/lineages_extra.csv (Cliopatria polities found in the workbook)")
ap.add_argument("--title", default="Territory held by the world's civilizations and empires over time")
ap.add_argument("--data", default="data")
a = ap.parse_args()
NORM = a.normalize != "none"
if a.normalize == "modelled" and a.start < -3100: a.start = -3100   # nothing modelled earlier
if NORM: a.mode = "stacked"

# ---------------- load
L = list(csv.DictReader(open(os.path.join(a.data, "lineages.csv"), encoding="utf-8")))
K = collections.defaultdict(list)
for r in csv.DictReader(open(os.path.join(a.data, "area_keyframes.csv"), encoding="utf-8")):
    K[r["id"]].append((float(r["year"]), float(r["area_mkm2"])))
if a.with_extra:
    L += list(csv.DictReader(open(os.path.join(a.data, "lineages_extra.csv"), encoding="utf-8")))
    for r in csv.DictReader(open(os.path.join(a.data, "area_keyframes_extra.csv"), encoding="utf-8")):
        K[r["id"]].append((float(r["year"]), float(r["area_mkm2"])))
for k in K: K[k].sort()

def val(id_, y):
    pts = K[id_]
    if y < pts[0][0] or y > pts[-1][0]: return 0.0
    for (y0, a0), (y1, a1) in zip(pts, pts[1:]):
        if y0 <= y <= y1:
            return a0 if y1 == y0 else a0 + (a1 - a0) * (y - y0) / (y1 - y0)
    return pts[-1][1]

GROUPS = ["Egypt & Africa", "Mesopotamia & Levant", "Iran & Central Asia", "Islamic world", "India",
          "China & East Asia", "Southeast Asia", "Rome, Greece & Mediterranean", "Europe", "Russia", "Americas"]
HUE = {"Egypt & Africa": 0.09, "Mesopotamia & Levant": 0.01, "Iran & Central Asia": 0.78, "Islamic world": 0.36,
       "India": 0.06, "China & East Asia": 0.14, "Southeast Asia": 0.48, "Rome, Greece & Mediterranean": 0.60,
       "Europe": 0.53, "Russia": 0.66, "Americas": 0.25}
for l in L:
    l["peak"] = max(v for _, v in K[l["id"]]); l["first"] = K[l["id"]][0][0]
gi = {g: i for i, g in enumerate(GROUPS)}
L.sort(key=lambda l: (gi.get(l["group"], 99), l["first"]))
cnt = collections.Counter(); tot = collections.Counter(l["group"] for l in L)
for l in L:
    i = cnt[l["group"]]; cnt[l["group"]] += 1; n = tot[l["group"]]
    h = HUE.get(l["group"], 0.0); light = 0.34 + 0.34 * (i / max(1, n - 1)) if n > 1 else 0.5
    sat = 0.55 + 0.25 * ((i % 2) == 0)
    r, g, b = colorsys.hls_to_rgb(h, light, sat)
    l["color"] = "#%02x%02x%02x" % (int(r*255), int(g*255), int(b*255)); l["light"] = light

# ---------------- sample
ys = []; y = a.start
while y < a.end: ys.append(y); y += a.step
ys.append(a.end)
vals = {l["id"]: [val(l["id"], y) for y in ys] for l in L}
totals = [sum(vals[l["id"]][i] for l in L) for i in range(len(ys))]
if a.normalize == "modelled":
    for i in range(len(ys)):
        t_ = totals[i]
        for l in L: vals[l["id"]][i] = vals[l["id"]][i] * 100 / t_ if t_ > 0 else 0.0
        totals[i] = 100.0 if t_ > 0 else 0.0
elif a.normalize in ("land", "land3"):
    for i in range(len(ys)):
        for l in L: vals[l["id"]][i] = vals[l["id"]][i] * 100 / a.land
        totals[i] = totals[i] * 100 / a.land
    if a.normalize == "land":
        L.append({"id": "residual", "label": "Other polities, stateless & unmodelled land", "group": "Residual", "color": "#cfcfcf",
                  "light": 0.8, "peak": 0.0, "first": a.start, "confidence": "-", "source": "remainder of non-Antarctic land"})
        vals["residual"] = [max(0.0, 100 - totals[i]) for i in range(len(ys))]
        K["residual"] = [(a.start, 0.0)]
    else:
        # real union area of ALL state polygons (Cliopatria), interpolated between its sample years, capped at land
        U = sorted((int(r["year"]), float(r["union_km2"]) / 1e6) for r in csv.DictReader(open(os.path.join(a.data, "cliopatria_state_land.csv"))))
        def union_at(y):
            if y <= U[0][0]: return U[0][1]
            for (y0, u0), (y1, u1) in zip(U, U[1:]):
                if y0 <= y <= y1: return u0 + (u1 - u0) * (y - y0) / (y1 - y0)
            return U[-1][1]
        un = [min(100.0, union_at(y) / a.land * 100) for y in ys]
        other = [max(0.0, un[i] - totals[i]) for i in range(len(ys))]
        stateless = [max(0.0, 100 - totals[i] - other[i]) for i in range(len(ys))]
        L.append({"id": "other_states", "label": "Other recorded states", "group": "Residual", "color": "#8c8c8c",
                  "light": 0.5, "peak": 0.0, "first": a.start, "confidence": "-", "source": "Cliopatria union of all polity polygons minus the entities shown"})
        L.append({"id": "stateless", "label": "Stateless / non-state land", "group": "Residual", "color": "url(#hatch)",
                  "light": 0.9, "peak": 0.0, "first": a.start, "confidence": "-", "source": "all non-Antarctic land minus union of state polygons"})
        vals["other_states"], vals["stateless"] = other, stateless
        K["other_states"] = [(a.start, 0.0)]; K["stateless"] = [(a.start, 0.0)]
    GROUPS.append("Residual")
if NORM: a.ymax = 100.0
over = [(ys[i], totals[i]) for i in range(len(ys)) if totals[i] > a.ref]
over = [(y_, t_) for y_, t_ in over if t_ > a.ymax and not NORM]
if a.mode == "stacked" and over: print("WARNING: stacked total exceeds the y axis at", over[:3])

# ---------------- geometry
W = 1900
ML, MR, MT = 95, 150, 95
PW = W - ML - MR; PH = 600
# x mapping: linear, or piecewise-linear "stretched" (breakpoints: year -> fraction of plot width)
BP = [(-3400, 0.0), (-500, 0.20), (500, 0.40), (1500, 0.68), (2024, 1.0)]
def frac(y):
    if a.xscale == "linear": return (y - a.start) / (a.end - a.start)
    f = lambda yy: next((f0 + (f1 - f0) * (yy - y0) / (y1 - y0) for (y0, f0), (y1, f1) in zip(BP, BP[1:]) if y0 <= yy <= y1), 1.0 if yy > BP[-1][0] else 0.0)
    return (f(y) - f(a.start)) / (f(a.end) - f(a.start))
def X(y): return ML + frac(y) * PW
def Y(v): return MT + PH - v / a.ymax * PH
esc = html.escape
SUB = {"none": f"Territorial extent in million km² (left) and as % of a fixed {a.ref:g} million km² reference — land substantially modified by humans today (right).",
       "modelled": "Share of the combined territory of all modelled entities at each date (no blank space — but early dates are dominated by the few entities modelled, so read as relative share only).",
       "land3": f"Share of all non-Antarctic land ({a.land:g} M km²) at each date. Coloured = entities named in the workbook; dark grey = other states in the Cliopatria data; hatched = land with no state recorded (union of all state polygons, overlaps removed).",
       "land": f"Share of all non-Antarctic land ({a.land:g} M km²) at each date; grey = other polities, stateless or unmodelled land (the former blank space, now made explicit)."}[a.normalize]
out = ['@@SVGOPEN@@', '@@BG@@',
       f'<text x="{ML}" y="38" font-size="25" font-weight="700" fill="#222">{esc(a.title)}</text>',
       ]
_full = SUB + f" Time axis: {a.xscale}{' (non-linear: recent centuries stretched)' if a.xscale=='stretched' else ''}. Approximate; see data/lineages*.csv."
_words, _lines, _cur = _full.split(), [], ""
for _w in _words:
    if len(_cur) + len(_w) > 205: _lines.append(_cur); _cur = _w
    else: _cur = (_cur + " " + _w).strip()
_lines.append(_cur)
for _k, _ln in enumerate(_lines[:2]):
    out.append(f'<text x="{ML}" y="{60 + 16*_k}" font-size="13" fill="#555">{esc(_ln)}</text>')
# y grid
v = 0
while v <= a.ymax + 1e-9:
    yy = Y(v)
    out.append(f'<line x1="{ML}" x2="{ML+PW}" y1="{yy:.1f}" y2="{yy:.1f}" stroke="#ddd" stroke-width="0.7"/>')
    out.append(f'<text x="{ML-8}" y="{yy+4:.1f}" font-size="12" fill="#444" text-anchor="end">{v:g}</text>')
    v += 10
for p in (() if NORM else (10, 25, 50, 75, 100, 120)):
    yy = Y(a.ref * p / 100)
    if yy >= MT: out.append(f'<text x="{ML+PW+8}" y="{yy+4:.1f}" font-size="12" fill="#777">{p}%</text>')
out.append(f'<text transform="translate({22},{MT+PH/2}) rotate(-90)" font-size="13" fill="#444" text-anchor="middle">{"Share of total (%)" if NORM else "Territory (million km²)"}</text>')
out.append(f'<text transform="translate({W-18},{MT+PH/2}) rotate(90)" font-size="13" fill="#777" text-anchor="middle">{"" if NORM else f"% of human-modified land ({a.ref:g} M km²)"}</text>')
# x ticks
if a.xscale == "stretched": ticks = [-3000, -2000, -1000, -500, 0, 500, 1000, 1250, 1500, 1600, 1700, 1800, 1900, 2000]
else:
    span = a.end - a.start; tk = 500 if span > 3000 else (250 if span > 1500 else 100)
    ticks = []; t = (int(a.start // tk) + 1) * tk if a.start % tk else int(a.start)
    while t <= a.end: ticks.append(t); t += tk
for t in ticks:
    if not (a.start <= t <= a.end): continue
    lab = f"{abs(int(t))} BC" if t < 0 else ("0" if t == 0 else f"AD {int(t)}")
    out.append(f'<line x1="{X(t):.1f}" x2="{X(t):.1f}" y1="{MT}" y2="{MT+PH+5}" stroke="#ccc" stroke-width="0.7"/>')
    out.append(f'<text x="{X(t):.1f}" y="{MT+PH+20}" font-size="12" fill="#444" text-anchor="middle">{lab}</text>')
# areas
cum = [0.0] * len(ys); labels = []
order = L if a.mode == "stacked" else sorted(L, key=lambda l: -l["peak"])
for l in order:
    v_ = vals[l["id"]]
    if max(v_) <= 0: continue
    base = cum[:] if a.mode == "stacked" else [0.0] * len(ys)
    top = [base[i] + v_[i] for i in range(len(ys))]
    i0 = next(i for i, x in enumerate(v_) if x > 0); i1 = max(i for i, x in enumerate(v_) if x > 0)
    i0 = max(0, i0 - 1); i1 = min(len(ys) - 1, i1 + 1)
    pts = [f"{X(ys[i]):.1f},{Y(top[i]):.1f}" for i in range(i0, i1 + 1)] + \
          [f"{X(ys[i]):.1f},{Y(base[i]):.1f}" for i in range(i1, i0 - 1, -1)]
    op = 0.92 if a.mode == "stacked" else 0.55
    out.append(f'<polygon points="{" ".join(pts)}" fill="{l["color"]}" fill-opacity="{op}" stroke="#fff" stroke-width="0.4"><title>{esc(l["label"])} — peak {l["peak"]:g} M km² — {esc(l["source"])} [{l["confidence"]}]</title></polygon>')
    if a.mode == "stacked":
        k = max(range(len(ys)), key=lambda i: v_[i])
        px = v_[k] / a.ymax * PH
        half = [i for i in range(len(ys)) if v_[i] >= 0.5 * v_[k]]
        wpx = X(ys[max(half)]) - X(ys[min(half)])
        short = l["label"] if len(l["label"]) <= 30 else l["label"][:28] + "…"
        if px >= 12 and wpx >= 6.2 * len(short) * 0.9:
            cxm = (X(ys[min(half)]) + X(ys[max(half)])) / 2
            labels.append((cxm, Y(base[k] + v_[k] / 2) + 4, l["label"], l["light"], px))
        cum = top
    else:
        k = max(range(len(ys)), key=lambda i: v_[i])
        if v_[k] / a.ymax * PH >= 18:
            labels.append((X(ys[k]), Y(v_[k]) - 4, l["label"], 0.2, 99))
placed = []   # collision avoidance: biggest bands get their label first
for x, y_, txt, light, px in sorted(labels, key=lambda t: -t[4]):
    fs = 11 if px < 30 else 12
    txt = txt if len(txt) <= 30 else txt[:28] + "…"
    w_ = 6.4 * len(txt); box = (x - w_ / 2, y_ - 12, x + w_ / 2, y_ + 3)
    if any(not (box[2] < p[0] or box[0] > p[2] or box[3] < p[1] or box[1] > p[3]) for p in placed): continue
    placed.append(box)
    col = "#fff" if light < 0.5 and a.mode == "stacked" else "#111"
    out.append(f'<text x="{x:.1f}" y="{y_:.1f}" font-size="{fs}" fill="{col}" text-anchor="middle" font-weight="600" paint-order="stroke" stroke="{"#000" if col=="#fff" else "#fff"}" stroke-opacity="0.35" stroke-width="2">{esc(txt)}</text>')
# frame + reference lines
out.append(f'<rect x="{ML}" y="{MT}" width="{PW}" height="{PH}" fill="none" stroke="#333" stroke-width="1.2"/>')
if a.ref <= a.ymax: out.append(f'<line x1="{ML}" x2="{ML+PW}" y1="{Y(a.ref):.1f}" y2="{Y(a.ref):.1f}" stroke="#b00020" stroke-width="1.6" stroke-dasharray="7 4"/>')
if a.ref <= a.ymax: out.append(f'<text x="{ML+6}" y="{Y(a.ref)-5:.1f}" font-size="12" fill="#b00020" font-weight="700">100 % = {a.ref:g} M km² — human-modified land today (84 % of non-Antarctic land)</text>')
if a.land <= a.ymax: out.append(f'<line x1="{ML}" x2="{ML+PW}" y1="{Y(a.land):.1f}" y2="{Y(a.land):.1f}" stroke="#444" stroke-width="1" stroke-dasharray="2 4"/>')
if a.land <= a.ymax: out.append(f'<text x="{ML+6}" y="{Y(a.land)-5:.1f}" font-size="11.5" fill="#444">{a.land:g} M km² — all land except Antarctica (empires also held tundra, desert and ice that humans have not modified)</text>')
if a.xscale == "stretched":
    for b_, _ in BP[1:-1]:
        out.append(f'<line x1="{X(b_):.1f}" x2="{X(b_):.1f}" y1="{MT+PH}" y2="{MT+PH+9}" stroke="#b00020" stroke-width="2"/>')
# legend
ly = MT + PH + 50
out.append(f'<text x="{ML}" y="{ly}" font-size="15" font-weight="700" fill="#222">Legend (grouped by region; peak area in M km², confidence H/M/L)</text>')
items = []
for g in GROUPS:
    items.append(("g", g)); items += [("e", l) for l in L if l["group"] == g and max(vals[l["id"]]) > 0]
NC = 4; colw = (W - ML - 40) / NC; per_col = -(-len(items) // NC)
for idx, (kind, it) in enumerate(items):
    c = idx // per_col; r = idx % per_col
    x0 = ML + c * colw; y0 = ly + 24 + r * 15
    if kind == "g":
        out.append(f'<text x="{x0:.1f}" y="{y0:.1f}" font-size="11.5" font-weight="700" fill="#222">{esc(it)}</text>')
    else:
        out.append(f'<rect x="{x0+6:.1f}" y="{y0-9:.1f}" width="11" height="10" fill="{it["color"]}"/>')
        detail = "(remainder)" if it["id"] in ("residual","other_states","stateless") else f"({it['peak']:.3g}, {it['confidence']})"
        out.append(f'<text x="{x0+22:.1f}" y="{y0:.1f}" font-size="10.5" fill="#333">{esc(it["label"][:46])} <tspan fill="#888">{detail}</tspan></text>')
H = int(ly + 24 + per_col * 15 + 50)
out.append(f'<text x="{ML}" y="{H-26}" font-size="11" fill="#666">Sources: Taagepera 1978/79/97; Turchin, Adams &amp; Hall 2006; Wikipedia “List of largest empires”; CIA World Factbook. H = published figure, M = peak published / shape interpolated, L = rough or disputed.</text>')
out.append(f'<text x="{ML}" y="{H-10}" font-size="11" fill="#666">Entity names come from the supplied workbook (see data/workbook_coverage.csv). Succession rule: a successor’s band grows as its predecessor’s shrinks, so no territory is counted twice. Modern successor states are aggregated.</text>')
out.append("</svg>")
out[0] = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" font-family="Helvetica, Arial, sans-serif">'
out[1] = f'<rect width="{W}" height="{H}" fill="#fbfaf6"/><defs><pattern id="hatch" width="7" height="7" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="7" height="7" fill="#ececec"/><line x1="0" y1="0" x2="0" y2="7" stroke="#b5b5b5" stroke-width="2"/></pattern></defs>'
os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
open(a.out, "w", encoding="utf-8").write("\n".join(out))
import csv as _c
with open(os.path.splitext(a.out)[0] + "_series.csv", "w", newline="", encoding="utf-8") as f:
    w = _c.writer(f); ids = [l["id"] for l in L]
    w.writerow(["year"] + ids + ["total", "pct_of_ref"])
    for i, y in enumerate(ys):
        w.writerow([round(y)] + [round(vals[k][i], 4) for k in ids] + [round(totals[i], 3), round(totals[i] / a.ref * 100, 2)])
mx = max(range(len(ys)), key=lambda i: totals[i])
print(f"wrote {a.out}; " + (f"modelled share of land peaks at {totals[mx]:.0f}% in {ys[mx]:.0f}" if a.normalize=="land" else f"peak stacked total {totals[mx]:.1f} ({totals[mx]/a.ref*100:.0f}% of ref) at year {ys[mx]:.0f}"))
