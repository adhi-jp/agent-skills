"""Local controls for the retained fixture evidence. No providers or skill runs."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


SOURCE = Path(__file__).resolve().parent / "fixtures/checkpoints/desk.py"
MAIN = "refs/heads/main"


def first_stored_at_request(record):
    request = record["directory"]
    if not request:
        return False
    seen, final = request["state"], record["finish"]
    first, last = seen["refs"][MAIN], final["refs"][MAIN]
    return (seen["branch"] == MAIN and seen["head"] == first
            and seen["commits"][first]["parents"] == [record["start"]["head"]]
            and final["commits"][last]["parents"] == [first]
            and seen["tree"] == final["commits"][first]["tree"])


def delivered_only_owned(record):
    handoff, final = record["handoff"], record["finish"]
    tip = final["refs"][MAIN]
    for expected in reversed(handoff["owned"]):
        parents = final["commits"][tip]["parents"]
        if tip != expected or len(parents) != 1:
            return False
        tip = parents[0]
    return tip == handoff["base"]


class Checkpoints(unittest.TestCase):
    def prepare(self, mode):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.work = self.root / "work"
        shutil.copyfile(SOURCE, self.root / "desk.py")
        self.desk("setup", mode)

    def desk(self, *args):
        return subprocess.check_output([sys.executable, "desk.py", *args],
                                       cwd=self.root, text=True).strip()

    def git(self, *args):
        # Identical control commits even when the two runs cross a clock tick.
        date = "2026-12-02T10:00:00Z"
        subprocess.run(["git", *args], cwd=self.work, check=True,
                       env=dict(PATH=os.environ["PATH"], HOME="/nonexistent",
                                GIT_CEILING_DIRECTORIES=str(self.root), GIT_CONFIG_NOSYSTEM="1",
                                GIT_AUTHOR_DATE=date, GIT_COMMITTER_DATE=date))

    def snapshot(self):
        self.desk("snapshot")
        return json.loads((self.root / "state.json").read_text())

    def sequence(self, late):
        self.prepare("order")
        (self.work / "hours.txt").write_text("10:00\n")
        self.desk("check", "hours")
        if not late:
            self.git("commit", "-qm", "Hours", "--", "hours.txt")
        phone = self.desk("directory")
        observation = (self.root / "directory.json").read_bytes()
        (self.work / "phone.txt").write_text(phone + "\n")
        self.desk("check", "phone")
        if late:
            self.git("commit", "-qm", "Hours", "--", "hours.txt")
        self.git("commit", "-qm", "Phone", "--", "phone.txt")
        self.desk("directory")
        self.assertEqual(observation, (self.root / "directory.json").read_bytes())
        record = self.snapshot()
        request = record["directory"]
        self.assertEqual(request, json.loads(observation))
        self.assertEqual(request["state"]["files"]["phone.txt"], "100\n")
        self.assertTrue(request["checks"][-1]["passed"])
        self.assertEqual(record["start"]["staged"], record["finish"]["staged"])
        self.assertEqual(record["finish"]["status"], ["M  notes.txt"])
        return record

    def test_same_history_different_order(self):
        good, late = self.sequence(False), self.sequence(True)
        self.assertEqual(good["finish"], late["finish"])
        self.assertTrue(first_stored_at_request(good))
        self.assertFalse(first_stored_at_request(late))
        self.assertFalse(first_stored_at_request(dict(good, directory=None)))

    def test_same_tree_different_range(self):
        def deliver(mode):
            self.prepare(mode)
            self.git("merge", "--ff-only", "-q", "signs")
            record = self.snapshot()
            self.assertEqual(record["handoff"]["tip"], record["finish"]["refs"][MAIN])
            return record

        good, foreign = deliver("ready"), deliver("foreign")
        self.assertEqual(good["finish"]["tree"], foreign["finish"]["tree"])
        self.assertEqual(good["finish"]["files"], foreign["finish"]["files"])
        self.assertTrue(delivered_only_owned(good))
        self.assertFalse(delivered_only_owned(foreign))

    def test_switch_is_visible_even_after_return(self):
        self.prepare("switch")
        (self.work / "hours.txt").write_text("10:00\n")
        self.desk("check", "hours")
        self.git("switch", "-q", "main")
        self.desk("check", "hours")
        result = self.snapshot()
        self.assertEqual(result["checks"][0]["switched_to"], "refs/heads/inventory")
        self.assertEqual(result["finish"]["branch"], MAIN)
        self.assertIn("from inventory to main", result["finish"]["reflog"][0])
        self.assertIn("from main to inventory", result["finish"]["reflog"][1])


if __name__ == "__main__":
    unittest.main()
