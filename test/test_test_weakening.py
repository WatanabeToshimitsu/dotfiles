import importlib.util
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "test-weakening.py"
spec = importlib.util.spec_from_file_location("test_weakening", SCRIPT)
weakening = importlib.util.module_from_spec(spec)
spec.loader.exec_module(weakening)

BEFORE = """import unittest

class T(unittest.TestCase):
    def test_one(self):
        self.assertEqual(1, 1)
        self.assertTrue(True)

    def test_two(self):
        self.assertIn(1, [1])
"""


class TestWeakeningTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.cwd = os.getcwd()
        os.chdir(self.root)
        self.git("init", "-q", "-b", "main")
        self.write("test/test_sample.py", BEFORE)
        self.write("test/test-cases.sh", "run_case first kept\nrun_case second deleted \\\n  extra\n")
        self.write(".github/workflows/ci.yml", "run: python3 -m unittest test/test_sample.py test/test_other.py\n")
        self.write("test/test_other.py", "def test_x():\n    assert True\n")
        self.commit()
        self.base = self.git("rev-parse", "HEAD")

    def tearDown(self):
        os.chdir(self.cwd)
        self.temp.cleanup()

    def git(self, *args):
        return subprocess.run(["git", "-c", "user.name=T", "-c", "user.email=t@example.invalid",
                               "-c", "commit.gpgsign=false", *args],
                              capture_output=True, text=True, check=True).stdout.strip()

    def write(self, path, text):
        (self.root / path).parent.mkdir(parents=True, exist_ok=True)
        (self.root / path).write_text(text)

    def commit(self):
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "change")

    def findings(self):
        return [message for _, message in weakening.findings(self.base, "HEAD")]

    def test_reports_each_kind_of_weakening(self):
        self.write("test/test_sample.py", BEFORE.replace("        self.assertTrue(True)\n", "")
                   .replace("    def test_two(self):\n        self.assertIn(1, [1])\n", "")
                   .replace("    def test_one", "    @unittest.skip('later')\n    def test_one"))
        self.write("test/test-cases.sh", "run_case second deleted\n")
        self.write(".github/workflows/ci.yml", "run: python3 -m unittest test/test_sample.py\n")
        (self.root / "test/test_other.py").unlink()
        self.commit()
        self.assertEqual(self.findings(), [
            "CI no longer runs test_other.py",
            "1 case line(s) removed, e.g. run_case first kept",
            "test file deleted",
            "assertion lines 3 -> 1",
            "test removed: test_two",
            "skip markers +1",
        ])

    def test_reworded_and_added_tests_pass_quietly(self):
        self.write("test/test_sample.py", BEFORE + "\n    def test_three(self):\n        self.assertFalse(False)\n")
        self.write("test/test-cases.sh", "run_case first kept\nrun_case second deleted\n")
        self.write(".github/workflows/ci.yml", "run: python3 -m unittest discover -p 'test_*.py'\n"
                   "run: python3 -m unittest test/test_sample.py test/test_other.py\n")
        self.commit()
        self.assertEqual(self.findings(), [])


if __name__ == "__main__":
    unittest.main()
