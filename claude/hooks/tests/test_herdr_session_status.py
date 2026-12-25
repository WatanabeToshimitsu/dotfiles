from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "herdr-session-status.py"
SETTINGS = Path(__file__).resolve().parents[2] / "settings.json"

# Only the CLI boundary is fake. The actual hook runs with a private home.
FAKE_HERDR = """#!/usr/bin/env python3
import json, os, sys, time
with open(os.environ["FAKE_HERDR_LOG"], "a") as log:
    first_call = log.tell() == 0
    log.write(json.dumps(sys.argv[1:], ensure_ascii=False) + "\\n")
if sys.argv[1:3] == ["workspace", "get"]:
    print(json.dumps({"result": {"workspace": json.loads(os.environ["FAKE_HERDR_WORKSPACE"])}}))
if sys.argv[1:3] == ["pane", "list"]:
    if os.environ.get("SLOW_PANE_LOOKUP"):
        time.sleep(1.1)
    panes = json.loads(os.environ["FAKE_PANES"])
    if os.environ.get("DELAY_REGISTRATION") and not first_call:
        panes[0]["agent_session"]["value"] = "new"
    print(json.dumps({"result": {"panes": panes}}))
if sys.argv[1:3] == ["pane", "report-metadata"] and os.environ.get("FAIL_PANE"):
    sys.exit(1)
sys.exit(int(os.environ.get("FAKE_HERDR_EXIT", "0")))
"""

REPLY = "PR を作成しました。\n\n目的: 状態表示 herdr ─ いま: レビュー待ち\nユーザーのタスク: PR の差分を見て、マージしてよいか返事をする"


def matcher_selects(matcher, value):
    """Apply the hooks matcher rules in https://code.claude.com/docs/en/hooks."""
    if matcher in (None, "", "*"):
        return True
    if re.fullmatch(r"[A-Za-z0-9_\- ,|]*", matcher):
        return value in {part.strip() for part in re.split(r"[|,]", matcher)}
    # Why not Python's re: matchers are JavaScript regular expressions, and some syntax differs.
    test = "process.exit(new RegExp(process.argv[1]).test(process.argv[2]) ? 0 : 1)"
    return subprocess.run(["node", "-e", test, "--", matcher, value]).returncode == 0


