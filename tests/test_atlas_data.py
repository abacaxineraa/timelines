import csv
import json
import tempfile
import unittest
from pathlib import Path

try:
    from src.smoothing import atlas_data
except ImportError:
    atlas_data = None


class AtlasDataTests(unittest.TestCase):
    def setUp(self):
        if atlas_data is None:
            self.fail("atlas_data module is not implemented")
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.data_dir = Path(self.temp_dir.name)
        self._write_csv("event_region_groups.csv", [
            ("source_section", "region_group"),
            ("EGYPT", "Egypt & Africa"),
            ("EASTERN EUROPE", "Europe"),
            ("WARS AND BATTLES", "global"),
        ])
        self._write_csv("lineages.csv", [
            ("id", "label", "group", "workbook_regex", "source", "confidence"),
            ("russia", "Russia / USSR / Russian Federation", "Russia", "Russia|Soviet", "source", "H"),
            ("collective", "Several states", "Europe", "states", "source", "M"),
            ("egypt_test", "Egypt", "Egypt & Africa", "Egypt", "source", "M"),
        ])
        self._write_csv("lineages_extra.csv", [
            ("id", "label", "group", "workbook_regex", "source", "confidence"),
        ])
        self._write_csv("events.csv", [
            ("id", "layer", "label", "start_year", "end_year", "source_sections", "source_cells"),
            ("napoleon-russia", "wars_and_battles", "Napoleon invades Russia", "1812", "1814",
             "EASTERN EUROPE;WARS AND BATTLES", "CXH2508;CXH4915"),
        ])
        self._write_csv("period_names.csv", [
            ("lineage_id", "label", "start_year", "end_year", "source_cells"),
            ("russia", "Russian Empire", "1722", "1917", "AA1"),
            ("russia", "Soviet Union", "1917", "1991", "AA2"),
            ("russia", "Russian Federation", "1991", "2025", "AA3"),
            ("collective", "North polity", "100", "200", "AB1"),
            ("collective", "South polity", "100", "200", "AB2"),
        ])

    def _write_csv(self, filename, rows):
        with (self.data_dir / filename).open("w", encoding="utf-8", newline="") as stream:
            csv.writer(stream).writerows(rows)

    def test_checked_in_tables_load_and_cover_source_sections(self):
        data_dir = Path(__file__).resolve().parents[1] / "data" / "csv_data"
        with (data_dir / "bars.csv").open(encoding="utf-8-sig", newline="") as stream:
            source_sections = {row["section"] for row in csv.DictReader(stream)}
        with (data_dir / "event_region_groups.csv").open(encoding="utf-8-sig", newline="") as stream:
            mapped_sections = {row["source_section"] for row in csv.DictReader(stream)}
        self.assertEqual(source_sections, mapped_sections)

        data = atlas_data.load_atlas_data(data_dir)
        self.assertTrue(data.events)
        self.assertTrue(data.period_names)
        lineages = []
        for filename in ("lineages.csv", "lineages_extra.csv"):
            with (data_dir / filename).open(encoding="utf-8-sig", newline="") as stream:
                lineages.extend(csv.DictReader(stream))
        composite_ids = {
            row["id"] for row in lineages
            if any(separator in row["label"] for separator in ("/", "&", " and "))
        }
        period_ids = {period.lineage_id for period in data.period_names}
        self.assertLessEqual(composite_ids, period_ids)

        base_label = "Russia / USSR / Russian Federation"
        self.assertEqual(atlas_data.names_at("russia", 1800, base_label, data.period_names),
                         ("Russian Empire",))
        self.assertEqual(atlas_data.names_at("russia", 1950, base_label, data.period_names),
                         ("Soviet Union",))
        self.assertEqual(atlas_data.names_at("russia", 2000, base_label, data.period_names),
                         ("Russian Federation",))

    def test_checked_in_events_match_source_dates_and_region_evidence(self):
        data_dir = Path(__file__).resolve().parents[1] / "data" / "csv_data"
        data = atlas_data.load_atlas_data(data_dir)
        with (data_dir / "bars.csv").open(encoding="utf-8-sig", newline="") as stream:
            bars = {}
            for row in csv.DictReader(stream):
                bars.setdefault((row["section"], row["row"]), []).append(row)
        text_path = data_dir.parent / "initially_extracted" / "text.jsonl"
        with text_path.open(encoding="utf-8-sig") as stream:
            source_cells = {
                item["cell"]: item
                for line in stream
                if (item := json.loads(line)).get("text", "").strip()
            }

        for event in data.events:
            for section, cell in zip(event.source_sections, event.source_cells):
                source_cell = source_cells[cell]
                self.assertTrue(any(
                    (event.start_year, event.end_year)
                    == (int(row["start_year"]), int(row["end_year"]))
                    for row in bars[(section, str(source_cell["row"]))]
                ))
                label_words = [word.strip("'") for word in event.label.split()[:2]]
                source_text = source_cell["text"].replace("\xa0", " ").casefold()
                self.assertTrue(all(word.casefold() in source_text for word in label_words))

        events = {event.id: event for event in data.events}
        self.assertEqual(events["battle-of-carchemish"].region_group, "Mesopotamia & Levant")
        self.assertEqual(events["battle-of-manzikert"].region_group, "Islamic world")
        self.assertEqual(events["battle-of-megiddo"].region_group, "global")
        self.assertEqual(events["world-war-i"].region_group, "global")
        self.assertEqual(events["world-war-ii"].region_group, "global")
        self.assertEqual(events["treaty-of-tordesillas"].region_group, "global")

    def test_checked_in_period_names_match_source_cells_and_dates(self):
        data_dir = Path(__file__).resolve().parents[1] / "data" / "csv_data"
        data = atlas_data.load_atlas_data(data_dir)
        with (data_dir / "bars.csv").open(encoding="utf-8-sig", newline="") as stream:
            bars_by_row = {}
            for row in csv.DictReader(stream):
                bars_by_row.setdefault(row["row"], []).append(row)
        text_path = data_dir.parent / "initially_extracted" / "text.jsonl"
        with text_path.open(encoding="utf-8-sig") as stream:
            source_cells = {
                item["cell"]: item
                for line in stream
                if (item := json.loads(line)).get("text", "").strip()
            }

        for period in data.period_names:
            for cell in period.source_cells:
                source_cell = source_cells[cell]
                source_text = source_cell["text"].replace("\xa0", " ").casefold()
                self.assertIn(period.label.casefold(), source_text)
                self.assertTrue(any(
                    (period.start_year, period.end_year)
                    == (int(row["start_year"]), int(row["end_year"]))
                    for row in bars_by_row[str(source_cell["row"])]
                ))

    def test_event_layers_and_groups_are_valid(self):
        data = atlas_data.load_atlas_data(self.data_dir)
        event, = data.events
        self.assertEqual(event.layer, "wars_and_battles")
        self.assertEqual(event.region_group, "Europe")

        with (self.data_dir / "events.csv").open(encoding="utf-8", newline="") as stream:
            rows = list(csv.reader(stream))
        rows[1][1] = "unknown"
        self._write_csv("events.csv", rows)
        with self.assertRaisesRegex(ValueError, "layer"):
            atlas_data.load_atlas_data(self.data_dir)

    def test_unmapped_source_section_stays_global(self):
        self._write_csv("events.csv", [
            ("id", "layer", "label", "start_year", "end_year", "source_sections", "source_cells"),
            ("unplaced", "other", "Unplaced event", "1200", "1202", "UNMAPPED SECTION", "AB12"),
        ])
        data = atlas_data.load_atlas_data(self.data_dir)
        self.assertEqual(data.events[0].region_group, "global")

    def test_conflicting_regional_mappings_stay_global(self):
        self._write_csv("event_region_groups.csv", [
            ("source_section", "region_group"),
            ("EGYPT", "Egypt & Africa"),
            ("EASTERN EUROPE", "Europe"),
            ("WARS AND BATTLES", "global"),
        ])
        self._write_csv("events.csv", [
            ("id", "layer", "label", "start_year", "end_year", "source_sections", "source_cells"),
            ("conflict", "regional", "Event in two regions", "100", "102", "EGYPT;EASTERN EUROPE", "A1;B1"),
        ])
        data = atlas_data.load_atlas_data(self.data_dir)
        self.assertEqual(data.events[0].region_group, "global")

    def test_duplicate_event_keeps_one_record_and_all_sources(self):
        data = atlas_data.load_atlas_data(self.data_dir)
        self.assertEqual(len(data.events), 1)
        self.assertEqual(data.events[0].source_sections, ("EASTERN EUROPE", "WARS AND BATTLES"))
        self.assertEqual(data.events[0].source_cells, ("CXH2508", "CXH4915"))

    def test_period_names_use_half_open_boundaries(self):
        periods = atlas_data.load_atlas_data(self.data_dir).period_names
        self.assertEqual(atlas_data.names_at("russia", 1800, "Russia / USSR / Russian Federation", periods),
                         ("Russian Empire",))
        self.assertEqual(atlas_data.names_at("russia", 1950, "Russia / USSR / Russian Federation", periods),
                         ("Soviet Union",))
        self.assertEqual(atlas_data.names_at("russia", 2000, "Russia / USSR / Russian Federation", periods),
                         ("Russian Federation",))
        self.assertEqual(atlas_data.names_at("russia", 1917, "Russia / USSR / Russian Federation", periods),
                         ("Soviet Union",))

    def test_concurrent_period_names_are_returned_together(self):
        periods = atlas_data.load_atlas_data(self.data_dir).period_names
        self.assertEqual(atlas_data.names_at("collective", 150, "Several states", periods),
                         ("North polity", "South polity"))


if __name__ == "__main__":
    unittest.main()
