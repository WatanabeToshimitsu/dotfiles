from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import unittest


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "hook-replay.py"
PRIVATE = "echo private-marker-7f3a"


def transcript_line(command, *, timestamp=None, **flags):
    timestamp = timestamp or datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    return json.dumps({"type": "assistant", "timestamp": timestamp, "message": {"content": [
        {"type": "text", "text": "running"},
        {"type": "tool_use", "name": "Bash", "input": {"command": command, **flags}},
    ]}})


class HookReplayTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        transcripts = self.root / "projects" / "repo"
        transcripts.mkdir(parents=True)
        recent = ["git add -A", "git add -A", PRIVATE, "git push --force origin main"]
        lines = [*map(transcript_line, recent), transcript_line("npm run dev", run_in_background=True)]
        (transcripts / "recent.jsonl").write_text("\n".join(lines) + "\nnot json\n")
        old = transcripts / "old.jsonl"
        old.write_text(transcript_line("git add --all") + "\n")
        month_ago = time.time() - 30 * 86400
        os.utime(old, (month_ago, month_ago))
        # The old guards allow everything, standing in for a version before a fix.
        self.allow_all = self.root / "allow-all"
        self.allow_all.mkdir()
        for name in ("validate-bash.sh", "remote-mutation-guard.py"):
            (self.allow_all / name).write_text("exit 0\n" if name.endswith(".sh") else "")

    def replay(self, *args):
        return subprocess.run([sys.executable, str(SCRIPT), "--transcripts", str(self.root / "projects"),
                               "--out", str(self.root / "details.jsonl"), *args],
                              capture_output=True, text=True, timeout=120)

    def test_counts_changed_decisions_between_two_hook_versions(self):
        result = self.replay("--before", str(self.allow_all))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("commands replayed: 4", result.stdout)
        self.assertIn("validate-bash: allow -> deny: 2", result.stdout)
        self.assertIn("remote-mutation-guard: allow -> deny: 1", result.stdout)
        details = [json.loads(line) for line in (self.root / "details.jsonl").read_text().splitlines()]
        self.assertEqual(sorted(entry["tool_input"]["command"] for entry in details),
                         ["git add -A", "git push --force origin main", "npm run dev"])

    def test_since_counts_only_recent_calls_in_a_resumed_session(self):
        resumed = self.root / "projects" / "repo" / "resumed.jsonl"
        blob = json.loads(transcript_line("echo cached"))
        blob["type"] = "api-request-blob"
        undated = json.loads(transcript_line("echo undated"))
        del undated["timestamp"]
        resumed.write_text("\n".join([
            transcript_line("git add --all", timestamp="2000-01-01T00:00:00Z"),
            json.dumps(blob),
            json.dumps(undated),
            transcript_line("echo broken", timestamp="invalid"),
            transcript_line("echo recent"),
        ]))
        result = self.replay("--before", str(self.allow_all), "--since", "1")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("commands replayed: 5", result.stdout)

    def test_the_same_version_on_both_sides_changes_nothing(self):
        result = self.replay("--before", "HEAD", "--after", "HEAD")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("changed decisions: 0", result.stdout)

    def test_commands_stay_out_of_stdout_and_the_repository(self):
        result = self.replay("--before", str(self.allow_all))
        self.assertNotIn("private-marker", result.stdout + result.stderr)
        inside = subprocess.run([sys.executable, str(SCRIPT), "--before", "HEAD",
                                 "--out", str(ROOT / "replay.jsonl")], capture_output=True, text=True)
        self.assertNotEqual(inside.returncode, 0)
        self.assertFalse((ROOT / "replay.jsonl").exists())
        dangling = self.root / "dangling.jsonl"
        dangling.symlink_to(self.root / "not-yet.jsonl")
        for existing in ("/dev/stdout", str(self.root / "projects" / "repo" / "recent.jsonl"), str(dangling)):
            with self.subTest(out=existing):
                refused = subprocess.run([sys.executable, str(SCRIPT), "--before", str(self.allow_all),
                                          "--transcripts", str(self.root / "projects"), "--out", existing],
                                         capture_output=True, text=True)
                self.assertNotEqual(refused.returncode, 0)
                self.assertNotIn("private-marker", refused.stdout)
        self.assertFalse((self.root / "not-yet.jsonl").exists())


if __name__ == "__main__":
    unittest.main()
