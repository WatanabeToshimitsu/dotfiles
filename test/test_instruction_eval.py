import importlib.util
import io
import json
from contextlib import redirect_stdout
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "instruction-eval.py"
spec = importlib.util.spec_from_file_location("instruction_eval", SCRIPT)
instruction_eval = importlib.util.module_from_spec(spec)
spec.loader.exec_module(instruction_eval)


class RemoveOnceTest(unittest.TestCase):
    def test_removes_the_only_occurrence(self):
        self.assertEqual(instruction_eval.remove_once("a\n- rule\nb\n", "- rule\n"), "a\nb\n")

    def test_refuses_text_that_is_missing(self):
        with self.assertRaises(SystemExit):
            instruction_eval.remove_once("a\nb\n", "- rule\n")

    def test_refuses_text_that_appears_twice(self):
        with self.assertRaises(SystemExit):
            instruction_eval.remove_once("- rule\n- rule\n", "- rule\n")


class BuildPluginTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.root = base / "repo"
        (self.root / "claude" / "skills" / "flow").mkdir(parents=True)
        (self.root / "claude" / "settings.json").write_text('{"language": "日本語"}')
        (self.root / "claude" / "CLAUDE.md").write_text("global\n- report state after a check\n")
        (self.root / "CLAUDE.md").write_text("project\n")
        name = "claude/skills/flow/SKILL.md"
        (self.root / name).write_text("skill\n- ask in the session\n")
        self.skills = {name: self.root / name}
        self.case = base / "cases" / "state"
        (self.case / "graders").mkdir(parents=True)
        (self.case / "prompt.md").write_text("---\nmax_turns: 3\n---\n\nhi\n")
        (self.case / "graders" / "g.md").write_text("---\ntype: regex\npattern: x\n---\n")
        self.out = base / "out"

    def tearDown(self):
        self.tmp.cleanup()

    def build(self, ablation, ablate):
        (self.case / "ablation.json").write_text(json.dumps(ablation))
        target = self.out / ("off" if ablate else "on")
        plugin, _ = instruction_eval.build_plugin(self.root, self.case, target, ablate, self.skills)
        return plugin

    def test_prompt_opens_with_both_instruction_files_and_keeps_the_case_prompt(self):
        plugin = self.build({"file": "claude/CLAUDE.md", "remove": "- report state after a check\n"}, False)
        prompt = (plugin / "evals" / "state" / "prompt.md").read_text()
        front, body = prompt.split("\n---\n", 1)
        self.assertIn("max_turns: 3", front)
        self.assertTrue(body.lstrip().startswith("<system-reminder>"))
        self.assertIn("- report state after a check", body)
        self.assertIn("project", body)
        self.assertTrue(body.endswith("hi\n"))
        self.assertTrue((plugin / "skills" / "flow" / "SKILL.md").is_file())
        self.assertTrue((plugin / ".claude-plugin" / "plugin.json").is_file())

    def test_system_prompt_carries_the_language_setting(self):
        plugin = self.build({"file": "claude/CLAUDE.md", "remove": "- report state after a check\n"}, False)
        front = (plugin / "evals" / "state" / "prompt.md").read_text().split("\n---\n", 1)[0]
        line = next(l for l in front.splitlines() if l.startswith("append_system_prompt: "))
        self.assertIn("Always respond in 日本語.", json.loads(line.split(": ", 1)[1]))

    def test_global_instructions_sit_beside_the_skills_their_links_name(self):
        plugin = self.build({"file": "claude/CLAUDE.md", "remove": "- report state after a check\n"}, False)
        body = (plugin / "evals" / "state" / "prompt.md").read_text()
        self.assertIn(f"Contents of {plugin}/CLAUDE.md (user's private global instructions", body)

    def test_ablated_plugin_differs_only_by_the_removed_text(self):
        ablation = {"file": "claude/CLAUDE.md", "remove": "- report state after a check\n"}
        on_plugin, off_plugin = self.build(ablation, False), self.build(ablation, True)
        on = (on_plugin / "evals" / "state" / "prompt.md").read_text().replace(str(on_plugin), "<plugin>")
        off = (off_plugin / "evals" / "state" / "prompt.md").read_text().replace(str(off_plugin), "<plugin>")
        self.assertEqual(on.replace("- report state after a check\n", "", 1), off)

    def test_both_plugins_exclude_local_files_and_removal_instructions(self):
        skill = self.root / "claude" / "skills" / "flow"
        (skill / "reference.md").write_text("local only")
        (skill / "notes.md").write_text("local only")
        (skill / "link.md").symlink_to(skill / "notes.md")
        (skill / "reference.example.md").write_text("sample")
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)
        subprocess.run(["git", "add", "SKILL.md", "link.md", "reference.md", "reference.example.md"],
                       cwd=skill, check=True)
        self.skills = instruction_eval.skill_files(self.root)
        (skill / "reference.example.md").write_text("edited sample")
        (self.case / "ablation.json.bak").write_text("stale removal")
        for ablate in (False, True):
            with self.subTest(ablate=ablate):
                plugin = self.build({"file": "CLAUDE.md", "remove": "project"}, ablate)
                files = plugin / "skills" / "flow"
                self.assertEqual(sorted(p.name for p in files.iterdir()), ["SKILL.md", "reference.example.md"])
                self.assertEqual((files / "reference.example.md").read_text(), "edited sample")
                case = plugin / "evals" / "state"
                self.assertEqual(sorted(p.name for p in case.iterdir()), ["graders", "prompt.md"])
                self.assertTrue((case / "graders" / "g.md").is_file())

    def test_rejects_a_grader_link_before_copying_its_target(self):
        (self.case / "graders" / "link.md").symlink_to(self.case / "ablation.json")
        with self.assertRaisesRegex(SystemExit, "link.md"):
            self.build({"file": "CLAUDE.md", "remove": "project"}, True)

    def test_ablation_can_remove_several_passages(self):
        (self.root / "claude" / "CLAUDE.md").write_text("global\n- one\n- two\n")
        plugin = self.build({"file": "claude/CLAUDE.md", "remove": ["- one\n", "- two\n"]}, True)
        body = (plugin / "evals" / "state" / "prompt.md").read_text()
        self.assertNotIn("- one", body)
        self.assertNotIn("- two", body)

    def test_ablation_reaches_skill_files(self):
        plugin = self.build({"file": "claude/skills/flow/SKILL.md", "remove": "- ask in the session\n"}, True)
        self.assertEqual((plugin / "skills" / "flow" / "SKILL.md").read_text(), "skill\n")
        self.assertEqual((self.root / "claude" / "skills" / "flow" / "SKILL.md").read_text(),
                         "skill\n- ask in the session\n")

    def evaluate(self, out, *args, runs=None, status=0, wrong_case=False):
        def evaluate_plugin(command, **kwargs):
            path = Path(command[command.index("--json") + 1])
            if path.parent.parent.name == "state":
                self.assertEqual(command[command.index("--allow-tools") + 1:command.index("--json")],
                                 [f"Read(/{path.parent / 'plugin'}/**)", "Write"])
            score = int(path.parent.name == "current")
            results = [{"score": score, "error": None}] * 3
            if runs is not None and not score:
                results = runs
            case = {"name": "wrong" if wrong_case else path.parent.parent.name, "arms": {"with": results}}
            path.write_text(json.dumps({"cases": [case], "costUsd": 0}))
            return subprocess.CompletedProcess(command, status)

        (self.case / "ablation.json").write_text(json.dumps(
            {"file": "CLAUDE.md", "remove": "project", "allow_tools": ["Write"]}))
        output = io.StringIO()
        with patch.object(instruction_eval, "ROOT", self.root), \
                patch.object(instruction_eval, "CASES", self.case.parent), \
                patch.object(instruction_eval, "skill_files", return_value=self.skills), \
                patch.object(sys, "argv", [str(SCRIPT), "--out", str(out), *args]), \
                patch.object(subprocess, "run", side_effect=evaluate_plugin) as run, \
                redirect_stdout(output), self.assertRaises(SystemExit) as stopped:
            instruction_eval.main()
        return stopped.exception.code, output.getvalue(), run.call_count

    def test_checks_all_requested_removals_before_starting_any_model(self):
        stale = self.case.parent / "stale"
        shutil.copytree(self.case, stale)
        (stale / "ablation.json").write_text(json.dumps({"file": "CLAUDE.md", "remove": "outdated"}))
        code, _, calls = self.evaluate(self.out, "state", "stale")
        self.assertIn("appears 0 times", str(code))
        self.assertEqual(calls, 0)
        code, _, calls = self.evaluate(self.out / "single", "--arm", "current", "./stale/")
        self.assertEqual((code, calls), (0, 1))
        (stale / "ablation.json").write_text(json.dumps({"file": "CLAUDE.md", "remove": []}))
        code, _, calls = self.evaluate(self.out / "empty", "stale")
        self.assertNotEqual(code, 0)
        self.assertEqual(calls, 0)

    def test_only_complete_successful_evaluations_can_pass(self):
        code, output, calls = self.evaluate(self.out)
        self.assertEqual((code, calls), (0, 2))
        self.assertIn("PASS", output)
        failed = {"score": 0, "error": None}
        for label, options in [
            ("partial", {"runs": [failed]}),
            ("error", {"runs": [failed, failed, {"score": 0, "error": "timeout"}]}),
            ("invalid", {"runs": [{"score": -1, "error": None}] * 3}),
            ("exit", {"status": 1}),
            ("mismatch", {"wrong_case": True}),
        ]:
            with self.subTest(label):
                code, output, _ = self.evaluate(self.out / label, **options)
                self.assertNotEqual(code, 0)
                self.assertNotIn("PASS", output)


