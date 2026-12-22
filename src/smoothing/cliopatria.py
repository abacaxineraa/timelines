"""Read compact Cliopatria polity intervals from a GeoJSON feature collection."""

import json
import math
from pathlib import Path


class _JsonStream:
    def __init__(self, stream):
        self.stream = stream
        self.buffer = ""
        self.position = 0
        self.eof = False
        self.decoder = json.JSONDecoder()

    def _fill(self):
        self.buffer = self.buffer[self.position:]
        self.position = 0
        chunk = self.stream.read(65536)
        self.buffer += chunk
        self.eof = not chunk

    def peek(self):
        while True:
            while self.position < len(self.buffer) and self.buffer[self.position].isspace():
                self.position += 1
            if self.position < len(self.buffer):
                return self.buffer[self.position]
            if self.eof:
                return ""
            self._fill()

    def expect(self, char):
        if self.peek() != char:
            raise ValueError(f"Invalid GeoJSON: expected {char!r}")
        self.position += 1

    def value(self):
        self.peek()
        while True:
            try:
                value, end = self.decoder.raw_decode(self.buffer, self.position)
            except json.JSONDecodeError as error:
                if self.eof:
                    raise ValueError("Invalid GeoJSON value") from error
                self._fill()
                continue
            if end == len(self.buffer) and not self.eof:
                self._fill()
                continue
            self.position = end
            return value


def _point_region(lon, lat):
    if not (-180 <= lon <= 180 and -90 <= lat <= 90):
        return "Unspecified"
    if -18 <= lon < 52 and -36 <= lat < 32:
        return "Egypt & Africa"
    if -170 <= lon < -30:
        return "Americas"
    if 25 <= lon < 180 and lat >= 50:
        return "Russia"
    if -25 <= lon < 45 and lat >= 35:
        return "Europe"
    if 25 <= lon < 65 and 10 <= lat < 45:
        return "Islamic world"
    if 60 <= lon < 90 and 5 <= lat < 40:
        return "India"
    if 90 <= lon < 150 and lat >= 20:
        return "China & East Asia"
    if 90 <= lon < 180 and -15 <= lat < 20:
        return "Southeast Asia"
    if 110 <= lon <= 180 and -50 <= lat < -15:
        return "Oceania"
    if 45 <= lon < 100 and 35 <= lat < 50:
        return "Iran & Central Asia"
    return "Unspecified"


def _geometry_regions(geometry):
    if not isinstance(geometry, dict):
        return {}
    counts = {}

    def visit(value):
        if not isinstance(value, list):
            return
        if (len(value) >= 2 and type(value[0]) in (int, float)
                and type(value[1]) in (int, float)):
            region = _point_region(value[0], value[1])
            counts[region] = counts.get(region, 0) + 1
        else:
            for item in value:
                visit(item)

    visit(geometry.get("coordinates"))
    return counts


def load_cliopatria(path: Path, *, region_assignments=None, feature_callback=None) -> dict[str, list[list[int | float]]]:
    """Return each polity's inclusive source intervals, with area in million km²."""
    records = {}
    region_weights = {}
    with Path(path).open(encoding="utf-8-sig") as file:
        reader = _JsonStream(file)
        reader.expect("{")
        collection_type = None
        found_features = False
        while reader.peek() != "}":
            key = reader.value()
            reader.expect(":")
            if key == "features":
                if found_features:
                    raise ValueError("Duplicate GeoJSON features")
                found_features = True
                reader.expect("[")
                while reader.peek() != "]":
                    item = reader.value()
                    if not isinstance(item, dict) or item.get("type") != "Feature":
                        raise ValueError("Invalid GeoJSON feature")
                    props = item.get("properties")
                    if not isinstance(props, dict):
                        raise ValueError("GeoJSON feature has no properties")
                    if props.get("Type") not in ("POLITY", "RELATION"):
                        raise ValueError(f"Unknown Cliopatria feature type: {props.get('Type')!r}")
                    if props.get("Type") == "POLITY":
                        name, start, end, area = (props.get(key) for key in ("Name", "FromYear", "ToYear", "Area"))
                        if (not isinstance(name, str) or not name.strip()
                                or type(start) is not int or type(end) is not int or start > end
                                or type(area) not in (int, float) or not math.isfinite(area) or area < 0):
                            raise ValueError(f"Invalid Cliopatria polity record: {name!r}")
                        records.setdefault(name, []).append([start, end, area / 1_000_000])
                        if feature_callback is not None:
                            feature_callback(props, item.get("geometry"))
                        if region_assignments is not None:
                            counts = _geometry_regions(item.get("geometry"))
                            total = sum(counts.values())
                            weights = region_weights.setdefault(name, {})
                            for region, count in counts.items():
                                weights[region] = weights.get(region, 0) + count / total * area * (end-start+1)
                    if reader.peek() != "]":
                        reader.expect(",")
                        if reader.peek() == "]":
                            raise ValueError("Trailing comma in GeoJSON features")
                reader.expect("]")
            else:
                value = reader.value()
                if key == "type":
                    collection_type = value
            if reader.peek() != "}":
                reader.expect(",")
                if reader.peek() == "}":
                    raise ValueError("Trailing comma in GeoJSON collection")
        reader.expect("}")
        if reader.peek() or collection_type != "FeatureCollection" or not found_features:
            raise ValueError("Expected a GeoJSON FeatureCollection")
    if region_assignments is not None:
        for name in records:
            weights = region_weights.get(name, {})
            region = max(weights, key=weights.get) if weights else "Unspecified"
            region_assignments[name] = {"region": region, "approximate": True}
    return {name: sorted(intervals) for name, intervals in sorted(records.items())}
