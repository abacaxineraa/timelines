import unittest

try:
    from shapely.geometry import box, mapping
    from src.smoothing.cliopatria_overlap import allocate_intervals, build_allocations, split_polity_areas
except ModuleNotFoundError as error:
    if error.name not in {"shapely", "pyproj"}:
        raise
    box = None


@unittest.skipIf(box is None, "Install the Cliopatria geometry dependencies")
class SharedTerritoryTests(unittest.TestCase):
    def test_equal_split_including_three_way_overlap_and_same_name(self):
        areas = split_polity_areas({
            "A": [box(0, 0, 2, 1), box(1, 0, 2, 1)],
            "B": [box(1, 0, 3, 1)],
            "C": [box(1, 0, 2, 1)],
            "D": [box(4, 0, 5, 1)],
        })
        self.assertAlmostEqual(areas["A"], 4 / 3)
        self.assertAlmostEqual(areas["B"], 4 / 3)
        self.assertAlmostEqual(areas["C"], 1 / 3)
        self.assertAlmostEqual(areas["D"], 1)
        self.assertAlmostEqual(sum(areas.values()), 4)

    def test_interval_changes_use_inclusive_endpoints(self):
        allocated = allocate_intervals([
            ("A", 0, 2, box(0, 0, 2, 1)),
            ("B", 1, 1, box(1, 0, 3, 1)),
        ])
        self.assertEqual(allocated, {
            "A": [[0, 0, 2], [1, 1, 1.5], [2, 2, 2]],
            "B": [[1, 1, 1.5]],
        })

    def test_parent_is_excluded_and_membership_tracks_source_years(self):
        def record(name, start, end, geom, components="", member=""):
            return ({"Name": name, "FromYear": start, "ToYear": end,
                     "Components": components, "MemberOf": member}, mapping(geom))

        individual, memberships = build_allocations([
            record("Empire", 0, 2, box(0, 0, 2, 1), member="(Empire)"),
            record("(Empire)", 1, 1, box(0, 0, 3, 1), components="Empire;Kingdom"),
            record("Kingdom", 1, 1, box(1, 0, 3, 1), member="(Empire)"),
        ])
        self.assertNotIn("(Empire)", individual)
        self.assertEqual(memberships["Empire"], [[0, 2, "(Empire)"]])
        self.assertEqual(memberships["Kingdom"], [[1, 1, "(Empire)"]])
        self.assertEqual([interval[:2] for interval in individual["Empire"]], [[0, 0], [1, 1], [2, 2]])
        self.assertAlmostEqual(individual["Empire"][1][2], individual["Kingdom"][0][2], places=7)
        self.assertLess(individual["Empire"][1][2], individual["Empire"][0][2])


if __name__ == "__main__":
    unittest.main()
