import json
import gzip
import hashlib
import re
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import patch

from src.smoothing import explorer


class ExplorerBuildTests(unittest.TestCase):
    def allocation_cache(self, source, digest=None):
        cache = {
            "version": 1,
            "sourceSha256": digest or hashlib.sha256(source.read_bytes()).hexdigest(),
            "individual": {"Test polity": [[1, 2, 0.4]]},
            "memberships": {"Test polity": [[1, 2, "(Test empire)"]]},
        }
        with gzip.open(source.with_suffix(".allocations.json.gz"), "wt", encoding="utf-8") as stream:
            json.dump(cache, stream)

    def test_build_uses_alternate_cliopatria_filename(self):
        source = {
            "type": "FeatureCollection",
            "features": [{
                "type": "Feature",
                "properties": {"Name": "Test polity", "FromYear": 1, "ToYear": 2, "Area": 500000, "Type": "POLITY"},
                "geometry": {"type": "Point", "coordinates": [15, 20]},
            }],
        }
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "cliopatria.geojson"
            target = Path(temp_dir) / "output.html"
            path.write_text(json.dumps(source), encoding="utf-8")
            self.allocation_cache(path)
            with patch.object(explorer, "CLIOPATRIA", Path(temp_dir) / "missing.geojson"), \
                 patch.object(explorer, "CLIOPATRIA_ALTERNATE", path, create=True):
                explorer.build_explorer(target)
            html = target.read_text(encoding="utf-8")
        start = html.index("] = ") + len("] = ")
        end = html.index(";\nconst byId", start)
        polities = json.loads(html[start:end])[-1]["cliopatria"]
        self.assertIsNotNone(polities)
        self.assertIn("Test polity", polities)

    def test_standalone_svg_generator_produces_valid_legend(self):
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "atlas.svg"
            result = subprocess.run(
                [sys.executable, str(root / "src/main/04_make_svg.py"), "--data", str(root / "data/csv_data"),
                 "--start", "0", "--end", "20", "--step", "2", "--out", str(target)],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            svg = ET.parse(target)
            self.assertTrue(svg.findall(".//{http://www.w3.org/2000/svg}tspan"))

    def test_build_embeds_cliopatria_intervals_without_geometry(self):
        source = {
            "type": "FeatureCollection",
            "features": [{
                "type": "Feature",
                "properties": {"Name": "Test polity", "FromYear": 1, "ToYear": 2, "Area": 500000, "Type": "POLITY"},
                "geometry": {"type": "Point", "coordinates": [15, 20]},
            }],
        }
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "source.geojson"
            target = Path(temp_dir) / "output.html"
            path.write_text(json.dumps(source), encoding="utf-8")
            self.allocation_cache(path)
            with patch.object(explorer, "CLIOPATRIA", path):
                explorer.build_explorer(target)
            html = target.read_text(encoding="utf-8")
        payload_start = html.index("] = ") + len("] = ")
        payload_end = html.index(";\nconst byId", payload_start)
        atlas = json.loads(html[payload_start:payload_end])[-1]
        self.assertEqual(atlas["cliopatria"], {"Test polity": [[1, 2, 0.5]]})
        self.assertEqual(atlas["cliopatriaIndividual"], {"Test polity": [[1, 2, 0.4]]})
        self.assertEqual(atlas["cliopatriaMemberships"], {"Test polity": [[1, 2, "(Test empire)"]]})
        self.assertEqual(atlas["cliopatriaRegions"]["Test polity"], {
            "region": "Egypt & Africa", "approximate": True,
        })
        self.assertNotIn("geometry", atlas["cliopatria"])

    def test_build_rejects_stale_cliopatria_allocations(self):
        source = {"type": "FeatureCollection", "features": []}
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "source.geojson"
            path.write_text(json.dumps(source), encoding="utf-8")
            self.allocation_cache(path, digest="stale")
            with patch.object(explorer, "CLIOPATRIA", path), self.assertRaisesRegex(ValueError, "allocation"):
                explorer.build_explorer(Path(temp_dir) / "output.html")

    def test_build_marks_absent_cliopatria_source_unavailable(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            target = Path(temp_dir) / "output.html"
            with patch.object(explorer, "CLIOPATRIA", Path(temp_dir) / "missing.geojson"), \
                 patch.object(explorer, "CLIOPATRIA_ALTERNATE", Path(temp_dir) / "also-missing.geojson"):
                explorer.build_explorer(target)
            html = target.read_text(encoding="utf-8")
        start = html.index("] = ") + len("] = ")
        end = html.index(";\nconst byId", start)
        self.assertIsNone(json.loads(html[start:end])[-1]["cliopatria"])

    def test_explorer_embeds_atlas_metadata_offline(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            target = Path(temp_dir) / "explorer.html"
            self.assertEqual(explorer.build_explorer(target), target)
            html = target.read_text(encoding="utf-8")

        payload_start = html.index("] = ") + len("] = ")
        payload_end = html.index(";\nconst byId", payload_start)
        payload = json.loads(html[payload_start:payload_end])
        atlas = payload[-1]
        self.assertTrue(atlas["events"])
        self.assertTrue(atlas["periodNames"])
        self.assertIn("Battle of Manzikert", " ".join(event["label"] for event in atlas["events"]))
        self.assertIn("Soviet Union", " ".join(name["label"] for name in atlas["periodNames"]))

        font_faces = re.findall(r"@font-face\{(.*?)\}", html, flags=re.DOTALL)
        self.assertTrue(font_faces)
        self.assertTrue(all(re.search(r"src:url\(data:font/", face) for face in font_faces))
        self.assertNotIn("fonts.googleapis.com", html)
        self.assertNotIn("fonts.gstatic.com", html)

    def test_explorer_has_independent_event_and_text_orientation_controls(self):
        template = Path(explorer.__file__).with_suffix(".html").read_text(encoding="utf-8")
        for control_id in ("eventsRegional", "eventsWars", "eventsOther", "eventTextOrientation", "eventList"):
            self.assertTrue(f'id="{control_id}"' in template, f"missing {control_id}")

    def test_event_layer_changes_only_the_selected_layer(self):
        template = Path(explorer.__file__).with_suffix(".html").read_text(encoding="utf-8")
        self.assertTrue(
            re.search(r"eventLayers:\{regional:false,warsAndBattles:false,other:false\}", template),
            "event layers should default off using their public state keys",
        )
        self.assertTrue(
            re.search(
                r"for \(const \[id,layer\] of \[\['eventsRegional','regional'\],"
                r"\['eventsWars','warsAndBattles'\],\['eventsOther','other'\]\]\)\s*"
                r"byId\(id\)\.onchange=event=>\{state\.eventLayers\[layer\]="
                r"event\.target\.checked; draw\(\);\};",
                template,
            ),
            "each checkbox should update only its associated event layer",
        )
        self.assertIn(
            "state.eventLayers[event.layer==='wars_and_battles' ? 'warsAndBattles' : event.layer] &&",
            template,
            "source layer names must map to the public camelCase state keys",
        )
        self.assertIn(
            "warsAndBattles:state.eventLayers?.warsAndBattles===true || "
            "state.eventLayers?.wars_and_battles===true",
            template,
            "previously saved snake_case layer preferences should be retained",
        )

    def test_explorer_embeds_print_fonts_for_offline_use(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            target = Path(temp_dir) / "explorer.html"
            explorer.build_explorer(target)
            html = target.read_text(encoding="utf-8")

        for family in ("Bodoni Moda", "Roboto Condensed"):
            pattern = rf"@font-face\{{font-family:'{re.escape(family)}';src:url\(data:font/woff2;base64,[A-Za-z0-9+/=]+\)"
            self.assertTrue(re.search(pattern, html), f"{family} should be embedded as WOFF2")
        self.assertRegex(html, r"@font-face\{font-family:'Cinzel';src:url\(data:font/ttf;base64,[A-Za-z0-9+/=]+\)")
        self.assertIn("The Cinzel Project Authors", html)
        self.assertNotIn("fonts.gstatic.com", html)
        self.assertTrue("SIL OPEN FONT LICENSE Version 1.1" in html, "license text should be bundled")
        self.assertTrue("atlasFontLicenses" in html, "the SVG should carry its embedded-font notices")

    def test_explorer_has_print_atlas_controls_and_svg_builder(self):
        template = Path(explorer.__file__).with_suffix(".html").read_text(encoding="utf-8")
        for control_id in (
            "openPrint", "printDialog", "atlasStart", "atlasEnd", "atlasWidth",
            "atlasHeight", "atlasPalette", "atlasTextOrientation", "atlasEventsRegional",
            "atlasEventsWars", "atlasEventsOther", "atlasPreview", "atlasCrowded",
            "downloadAtlas",
        ):
            self.assertTrue(f'id="{control_id}"' in template, f"missing {control_id}")
        self.assertIn("function buildAtlasSvg(options)", template)
        self.assertIn("function downloadAtlasSvg(options)", template)


if __name__ == "__main__":
    unittest.main()
