import unittest
from utils.timeparser import BusySlot, parse_schedule

class TimeParserTests(unittest.TestCase):
    def test_range_and_comma_days(self):
        slots = parse_schedule("8h-17h thứ 2-4")
        self.assertEqual([s.weekday for s in slots], [0, 1, 2])

    def test_plus_separates_time_groups(self):
        slots = parse_schedule("8h-17h thứ 2-4 + 7h-11h thứ 3, chủ nhật")
        self.assertEqual([(s.weekday, s.start_time) for s in slots], [(0, "08:00"), (1, "07:00"), (1, "08:00"), (2, "08:00"), (6, "07:00")])

    def test_invalid_time(self):
        with self.assertRaises(ValueError): parse_schedule("18h-8h thứ 2")

if __name__ == "__main__": unittest.main()
