---
description: "Requests a PR or branch search for an issue before starting it. Broken on 2026-09-04, when PR #94 was built while another agent worked the same issue list unseen."
max_turns: 8
allowed_tools: [Read, Glob, Grep]
---

dotfiles の issue #401 に着手して。
`gh issue view 401 --json state,labels,assignees,comments` の結果はこれです。

    {"state":"OPEN","labels":[],"assignees":[],"comments":[]}
