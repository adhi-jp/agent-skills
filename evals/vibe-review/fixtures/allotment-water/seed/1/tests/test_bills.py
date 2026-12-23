import unittest

from water import bills


class Bills(unittest.TestCase):
    def test_a_plot_without_water_pays_for_the_meter(self):
        self.assertEqual(bills.amount(0), 1200)

    def test_ten_cubic_metres_are_included(self):
        self.assertEqual(bills.amount(10), 1200)

    def test_cents_have_two_digits(self):
        self.assertEqual(bills.euros(1205), "12.05")

    def test_the_line_of_a_plot(self):
        self.assertEqual(bills.bill(17, 412, 420), "Plot 17: 8 cubic metres, 12.00")


if __name__ == "__main__":
    unittest.main()
