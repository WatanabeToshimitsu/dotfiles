#!/usr/bin/env python3
"""Stop hook: push back once on a reply that reports unchecked work without a reason.

A note such as 「テストは走らせていません」 often names a check one command would
settle. The hook blocks the first stop of a turn whose final reply carries such a
note, unless the same sentence names a concrete blocker such as a missing
permission or a user's instruction. The agent then appends, for each note, either
the check's result or a one-line reason. Code, quotes, block quotes, table rows
and URLs are ignored, so state names and examples pass.

Try it: echo '{"last_assistant_message": "..."}' | python3 unchecked-report-guard.py
"""

import json
import re
import sys

IGNORED = re.compile(
    r"```.*?```|~~~.*?~~~|`[^`\n]*`|「[^」]*」|^[ \t]*(?:>|\|)[^\n]*$|https?://[^\s)）」>\]。、]+",
    re.S | re.M,
)
NOTE = re.compile(
    r"(?:確かめ|(?:確認|検証|テスト)(?:[はもを]|まで)?(?:し|でき)|試し|読ん|走らせ|動かし|回し|実行し|測っ|調べ|見)"
    r"[てで][はも]?(?:い(?:ない|ません)|おり(?:ません)|おらず)(?!でした|かった|なら|場合|とき|限り)"
    r"|未(?:確認|検証)(?:です|のまま)?(?=\s*(?:[。.)）:：]|$))",
    re.M,
)
# A blocker the agent cannot lift itself. Effort words such as 時間 stay out on purpose.
CANNOT = (
    r"(?:権限|認証|ログイン|接続|アクセス|閲覧|起動|取得)(?:が|は|も)?(?:な[くい]|でき(?:ず|ない|ません))"
    r"|届か(?:ず|ない)|禁止さ?れ|禁じ"
)
BLOCKER = re.compile(
    CANNOT + r"|(?:指示|範囲外|課金|有料|本番|手元にな|存在しな)[^。\n]{0,20}(?:ため|ので|から)"
    # The one-line form the block reason asks for: 「<対象> は未確認: <理由>」.
    r"|未(?:確認|検証)[:：][^。\n]*?(?:" + CANNOT + r"|指示|範囲外|課金|有料|本番|マージ後|手元にな|存在しな)"
)
# 「1 回しか」 limits a check that ran; 「誰も見ていない」 and 「状態は未確認」 describe things, not the agent's checks.
NOT_A_REPORT = re.compile(r"しか(?![しも])|誰も見|(?:状態|ステータス)(?:は|が)?未")

REASON = """この返信に、確かめていないことの報告があります。
{quoted}
それぞれについて、次のどちらかだけを追記してください。すでに届いた本文は再掲しません。
1. いま手元の道具で確かめられるなら、確かめて結果だけを書く。走らせて失敗したら、失敗のまま書く。
2. 確かめられない、または確かめてはいけないなら、「<対象> は未確認: <理由>」の形で 1 行だけ書く。
納得できる理由の例: 閲覧する権限がない。ホストに接続できない。利用者が実行するなと指示した。実行すると本番や課金に触れる。マージ後にしか観測できない。
納得できない理由の例: 時間がかかる。頼まれていない。おそらく問題ない。あとで確認する。コマンド 1 つやファイル 1 つで済むことは 1 を選ぶ。
注記を言い換えて残さないこと。走らせていない確認を、通ったと書かないこと。
引用した文が報告ではなく、状態名や仕様の説明なら、ツールを使わずに「該当なし」とだけ書く。
締めの行だけを求める差し戻しが同時に来ても、先にこの確認をして、追記の最後に返信の決まりどおりの締めの行を付けること。"""


def unchecked_notes(text):
    notes = []
    for sentence in re.split(r"(?<=[。\n])", IGNORED.sub("", text)):
        start, reported = 0, False
        for match in NOTE.finditer(sentence):
            clause = max(start, sentence.rfind("、", 0, match.start()) + 1)
            reported = reported or not NOT_A_REPORT.search(sentence[clause : match.end()])
            start = match.end()
        if reported and not BLOCKER.search(sentence):
            notes.append(sentence.strip().lstrip("-* ").strip()[:120])
    return notes


def main():
    try:
        data = json.load(sys.stdin)
    except (ValueError, RecursionError):
        return
    if not isinstance(data, dict) or data.get("stop_hook_active"):
        return
    message = data.get("last_assistant_message")
    notes = unchecked_notes(message) if isinstance(message, str) else []
    if notes:
        quoted = "\n".join("- " + note for note in notes[:5])
        print(json.dumps({"decision": "block", "reason": REASON.format(quoted=quoted)}))


if __name__ == "__main__":
    main()
