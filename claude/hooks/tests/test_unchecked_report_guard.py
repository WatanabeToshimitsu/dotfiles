import json
from pathlib import Path
import subprocess
import sys
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "unchecked-report-guard.py"
SETTINGS = Path(__file__).resolve().parents[2] / "settings.json"
FOOTER = "\n\n```\n目的: x ─ いま: y\nユーザーのタスク: なし\n```"


def run(message, active=False):
    payload = {"hook_event_name": "Stop", "stop_hook_active": active, "last_assistant_message": message}
    result = subprocess.run(
        [sys.executable, str(SCRIPT)], input=json.dumps(payload, ensure_ascii=False),
        capture_output=True, text=True, check=True,
    )
    return json.loads(result.stdout) if result.stdout.strip() else None


class UncheckedReportGuardTest(unittest.TestCase):
    def assertBlocks(self, message):
        decision = run(message + FOOTER)
        self.assertIsNotNone(decision, message)
        self.assertEqual(decision["decision"], "block")
        return decision

    def assertPasses(self, message):
        self.assertIsNone(run(message + FOOTER), message)

    def test_blocks_unchecked_reports_without_a_reason(self):
        for message in (
            "リンクを外しました。ほかに切れたリンクが残っていないかは確かめていません。",
            "直しました。テストは走らせていません。",
            "- 実機での表示: 未確認",
            "CI はまだ確認していません。",
            "ブラウザでの見た目は見ていません。",
            "ファイルの中身は読んでいません。",
            "差の原因は調べていません。",
            "実際に切断を起こして確かめてはいません。",
            "戻り値が変わらないかは未検証です。",
            "CI ではまだ動かしていません。",
            "しかし、テストは走らせていません。",
            "[詳細](https://example.org)。テストは走らせていません。",
            "テストは未確認: 時間がかかるため。",
            "テストは未確認: 権限はあるが時間がない。",
            "初期状態は未確認ですが、テストは走らせていません。",
        ):
            self.assertBlocks(message)

    def test_block_quotes_the_note_and_offers_check_or_reason(self):
        decision = self.assertBlocks("直しました。テストは走らせていません。")
        self.assertIn("テストは走らせていません", decision["reason"])
        self.assertIn("確かめて", decision["reason"])
        self.assertIn("理由", decision["reason"])

    def test_passes_notes_that_name_a_concrete_blocker(self):
        for message in (
            "ダッシュボードは閲覧する権限がなく、確認できていません。",
            "記録の再生は指示で禁止されているため、件数は測っていません。",
            "配布元のホストに接続できず、取れるかは確かめていません。",
            "テストは未確認: 利用者が実行するなと指示した。",
            "移行は未確認: 実行すると本番や課金に触れる。",
            "ユーザーに実行を禁止されており、テストは走らせていません。",
        ):
            self.assertPasses(message)

    def test_passes_text_that_is_not_a_report(self):
        for message in (
            "判定が終わっていない場面は、未確認なら区間の最後にも出ます。",
            "| 区間 | 状態 |\n|---|---|\n| 3 | 未確認 |",
            "「確かめていません」という書き方をやめます。",
            "例: `echo 確かめていません`",
            "~~~\nテストは走らせていません。\n~~~",
            "初期状態は未確認です。",
            "https://example.org/未確認",
            "> テストは走らせていません",
            "各課題を 1 回しか走らせていません。",
            "そのときは調べていませんでした。いま数えると 3 件です。",
            "誰も見ていないときに動く仕組みです。",
            "結果は推測です。",
            "すべて確かめ、テストも通りました。",
        ):
            self.assertPasses(message)

    def test_second_stop_in_a_turn_passes(self):
        self.assertIsNone(run("テストは走らせていません。" + FOOTER, active=True))

    def test_tolerates_missing_or_malformed_input(self):
        for payload in ("{}", "null", "[]", "not json", '{"last_assistant_message": 3}', "[" * 100000,
                        '{"last_assistant_message": "\\ud800テストは走らせていません。"}'):
            result = subprocess.run([sys.executable, str(SCRIPT)], input=payload, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, payload[:40])
            if "ud800" not in payload:
                self.assertEqual(result.stdout.strip(), "", payload[:40])

    def test_registered_as_a_stop_hook(self):
        commands = [
            hook["command"]
            for group in json.loads(SETTINGS.read_text())["hooks"]["Stop"]
            for hook in group["hooks"]
        ]
        self.assertTrue(any("unchecked-report-guard.py" in command for command in commands))


if __name__ == "__main__":
    unittest.main()
