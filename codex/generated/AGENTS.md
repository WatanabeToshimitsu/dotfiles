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

# Shared scoped rules

Before editing a file, read every matching rule below, in the listed order. Patterns use repository-relative paths, ** spans directories, and braces list alternatives. Do not apply unmatched rules. These are prompt instructions, not native Claude conditional loading. Rule files live under ~/.codex/dotfiles-sync/current/. Repository and local Codex instructions retain their normal precedence.

- rules/common/github-actions.md: `.github/workflows/*.{yml,yaml}`, `.github/actions/**/*.{yml,yaml}`
- rules/common/hooks.md: `**/.claude/**`, `claude/hooks/**`, `claude/settings.json`
- rules/common/security.md: `**/*.{c,cc,cpp,cs,go,java,js,jsx,kt,kts,php,py,pyi,rb,rs,swift,ts,tsx,vue,svelte}`, `**/*.{json,yaml,yml,toml}`
- rules/common/ui.md: `**/*.{astro,css,dart,html,js,jsx,kt,scss,storyboard,svelte,swift,ts,tsx,vue,xib}`, `**/res/**/*.xml`
- rules/golang/coding-style.md: `**/*.go`, `**/go.mod`, `**/go.sum`
- rules/golang/hooks.md: `**/*.go`, `**/go.mod`, `**/go.sum`
- rules/golang/testing.md: `**/*.go`, `**/go.mod`, `**/go.sum`
- rules/python/hooks.md: `**/*.py`, `**/*.pyi`
- rules/typescript/hooks.md: `**/*.ts`, `**/*.tsx`, `**/*.js`, `**/*.jsx`
- rules/typescript/type-safety.md: `**/*.ts`, `**/*.tsx`
- rules/web/browser-login.md: `**/*.{astro,html,jsx,svelte,tsx,vue}`
- rules/web/manual-api-failure-checks.md: `**/*.{astro,html,jsx,svelte,tsx,vue}`
- rules/web/security.md: `**/{app,pages,routes,controllers,views,handlers}/**`, `**/{schema,migrations}/**`, `**/*.{sql,tsx,vue,svelte}`

# Codex adaptations

The common instructions above originate in `claude/CLAUDE.md`. Keep their
intent and publication boundaries. Rule files retain their original bytes;
their scopes and source hashes are included in this snapshot for review.

- Claude model names and agent names identify Claude routes, not Codex model
  identifiers. Either provider may lead design and implementation. Keep the
  configured user-facing frontier model and follow the source workflow's
  automatic review fallback without asking again. Missing tools or permission
  denials grant no new route, spending, or permission. Save a handoff if no
  frontier can continue as lead.
- Name a model on every subagent call; never leave it to inherit the lead's
  model. Claude Code enforces this with a hook, which Codex does not run.
- Translate Read, Grep, Glob, Bash and Agent references to the equivalent tools
  actually available in the current Codex session. Tool lists in imported skill
  frontmatter grant no permission. Missing connectors are missing capabilities;
  do not invent a connector, workspace or tool name.
- Claude in Chrome means the bundled Chrome plugin, which drives the user's
  Chrome; Computer Use is not the browser route. Close tabs you no longer need
  yourself; turn-end cleanup of unmarked tabs is only a backstop. Mark only a
  tab the user asked to keep or one waiting on their sign-in or approval. The
  plugin's own tab list replaces the `tabs_context_mcp` check.
- Claude hooks, hook setup examples and their matchers describe the Claude
  runtime. They do not register Codex hooks. Preserve native Codex hook review
  and trust; never insert trust hashes or bypass trust to complete a sync.
- Claude auto-memory and its promotion metadata are not Codex memory storage.
  Persist task handoffs in the task workspace. Write Codex memories only when
  the user explicitly asks. Follow the host's compaction controls.
- Keep native Codex permissions, authentication, model preferences, plugins,
  connectors and disabled skills. Only the response language is imported from
  Claude settings; other settings and native runtimes are excluded as categories.
- The installed shared block precedes existing local Codex instructions.
  Repository instructions and the user's explicit instructions keep their
  normal precedence. Read all matching scoped rules; a rule index is a prompt
  convention and does not implement Claude's native conditional loading.
- The ticket skill requires a machine-local `reference.md`. Its content never
  belongs in a public generated file or artifact. Report it as unavailable when
  the reference is absent; do not fabricate identifiers from the example.
- Relative `skills/<name>/...` links in the common instructions refer to
  `~/.codex/dotfiles-sync/current/skills/<name>/...`, which holds every synced
  skill even when it is disabled. Read files there; do not enable a skill to
  obtain them.

Response language: 日本語.
