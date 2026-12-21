import json
import re
import tempfile
import unittest
from pathlib import Path

from src.smoothing import explorer


class ExplorerBuildTests(unittest.TestCase):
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


if __name__ == "__main__":
    unittest.main()
