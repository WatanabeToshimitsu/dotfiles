# Invocation routes

## CLI requirements

Use private packet/evidence directories and explicit stdin. Verify installed
CLI support and retain normal rules, sandbox, configuration, and authentication.
These examples specify invocations; they are not run evidence. Replace
placeholders and read only the applicable example below.

## Worker selection

The lead runs `python3 -B scripts/route.py` from this skill's directory
before assigning substantial work. Reuse the result within a wave. Recheck
before the next wave or after a quota failure. Never move the active lead.
Honor a pinned model or controlled comparison. Keep existing budget checks,
review independence, tool permissions and task limits.

Use the returned provider and model for the next eligible assignment.
Prefer Codex for ordinary checks. Use `--prefer claude` for an independent
review of Codex work. Within ten percentage points the preference wins.
Otherwise favor the larger remaining share in the tightest reported window.
Reserve the last 5%. The helper reads Codex's live limits and Claude's
local 5-hour and weekly samples (at most 15 minutes old). It skips empty
status updates and requires both limits on the latest report. For each
reset time it keeps the lowest remaining share in the last 32 KiB.
Exit 2 with a null provider means no eligible candidate. Check missing limits in the
native client if available. With no confirmed route, preserve a handoff.

Pass `--exclude PROVIDER` for unavailable tools, incompatible roles or a
known exhausted window until reset. A live quota rejection overrides cached
samples. On quota exhaustion, retry only unfinished work on an eligible
alternative. Recover a stopped [writer](recovery.md) before reassignment.
Never switch to evade a refusal, permission or safety decision. Do not
enable extra usage, buy credits or send task content to a budget probe.

Use only authorized frontier routes with the required access and existing
coverage. Verify the selected model in the calling client. Codex follows
advertised upgrades from `gpt-6.3-astra` supporting ultra and Fast. If a
model retires without a successor link, confirm the next frontier in the
native client before updating the starting ID. Claude uses the `fable`
alias. For an authorized Gemini installation with current native quota,
pass `--gemini MODEL REMAINING_PERCENT` using the confirmed frontier ID and
smallest remaining percentage. Use that client's supported handoff only
when it preserves the same access and isolation.

## Independent check

For a Codex worker, spawn the selected model with `fork_turns="none"`
and `reasoning_effort="ultra"`. Use the session's Fast setting. From another
client, substitute the selected Codex ID in the examples below.

```sh
rtk proxy codex exec -m "<model>" -c model_reasoning_effort=ultra \
  --sandbox read-only --ephemeral -C "<work directory>" - < "<packet-dir>/request.md"
```

Pass the role-specific request from the [stage contract](../SKILL.md#independent-check).
Require the actual command or steps, candidate identifier, expected and
observed output, and blockers. For non-Git experiments, run from an
authorized checkout with access to the permitted inputs. Use an isolated
copy and scratch data when execution needs writes, within existing permissions.
Never grant a reviewer implementation or publication authority.

## Review copy

Give each B or D reviewer its own disposable worktree at the reviewed head, and
remove it after the review.

```bash
git worktree add --detach "<copy>" "<reviewed-head>"
git worktree remove --force "<copy>"
```

## Codex review

```bash
rtk proxy codex exec -m "<model>" -c model_reasoning_effort=ultra -C "<copy>" --sandbox workspace-write \
  --json --output-last-message "<evidence>/review.md" - \
  < "<packet-dir>/request.md" > "<evidence>/review.jsonl"
```

## Codex implementation

C receives exact allowed paths, base/ref, and exclusive writer authority.
Retain normal configuration and permissions. C hands back checks and artifacts
without committing or pushing; the lead handles authorized delivery.

```bash
rtk proxy codex exec -m "<model>" -c model_reasoning_effort=ultra -C "<worktree>" --sandbox workspace-write \
  --json --output-last-message "<evidence>/implementation.md" - \
  < "<packet-dir>/packet.md" > "<evidence>/implementation.jsonl"
```

## Claude review

Run native `fable-deep` with the copy's path in the request. From another
client, run the following in the authorized disposable copy. Give the
worker the same role, evidence boundaries and stop conditions.

```sh
rtk proxy claude -p --model fable --effort high --no-session-persistence \
  --tools Read,Glob,Grep,Bash < "<packet-dir>/request.md"
```

For implementation, use a separate write-capable worker with the exact
paths and writer authority. Never turn the review helper into a writer.
