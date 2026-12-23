import unittest
from datetime import datetime, timezone

from dispenser.loop import tick
from dispenser.panel import panel_text
from dispenser.watch import check

CONFIG = {"timezone": "Europe/Vienna", "rounds": ["08:00", "20:00"]}


def utc(*parts):
    return datetime(*parts, tzinfo=timezone.utc)


class LoopTest(unittest.TestCase):
    def setUp(self):
        self.given = []
        self.state = {}

    def tick(self, now):
        tick(now, CONFIG, self.state, lambda: self.given.append(now))

    def test_gives_the_morning_round(self):
        self.tick(utc(2026, 6, 1, 5, 59))
        self.assertEqual(self.given, [])
        self.tick(utc(2026, 6, 1, 6, 0))
        self.assertEqual(len(self.given), 1)

    def test_gives_a_round_once_when_called_twice_in_its_minute(self):
        self.tick(utc(2026, 6, 1, 6, 0, 1))
        self.tick(utc(2026, 6, 1, 6, 0, 59))
        self.assertEqual(len(self.given), 1)


class WatchTest(unittest.TestCase):
    def test_phones_only_when_the_round_was_not_given(self):
        calls = []
        check(utc(2026, 6, 1, 7, 0), CONFIG, {"last_round": "2026-06-01 08:00"}, calls.append)
        self.assertEqual(calls, [])
        check(utc(2026, 6, 1, 7, 0), CONFIG, {"last_round": "2026-05-31 20:00"}, calls.append)
        self.assertEqual(calls, ["The 08:00 round was not given"])


class PanelTest(unittest.TestCase):
    def test_counts_down_to_the_next_round(self):
        self.assertEqual(panel_text(utc(2026, 6, 1, 14, 50), CONFIG), "Next round in 3 h 10 min")


if __name__ == "__main__":
    unittest.main()
