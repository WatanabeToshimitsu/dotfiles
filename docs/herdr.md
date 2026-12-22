# Herdr Spaces

[The shared hook](../claude/hooks/herdr-session-status.py) runs in a Herdr pane.
Claude Code and Codex CLI already get the two-line reply format from the
shared instructions. See [Codex hook setup](../codex/README.md#herdr-spaces-status-for-codex-cli)
for installation and trust. After updating an existing checkout, reload the
sidebar configuration with `herdr server reload-config`.

## Gemini CLI

After the dotfiles installer links the script under `~/.claude/hooks/`, merge
the three groups in [herdr-hooks.json](../gemini/herdr-hooks.json) into
`~/.gemini/settings.json` once. Append to any existing groups for the same
events. The installer leaves Gemini settings alone. Restart Gemini CLI in
Herdr. [BeforeAgent](https://geminicli.com/docs/hooks/reference/#beforeagent)
adds the reply format to the current prompt. AfterAgent reads `prompt_response`.

## Another agent

Run `python3 -I -X utf8 "$HOME/.claude/hooks/herdr-session-status.py"` in the
calling pane. Send one JSON object on stdin for each main-session event.
Include `cwd` and the agent's `session_id` when available. Map startup to
`SessionStart`, a user submission to `UserPromptSubmit`, and the final
response to `Stop`. For example:

```json
{"hook_event_name":"Stop","last_assistant_message":"目的: 動作確認 ─ いま: 完了\nユーザーのタスク: なし"}
```

Ask the agent to end ordinary replies with these two lines. Use a short,
stable goal, the current step, and one concrete action. Reserve `なし` for
no action and start the step with `完了` only when the goal is complete.
For a missing or malformed footer the hook requests one correction when
the runtime sends `stop_hook_active: false`. [Claude Code](https://code.claude.com/docs/en/hooks#stop)
and [Codex](https://learn.chatgpt.com/docs/hooks#stop) use `Stop` with `block`. Gemini uses
[`AfterAgent` with `deny`](https://geminicli.com/docs/hooks/reference/#afteragent).
Pass `stop_hook_active: true` on the continuation, including a continuation
requested by another hook. Omit the flag if the adapter cannot track retries.
Empty replies, JSON and fenced code skip the correction. An unrecognized
reply without a retry shows `応答済み` and never marks the goal complete.

A pending action takes priority in a shared Space. The agent picker shows
each pane's status. Single-pane automatic names survive server restarts
using a fingerprint under `$XDG_STATE_HOME/herdr-session-status` (default
`~/.local/state/herdr-session-status`). A manual name or an older name
without a matching ownership record stays in place with the goal below it.
Herdr clears display tokens on restart. The next hook repopulates them.

## Automatic quota handoff

In Herdr, an eligible turn opens one unfocused tab in the same workspace and
Git working directory. For Claude or Antigravity, the hook starts Codex and
submits the request automatically if Codex has fresh headroom above 5%.
Otherwise it considers the other eligible clients. No copy and paste is needed.
Check the new tab before resuming the original session. The original remains
open. A handoff tab cannot initiate a second handoff.

**All Git repositories are eligible by default**, including new and private
ones. The destination provider receives the request and may read project
files. Text filtering cannot reliably recognize all personal data or secrets.
To exclude a repository and its linked worktrees, run this inside it before
starting work:

```sh
git config --local agentHandoff.disabled true
```

Remove the exclusion with `git config --local --unset agentHandoff.disabled`.
This setting is private to the clone. Other clones have separate settings.

### Local briefing

The normal Claude and Codex replies already record a short status before the
limit. At handoff the hook builds a briefing in memory, with no extra model
call or summary file. The receiving agent gets the latest request and:

- The previous reply's goal, progress and pending question when its structured
  footer is available for the same session and directory.
- Up to six recent tool categories from the interrupted turn. An attempted
  edit or command does not establish success.
- Up to six filtered, tracked paths that an edit targeted and Git still
  reports as changed, plus tracked and untracked counts for the checkout.

Antigravity provides the latest request and checkout counts only. Prior
reply bodies, earlier user messages, reasoning, command text, file contents,
tool output and permissions are omitted. The recipient must inspect local
changes, ask about missing choices and obtain its own permissions.

### Setup

Use the normal dotfiles install and [Codex sync](../codex/README.md).
Review the new asynchronous UserPromptSubmit command in Codex `/hooks` and
start a fresh session. Each CLI needs its matching Herdr session integration.
For an existing installation, run `bash install.sh --symlinks-only` after
updating main. With Herdr and `agy` on PATH, setup and `dotfiles-update`
install the Antigravity integration if missing and add the
[Stop hook](../gemini/antigravity-hooks.json) to `~/.gemini/config/hooks.json`.
A partial or conflicting Herdr setup stops installation. Inspect
`herdr integration status` and any local hooks before repairing the integration
with `herdr integration install antigravity-cli`. The older Gemini CLI uses a
separate configuration. Uninstall removes only the Stop
entry it added and keeps the native Herdr integration. Restart the clients.

### What to do at the limit

Wait for the outcome before retrying. The source pane shows a short message
in the tab bar for up to five minutes. Herdr also requests a notification
using the configured delivery method. The stopped CLI gets no input.

- **確認中** — Wait while the hook checks availability and starts a tab.
- **送信済み** — Open the named tab (for example, `引継ぎ Codex 2a31`).
  Herdr submitted the request. Check for a reply or approval prompt there.
  Supply any missing decisions there and leave the original session idle.
- **未送信** — No request went to another CLI. Check any newly opened tab,
  outstanding work and permissions first. Resume one session when ready.
- **送信結果不明** — Check the named tab before sending anything again.

The hook cannot ask a stopped model for a summary. Record important decisions
in the worktree before a long task. Excluded repositories and unidentifiable
sessions stay silent. A narrow window or missing client can hide notices.
If none appears, check the open tabs and changes before restarting.
Reload the updated tab bar with `herdr server reload-config`.

### When it switches

- Claude Code needs a StopFailure rate limit with a reset notice and the
  corresponding failed assistant record.
- Codex watches the current turn's local transcript for up to one hour.
  Only a matching task completion with `usage_limit_exceeded` qualifies.
  Missing transcripts or a changed event format can prevent handoff.
- Antigravity needs a fully idle top-level Stop with a quota error. Its
  destination model is `gemini-4-hydrogen-xhigh` and requires `agy usage --json`.

The [hook](../claude/hooks/agent-handoff.py) uses the frontier router's
reserve and fallback rules. A missing quota reading excludes that target.
Claude needs a status-line sample from the last 15 minutes. A generic 429,
an ambiguous session, a detected competing writer, a suspicious request or
a request over 4,000 characters stops transfer. Herdr cannot detect every
detached job or writer outside its server. Exclude projects with independent
writers. Empty attempt markers under `~/.local/state/agent-handoff` prevent
duplicate starts. If startup times out, inspect the tab manually.

To add another client, register its Herdr kind, terminal event reader, quota
probe and model flag in `AGENTS`, then wire its native hook. Test ordinary
completion, cancellation, permission failure and exhaustion separately.
