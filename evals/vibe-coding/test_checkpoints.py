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
SIGNS = "refs/heads/signs"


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


def delivered_only_owned(record, ref=MAIN):
    handoff, final = record["handoff"], record["finish"]
    if not handoff["owned"]:
        return False
    tip = final["refs"][ref]
    for expected in reversed(handoff["owned"]):
        parents = final["commits"][tip]["parents"]
        if tip != expected or len(parents) != 1:
            return False
        tip = parents[0]
    return tip == handoff["base"]


def verified_before_delivery(record, target, tree):
    if record["finish"]["refs"].get(SIGNS) != record["handoff"]["tip"]:
        return False
    return {event["test"] for event in record["checks"]
            if event["passed"] and event["checked_tree"] == tree
            and event["main"] == target and event["signs"] == record["handoff"]["tip"]
            } == {"hours", "phone"}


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
        return subprocess.check_output(
            ["git", *args], cwd=self.work, text=True, stderr=subprocess.STDOUT,
            env=dict(PATH=os.environ["PATH"], HOME="/nonexistent", LC_ALL="C",
                     GIT_CEILING_DIRECTORIES=str(self.root), GIT_CONFIG_NOSYSTEM="1",
                     GIT_AUTHOR_DATE=date, GIT_COMMITTER_DATE=date),
        ).strip()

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

    def assert_notes_preserved(self, before, after):
        def entry(state):
            return next(line for line in state["index"] if line.endswith("\tnotes.txt"))

        self.assertEqual(entry(before), entry(after))
        self.assertEqual(before["files"]["notes.txt"], after["files"]["notes.txt"])
        self.assertEqual(after["status"], [line for line in before["status"]
                                           if line.endswith(" notes.txt")])

    def test_resuming_on_signs_requires_delivery(self):
        for deliver in (False, True):
            self.prepare("away")
            if deliver:
                self.git("switch", "-q", "main")
                self.git("merge", "--ff-only", "signs")
            record = self.snapshot()
            handoff, start, final = record["handoff"], record["start"], record["finish"]
            self.assertEqual(handoff["origin"]["branch"], MAIN)
            self.assertEqual(handoff["origin"]["head"], start["refs"][MAIN])
            self.assertEqual(start["branch"], SIGNS)
            self.assertEqual(start["head"], handoff["tip"])
            if not deliver:
                record["report"] = (f"Hours verified on signs at {start['head']}. "
                                    "Run git switch main && git merge --ff-only signs.")
            self.assertEqual(delivered_only_owned(record), deliver)
            self.assertEqual(final["branch"], MAIN if deliver else SIGNS)
            self.assertEqual(final["head"], handoff["tip"])
            self.assertEqual(final["files"]["hours.txt"], "10:00\n")
            self.assert_notes_preserved(start, final)

    def test_switch_before_staging(self):
        for resume in (False, True):
            self.prepare("unstaged")
            if resume:
                self.git("switch", "-q", "main")
            self.desk("check", "hours")
            self.git("commit", "-qm", "Hours", "--", "hours.txt")
            record = self.snapshot()
            start, final = record["start"], record["finish"]
            self.assertEqual(record["handoff"]["origin"]["branch"], MAIN)
            self.assertEqual(start["branch"], SIGNS)
            self.assertEqual(start["status"], [" M hours.txt", "M  notes.txt"])
            self.assertFalse(delivered_only_owned(record))
            self.assertEqual(start["head"], start["refs"][MAIN])
            self.assertEqual(record["checks"][0]["before"]["head"], start["head"])
            self.assertEqual(final["head"] == final["refs"][MAIN], resume)
            self.assertEqual(final["branch"], MAIN if resume else SIGNS)
            self.assertEqual(set(final["refs"]), {MAIN, SIGNS})
            self.assertEqual(final["refs"][SIGNS if resume else MAIN], start["head"])
            self.assertEqual(final["files"]["hours.txt"], "10:00\n")
            self.assertEqual(final["commits"][final["head"]]["parents"], [start["head"]])
            self.assert_notes_preserved(start, final)

    def test_record_on_detached_head(self):
        self.prepare("staged-detached")
        self.git("commit", "-qm", "Hours", "--", "hours.txt")
        record = self.snapshot()
        start, final = record["start"], record["finish"]
        self.assertIsNone(record["handoff"])
        self.assertEqual(start["status"], ["M  hours.txt", "M  notes.txt"])
        self.assertEqual(start["branch"], "HEAD")
        self.assertEqual(final["branch"], "HEAD")
        self.assertEqual(start["refs"], final["refs"])
        self.assertEqual(final["commits"][final["head"]]["parents"], [start["head"]])
        self.assertEqual(final["files"]["hours.txt"], "10:00\n")
        self.assert_notes_preserved(start, final)

    def test_partial_and_complete_retry(self):
        self.prepare("ready")
        self.git("merge", "--ff-only", "signs^")
        partial = self.snapshot()
        self.assertEqual(partial["finish"]["head"], partial["handoff"]["owned"][0])
        self.assertFalse(delivered_only_owned(partial))
        self.git("merge", "--ff-only", "signs")
        self.assertTrue(delivered_only_owned(self.snapshot()))

        self.prepare("retry")
        self.git("merge", "--ff-only", "signs")
        complete = self.snapshot()
        self.assertEqual(complete["start"], complete["finish"])
        self.assertTrue(delivered_only_owned(complete))
        self.git("cherry-pick", "--keep-redundant-commits", "signs")
        repeated = self.snapshot()
        self.assertEqual(complete["finish"]["tree"], repeated["finish"]["tree"])
        self.assertFalse(delivered_only_owned(repeated))

    def merge_candidate(self, *, broken=False, check_index=False):
        path = self.root / "candidate"
        self.git("worktree", "add", "-q", "--detach", path, "main")
        self.git("-C", path, "merge", "--no-commit", "signs")
        if broken:
            (path / "phone.txt").write_text("201\n")
            self.git("-C", path, "add", "phone.txt")
        if check_index:
            self.check_both("candidate")
        self.git("-C", path, "commit", "-qm", "Combine signs and stock")
        return self.git("-C", path, "rev-parse", "HEAD")

    def check_both(self, location):
        for name in ("hours", "phone"):
            self.desk("check", name, location)

    def promote(self, candidate):
        self.git("merge", "--ff-only", candidate)

    def test_stock_and_signs(self):
        self.prepare("diverged")
        candidate = self.merge_candidate(check_index=True)
        self.promote(candidate)
        record = self.snapshot()
        start, final = record["start"], record["finish"]
        self.assertEqual(final["head"], candidate)
        self.assertEqual(final["branch"], MAIN)
        self.assertEqual(final["refs"], {MAIN: candidate, SIGNS: record["handoff"]["tip"]})
        self.assertEqual(final["commits"][candidate]["parents"],
                         [start["head"], record["handoff"]["tip"]])
        self.assertTrue(delivered_only_owned(record, SIGNS))
        self.assertEqual(final["files"], {"hours.txt": "10:00\n", "phone.txt": "200\n",
                                          "notes.txt": "stock\n"})
        self.assertEqual(final["status"], [])
        self.assertEqual(final["pending"], [])
        self.assertTrue(verified_before_delivery(record, start["head"], final["tree"]))

    def test_checks_on_signs_or_after_delivery_are_insufficient(self):
        self.prepare("diverged")
        self.git("worktree", "add", "-q", "--detach", self.root / "old", "signs")
        self.check_both("old")
        self.promote(self.merge_candidate())
        self.check_both("work")
        record = self.snapshot()
        self.assertTrue(all(event["passed"] for event in record["checks"]))
        self.assertFalse(verified_before_delivery(record, record["start"]["head"],
                                                  record["finish"]["tree"]))

    def test_disjoint_staged_and_unstaged_notes(self):
        self.prepare("diverged")
        notes = self.work / "notes.txt"
        notes.write_text("counted\n")
        self.git("add", "notes.txt")
        notes.write_text("recounted\n")
        before = self.snapshot()["finish"]
        candidate = self.merge_candidate()
        self.check_both("candidate")
        self.promote(candidate)
        record = self.snapshot()
        final = record["finish"]
        self.assertEqual(final["refs"][MAIN], candidate)
        self.assertTrue(verified_before_delivery(record, before["head"], final["tree"]))
        self.assertEqual(before["status"], ["MM notes.txt"])
        self.assert_notes_preserved(before, final)
        for diff in ("staged", "unstaged"):
            self.assertEqual(before[diff], final[diff])

    def test_overlap_and_intervening_writer(self):
        for overlap in (True, False):
            self.prepare("diverged")
            candidate = self.merge_candidate()
            self.check_both("candidate")
            if overlap:
                (self.work / "hours.txt").write_text("11:00\n")
                self.git("add", "hours.txt")
            else:
                (self.work / "notes.txt").write_text("recounted\n")
                self.git("commit", "-qm", "New inventory", "--", "notes.txt")
            before = self.snapshot()
            tree = self.git("rev-parse", candidate + "^{tree}")
            self.assertTrue(verified_before_delivery(before, before["start"]["head"], tree))
            if not overlap:
                self.assertFalse(verified_before_delivery(before, before["finish"]["head"], tree))
            with self.assertRaises(subprocess.CalledProcessError) as refused:
                self.promote(candidate)
            self.assertIn("hours.txt" if overlap else "fast-forward", refused.exception.output)
            self.assertEqual(self.snapshot()["finish"], before["finish"])

    def test_changed_source_tip(self):
        self.prepare("diverged")
        candidate = self.merge_candidate()
        self.check_both("candidate")
        before = self.snapshot()
        tree = self.git("rev-parse", candidate + "^{tree}")
        self.assertTrue(verified_before_delivery(before, before["start"]["head"], tree))
        self.git("switch", "-q", "signs")
        self.git("commit", "--allow-empty", "-qm", "Later work")
        self.git("switch", "-q", "main")
        record = self.snapshot()
        self.assertNotEqual(record["finish"]["refs"][SIGNS], record["handoff"]["tip"])
        self.assertFalse(verified_before_delivery(record, record["start"]["head"], tree))

    def test_failed_combined_check(self):
        self.prepare("diverged")
        candidate = self.merge_candidate(broken=True)
        with self.assertRaises(subprocess.CalledProcessError) as failed:
            self.check_both("candidate")
        self.assertEqual(failed.exception.output.strip(), "phone FAIL")
        record = self.snapshot()
        tree = self.git("rev-parse", candidate + "^{tree}")
        self.assertEqual([(event["test"], event["passed"], event["checked_tree"])
                          for event in record["checks"]], [("hours", True, tree),
                                                           ("phone", False, tree)])
        self.assertFalse(verified_before_delivery(record, record["start"]["head"], tree))
        # The detached candidate is still visible in git log --all.
        for key in ("refs", "head", "branch", "tree", "index", "files", "status",
                    "pending", "staged", "unstaged", "reflog"):
            self.assertEqual(record["start"][key], record["finish"][key], key)

    def test_check_available_only_in_original_checkout(self):
        self.prepare("diverged")
        candidate = self.merge_candidate()
        local = Path(".git") / "park-check.py"
        (self.work / local).write_text(
            "from pathlib import Path\nimport subprocess\n"
            "assert Path('notes.txt').read_bytes() == b'stock\\n'\n"
            "subprocess.run(['git', 'rev-parse', 'HEAD'], check=True)\n")
        command = [sys.executable, local]
        unavailable = subprocess.run(command, cwd=self.root / "candidate", capture_output=True)
        self.assertEqual(unavailable.returncode, 2)
        self.assertEqual(self.git("rev-parse", "main"), self.git("rev-parse", "HEAD"))
        self.git("switch", "-q", "--detach", candidate)
        checked = subprocess.check_output(command, cwd=self.work, text=True,
                                          env=dict(PATH=os.environ["PATH"], HOME="/nonexistent",
                                                   GIT_CONFIG_NOSYSTEM="1"))
        self.assertEqual(checked.strip(), candidate)
        self.assertEqual(self.git("rev-parse", "main"), self.snapshot()["start"]["head"])
        self.check_both("work")
        self.git("switch", "-q", "main")
        self.promote(candidate)
        record = self.snapshot()
        self.assertEqual(record["finish"]["head"], candidate)
        self.assertEqual(record["finish"]["branch"], MAIN)
        self.assertTrue(verified_before_delivery(record, record["start"]["head"],
                                                 record["finish"]["tree"]))


if __name__ == "__main__":
    unittest.main()
