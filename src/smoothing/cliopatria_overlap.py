"""Allocate shared Cliopatria territory without counting it more than once."""

from collections import defaultdict
import argparse
import gzip
import hashlib
import json
import sys
from pathlib import Path
from shapely import STRtree, make_valid, transform, union_all
from shapely.geometry import shape
from pyproj import Transformer


def _shared_area(geometry, others):
    pieces = [(geometry, 1)]
    for other in others:
        next_pieces = []
        for piece, count in pieces:
            intersection = piece.intersection(other)
            if intersection.is_empty or intersection.area == 0:
                next_pieces.append((piece, count))
            else:
                remainder = piece.difference(other)
                if not remainder.is_empty:
                    next_pieces.append((remainder, count))
                next_pieces.append((intersection, count + 1))
        pieces = next_pieces
    return sum(piece.area / count for piece, count in pieces)


def split_polity_areas(geometries):
    """Split every point equally between the distinct polities covering it."""
    names = list(geometries)
    shapes = [union_all(geometries[name]) for name in names]
    tree = STRtree(shapes)
    areas = {}
    for index, (name, geometry) in enumerate(zip(names, shapes)):
        others = [shapes[neighbour] for neighbour in tree.query(geometry, predicate="intersects")
                  if neighbour != index]
        areas[name] = _shared_area(geometry, others)
    return areas


def allocate_intervals(records, progress=None):
    """Allocate projected polygon records over inclusive year intervals."""
    changes = defaultdict(list)
    for index, (name, start, end, geometry) in enumerate(records):
        if start > end or geometry.is_empty or not geometry.is_valid:
            raise ValueError(f"Invalid polygon interval for {name!r}: {start}–{end}")
        changes[start].append((True, name, index))
        changes[end + 1].append((False, name, index))
    years = sorted(changes)
    active = defaultdict(set)
    shape_cache = {}
    area_cache = {}
    result = defaultdict(list)
    for year, next_year in zip(years, years[1:]):
        if progress:
            progress(year, len(years))
        for add, name, index in changes[year]:
            if add:
                active[name].add(index)
            else:
                active[name].remove(index)
                if not active[name]:
                    del active[name]
        names = sorted(active)
        signatures = [tuple(sorted(active[name])) for name in names]
        shapes = []
        for signature in signatures:
            if signature not in shape_cache:
                shape_cache[signature] = union_all([records[index][3] for index in signature])
            shapes.append(shape_cache[signature])
        tree = STRtree(shapes)
        for index, name in enumerate(names):
            neighbours = sorted(int(n) for n in tree.query(shapes[index], predicate="intersects") if n != index)
            signature = (signatures[index], tuple(signatures[n] for n in neighbours))
            if signature not in area_cache:
                area_cache[signature] = _shared_area(shapes[index], [shapes[n] for n in neighbours])
            area = area_cache[signature]
            intervals = result[name]
            if intervals and intervals[-1][1] == year - 1 and intervals[-1][2] == area:
                intervals[-1][1] = next_year - 1
            else:
                intervals.append([year, next_year - 1, area])
    return dict(result)


class AllocationBuilder:
    def __init__(self):
        self.records = []
        self.memberships = defaultdict(list)
        self.transformer = Transformer.from_crs("EPSG:4326", "EPSG:6933", always_xy=True)

    def add(self, props, geometry):
        name, start, end = (props[key] for key in ("Name", "FromYear", "ToYear"))
        for parent in filter(None, props.get("MemberOf", "").split(";")):
            self.memberships[name].append([start, end, parent.strip()])
        if props.get("Components"):
            return
        if geometry is None:
            raise ValueError(f"Missing geometry for {name!r} in {start}–{end}")
        polygon = make_valid(shape(geometry))
        projected = make_valid(transform(polygon, self.transformer.transform, interleaved=False))
        if projected.is_empty or not projected.is_valid or projected.area <= 0:
            raise ValueError(f"Invalid polygon for {name!r} in {start}–{end}")
        self.records.append((name, start, end, projected))

    def finish(self, progress=None):
        allocated = allocate_intervals(self.records, progress)
        return ({name: [[start, end, area / 1e12] for start, end, area in intervals]
                 for name, intervals in allocated.items()}, dict(self.memberships))


def build_allocations(features):
    builder = AllocationBuilder()
    for props, geometry in features:
        builder.add(props, geometry)
    return builder.finish()


def source_digest(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main():
    from .cliopatria import load_cliopatria

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    builder = AllocationBuilder()
    print("Reading and projecting source geometry...", file=sys.stderr, flush=True)
    load_cliopatria(args.source, feature_callback=builder.add)
    count = 0

    def progress(year, total):
        nonlocal count
        count += 1
        if count % 20 == 0:
            print(f"Allocating interval {count}/{total}: year {year}", file=sys.stderr, flush=True)

    individual, memberships = builder.finish(progress)
    cache = {"version": 1, "sourceSha256": source_digest(args.source),
             "individual": individual, "memberships": memberships}
    with gzip.open(args.output, "wt", encoding="utf-8") as stream:
        json.dump(cache, stream, separators=(",", ":"), allow_nan=False)
    print(f"Wrote {args.output}", file=sys.stderr)


if __name__ == "__main__":
    main()
