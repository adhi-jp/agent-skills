import sqlite3
import unittest
from pathlib import Path

from lending import desk, nightly, reminders

SCHEMA = Path(__file__).parent.parent / "db" / "schema.sql"


class LendingTest(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.executescript(SCHEMA.read_text(encoding="utf-8"))
        self.db.execute("INSERT INTO instruments VALUES ('V-07', 'violin 3/4')")
        self.db.executemany(
            "INSERT INTO waiting (family, kind) VALUES (?, 'violin 3/4')",
            [("Okoye",), ("Lindqvist",)],
        )

    def held_for(self):
        return self.db.execute("SELECT family, until FROM holds").fetchall()

    def test_a_loan_runs_for_four_weeks(self):
        desk.lend(self.db, "V-07", "Moreau", "2026-02-12")
        due = self.db.execute("SELECT due FROM loans").fetchall()
        self.assertEqual(due, [("2026-03-12",)])

    def test_a_late_family_gets_a_letter(self):
        desk.lend(self.db, "V-07", "Moreau", "2026-02-12")
        letters = reminders.letters(self.db, "2026-03-19")
        self.assertEqual(len(letters), 1)
        self.assertIn("Dear Moreau", letters[0])

    def test_no_letter_during_the_loan(self):
        desk.lend(self.db, "V-07", "Moreau", "2026-02-12")
        self.assertEqual(reminders.letters(self.db, "2026-03-05"), [])

    def test_a_returned_instrument_is_held_for_the_first_family(self):
        desk.lend(self.db, "V-07", "Moreau", "2026-02-12")
        desk.take_back(self.db, "V-07", "2026-03-02")
        self.assertEqual(self.held_for(), [("Okoye", "2026-03-09")])

    def test_a_hold_stays_while_the_family_has_time(self):
        desk.offer(self.db, "V-07", "2026-03-02")
        nightly.run(self.db, "2026-03-05")
        self.assertEqual(self.held_for(), [("Okoye", "2026-03-09")])

    def test_an_instrument_that_nobody_collects_goes_to_the_next_family(self):
        desk.offer(self.db, "V-07", "2026-03-02")
        nightly.run(self.db, "2026-03-20")
        self.assertEqual(self.held_for(), [("Lindqvist", "2026-03-27")])

    def test_an_instrument_back_from_repair_is_offered(self):
        self.db.execute("INSERT INTO repairs VALUES ('V-07', '2026-03-02')")
        nightly.run(self.db, "2026-03-02")
        self.assertEqual(self.held_for(), [("Okoye", "2026-03-09")])


if __name__ == "__main__":
    unittest.main()
