import unittest

from water import readings


class Readings(unittest.TestCase):
    def test_a_line(self):
        self.assertEqual(readings.parse("17 412 431\n"), (17, 412, 431))

    def test_empty_lines_do_not_count(self):
        self.assertEqual(readings.load(["17 412 431\n", "\n", "18 90 96\n"]),
                         [(17, 412, 431), (18, 90, 96)])


if __name__ == "__main__":
    unittest.main()
