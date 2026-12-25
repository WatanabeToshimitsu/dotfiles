from datetime import datetime, timedelta, timezone
import fcntl
import json
import os
from pathlib import Path
import runpy
import subprocess
import tempfile
import unittest
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / "agent-handoff.py"
hook = runpy.run_path(str(SCRIPT))
main = hook["handoff"]
PROMPT = "Fix the broken parser without pushing."
LIMIT = "You've hit your weekly limit · resets Thursday"


class Handoff(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        home = Path(tmp.name).resolve()
        self.root = home / "repo"
        self.root.mkdir()
        self.git("init", "-q")
        self.enterContext(patch.dict(os.environ, HOME=str(home), HERDR_ENV="1",
                                     HERDR_SOCKET_PATH="/tmp/test.sock", HERDR_PANE_ID="p1",
                                     CODEX_HOME=str(self.root / ".codex"), AGENT_HANDOFF_CHILD=""))
        self.pane = dict(pane_id="p1", workspace_id="w1", cwd=str(self.root), agent="claude",
                         agent_session=dict(value="s1"), agent_status="idle")
        self.panes = [self.pane]
        self.log = home / ".claude/projects/project/s1.jsonl"
        self.log.parent.mkdir(parents=True)
        self.log.write_text(json.dumps(dict(type="user", uuid="u1", parentUuid="a0", message=dict(content=PROMPT))) + "\n")
        with self.log.open("a") as stream:
            print(json.dumps(dict(type="assistant", message=dict(content="private output"),
                                  isApiErrorMessage=True, error="rate_limit")), file=stream)
        self.failure = dict(hook_event_name="StopFailure", error="rate_limit", session_id="s1",
                            last_assistant_message=LIMIT, transcript_path=str(self.log), cwd=str(self.root))
        self.sent = []
        self.messages = []
        self.notices = []
        self.enterContext(patch.dict(main.__globals__, rpc=self.rpc, launch=self.launch,
                                     destination=lambda source: ("codex", "test-model")))

    def git(self, *args):
        subprocess.run(["git", *args], cwd=self.root, check=True, capture_output=True)

    def launch(self, target, model, pane, name):
        self.panes[-1]["agent"] = hook["AGENTS"][target][0]

    def rpc(self, method, **params):
        if method == "pane.list":
            return {"panes": self.panes}
        if method == "pane.report_metadata":
            self.assertEqual(params["pane_id"], "p1")
            self.messages.append(params["tokens"]["dotfiles_handoff"])
            return {}
        if method == "notification.show":
            self.notices.append(params["body"])
            return {}
        if method == "tab.create":
            self.assertEqual(params["cwd"], str(self.root))
            self.assertEqual(params["env"]["AGENT_HANDOFF_CHILD"], "1")
            self.panes.append(dict(self.pane, pane_id="p2", agent="codex", agent_session=None))
            return {"root_pane": self.panes[-1]}
        self.assertEqual(method, "agent.prompt")
        self.sent.append(params["text"])
        return {}

    def test_claude_limit_once_without_history(self):
        main("claude", self.failure)
        main("claude", self.failure)
        self.assertEqual(len(self.sent), 1)
        self.assertIn(PROMPT, self.sent[0])
        self.assertNotIn("private output", self.sent[0])
        self.assertIn("このタブ", self.sent[0])
        self.assertIn("確認中", self.messages[0])
        self.assertEqual(self.notices, [self.messages[-1]])
        self.assertIn("Codex", self.notices[0])
        self.assertIn("送信済み", self.notices[0])
        self.assertNotIn(PROMPT, "".join(self.messages))

    def test_follow_up_receives_status_and_tracked_edits_only(self):
        for name in ("parser.py", ".env", "other.py"):
            (self.root / name).write_text("existing")
            self.git("add", name)
        (self.root / "new.py").touch()
        status = "Prior discussion\n```sh\nls\n```\n\n目的: 修正 ─ いま: 字句解析を確認済み\nユーザーのタスク: 空行の扱いを選ぶ"
        previous = dict(type="assistant", uuid="a0", cwd=str(self.root), message=dict(content=[dict(type="text", text=status)]))
        actions = [dict(type="tool_use", name="Edit", input={"file_path": str(self.root / name)})
                   for name in ("parser.py", ".env", "new.py")]
        actions.append(dict(type="tool_use", name="Bash", input=dict(command="echo private-command")))
        user, error = map(json.loads, self.log.read_text().splitlines())
        user["message"]["content"] = "それで進めて"
        rows = [previous, user, dict(type="assistant", message=dict(content=actions)), error]
        self.log.write_text("".join(json.dumps(row) + "\n" for row in rows))
        main("claude", self.failure)
        text, = self.sent
        for fragment in ("それで進めて", "修正", "字句解析を確認済み", "空行の扱いを選ぶ", "parser.py", "コマンド"):
            self.assertIn(fragment, text)
        for private in ("Prior discussion", "private-command", "private output", ".env", "other.py", "new.py", str(self.root)):
            self.assertNotIn(private, text)

    def test_unrelated_or_example_footer_is_not_forwarded(self):
        status = "目的: 別の作業 ─ いま: 別の進捗\nユーザーのタスク: なし"
        current = self.log.read_text()
        for parent, reply in [("another", status), ("a0", f"記入例\n\n```\n{status}\n```")]:
            with self.subTest(parent=parent):
                prior = dict(type="assistant", uuid=parent, cwd=str(self.root),
                             message=dict(content=[dict(type="text", text=reply)]))
                self.log.write_text(json.dumps(prior) + "\n" + current)
                brief = hook["claude"](self.failure)[2]
                self.assertNotIn("別の進捗", brief.render(self.root, self.root, {}))

    def test_opposite_decisions_survive_the_same_follow_up(self):
        user, error = map(json.loads, self.log.read_text().splitlines())
        user["message"]["content"] = "その方針で実装して"
        prefix = hook["note_prefix"]("s1", user["message"]["content"])
        footer = "目的: CSV取込 ─ いま: 重複時の仕様を決定済み\nユーザーのタスク: なし"

        def reply(text):
            return dict(type="assistant", uuid="a0", cwd=str(self.root), sessionId="s1",
                        message=dict(content=[dict(type="text", text=text)]))

        for turn, choice in enumerate(("初回値を維持するため先頭行を残す", "最新値を採用するため末尾行を残す")):
            rows = [reply("Private discussion\n" + footer), dict(user, uuid=str(turn)),
                    reply(prefix + " " + choice), reply("Private progress"), error]
            self.log.write_text("".join(json.dumps(r) + "\n" for r in rows))
            main("claude", self.failure)
            self.assertIn(choice, self.sent[turn])
            self.assertNotIn("Private", self.sent[turn])

    def test_long_path_is_omitted_without_losing_the_briefing(self):
        brief = hook["Briefing"]()
        path = "claude/skills/delivery-workflow/scripts/route.py"
        brief.record("Edit", {"file_path": path})
        summary = brief.render(self.root, self.root, {path: (b"1", 0)})
        self.assertIn("ファイル編集", summary)
        self.assertTrue(hook["shareable"](summary))

    def codex_turn(self, prompt=PROMPT):
        session = "018fabcd-1234-7000-8000-0123456789ab"
        self.pane.update(agent="codex", agent_session=dict(value=session), terminal_title="repo | " + session)
        log = self.root / f".codex/sessions/rollout-test-{session}.jsonl"
        log.parent.mkdir(parents=True)
        return log, dict(hook_event_name="UserPromptSubmit", turn_id="t1", session_id=session,
                         prompt=prompt, transcript_path=str(log), cwd=str(self.root))

    def test_codex_note_needs_matching_visible_progress_and_passes_the_secret_check(self):
        log, data = self.codex_turn()
        prefix = hook["note_prefix"](data["session_id"], PROMPT)
        start = dict(type="event_msg", payload=dict(type="task_started", turn_id="t1"))
        end = dict(type="event_msg", payload=dict(type="task_complete", turn_id="t1",
                   error=dict(codex_error_info="usage_limit_exceeded")))

        def note(text, phase="commentary"):
            return dict(type="response_item", payload=dict(type="message", role="assistant", phase=phase,
                        content=[dict(type="output_text", text=prefix + " " + text)]))

        def run(value):
            context = dict(type="turn_context", payload=dict(turn_id="t1", cwd=str(self.root)))
            missing = dict(type="response_item", payload=dict(type="message", role="assistant", phase="commentary"))
            rows = [start, dict(type="turn_context", payload=dict(turn_id="t1", cwd="/other")), note("wrong cwd"),
                    context, missing, note("final", "final_answer"), note("multi\nline"), note(value), end]
            log.write_text("".join(json.dumps(r) + "\n" for r in rows))
            _, request, brief = hook["codex"](data)
            self.assertEqual(request, PROMPT)
            return brief.note

        self.assertEqual(run("先頭行を残す"), "先頭行を残す")
        self.assertIsNone(run("あ" * 181))
        self.assertIsNone(run("\nPrivate body"))
        for marker in ("確認コードは000000", "認証用のコードは000000です。", "Sign-in code: 000000",
                       "Sign\u2011in code: 000000", "Login\u00a0code: 000000"):
            with self.subTest(marker=marker):
                self.assertEqual(run(marker), marker)
                main("codex", data)
                self.assertIn("機密情報", self.notices[-1])
                self.assertEqual(len(self.panes), 1)

    def test_private_checkpoint_stops_transfer(self):
        current = self.log.read_text()
        for marker in ("API key: dummy", "OTP: 000000", "PIN: 0000", "パスコードはダミー",
                       "確認コードは000000", "one-time code 000000", "認証番号 000000", "otp_code=000000"):
            with self.subTest(marker=marker):
                reply = f"目的: 修正 ─ いま: {marker}\nユーザーのタスク: なし"
                prior = dict(type="assistant", uuid="a0", cwd=str(self.root),
                             message=dict(content=[dict(type="text", text=reply)]))
                self.log.write_text(json.dumps(prior) + "\n" + current)
                main("claude", self.failure)
                self.assertEqual(len(self.panes), 1)
                self.assertNotIn(marker, self.notices[-1])
                self.assertFalse(hook["shareable"](marker))

    def test_codex_briefing_only_uses_previous_completed_turn(self):
        log, data = self.codex_turn("続けてください")
        rows = [
            ("event_msg", dict(type="task_started", turn_id="t0")),
            ("turn_context", dict(turn_id="t0", cwd=str(self.root))),
            ("event_msg", dict(type="task_complete", turn_id="t0", last_agent_message=
                               "Private text\n目的: パーサー ─ いま: 次は境界値の確認\nユーザーのタスク: なし")),
            ("event_msg", dict(type="task_started", turn_id="t1")),
            ("response_item", dict(type="function_call", name="exec_command", arguments="private-command")),
            ("event_msg", dict(type="task_complete", turn_id="t1", error=dict(codex_error_info="usage_limit_exceeded")))]
        with patch.dict(main.__globals__, destination=lambda _: ("claude", "test")):
            log.write_text("".join(json.dumps(dict(type=t, payload=p))+"\n" for t, p in rows))
            main("codex", data)
        text, = self.sent
        self.assertIn("次は境界値の確認", text)
        self.assertIn("コマンド", text)
        self.assertNotIn("Private text", text)
        self.assertNotIn("private-command", text)

        for boundary in [("compacted", {}), ("event_msg", dict(type="thread_rolled_back")),
                         ("event_msg", dict(type="task_started", turn_id="missing"))]:
            events = rows[:3] + [boundary] + rows[3:]
            log.write_text("".join(json.dumps(dict(type=t, payload=p)) + "\n" for t, p in events))
            self.assertIsNone(hook["codex"](data)[2].previous)

    def test_healthy_codex_takes_priority_for_claude(self):
        agents = {"codex": ("codex", None, lambda: ("model", 22), "--model"),
                  "gemini": ("agy", None, lambda: ("other", 90), "--model")}
        with patch.dict(main.__globals__, AGENTS=agents), patch("shutil.which", return_value="available"):
            self.assertEqual(hook["destination"]("claude"), ("codex", "model"))
            agents["codex"] = ("codex", None, lambda: ("model", 5), "--model")
            self.assertEqual(hook["destination"]("claude"), ("gemini", "other"))

    def test_quota_notices_only_for_identified_turns(self):
        main("claude", dict(self.failure, hook_event_name="Stop"))
        with patch.dict(main.__globals__, destination=lambda _: None):
            self.pane["agent_session"] = dict(value="other")
            main("claude", self.failure)
            self.assertFalse(self.messages or self.notices)
            self.pane["agent_session"] = dict(value="s1")
            main("claude", self.failure)
        self.assertIn("未送信", self.notices[0])
        self.assertEqual(len(self.panes), 1)

    def test_concurrent_handoff_cautions_against_resending(self):
        fd = os.open(self.root, os.O_RDONLY)
        self.addCleanup(os.close, fd)
        fcntl.flock(fd, fcntl.LOCK_EX)
        main("claude", self.failure)
        self.assertEqual(len(self.panes), 1)
        self.assertIn("再送前", self.notices[-1])

    def test_missing_display_support_does_not_change_submission(self):
        def without_metadata(method, **params):
            if method == "pane.report_metadata":
                raise KeyError
            return self.rpc(method, **params)

        with patch.dict(main.__globals__, rpc=without_metadata):
            main("claude", self.failure)
        self.assertEqual(len(self.sent), 1)
        self.assertIn("送信済み", self.notices[-1])

    def test_timeout_after_submission_is_not_reported_as_success(self):
        def timeout(method, **params):
            result = self.rpc(method, **params)
            if method == "agent.prompt":
                raise TimeoutError
            return result

        with patch.dict(main.__globals__, rpc=timeout), self.assertRaises(TimeoutError):
            main("claude", self.failure)
        main("claude", self.failure)
        self.assertEqual(len(self.sent), 1)
        self.assertIn("送信結果不明", self.notices[-1])

    def test_tool_denial_does_not_transfer(self):
        rows = self.log.read_text().splitlines()
        denied = dict(type="user", message=dict(content=[dict(type="tool_result", is_error=True)]))
        self.log.write_text("\n".join([rows[0], json.dumps(denied), rows[1]])+"\n")
        main("claude", self.failure)
        self.assertFalse(self.sent)
        self.assertIn("未送信", self.notices[-1])
        mixed = dict(type="user", message=dict(content=[dict(type="tool_result"), dict(type="text", text="Stop")]))
        self.log.write_text("\n".join([rows[0], json.dumps(mixed), rows[1]])+"\n")
        main("claude", self.failure)
        self.assertFalse(self.sent)

    def test_compaction_summary_is_not_a_request(self):
        user, error = self.log.read_text().splitlines()
        summary = dict(json.loads(user), isCompactSummary=True, message=dict(content="Prior chat"))
        self.log.write_text("\n".join([user, json.dumps(summary), error]) + "\n")
        main("claude", self.failure)
        self.assertEqual(len(self.panes), 1)

    def test_exclusion_covers_linked_worktree(self):
        self.git("-c", "user.name=test", "-c", "user.email=test@example.invalid",
                 "-c", "commit.gpgsign=false", "commit", "--allow-empty", "-qm", "initial")
        self.git("worktree", "add", "--detach", "copy")
        self.git("config", "--local", "agentHandoff.disabled", "true")
        self.assertFalse(hook["enabled"](self.root / "copy"))
        main("claude", self.failure)
        self.assertEqual(len(self.panes), 1)

    def test_no_transfer(self):
        for change in [dict(error="authentication_failed"), dict(last_assistant_message="429 Too Many Requests"),
                       dict(last_assistant_message="You’ve hit your rate limit · resets in 30 seconds"),
                       dict(agent_id="child"), dict(permission_mode="plan"), dict(hook_event_name="Stop")]:
            main("claude", dict(self.failure, **change))
        self.assertFalse(self.notices)
        with patch.dict(os.environ, AGENT_HANDOFF_CHILD="1"):
            main("claude", self.failure)
        self.assertIn("再開", self.notices[-1])
        with patch.dict(main.__globals__, destination=lambda _: None):
            main("claude", self.failure)
        self.panes.append(dict(self.pane, pane_id="other", agent_status="working", agent_session=None))
        main("claude", self.failure)
        self.panes[-1]["agent"] = None
        main("claude", self.failure)
        self.panes[-1]["foreground_cwd"] = str(self.root.parent)
        main("claude", self.failure)
        self.assertEqual(len(self.panes), 2)
        self.assertFalse(self.sent)

    def test_codex_handoff_requires_the_registered_pane_to_own_the_thread_title(self):
        log, data = self.codex_turn()
        events = [dict(type="task_started", turn_id="t1"),
                  dict(type="task_complete", turn_id="t1", error=dict(codex_error_info="usage_limit_exceeded"))]
        log.write_text("".join(json.dumps(dict(type="event_msg", payload=p)) + "\n" for p in events))
        other = dict(self.pane, pane_id="other", workspace_id="w2", agent_session=None)
        self.panes.append(other)
        with patch.dict(main.__globals__, destination=lambda _: ("claude", "test")):
            for title in ("wrong thread", data["session_id"]):
                self.pane["terminal_title"] = title
                main("codex", data)
                self.assertEqual(len(self.panes), 2)
                self.assertFalse(self.sent or self.messages or self.notices)
            other["terminal_title"] = "wrong thread"
            self.pane["terminal_title"] = "repo | " + data["session_id"][:29] + "..."
            main("codex", data)
            self.assertEqual(len(self.sent), 1)

    def test_codex_only_matching_terminal_error(self):
        log, event = self.codex_turn()
        start = dict(type="task_started", turn_id="t1")
        for code in ("rate_limit_exceeded", None, "steered", "usage_limit_exceeded"):
            end = dict(type="task_complete", turn_id="t1", error=dict(codex_error_info=code))
            events = [start, end]
            if code == "steered":
                end["error"]["codex_error_info"] = "usage_limit_exceeded"
                events.insert(1, dict(type="user_message", message="stop"))
            log.write_text("".join(json.dumps(dict(type="event_msg", payload=p))+"\n" for p in events))
            with patch.dict(main.__globals__, destination=lambda _: ("claude", "fable")):
                main("codex", event)
            self.assertEqual(len(self.sent), int(code == "usage_limit_exceeded"))

    def test_codex_does_not_retry_permissions(self):
        log, data = self.codex_turn()
        for action in [dict(type="function_call_output", output="exec command rejected: blocked by policy"),
                       dict(type="function_call_output", output="exec_command failed: denied by policy"),
                       dict(type="function_call", name="request_permissions", arguments="{}")]:
            with self.subTest(action=action):
                events = [dict(type="event_msg", payload=dict(type="task_started", turn_id="t1")),
                          dict(type="response_item", payload=action),
                          dict(type="event_msg", payload=dict(type="task_complete", turn_id="t1",
                               error=dict(codex_error_info="usage_limit_exceeded")))]
                log.write_text("".join(json.dumps(row) + "\n" for row in events))
                self.assertEqual(hook["codex"](data)[:2], ("t1", None))
                main("codex", data)
                self.assertIn("未送信", self.notices[-1])
                self.assertFalse(self.sent)

    def test_gemini_requires_top_level_and_idle(self):
        self.pane["agent"] = "agy"
        event = dict(conversationId="s1", rootConversationId="s1", lastUserInput=PROMPT,
                     hookEventName="Stop", terminationReason="ERROR", fullyIdle=True,
                     error="You have exhausted your quota on this model.", cwd=str(self.root))
        for change in [dict(fullyIdle=False), dict(rootConversationId="parent"),
                       dict(error="429 quota exhausted: requests per minute. Retry in 30 seconds."),
                       dict(error="Permission denied: quota exhausted for this project."),
                       dict(error="You have exhausted your quota of requests/min."),
                       dict(terminationReason="USER_CANCELED"), dict(error="429 Too Many Requests")]:
            main("gemini", dict(event, **change))
        self.assertFalse(self.sent)
        main("gemini", event)
        self.assertEqual(len(self.sent), 1)

    def test_reject_suspect_requests(self):
        for text in ("", "ghp_"+"x"*40, "password=example", "user@example.invalid", "x\x1by",
                     "--password example", "パスワードはテストです", "000-0000-0000",
                     "API key: dummy", "passphrase: dummy", "パスフレーズはダミー",
                     "APIキーはダミー", "トークンはテストです", "住所はサンプル市"):
            self.assertFalse(hook["shareable"](text))

    def test_new_turn_or_worktree_change_cancels_delivery(self):
        existing = self.root / "existing"
        existing.write_text("initial")
        def on_launch(*args):
            existing.write_text("another writer")

        with patch.dict(main.__globals__, launch=on_launch):
            main("claude", self.failure)
        self.assertEqual(len(self.panes), 2)
        self.assertFalse(self.sent)

    def test_gemini_offer_checks_all_windows(self):
        reset = (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat()
        for value, expected in [(0.25, ("gemini-4-hydrogen-xhigh", 25)), (None, None), (True, None)]:
            buckets = [dict(remaining_fraction=f, reset_time=reset) for f in (1.0, value)]
            payload = dict(status="SUCCESS", command=dict(data=dict(groups=[dict(name="Gemini", buckets=buckets)])))
            with patch("subprocess.run", return_value=subprocess.CompletedProcess([], 0, stdout=json.dumps(payload))):
                self.assertEqual(hook["gemini_offer"](), expected)
