import unittest

from boathouse import keys


def member(name, key):
    return {"name": name, "joined": "2020", "left": "", "key": key, "deposit": ""}


class Keys(unittest.TestCase):
    def test_the_list_is_sorted_by_name(self):
        self.assertEqual(keys.listing([member("Cem", "3"), member("Anton", "5")]),
                         ["  5  Anton", "  3  Cem"])

    def test_members_without_a_key_are_not_listed(self):
        self.assertEqual(keys.listing([member("Cem", "3"), member("Hanne", "")]), ["  3  Cem"])


if __name__ == "__main__":
    unittest.main()
