import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch


SCRIPT = Path(__file__).resolve().parents[1] / "claude/skills/review-ml-results/scripts/resume.py"


class ResumeTest(unittest.TestCase):
    def setUp(self):
        self.prepare()

    def prepare(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.output = self.root / "result"
        self.data = self.root / "data"
        self.data.write_text("original")
        self.code = self.root / "eval.py"
        self.code.write_text(
            "from pathlib import Path\n"
            "with open('calls', 'a') as f: f.write('run\\n')\n"
            "Path('result').write_text(Path('data').read_text())\n"
        )
        self.cmd = [sys.executable, str(SCRIPT), "--output", "result",
                    "--input", "eval.py", "--input", "data", "--param", "model=a",
                    "--", sys.executable, "eval.py"]

    def run_step(self, cmd=None, success=True):
        result = subprocess.run(cmd or self.cmd, cwd=self.root, capture_output=True, text=True, timeout=10, stdin=subprocess.DEVNULL)
        self.assertEqual(result.returncode == 0, success, result.stderr)
        return result.stdout + result.stderr

    def test_success_is_reused_only_for_the_same_step(self):
        self.run_step()
        self.assertIn("reuse", self.run_step())
        for path in (self.data, self.code, self.output):
            with self.subTest(file=path.name):
                original = path.read_bytes()
                path.write_bytes(b"changed")
                self.assertIn("changed", self.run_step(success=False))
                self.assertEqual(path.read_bytes(), b"changed")
                path.write_bytes(original)
        for cmd in ([v if v != "model=a" else "model=b" for v in self.cmd],
                    self.cmd + ["different"]):
            self.assertIn("changed", self.run_step(cmd, success=False))
        self.assertEqual((self.root / "calls").read_text(), "run\n")

    @unittest.skipUnless(hasattr(os, "O_SEARCH") or hasattr(os, "O_PATH"), "requires search-only descriptors")
    def test_running_and_reusing_a_step_does_not_require_listing_the_output_directory(self):
        directory = self.root / "drop"
        directory.mkdir()
        self.addCleanup(directory.chmod, 0o700)
        directory.chmod(0o300)
        self.cmd[3] = "drop/result"
        self.code.write_text("from pathlib import Path\nPath('drop/result').write_text('ok')\n")
        self.run_step()
        self.assertIn("reuse", self.run_step())

    def test_renaming_an_input_can_change_its_label(self):
        self.code.write_text(
            "from pathlib import Path\n"
            "Path('result').write_text(next(Path().glob('*.csv')).stem)\n"
        )
        self.data.rename(self.root / "car.csv")
        self.run_step(["car.csv" if arg == "data" else arg for arg in self.cmd])
        (self.root / "car.csv").rename(self.root / "bus.csv")
        cmd = ["bus.csv" if arg == "data" else arg for arg in self.cmd]
        self.assertIn("changed: inputs", self.run_step(cmd, success=False))
        self.assertEqual(self.output.read_text(), "car")

    def test_retargeting_an_input_link_can_change_its_label(self):
        for label in ("car", "bus"):
            directory = self.root / label
            directory.mkdir()
            (directory / "sample").write_text("same")
        self.code.write_text(
            "from pathlib import Path\n"
            "Path('result').write_text(Path('data').resolve().parent.name)\n"
        )
        self.data.unlink()
        self.data.symlink_to("car/sample")
        self.run_step()
        self.assertIn("reuse", self.run_step())
        self.data.unlink()
        self.data.symlink_to("bus/sample")
        self.assertIn("changed: inputs", self.run_step(success=False))
        self.assertEqual(self.output.read_text(), "car")

    def test_broken_input_link_does_not_expose_its_target(self):
        self.data.unlink()
        self.data.symlink_to("private-target")
        self.assertNotIn("private-target", self.run_step(success=False))
        self.assertFalse((self.root / "calls").exists())

    def test_unverified_output_or_broken_link_is_never_overwritten(self):
        self.output.write_text("legacy")
        self.run_step(success=False)
        self.assertEqual(self.output.read_text(), "legacy")
        self.output.unlink()
        self.output.symlink_to("absent")
        self.run_step(success=False)
        self.assertFalse((self.root / "absent").exists())
        self.assertFalse((self.root / "calls").exists())

    def test_failed_or_unstable_step_cannot_be_reused(self):
        for suffix in ("raise SystemExit(1)", "Path('data').write_text('new')",
                       "Path('result').write_text('')", "Path('result').unlink()"):
            with self.subTest(suffix=suffix):
                self.prepare()
                with self.code.open("a") as f:
                    f.write(suffix + "\n")
                self.run_step(success=False)
                if self.output.exists():
                    self.run_step(success=False)
                    self.assertEqual((self.root / "calls").read_text(), "run\n")

    def test_private_arguments_and_malformed_receipt(self):
        cmd = self.cmd + ["sensitive-value"]
        text = self.run_step(cmd)
        receipt = self.root / "result.ml-run.json"
        json.loads(receipt.read_text())
        self.assertNotIn("sensitive-value", text + receipt.read_text())
        receipt.write_text("{")
        self.run_step(cmd, success=False)
        self.assertEqual((self.root / "calls").read_text(), "run\n")

    def test_retargeting_output_directory_cannot_mix_run_receipts(self):
        self.cmd[3] = "latest/result"
        self.code.write_text(
            "import sys\n"
            "from pathlib import Path\n"
            "link = Path('latest')\n"
            "(link / 'result').write_text(link.resolve().name)\n"
            "if len(sys.argv) > 1:\n"
            "    link.unlink()\n"
            "    link.symlink_to('saved')\n"
            "    sys.exit(int(sys.argv[1]))\n"
        )
        latest = self.root / "latest"
        (self.root / "saved").mkdir()
        latest.symlink_to("saved")
        self.run_step()
        for status in ("0", "1"):
            with self.subTest(status=status):
                run = self.root / status
                run.mkdir()
                latest.unlink()
                latest.symlink_to(run)
                self.run_step(self.cmd + [status], success=False)
                self.assertIn("reuse", self.run_step())
                self.assertFalse((run / "result.ml-run.json").exists())

    def test_reuse_reads_the_output_from_the_same_directory_as_the_receipt(self):
        self.cmd[3] = "latest/result"
        self.code.write_text("from pathlib import Path\nPath('latest/result').write_text('original')\n")
        for name in ("a", "b"):
            (self.root / name).mkdir()
        latest = self.root / "latest"
        latest.symlink_to("a")
        self.run_step()
        (self.root / "a/result").write_text("changed")
        (self.root / "b/result").write_text("original")
        main = runpy.run_path(str(SCRIPT))["main"]
        read_output = main.__globals__["output_hash"]

        def read_while_switched(*args):
            latest.unlink()
            latest.symlink_to("b")
            try:
                return read_output(*args)
            finally:
                latest.unlink()
                latest.symlink_to("a")

        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(self.root)
        with patch.object(sys, "argv", self.cmd[1:]), patch.dict(main.__globals__, output_hash=read_while_switched):
            with self.assertRaisesRegex(SystemExit, "changed: output"):
                main()

    def test_cleanup_follows_the_reserved_directory_when_renamed(self):
        self.cmd[3] = "run/result"
        (self.root / "run").mkdir()
        self.code.write_text(
            "from pathlib import Path\n"
            "Path('run').rename('moved')\n"
            "Path('run').mkdir()\n"
            "Path('run/result.ml-run.json').write_text('other')\n"
            "raise SystemExit(1)\n"
        )
        self.run_step(success=False)
        self.assertFalse((self.root / "moved/result.ml-run.json").exists())
        self.assertEqual((self.root / "run/result.ml-run.json").read_text(), "other")

    def test_concurrent_second_run_cannot_start(self):
        with self.code.open("a") as f:
            f.write("import sys\nprint('ready', flush=True)\nsys.stdin.readline()\n")
        with subprocess.Popen(self.cmd, cwd=self.root, stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE, text=True) as first:
            try:
                self.assertEqual(first.stdout.readline().strip(), "ready")
                self.run_step(success=False)
            finally:
                first.communicate("\n", timeout=10)
        self.assertEqual(first.returncode, 0)
        self.assertEqual((self.root / "calls").read_text(), "run\n")
