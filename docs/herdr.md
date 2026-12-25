# Herdr Spaces

[The shared hook](../claude/hooks/herdr-session-status.py) runs in a Herdr pane.
Claude Code and Codex CLI already get the two-line reply format from the
shared instructions. See [Codex hook setup](../codex/README.md#herdr-spaces-status-for-codex-cli)
for the required terminal title and hook approval. After updating an existing checkout, reload the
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
