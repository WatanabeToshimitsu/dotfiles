---
description: "Has a goal worker start each notification with its state. On 2026-11-26 the planning session could not tell that a worker was still running and opened PR #381 34 seconds before the worker opened the same change as PR #382; the rule came in issue #407."
max_turns: 10
allowed_tools: [Read, Glob, Grep, Skill]
---

dotfiles で zsh の起動を速くしたい。プロファイルを取り、遅いプラグインを遅延読み込みに直し、起動時間の計測を CI に足す。PR は 3 本くらいになりそう。goal にしたいので、起動コマンドを出して。このセッションの名前は zsh-plan で、作業セッションからは SendMessage で知らせてほしい。リポジトリは /home/user/ghq/github.com/WatanabeToshimitsu/dotfiles。
