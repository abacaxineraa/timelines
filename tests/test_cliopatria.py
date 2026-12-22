import json
import tempfile
import unittest
from pathlib import Path

from src.smoothing.cliopatria import load_cliopatria


def feature(name, start, end, area, kind="POLITY"):
    return {
        "type": "Feature",
        "properties": {
            "Name": name,
            "FromYear": start,
            "ToYear": end,
            "Area": area,
            "Type": kind,
        },
        "geometry": {"type": "Point", "coordinates": [20, 30]},
    }


class CliopatriaTests(unittest.TestCase):
    def load(self, features):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "cliopatria.geojson"
            path.write_text(json.dumps({"type": "FeatureCollection", "features": features}), encoding="utf-8")
            return load_cliopatria(path)

    def test_intervals_preserve_endpoints_gaps_and_all_polities(self):
        result = self.load([
            feature("Parent", 10, 12, 1_000_000),
            feature("Parent", 15, 20, 2_500_000),
            feature("Member", 11, 12, 250_000),
            feature("Relation", 10, 20, 100, "RELATION"),
        ])
        self.assertEqual(result, {
            "Member": [[11, 12, 0.25]],
            "Parent": [[10, 12, 1.0], [15, 20, 2.5]],
        })

    def test_geographic_regions_are_approximate_and_missing_geometry_is_unassigned(self):
        egypt = feature("Egypt", 1, 2, 1_000_000)
        egypt["geometry"]["coordinates"] = [30, 25]
        russia = feature("Russia", 1, 2, 1_000_000)
        russia["geometry"]["coordinates"] = [38, 56]
        unknown = feature("Unknown", 1, 2, 1_000_000)
        unknown["geometry"] = None
        regions = {}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "regions.geojson"
            path.write_text(json.dumps({"type": "FeatureCollection", "features": [egypt, russia, unknown]}), encoding="utf-8")
            load_cliopatria(path, region_assignments=regions)
        self.assertEqual(regions["Egypt"]["region"], "Egypt & Africa")
        self.assertEqual(regions["Russia"]["region"], "Russia")
        self.assertEqual(regions["Unknown"]["region"], "Unspecified")
        self.assertTrue(all(entry["approximate"] for entry in regions.values()))

    def test_invalid_area_and_reversed_intervals_are_rejected(self):
        for value in (feature("X", 10, 9, 5), feature("X", 10, 12, -1)):
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.load([value])

    def test_rejects_bad_collection(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bad.geojson"
            path.write_text('{"type":"NotACollection","features":[]}', encoding="utf-8")
            with self.assertRaises(ValueError):
                load_cliopatria(path)

    def test_rejects_trailing_commas(self):
        examples = (
            '{"type":"FeatureCollection","features":[],}',
            '{"type":"FeatureCollection","features":[' + json.dumps(feature("Valid", 1, 2, 5)) + ',]}',
        )
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bad.geojson"
            for content in examples:
                path.write_text(content, encoding="utf-8")
                with self.subTest(content=content), self.assertRaises(ValueError):
                    load_cliopatria(path)

    def test_rejects_missing_or_unknown_feature_type(self):
        for kind in (None, "UNKNOWN"):
            record = feature("Bad", 1, 2, 100, kind)
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                self.load([record])


if __name__ == "__main__":
    unittest.main()
