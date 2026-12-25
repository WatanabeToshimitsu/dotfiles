import json
from http.client import HTTPConnection
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from urllib.parse import urlsplit

SCRIPT = Path(__file__).resolve().parents[1] / "claude/skills/review-workspace/scripts/workspace.py"


class ReviewWorkspaceTest(unittest.TestCase):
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
            (self.repo / name).write_text(value)
        self.git("add", "--", *updates)
        self.git("commit", "-qm", "fixture")
        return self.git("rev-parse", "HEAD")

    def test_workspace_uses_committed_lines_and_serves_only_the_guide(self):
        self.git("config", "diff.interHunkContext", "3")
        self.git("config", "diff.suppressBlankEmpty", "true")
        caller = "call\n[done].py"
        base = self.commit(item="before\n\nend\n", link="old", **{caller: 'save("名前")\n'})
        # Git emits two patches for a file replaced by a symlink.
        (self.repo / "link").unlink()
        (self.repo / "link").symlink_to("item")
        self.git("add", "link")
        head = self.commit(item="</script><script>alert(1)</script>\n\nnew\n", other="extra")
        (self.repo / "item").write_text("local edit")
        guide = self.repo / "guide.json"
        step = {"label": "Save", "path": "./item", "start": 1, "end": 3, "note": "Check the input."}
        data = {"full": f"{base}..{head}", "title": "Review", "items": [
            {"title": "Save", "question": "Keep input?", "summary": "Check the error",
             "steps": [step, dict(step, path=caller, end=1), dict(step, path="item", side="base")]}]}
        guide.write_text(json.dumps(data))
        cmd = [sys.executable, "-B", SCRIPT, data["full"], str(guide)]
        with subprocess.Popen(cmd, cwd=self.repo, stdout=subprocess.PIPE, text=True) as server:
            try:
                url = urlsplit(server.stdout.readline().strip())
                self.assertEqual(url.hostname, "127.0.0.1")
                client = HTTPConnection(url.netloc, timeout=4)
                self.addCleanup(client.close)
                for path, headers, status in [(url.path, {}, 200), ("/", {}, 404), ("/guide.json", {}, 404),
                                              (url.path, {"Host": "example.org"}, 403)]:
                    client.request("GET", path, headers=headers)
                    res = client.getresponse()
                    page = res.read().decode()
                    self.assertEqual(res.status, status)
                    if status == 200:
                        self.assertIn("default-src 'none'", res.getheader("Content-Security-Policy"))
                        self.assertNotIn("<script>alert(1)", page)
                        self.assertNotIn("local edit", page)
                        payload = json.loads(page.split('id="data">', 1)[1].split("</script>", 1)[0])
                        steps = payload["items"][0]["steps"]
                        self.assertEqual(payload["files"], ["item", "link", "other"])
                        self.assertIn("\n \n-end\n+new", payload["patches"][0])
                        self.assertEqual(payload["patches"][1].count("diff --git "), 2)
                        self.assertIn("+extra", payload["patches"][2])
                        self.assertNotIn("port", payload)
                        self.assertEqual(["".join(t for t, _ in s["lines"][0]) for s in steps],
                                         ["</script><script>alert(1)</script>", 'save("名前")', "before"])
                        self.assertEqual([s["changed"] for s in steps], [[1, 3], [], [1, 3]])
                        self.assertEqual(steps[1]["path"], repr(caller))
            finally:
                server.terminate()
        for edit in ({"start": 0}, {"end": 4}, {"path": "../item"}, {"path": "guide.json"},
                     {"side": "other"}):
            data["items"][0]["steps"][0] = dict(step, **edit)
            guide.write_text(json.dumps(data))
            self.assertNotEqual(subprocess.run(cmd, cwd=self.repo, capture_output=True, timeout=5).returncode, 0)
        data["items"][0]["steps"][0] = step
        data["items"][0]["preview"] = "https://example.org/"
        guide.write_text(json.dumps(data))
        self.assertNotEqual(subprocess.run(cmd, cwd=self.repo, capture_output=True, timeout=5).returncode, 0)
        del data["items"][0]["preview"]
        data["full"] = f"{base}..{base}"
        guide.write_text(json.dumps(data))
        self.assertNotEqual(subprocess.run(cmd, cwd=self.repo, capture_output=True, timeout=5).returncode, 0)


if __name__ == "__main__":
    unittest.main()
