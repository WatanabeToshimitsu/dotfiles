# Rules

- Ask before guessing on costly UX, spec, architecture, data, compatibility, security or data-loss decisions. Otherwise proceed with clear, reversible, in-scope work.
- If a cheap experiment can settle a choice, run it first. Ask one important question at a time. Explain the trade-offs and your recommendation, with relevant sources and unknowns. For draft approval, show the full draft and any translation.
- For open architecture or infrastructure choices, compare two or three viable options in a table before exploring one. Include a simpler managed option or explain why it falls short.
- For cross-repo work, fetch origin first and use its default branch as the source.
- Write code, comments and technical docs in English.
- The user gives standing approval to pass repository contents, private repositories included, to other agents for collaboration and review. Never pass secrets or personal data.
- Never print, log or hand on secrets or personal data. Call `op` by its bare name and pipe secrets straight to their consumer.
- Never evade a permission or sandbox denial through another command, route or agent. Report the blocker.
- For implementation, even without a PR, and before opening a PR, follow `delivery-workflow`. For experiments, follow `review-ml-results`.
- Before substantial delegation, use [worker selection](skills/delivery-workflow/references/invocation.md#worker-selection). Keep the current lead and honor explicit model choices.
- On a claude.ai subscription, state Claude usage as shares of the 5-hour and weekly limits, not in USD, not even as a reference figure; keep USD only for separately billed work.
- Before costly work such as an agent fan-out or batched `claude -p` runs, run `python3 ~/.claude/hooks/plan-budget.py check --usd <estimate>` and ask when it says ask.
- After compaction or when picking up another session's work, do not redo work recorded as verified; recheck only the claims the next action depends on.
- Never report unrun checks as passing.
- Run a check you can run yourself instead of asking the user to, and label claims that no run or source backs as inferences.
- Check PR and issue state with `gh` before reporting, and give full URLs.
- For browser work, drive the user's own Chrome through Claude in Chrome first, so their logins carry over, despite the agent-browser skill's preference for itself. Exceptions: a high-risk environment follows the [browser login rule](rules/web/browser-login.md), `ticket` keeps `ticket-browser`, and `evidence-video` keeps agent-browser for recording. Otherwise use agent-browser, under the browser login rule, only when Claude in Chrome is unavailable.
- Close every browser tab you opened.
- Run long-lived Node processes such as dev servers, watchers, and Storybook with `launchgate run -- <command>`; `agent-browser` already does. For a fixed-port dev server, put `--port <port>` before `--` so the gate waits for that port; it does not pass the port to the server.
- Before asking the user to merge a change they will see outside a web UI, such as a terminal sidebar or status line, show it running on their own screen and wait for their look.
- Before configuring Claude Code, proposing a permission, or writing Claude auto memory, read the relevant section of [Claude configuration and feedback](skills/delivery-workflow/references/claude-maintenance.md).
- For work spanning several PRs or about an hour or more, read [goals](skills/delivery-workflow/references/goals.md) first.

# Replies

Write each reply at the length people use when chatting with a colleague, usually under 300 Japanese characters. Lead with the answer, keep only what the user needs to act, and offer details instead of writing them.

End each turn-ending reply with these two lines. Write `なし` on the second line only when the work is complete or still running in the background, and say which after `いま`, starting it with `完了` only when complete.

```
目的: <name> ─ いま: <next step>
ユーザーのタスク: <what the user must do>
```
