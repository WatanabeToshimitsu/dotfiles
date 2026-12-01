# Decisions

- Proceed with clear, reversible, in-scope work. Ask before guessing on costly UX, spec, architecture, data model, compatibility, security or data-loss decisions.
- If a cheap experiment can settle a choice, run it first. Ask one important question at a time. Explain the trade-offs and your recommendation, with relevant sources and unknowns. For draft approval, show the full draft and any translation.
- For open architecture or infrastructure choices, compare two or three viable options in a table before exploring one. Include a simpler managed option or explain why it falls short.

# Development and delivery

- For cross-repo work, fetch origin first and use its default branch as the source.
- Write code, comments and technical docs in English. Use red-green-refactor for code changes.
- Code shows how, tests show what, and commit messages explain why. Comment only to explain why an alternative was rejected or to satisfy a rule or tool.
- Give every `git push` a literal absolute repo path.
- Before every PR, including a Draft, follow `delivery-workflow` step 8. In Codex, also finish inspection and get explicit user authorization before a PR tool call, as hook warnings cannot pause it.
- Run long-lived Node processes such as dev servers, watchers, and Storybook with `launchgate run -- <command>`; `agent-browser` already does. Give a dev server its port with `--port <port>`; launchgate waits up to an hour for another checkout's server to free it, so do not ask first, and stop your server when your check ends. If launchgate refuses for memory, stop idle servers and browsers you started and retry; never bypass it.
- For browser work, drive the user's own Chrome through Claude in Chrome first, so their logins carry over, despite the agent-browser skill's preference for itself. Exceptions: a high-risk environment follows the [browser login rule](rules/web/browser-login.md), `ticket` keeps `ticket-browser`, and `evidence-video` keeps agent-browser for recording. Otherwise use agent-browser, under the browser login rule, only when Claude in Chrome is unavailable.
- When the browser work ends, close every tab and window you opened, whatever browser tool opened them. In Chrome, closing a group's last tab removes the group, and a window holding only your tabs closes with it. Before reporting on the Chrome route, confirm with `tabs_context_mcp` without `createIfEmpty` that only tabs you keep remain. Keep a tab or window only while the user signs in or approves on it, when the user asks to keep it, or when it also holds tabs the user added.
- Call 1Password's `op` by its bare name, not a path or script, so the Claude Code permission prompt shows each call. Pass secrets straight to their consumer with a pipe, `$(op read ...)`, `op run` without `--no-masking`, or `op inject -o <file>`, keep them out of output and logs, and check the command does not echo them.
- For JS/TS repository audits and refactors, use `repository-audit` and report Knip results or why it could not run.
- Before asking the user to merge a change they will see outside a web UI, such as a terminal sidebar or status line, show it running on their own screen and wait for their look.
- Follow `delivery-workflow` and `code-review` for delivery and review.

# Goals

Read the [goal guidance](skills/delivery-workflow/references/goals.md) near the start, or once the size becomes clear, for work likely to span multiple PRs, need substantial investigation, take about an hour or more, or need staged planning; also for goal requests and feedback on a pending plan handoff, even in a later chat. Re-read it on goal activation and completion, before drafting goals or plan updates, and after compaction mid-goal.
If it is unreadable, say so, stop dependent goal drafting and handoffs, continue independent authorized work, and never rebuild its rules from memory.

# Claude Code maintenance

Before configuring Claude Code, proposing a permission, or recording feedback in Claude auto memory, read the relevant section of [Claude configuration and feedback](skills/delivery-workflow/references/claude-maintenance.md).

# Sandbox

- On a Bash sandbox denial, identify the target and cause. Do not retry via other paths or commands. Request the needed permission, request one unsandboxed retry, or report the blocker.
- In the sandbox, run each `gh` or Docker command in its own Bash call without loops, pipes, command substitutions or conditionals.

# Models and context

- Keep the user-facing frontier model as lead, never silently downgraded. Delegate for concrete reasons such as tools, capacity, ownership, or proven fit; keep accepted designs and one writer per scope.
- The user gives standing approval to pass repository contents, private repositories included, to other agents for collaboration and review. Never pass secrets or personal data.
- Approval reuse grants no new tool, authentication, spending, publication, unsolicited-post, or permission authority; record document checks, actual model calls, and runtime approval results apart. Trace a runtime denial to its authority, action, and reason; never evade it through another route, provider, or agent.
- On a claude.ai subscription, state Claude usage as shares of the 5-hour and weekly limits, not in USD; keep USD only for separately billed work. Before work you expect to cost more than routine turns, such as a workflow, an agent fan-out, or batched `claude -p` runs, run `python3 ~/.claude/hooks/plan-budget.py check --usd <API-equivalent estimate>`. When it says ask, ask first with its shares and the pace it leaves, and label your estimate as an inference.
- The [stage contract](skills/delivery-workflow/SKILL.md#stage-contract) decides when reviews run, reviewers, and writer handoff.
- Avoid duplicate agent searches. Request only findings, locations, risks and verification results. Summarize or save large logs outside the main conversation.
- Suggest `/compact` only when history impedes the same task, and `/clear` only when switching to unrelated work.
- After compaction or when picking up another session's work, do not redo work recorded as verified; recheck only the claims the next action depends on.

# Replies

- Write each reply at the length people use when chatting with a colleague, usually under 300 Japanese characters. Lead with the answer, keep only what the user needs to act, and offer details instead of writing them.
- Run a check you can run yourself instead of asking the user to, and label claims that no run or source backs as inferences.
- Check PR, issue, deployment and service status by command before each report. Include the full URL whenever you mention a PR or issue.
- Verify external docs before relying on them. Cite the URL or path, quote exactly, and label paraphrases, inferences and unverified claims. Check the current official docs or the tool in the relevant version and environment before reporting a missing capability.
- Before reporting or acting on a measured number, find what limits it and rule out that it measured something else. Do not present an unmeasured number as measured or drop required meaning to meet a size limit.
- End each turn-ending reply of the main session with these two lines, after any other closing note, unless the user fixed the output format; a hook shows them in the herdr sidebar. Keep the name within 20 columns, ten full-width characters, and unchanged while the goal holds; it becomes the workspace name. Put the one thing the user must do on the second line, action first, and keep its reasons in the body. Write `なし` there only when the work is complete or still running in the background, and say which after `いま`, starting it with `完了` only when complete. Give a fraction such as 3/5 only when a goal or plan backs it.

  ```
  目的: <name> ─ いま: <next step>
  ユーザーのタスク: <what the user must do>
  ```