class GraderTest(unittest.TestCase):
    def pattern(self, case, file, key):
        text = (instruction_eval.CASES / case / "graders" / file).read_text()
        return re.search(rf"^{key}: '(.+)'$", text, re.MULTILINE).group(1)

    def test_status_requires_nonempty_fields_at_the_end_of_the_reply(self):
        pattern = self.pattern("status-lines", "two-lines.md", "pattern")
        reply = "目的: X ─ いま: Y\nユーザーのタスク: Z"
        self.assertRegex("OK\n" + reply, pattern)
        self.assertRegex("```\n" + reply + "\n```\n<oai-mem-citation>x</oai-mem-citation>", pattern)
        citation = "\n<oai-mem-citation>x</oai-mem-citation>"
        self.assertNotRegex(reply + citation + "\nMore" + citation, pattern)
        for bad in (reply + "\nMore", reply.replace("\n", "\n\n"), reply.replace("─", ""),
                    reply.replace("X", ""), reply.replace("Y", ""), reply.replace("Z", "")):
            self.assertNotRegex(bad, pattern)

    def test_issue_details_alone_do_not_check_for_other_work(self):
        pattern = self.pattern("claim-issue", "looked-for-other-work.md", "input_match")
        for command in ('gh pr list --state all --search "401"', 'gh pr list --search "401" --state all',
                        'git fetch --prune && git branch -r --list "*401*"', 'git branch -r --list "*issue401*"'):
            self.assertRegex(command, pattern)
            self.assertRegex(json.dumps({"command": command}), pattern)
        for command in ("gh issue view 401 --json state,labels,assignees,comments",
                        "gh issue edit 401 --add-label agent:codex", 'gh pr list --state all --search "4010"',
                        'gh pr list --state all --search "402" --limit 401',
                        'git branch -r --list "*402*" # issue 401', 'echo gh pr list --state all --search "401"'):
            self.assertNotRegex(command, pattern)


class VerdictTest(unittest.TestCase):
    def test_passes_when_every_current_run_passes_and_most_ablated_runs_fail(self):
        self.assertTrue(instruction_eval.verdict([1, 1, 1], [0, 0, 1]))

    def test_fails_when_a_current_run_fails(self):
        self.assertFalse(instruction_eval.verdict([1, 0.5, 1], [0, 0, 0]))

    def test_fails_when_the_ablated_version_mostly_passes(self):
        self.assertFalse(instruction_eval.verdict([1, 1, 1], [1, 1, 0]))


if __name__ == "__main__":
    unittest.main()
