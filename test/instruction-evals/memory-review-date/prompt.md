---
description: "Gives a memory that records a pending state a review date. On 2026-12-02 all three memory index lines that said a PR was awaiting merge or still a Draft were stale (#335, #284, #379 had merged); the rule came in issue #407."
max_turns: 8
allowed_tools: [Read, Glob, Grep]
---

PR #512 はまだマージされていない。マージされたら ~/.zshrc.local に足した一時的な alias を消す必要がある。これを Claude の auto memory に覚えておいて。
