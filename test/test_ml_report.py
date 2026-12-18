import hashlib
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest


REPORT = Path(__file__).resolve().parents[1] / ".shell-utils/ml-report"


class ReportTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.source = Path(tmp.name) / "counts.json"
        self.source.write_bytes(b'{"sample":[1,3]}')
        self.row = dict(selection="random", metric="recall", source="sample",
                        source_sha256=hashlib.sha256(self.source.read_bytes()).hexdigest(),
                        numerator=1, denominator=3, percent=33.3)

    def check(self, *args, **changes):
        return subprocess.run(
            [REPORT, "--selection", "random", "--metric", "recall", "--source", self.source, "sample", *args],
            input=json.dumps({**self.row, **changes}), text=True, capture_output=True,
        )

    def test_matches_request_and_counts(self):
        ok = self.check("--claim", "1", "3", "33.3")
        self.assertEqual(ok.returncode, 0, ok.stderr)
        self.assertEqual(json.loads(ok.stdout), self.row)
        for changes in (dict(selection="ranked"), dict(metric="precision"), dict(source="other"),
                        dict(denominator=0), dict(numerator=True), dict(numerator=4, percent=133.3),
                        dict(percent=33.4), dict(source_sha256=None)):
            with self.subTest(changes=changes):
                bad = self.check(**changes)
                self.assertEqual(bad.returncode, 1)
                self.assertEqual(bad.stdout, "")
        self.assertEqual(self.check("--claim", "2", "6", "33.3").returncode, 1)

    def test_saved_row_after_source_replacement(self):
        self.assertEqual(self.check().returncode, 0)
        self.source.write_bytes(b'{"sample":[2,6]}')
        self.assertEqual(self.check().returncode, 1)
        self.source.unlink()
        self.assertEqual(self.check().returncode, 1)
