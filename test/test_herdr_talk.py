import importlib.machinery
import importlib.util
import unittest
from pathlib import Path
from unittest.mock import patch


script = Path(__file__).resolve().parents[1] / ".shell-utils/herdr-talk"
loader = importlib.machinery.SourceFileLoader("talk", str(script))
talk = importlib.util.module_from_spec(importlib.util.spec_from_loader("talk", loader))
loader.exec_module(talk)


def agent(n, kind="claude"):
    return dict(pane_id=f"w1:p{n}", terminal_id=f"terminal{n}", agent=kind,
                agent_session=dict(agent=kind, kind="id", value=f"s{n}"),
                tokens=dict(goal=f"Goal {n}", task=f"Question {n}", task2="?"),
                agent_status="idle", state_change_seq=4, revision=9)


class Conversation(unittest.TestCase):
    def setUp(self):
        self.a, self.b = agent(1), agent(2, "codex")
        self.agents = [self.a, self.b]
        self.sent = []
        self.screen = "❯\n───────\n  ? for shortcuts"
        self.spoken = []
        self.hub = talk.Hub()
        for name, fake in [("rpc", self.rpc), ("say", self.spoken.append)]:
            p = patch.object(talk, name, fake)
            p.start()
            self.addCleanup(p.stop)

    def rpc(self, method, **params):
        if method == "agent.list":
            return {"agents": self.agents}
        if method == "agent.read":
            return {"read": {"text": self.screen}}
        self.assertEqual(method, "agent.prompt")
        self.sent.append(params)
        return {"type": "agent_prompted"}

    def step(self, *answers):
        with patch.object(talk, "listen", side_effect=answers):
            self.hub.step()

    def test_defer_and_confirm_only_the_second_question(self):
        self.step("あとで。")
        self.assertNotIn("Question", "".join(self.spoken))
        self.screen = "›\n───────\n  model · 100% left"
        self.step("どうぞ", "二番でお願いします。", "送信。")
        self.assertIn("Question 2?", "".join(self.spoken))
        self.assertIn("二番でお願いします", self.spoken[-2])
        self.assertEqual(self.sent, [dict(target="w1:p2", text="二番でお願いします。")])
        self.step()
        self.assertEqual(len(self.sent), 1)

    def test_silence_then_retry_and_mute(self):
        with patch.object(talk.time, "monotonic", return_value=0):
            self.step("")
            self.step()
            self.assertEqual(len(self.spoken), 1)
        with patch.object(talk.time, "monotonic", return_value=120):
            self.step("この人は外して")
            self.step("次の人")
        self.assertEqual(self.sent, [])
        self.assertNotIn("Question", "".join(self.spoken))

    def test_keyboard_answer_session_replacement_or_new_turn_voids_confirmation(self):
        for change in (dict(tokens={}), dict(agent_status="blocked"),
                       dict(terminal_id="other"), dict(state_change_seq=5),
                       dict(agent_session=agent(3)["agent_session"])):
            with self.subTest(change=change):
                self.interrupt_confirmation(change)
        self.assertEqual(self.sent, [])

    def interrupt_confirmation(self, change):
        self.agents = [agent(1)]

        def interrupt():
            yield "どうぞ"
            yield "続けて"
            self.agents[0].update(change)
            yield "送信"

        with patch.object(talk, "listen", side_effect=interrupt()):
            talk.Hub().step()

    def test_no_implicit_approval_or_ambiguous_target(self):
        self.step("どうぞ", "続けて", "送信しないで")
        self.agents = [self.a, dict(self.a, pane_id="w1:p3")]
        talk.Hub().step()
        self.assertEqual(self.sent, [])

    def test_voice_follow_up_does_not_read_unrelated_completions(self):
        self.agents = [self.a]
        self.step("どうぞ", "詳しく教えて", "送信")
        self.a.update(agent_status="working", state_change_seq=5)
        self.step()
        self.a.update(agent_status="done", tokens=dict(goal="Goal 1", now="詳しい説明"), state_change_seq=6)
        self.b["tokens"] = dict(goal="Goal 2", now="Unrelated")
        self.agents.append(self.b)
        self.step("どうぞ", "終わり")
        self.step()
        self.assertIn("詳しい説明", "".join(self.spoken))
        self.assertNotIn("Unrelated", "".join(self.spoken))
        self.assertEqual(len(self.sent), 1)

    def test_manual_choice_and_dim_codex_placeholder(self):
        self.a["tokens"] = {}
        self.b["tokens"] = {}
        self.screen = "\x1b[1m›\x1b[0m \x1b[0m\x1b[2mAsk Codex to do anything\x1b[0m\n\x1b[38;2;128;128;128m─────\x1b[0m\n  ? for shortcuts"
        with patch.object(talk, "listen", side_effect=["2番", "テストして", "送信"]):
            self.hub.step(manual=True)
        self.assertEqual(self.sent, [dict(target="w1:p2", text="テストして")])

    def test_defer_follows_session_across_pane_moves(self):
        self.agents = [self.a]
        self.step("あとで")
        self.a.update(pane_id="w2:p1", interactive_ready=False)
        self.step()
        self.a.update(interactive_ready=True)
        self.step()
        self.assertEqual(len(self.spoken), 1)

    def test_new_dialog_after_readback_cancels_send(self):
        def interrupted():
            yield "どうぞ"
            yield "続けて"
            self.screen = "New output\n" + self.screen
            yield "送信"

        with patch.object(talk, "listen", side_effect=interrupted()):
            self.hub.step()
        self.assertEqual(self.sent, [])

    def test_blocked_dialog_is_notification_only(self):
        self.a.update(agent_status="blocked", tokens={})
        self.step("どうぞ")
        self.assertIn("画面", self.spoken[-1])
        self.assertEqual(self.sent, [])

    def test_codex_multiline_draft_is_not_a_placeholder(self):
        self.agents = [self.b]
        self.screen = "›\n\nleft to type"
        self.step("どうぞ", "続けて", "送信")
        self.assertEqual(self.sent, [])

    def test_draft_or_unrecognized_dialog_is_not_a_prompt(self):
        for screen in ("❯ unfinished\n────", "❯\n────\nApprove? [y/n]",
                       "❯\n────\nApprove? [y / n]", "❯\nsecond line\n────"):
            with self.subTest(screen=screen):
                self.screen = screen
                self.hub = talk.Hub()
                self.step("どうぞ", "続けて", "送信")
        self.assertEqual(self.sent, [])


if __name__ == "__main__":
    unittest.main()
