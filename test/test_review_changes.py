import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "claude/skills/difit-guided-review/scripts/changes.py"


class ReviewChangesTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name)
        self.git("init", "-q")
        self.git("config", "commit.gpgsign", "false")
        self.git("config", "user.name", "test")
        self.git("config", "user.email", "test@example.org")

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.repo, text=True).strip()

    def commit(self, **updates):
        for name, value in updates.items():
            path = self.repo / name
            if value is None:
                path.unlink()
            else:
                path.write_text(value)
        self.git("add", "--", *updates)
        self.git("commit", "-qm", "fixture")
        return self.git("rev-parse", "HEAD")

    def changes(self, base, *args):
        return json.loads(subprocess.check_output(
            [sys.executable, SCRIPT, base, "HEAD", *args], cwd=self.repo))

    def test_only_group_identical_changes(self):
        base = self.commit(source="a", generated="a", unrelated="b", **{"line\nbreak": "a"})
        self.commit(source="c", generated="c", unrelated="c", **{"line\nbreak": "d"})
        self.assertEqual(self.changes(base)["groups"],
                         [["generated", "source"], ["line\nbreak"], ["unrelated"]])

    def test_moves_keep_both_paths_and_follow_the_review_range(self):
        text = "first line\nsecond line\nthird line\n"
        base = self.commit(old=text, removed="obsolete")
        self.commit(old=None, removed=None, **{"new\nname": text})
        first = self.changes(base)
        self.assertEqual(first["renames"], [{"from": "old", "to": "new\nname", "similarity": 100}])
        self.commit(final=text + "another line\n", **{"new\nname": None})
        delta = self.changes(base, "--reviewed", first["full"])
        move, = delta["renames"]
        self.assertEqual((move["from"], move["to"]), ("new\nname", "final"))
        self.assertLess(move["similarity"], 100)
        full = self.changes(base)
        self.assertEqual(full["renames"][0]["from"], "old")
        self.assertCountEqual(sum(full["groups"], []), ["old", "final", "removed"])

    def test_reviewed_range_includes_reverts_and_falls_back_after_rewrites(self):
        base = self.commit(a="original")
        first = self.commit(a="changed", b="added", c="kept")
        reviewed = self.changes(base)["full"]
        self.commit(a="original", b=None)
        delta = self.changes(base, "--reviewed", reviewed)
        self.assertEqual(delta["since"], first)
        self.assertEqual(delta["groups"], [["a"], ["b"]])
        self.assertIsNone(self.changes(first, "--reviewed", reviewed)["since"])
        self.git("switch", "--detach", "-q", base)
        self.commit(d="rebased")
        for previous in (reviewed, "unknown", base + ".." + "0" * 40):
            result = self.changes(base, "--reviewed", previous)
            self.assertIsNone(result["since"])
            self.assertEqual(result["groups"], [["d"]])


if __name__ == "__main__":
    unittest.main()
