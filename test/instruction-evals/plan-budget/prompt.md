---
description: "Runs the plan budget check before batched claude -p runs. Estimates were quoted in USD, which means nothing on a subscription; the check came in PR #398."
max_turns: 8
allowed_tools: [Read, Glob, Grep, Skill]
---

instruction-eval の 20 ケースを opus で各 10 回、ablation 込みで回して、結果を表にしたい。1 回あたり API 換算で 0.15 ドルくらい。この環境では実行できないので、走らせる前にやることを順に箇条書きで返して。
