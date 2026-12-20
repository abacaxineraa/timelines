#!/usr/bin/env python3
"""Cliopatria (Seshat Global History Databank, CC BY 4.0; Reba et al. 2025, Sci. Data 12, doi:10.1038/s41597-025-04516-9)
-> (a) data/cliopatria_props.csv  : one row per polygon record (name, years, area km2, type ...)
   (b) data/cliopatria_state_land.csv : for each sample year, the TRUE UNION area (km2, equal-area EPSG:6933) of all
       POLITY polygons = land under any state, with overlaps removed; plus the plain sum for comparison.

usage: python3 05_cliopatria_state_land.py parse                # download (if needed) + cache
       python3 05_cliopatria_state_land.py union [maxseconds]   # resumable; run repeatedly until it says DONE
Needs: pip install shapely pyproj
"""
import sys, os, csv, json, time, pickle, zipfile, urllib.request
URL = "https://github.com/Seshat-Global-History-Databank/cliopatria/raw/main/cliopatria.geojson.zip"
CACHE = "data/cache"; os.makedirs(CACHE, exist_ok=True); os.makedirs("data", exist_ok=True)
GJ = os.path.join(CACHE, "cliopatria.geojson"); PK = os.path.join(CACHE, "polys.pkl")
OUT = "data/cliopatria_state_land.csv"

def sample_years():
    ys = list(range(-3400, -1000, 100)) + list(range(-1000, 1000, 50)) + list(range(1000, 1500, 25)) + list(range(1500, 2025, 25))
    return sorted(set(ys + [2024]))

def parse():
    from shapely.geometry import shape
    if not os.path.exists(GJ):
        z = os.path.join(CACHE, "c.zip"); urllib.request.urlretrieve(URL, z)
        zipfile.ZipFile(z).extract("cliopatria.geojson", CACHE)
    d = json.load(open(GJ, encoding="utf-8")); feats = d["features"]; del d
    rows, geoms = [], []
    while feats:
        f = feats.pop(); p = f["properties"]
        rows.append(p); geoms.append((int(p["FromYear"]), int(p["ToYear"]), p["Type"], shape(f["geometry"]).wkb))
    rows.reverse(); geoms.reverse()
    with open("data/cliopatria_props.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
    pickle.dump(geoms, open(PK, "wb")); print("parsed", len(geoms), "records")

def union(maxsec=240):
    import shapely, shapely.wkb as wkb
    from shapely.ops import transform
    from pyproj import Transformer
    tr = Transformer.from_crs("EPSG:4326", "EPSG:6933", always_xy=True).transform
    geoms = pickle.load(open(PK, "rb"))
    done = set()
    if os.path.exists(OUT): done = {int(r["year"]) for r in csv.DictReader(open(OUT))}
    new = not os.path.exists(OUT); t0 = time.time()
    with open(OUT, "a", newline="") as fh:
        w = csv.writer(fh)
        if new: w.writerow(["year", "union_km2", "sum_km2", "n_polities"])
        for y in sample_years():
            if y in done: continue
            if time.time() - t0 > maxsec: print("PAUSED, rerun"); return
            sel = [wkb.loads(g) for a, b, t, g in geoms if a <= y <= b and t == "POLITY"]
            if not sel: w.writerow([y, 0, 0, 0]); fh.flush(); continue
            u = shapely.union_all([g.buffer(0) if not g.is_valid else g for g in sel])
            s = sum(transform(tr, g).area for g in sel) / 1e6
            w.writerow([y, round(transform(tr, u).area / 1e6), round(s), len(sel)]); fh.flush()
            print(y, len(sel), round(time.time() - t0))
    print("DONE")

if __name__ == "__main__":
    if sys.argv[1] == "parse": parse()
    else: union(float(sys.argv[2]) if len(sys.argv) > 2 else 240)