class HerdrSessionStatusTest(unittest.TestCase):
    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        herdr = Path(temp.name) / "herdr"
        herdr.write_text(FAKE_HERDR, encoding="utf-8")
        herdr.chmod(herdr.stat().st_mode | stat.S_IXUSR)
        self.log = Path(temp.name) / "calls.jsonl"
        self.env = {
            **os.environ,
            "HOME": temp.name,
            "XDG_STATE_HOME": temp.name,
            "HERDR_SOCKET_PATH": str(Path(temp.name) / "herdr.sock"),
            "FAKE_PANES": json.dumps([{"pane_id": "w1:p1", "workspace_id": "w1"}]),
            "HERDR_ENV": "1",
            "HERDR_PANE_ID": "w1:p1",
            "HERDR_WORKSPACE_ID": "w1",
            "HERDR_BIN_PATH": str(herdr),
            "FAKE_HERDR_LOG": str(self.log),
        }

    def run_hook(self, reply=REPLY, label="dotfiles", tokens=None, pane_count=1, command=None, retry=None, **payload):
        self.env["FAKE_HERDR_WORKSPACE"] = json.dumps(
            {"label": label, "pane_count": pane_count, "tokens": tokens or {}}
        )
        result = subprocess.run(
            command or [sys.executable, str(SCRIPT)],
            input=json.dumps(
                {"hook_event_name": "Stop", "last_assistant_message": reply, "cwd": "/repos/dotfiles", **payload}
            ),
            env=self.env,
            capture_output=True,
            text=True,
            check=False,
        )
        if retry:
            decision = json.loads(result.stdout)
            self.assertEqual(decision["decision"], retry)
            self.assertIn("目的:", decision["reason"])
            self.assertIn("ユーザーのタスク:", decision["reason"])
        elif payload.get("hook_event_name") == "BeforeAgent":
            context = json.loads(result.stdout)["hookSpecificOutput"]
            self.assertEqual(context["hookEventName"], "BeforeAgent")
            self.assertIn("ユーザーのタスク:", context["additionalContext"])
        else:
            self.assertEqual(result.stdout, "")
        self.assertEqual((result.returncode, result.stderr), (0, ""))
        if not self.log.exists():
            return []
        return [json.loads(line) for line in self.log.read_text(encoding="utf-8").splitlines()]

    def status(self, calls, target=("pane", "w1:p1")):
        """The status token values reported to the pane, or to another target, by name."""
        reports = [call for call in calls if call[1] == "report-metadata" and (call[0], call[2]) == target]
        call = next(call for call in reports if any(arg.startswith("task=") for arg in call))
        tokens = dict(arg.split("=", 1) for arg in call if "=" in arg)
        self.project = tokens.pop("project", None)
        self.goal = tokens.pop("goal", None)
        tokens.pop("autoname", None)
        tokens.pop("autoname_prev", None)
        return tokens

    def renames(self, calls):
        return [call for call in calls if call[:2] == ["workspace", "rename"]]

    def markers(self, calls):
        """The names each workspace report records as this hook's own."""
        reports = [call for call in calls if call[:2] == ["workspace", "report-metadata"]]
        tokens = [dict(arg.split("=", 1) for arg in call if "=" in arg) for call in reports]
        return [{k: v for k, v in t.items() if k.startswith("autoname")} for t in tokens if "autoname" in t]

    def test_reports_the_users_task_wrapped_to_the_sidebar(self) -> None:
        self.assertEqual(
            self.status(self.run_hook()),
            {
                "task": "PR の差分を見て、マージし",
                "task2": "てよいか返事をする",
                "task3": "",
                "now": "",
                "done": "",
            },
        )

    def test_keeps_the_rest_of_a_long_task_on_the_third_row(self) -> None:
        status = self.status(
            self.run_hook("目的: 状態表示 herdr ─ いま: 確認待ち\nユーザーのタスク: " + "あ" * 13 + "い" * 13 + "う" * 20)
        )

        self.assertEqual((status["task"], status["task2"], status["task3"]), ("あ" * 13, "い" * 13, "う" * 20))

    def test_keeps_a_combining_mark_on_the_row_of_its_base_character(self) -> None:
        status = self.status(
            self.run_hook("目的: 状態表示 herdr ─ いま: 確認待ち\nユーザーのタスク: " + "あ" * 12 + "か\u3099" + "い")
        )

        self.assertEqual((status["task"], status["task2"]), ("あ" * 12 + "か\u3099", "い"))

    def test_reports_the_next_step_when_nothing_is_asked_of_the_user(self) -> None:
        self.assertEqual(
            self.status(self.run_hook("目的: 状態表示 herdr ─ いま: CI の結果待ち\nユーザーのタスク: なし")),
            {"task": "", "task2": "", "task3": "", "now": "CI の結果待ち", "done": ""},
        )

    def test_marks_a_session_whose_goal_is_complete(self) -> None:
        status = self.status(self.run_hook("目的: 状態表示 herdr ─ いま: 完了（後片付け済み）\nユーザーのタスク: なし"))

        self.assertEqual((status["now"], status["done"]), ("完了（後片付け済み）", "✓"))

    def test_does_not_mark_a_complete_step_while_the_user_still_has_a_task(self) -> None:
        status = self.status(self.run_hook("目的: 状態表示 herdr ─ いま: 完了\nユーザーのタスク: PR をマージする"))

        self.assertEqual(status["done"], "")

    def test_reports_a_task_that_only_begins_with_the_reserved_word(self) -> None:
        status = self.status(self.run_hook("目的: 状態表示 herdr ─ いま: 設定待ち\nユーザーのタスク: なしに変更して保存する"))

        self.assertEqual(status["task"], "なしに変更して保存する")

    def test_reads_status_lines_wrapped_in_a_code_fence(self) -> None:
        status = self.status(self.run_hook("```\n目的: 状態表示 herdr ─ いま: 完了\nユーザーのタスク: なし\n```"))

        self.assertEqual(status["now"], "完了")

    def test_reads_status_before_a_trailing_codex_memory_citation(self) -> None:
        citation = "\n\n<oai-mem-citation>\n<citation_entries>\nprivate\n</citation_entries>\n</oai-mem-citation>\n"
        calls = self.run_hook(REPLY + citation, stop_hook_active=False)

        self.assertEqual(self.renames(calls), [["workspace", "rename", "w1", "状態表示 herdr"]])
        self.assertEqual(self.status(calls)["task"], "PR の差分を見て、マージし")

    def assert_neutral(self, reply):
        calls = self.run_hook(reply)
        self.assertEqual(self.renames(calls), [])
        self.assertEqual(self.status(calls), {"task": "", "task2": "", "task3": "", "now": "応答済み", "done": ""})

    def test_does_not_claim_completion_without_a_footer(self) -> None:
        self.assert_neutral("了解です。")

    def test_missing_footer_requests_only_one_correction(self):
        for event, field, decision in (("Stop", "last_assistant_message", "block"),
                                       ("AfterAgent", "prompt_response", "deny")):
            with self.subTest(event=event):
                data = {"hook_event_name": event, field: "調査しました。"}
                calls = self.run_hook(None, retry=decision, stop_hook_active=False, **data)
                self.assertFalse(any(c[1] in ("report-metadata", "rename") for c in calls))
                self.log.unlink()
                calls = self.run_hook(None, stop_hook_active=True, **data)
                self.assertEqual(self.status(calls, ("workspace", "w1"))["now"], "応答済み")
                self.assertFalse(self.renames(calls))
                self.log.unlink()

    def test_accepts_a_corrected_footer(self):
        calls = self.run_hook("目的: 調査 ─ いま: 完了\nユーザーのタスク: なし", stop_hook_active=True)
        self.assertEqual(self.status(calls, ("workspace", "w1"))["done"], "✓")
        self.assertEqual(self.renames(calls), [["workspace", "rename", "w1", "調査"]])

    def test_slow_pane_lookup_does_not_silently_skip_the_correction(self):
        self.env["SLOW_PANE_LOOKUP"] = "1"
        self.run_hook("調査しました。", retry="block", stop_hook_active=False)

    def test_does_not_request_a_retry_for_structured_or_empty_responses(self):
        for reply in ('{"ok":true}', "```python\nprint(1)\n```", "~~~python\nprint(1)\n~~~", None):
            with self.subTest(reply=reply):
                calls = self.run_hook(reply, stop_hook_active=False)
                self.assertEqual(self.status(calls)["now"], "応答済み")
                self.log.unlink()

    def test_prose_between_code_blocks_can_still_request_a_correction(self):
        reply = "```diff\n-old\n```\n\n実行例です。\n\n```sh\nls\n```"
        self.run_hook(reply, retry="block", stop_hook_active=False)

    def test_ignores_an_incomplete_footer(self) -> None:
        self.assert_neutral("目的: 状態表示 herdr ─ いま: レビュー待ち")

    def test_ignores_a_footer_with_a_blank_line_between_fields(self) -> None:
        self.assert_neutral("目的: 状態表示 herdr ─ いま: レビュー待ち\n\nユーザーのタスク: なし")

    def test_ignores_a_mid_reply_example(self) -> None:
        self.assert_neutral(REPLY + "\n\n上の 2 行は例です。")

    def test_reads_a_fenced_footer_before_one_postscript(self):
        reply = "例外処理を修正しました。\n\n```\n目的: 確認 ─ いま: 確認待ち\nユーザーのタスク: 回答する\n```\n\n実機は未確認です。"
        self.assertEqual(self.status(self.run_hook(reply))["task"], "回答する")

    def test_does_not_report_a_fenced_template(self):
        self.assert_neutral("```\n目的: <name> ─ いま: <next step>\nユーザーのタスク: <task>\n```\n\n例です。")

    def test_does_not_report_an_introduced_example(self):
        self.assert_neutral("記入例\n\n```\n目的: 調査 ─ いま: 完了\nユーザーのタスク: なし\n```\n\nこの形式で終えてください。")

    def test_clears_the_status_when_the_user_sends_a_prompt(self) -> None:
        calls = self.run_hook(hook_event_name="UserPromptSubmit", last_assistant_message=None)

        cleared = {"task": "", "task2": "", "task3": "", "now": "", "done": ""}
        self.assertEqual((self.status(calls), self.status(calls, ("workspace", "w1"))), (cleared, cleared))
        self.assertEqual(sum(call[1] == "report-metadata" for call in calls), 2)

    def test_prompt_requests_an_early_note_only_with_fresh_low_quota(self):
        root = self.log.parent.resolve()
        self.git("init", "-q", str(root))
        now = datetime.now(timezone.utc)
        log = root / ".codex/sessions/rollout-test-s1.jsonl"
        log.parent.mkdir(parents=True)
        self.env.update(HOME=str(root), CODEX_HOME=str(root / ".codex"), CLAUDE_PLAN_BUDGET_DIR=str(root),
                        FAKE_HERDR_WORKSPACE=json.dumps(dict(label="test", pane_count=1)),
                        PATH=f"{root}:{self.env['PATH']}", AGENT_HANDOFF_CHILD="")
        data = dict(hook_event_name="UserPromptSubmit", prompt="それで進めて", session_id="s1", turn_id="t1",
                    cwd=str(root), transcript_path=str(log))

        def hint(source):
            self.env["FAKE_PANES"] = json.dumps([dict(pane_id="w1:p1", workspace_id="w1", agent=source)])
            result = subprocess.run([sys.executable, "-I", SCRIPT], input=json.dumps(data), text=True,
                                    env=self.env, capture_output=True, check=True)
            if not result.stdout:
                return ""
            return json.loads(result.stdout)["hookSpecificOutput"]["additionalContext"]

        self.assertEqual(hint("codex"), "")
        for age, used, expected in [(0, 85, True), (0, 84, False), (901, 99, False), (0, 100, False)]:
            window = dict(used_percent=used, window_minutes=300, resets_at=now.timestamp() + 3600)
            payload = dict(type="token_count", rate_limits=dict(limit_id="codex", primary=window))
            log.write_text(json.dumps(dict(type="event_msg", payload=payload,
                                           timestamp=(now - timedelta(seconds=age)).isoformat())) + "\n")
            context = hint("codex")
            if expected:
                self.assertIn("引き継ぎメモ[", context)
                self.assertNotIn("いま", context)
            else:
                self.assertEqual(context, "")

        (root / "claude").symlink_to(sys.executable)
        sample = dict(ts=now.timestamp(), h5=10, d7=90, h5_reset=now.timestamp() + 400, d7_reset=now.timestamp() + 3600)
        (root / "samples.jsonl").write_text(json.dumps(sample) + "\n")
        self.assertIn("引き継ぎメモ[", hint("claude"))
        self.env["AGENT_HANDOFF_CHILD"] = "1"
        self.assertEqual(hint("claude"), "")
        self.env["AGENT_HANDOFF_CHILD"] = ""
        self.git("-C", str(root), "config", "--local", "agentHandoff.disabled", "true")
        self.assertEqual(hint("claude"), "")

    def test_clears_the_previous_sessions_status_when_a_session_starts(self) -> None:
        calls = self.run_hook(hook_event_name="SessionStart", source="startup", last_assistant_message=None)

        cleared = {"task": "", "task2": "", "task3": "", "now": "", "done": ""}
        self.assertEqual((self.status(calls), self.status(calls, ("workspace", "w1"))), (cleared, cleared))
        self.assertEqual(sum(call[1] == "report-metadata" for call in calls), 2)

    def test_gemini_commands_inject_the_format_then_read_the_response(self):
        config = SCRIPT.parents[2] / "gemini/herdr-hooks.json"
        hooks = json.loads(config.read_text())["hooks"]
        home = self.log.parent
        (home / ".claude").mkdir()
        (home / ".claude/hooks").symlink_to(SCRIPT.parent)
        for event in ("SessionStart", "BeforeAgent", "AfterAgent"):
            self.assertEqual(hooks[event][0]["matcher"], "*")
            command = hooks[event][0]["hooks"][0]["command"]
            calls = self.run_hook(None, hook_event_name=event, prompt_response=REPLY, command=["sh", "-c", command])
            status = self.status(calls, ("workspace", "w1"))
            self.assertEqual(status["task"], "PR の差分を見て、マージし" if event == "AfterAgent" else "")
            self.log.unlink()

    def test_pane_error_still_updates_the_verified_workspace(self):
        self.env["FAIL_PANE"] = "1"
        calls = self.run_hook()
        self.assertTrue(self.status(calls, ("workspace", "w1"))["task"])
        self.assertTrue(self.renames(calls))

    def test_other_panes_do_not_clear_a_waiting_task(self):
        self.env["FAKE_PANES"] = json.dumps([
            {"pane_id": "w1:p1", "workspace_id": "w1"},
            {"pane_id": "w1:p2", "workspace_id": "w1", "tokens": {"task": "確認する", "task2": "項目"}},
        ])
        for event in ("SessionStart", "UserPromptSubmit", "Stop"):
            calls = self.run_hook("目的: B ─ いま: 完了\nユーザーのタスク: なし", pane_count=2, hook_event_name=event)
            self.assertEqual(self.status(calls)["task"], "")
            status = self.status(calls, ("workspace", "w1"))
            self.assertEqual((status["task"], status["task2"], status["done"]), ("確認する", "項目", ""))
            self.assertFalse(self.renames(calls))
            self.log.unlink()

    def test_routes_a_stale_pane_to_the_matching_live_session_only(self):
        self.env["FAKE_PANES"] = json.dumps([
            {"pane_id": "w1:p1", "workspace_id": "w1", "agent_session": {"value": "other"}},
            {"pane_id": "w2:p1", "workspace_id": "w2", "agent_session": {"value": "mine"}},
        ])
        calls = self.run_hook(session_id="mine")
        self.assertTrue(self.status(calls, ("workspace", "w2"))["task"])
        self.assertTrue(self.status(calls, ("pane", "w2:p1"))["task"])
        self.assertFalse(any("w1" in call or "w1:p1" in call for call in calls))
        self.log.unlink()
        self.assertFalse(any(c[1] in ("report-metadata", "rename") for c in self.run_hook(session_id="missing")))

    def test_start_waits_for_concurrent_native_session_registration(self):
        self.env["FAKE_PANES"] = json.dumps([
            {"pane_id": "w1:p1", "workspace_id": "w1", "agent_session": {"value": "old"}},
        ])
        self.env["DELAY_REGISTRATION"] = "1"
        calls = self.run_hook(hook_event_name="SessionStart", source="clear", session_id="new")
        self.assertEqual(self.status(calls, ("workspace", "w1"))["task"], "")

    def test_a_new_session_clears_the_status_through_the_hooks_settings_registers(self) -> None:
        hooks = json.loads(SETTINGS.read_text(encoding="utf-8"))["hooks"]
        self.env["FAKE_HERDR_WORKSPACE"] = json.dumps({"label": "dotfiles", "pane_count": 1})
        for source in ("startup", "clear"):
            with self.subTest(source=source):
                wired = [hook["command"] for group in hooks.get("SessionStart", [])
                         if matcher_selects(group.get("matcher"), source)
                         for hook in group["hooks"] if SCRIPT.name in hook["command"]]
                self.assertEqual(len(wired), 1)
                with tempfile.TemporaryDirectory() as home:
                    (Path(home) / ".claude").mkdir()
                    (Path(home) / ".claude" / "hooks").symlink_to(SCRIPT.parent)
                    subprocess.run(["bash", "-c", wired[0]], env={**self.env, "HOME": home}, check=True,
                                   input=json.dumps({"hook_event_name": "SessionStart", "source": source}),
                                   text=True, capture_output=True, timeout=10)
                calls = [json.loads(line) for line in self.log.read_text(encoding="utf-8").splitlines()]
                cleared = {"task": "", "task2": "", "task3": "", "now": "", "done": ""}
                self.assertEqual(self.status(calls), cleared)
                self.assertEqual(self.status(calls, ("workspace", "w1")), cleared)
                self.log.unlink()

    def test_codex_hooks_clear_and_report_in_spaces(self) -> None:
        config = SCRIPT.parents[2] / "codex/herdr-hooks.json"
        hooks = json.loads(config.read_text(encoding="utf-8"))["hooks"]
        home = self.log.parent
        self.env["HOME"] = str(home)
        (home / ".claude").mkdir()
        (home / ".claude/hooks").symlink_to(SCRIPT.parent)
        session = "018fabcd-1234-7000-8000-0123456789ab"
        self.env["FAKE_PANES"] = json.dumps([
            {"agent": "codex", "pane_id": "w1:p1", "workspace_id": "w1",
             "agent_session": {"value": session}, "terminal_title": "dotfiles | 018fabcd-9999-7000-8000-01234..."},
            {"agent": "codex", "pane_id": "w2:p1", "workspace_id": "w2",
             "terminal_title": "⠋ dotfiles | 018fabcd-1234-7000-8000-01234..."},
        ])
        for event in ("SessionStart", "UserPromptSubmit", "Stop"):
            with self.subTest(event=event):
                group, = hooks[event]
                if event == "SessionStart":
                    self.assertTrue(matcher_selects(group.get("matcher"), "startup"))
                handler, = [h for h in group["hooks"] if "herdr-session-status.py" in h["command"]]
                calls = self.run_hook(hook_event_name=event, session_id=session,
                                      command=["sh", "-c", handler["command"]])
                status = self.status(calls, ("workspace", "w2"))
                self.assertFalse(any("w1" in call or "w1:p1" in call for call in calls))
                self.assertEqual(status["task"], "PR の差分を見て、マージし" if event == "Stop" else "")
                self.log.unlink()

    def test_codex_needs_one_matching_codex_title_even_with_a_registered_session(self):
        session = "018fabcd-1234-7000-8000-0123456789ab"
        command = [sys.executable, str(SCRIPT), "--codex"]
        pane = {"agent": "codex", "pane_id": "w1:p1", "workspace_id": "w1",
                "agent_session": {"value": session}, "terminal_title": "dotfiles | " + session}
        for panes in ([dict(pane, terminal_title="dotfiles")], [dict(pane, agent="claude")],
                      [pane, dict(pane, pane_id="w2:p1", workspace_id="w2")]):
            self.env["FAKE_PANES"] = json.dumps(panes)
            calls = self.run_hook(command=command, session_id=session)
            self.assertFalse(any(c[1] in ("report-metadata", "rename") for c in calls))
            self.log.unlink()

        # A daemon started outside Herdr has no inherited pane.
        del self.env["HERDR_ENV"], self.env["HERDR_PANE_ID"]
        self.env["FAKE_PANES"] = json.dumps([pane])
        calls = self.run_hook(command=command, session_id=session)
        self.assertTrue(self.status(calls, ("workspace", "w1"))["task"])

    def test_reports_the_same_status_to_the_workspace(self) -> None:
        calls = self.run_hook()

        self.assertEqual(self.status(calls, ("workspace", "w1")), self.status(calls))

    def git(self, *args):
        identity = ("-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false")
        subprocess.run(["git", *identity, *args], check=True, capture_output=True)

    def test_reports_the_repository_name_as_the_project(self) -> None:
        repo = Path(self.env["FAKE_HERDR_LOG"]).parent / "my-repo"
        self.git("init", "-q", str(repo))
        (repo / "src").mkdir()

        self.status(self.run_hook(cwd=str(repo / "src")))

        self.assertEqual(self.project, "my-repo")

    def test_reports_the_main_repository_name_from_a_worktree(self) -> None:
        root = Path(self.env["FAKE_HERDR_LOG"]).parent
        self.git("init", "-q", str(root / "my-repo"))
        self.git("-C", str(root / "my-repo"), "commit", "-q", "--allow-empty", "-m", "init")
        self.git("-C", str(root / "my-repo"), "worktree", "add", "-q", str(root / "topic-branch"))

        self.status(self.run_hook(cwd=str(root / "topic-branch")))

        self.assertEqual(self.project, "my-repo")

    def test_reports_the_directory_name_as_the_project_outside_a_repository(self) -> None:
        plain = Path(self.env["FAKE_HERDR_LOG"]).parent / "notes"
        plain.mkdir()

        self.status(self.run_hook(cwd=str(plain)))

        self.assertEqual(self.project, "notes")

    def test_git_timeout_keeps_the_status_and_uses_the_directory_name(self):
        git = self.log.parent / "git"
        git.write_text("#!/bin/sh\nexec sleep 3\n")
        git.chmod(0o700)
        self.env["PATH"] = str(git.parent) + os.pathsep + self.env["PATH"]
        self.assertTrue(self.status(self.run_hook(), ("workspace", "w1"))["task"])
        self.assertEqual(self.project, "dotfiles")

    def test_reports_the_project_when_the_user_sends_a_prompt(self) -> None:
        self.status(self.run_hook(hook_event_name="UserPromptSubmit", last_assistant_message=None))

        self.assertEqual(self.project, "dotfiles")

    def test_names_a_workspace_that_still_has_its_default_label(self) -> None:
        calls = self.run_hook(label="dotfiles")

        self.assertEqual(self.renames(calls), [["workspace", "rename", "w1", "状態表示 herdr"]])
        self.assertEqual(self.markers(calls), [{"autoname": "状態表示 herdr", "autoname_prev": "dotfiles"}])

    def test_records_its_names_before_it_renames(self) -> None:
        """A rename that fails after the record leaves a label the next stop still recognises."""
        kinds = [call[1] for call in self.run_hook(label="dotfiles") if call[0] == "workspace"]

        self.assertEqual(kinds[-3:], ["get", "report-metadata", "rename"])

    def test_renames_a_workspace_whose_last_rename_failed(self) -> None:
        calls = self.run_hook(label="古い名前", tokens={"autoname": "届かなかった名前", "autoname_prev": "古い名前"})

        self.assertEqual(self.renames(calls), [["workspace", "rename", "w1", "状態表示 herdr"]])

    def test_renames_a_workspace_it_named_before(self) -> None:
        calls = self.run_hook(label="古い名前", tokens={"autoname": "古い名前"})

        self.assertEqual(self.renames(calls), [["workspace", "rename", "w1", "状態表示 herdr"]])

    def test_restart_loses_tokens_but_not_ownership_of_an_automatic_label(self):
        self.run_hook()
        self.log.unlink()
        calls = self.run_hook(REPLY.replace("状態表示 herdr", "次の目標"), label="状態表示 herdr")
        self.assertEqual(self.renames(calls), [["workspace", "rename", "w1", "次の目標"]])
        self.log.unlink()
        calls = self.run_hook(label="手動設定")
        self.assertFalse(self.renames(calls))
        self.status(calls, ("workspace", "w1"))
        self.assertEqual(self.goal, "状態表示 herdr")

    def test_does_not_adopt_a_typed_label_that_equals_the_goal(self) -> None:
        calls = self.run_hook(label="状態表示 herdr", tokens={})

        self.assertEqual((self.renames(calls), self.markers(calls)), ([], []))

    def test_keeps_a_label_the_user_typed(self) -> None:
        calls = self.run_hook(label="11/27 以降マージ", tokens={"autoname": "古い名前"})

        self.assertEqual((self.renames(calls), self.markers(calls)), ([], []))

    def test_keeps_the_label_of_a_workspace_with_several_panes(self) -> None:
        self.assertEqual(self.renames(self.run_hook(pane_count=2)), [])

    def test_does_not_rename_to_the_label_it_already_has(self) -> None:
        calls = self.run_hook(label="状態表示 herdr", tokens={"autoname": "状態表示 herdr"})

        self.assertEqual(self.renames(calls), [])

    def test_does_nothing_outside_herdr(self) -> None:
        del self.env["HERDR_ENV"]

        self.assertEqual(self.run_hook(), [])
        self.assertEqual(self.run_hook("調査しました。", stop_hook_active=False), [])

    def test_does_nothing_when_a_subagent_stops(self) -> None:
        self.assertEqual(self.run_hook(agent_id="agent-1"), [])
        self.assertEqual(self.run_hook("調査しました。", stop_hook_active=False, agent_id="agent-1"), [])

    def test_a_failing_herdr_does_not_fail_the_stop(self) -> None:
        self.env["FAKE_HERDR_EXIT"] = "1"

        self.run_hook()


if __name__ == "__main__":
    unittest.main()
