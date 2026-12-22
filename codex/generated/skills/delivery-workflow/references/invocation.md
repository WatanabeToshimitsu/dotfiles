# Invocation routes

## CLI requirements

Use private packet/evidence directories and explicit stdin. Verify installed
CLI support and retain normal rules, sandbox, configuration, and authentication.
These examples specify invocations; they are not run evidence. Replace
placeholders and read only the applicable example below.

## Worker selection

Keep the lead, pinned models and controlled comparisons. Before assigning
other workers, run `python3 -B scripts/route.py` from the skill root once
per wave. Add `--prefer claude` for reviews of Codex work. Use the returned
model only with confirmed access, plan coverage, isolation and budget approval.
For an installed Gemini client, pass `--gemini MODEL REMAINING_PERCENT`
with its confirmed frontier ID and lowest current remaining percentage.

Pass `--exclude PROVIDER` for unavailable routes and exhausted quotas until
reset, even if local samples disagree. After a quota failure, reselect and
retry only unfinished work after [writer recovery](recovery.md). On exit 2,
check native limits or save a handoff. Never bypass a denial or enable extra spending.

## Independent check

For a Codex worker, spawn the selected model with `fork_turns="none"`
and `reasoning_effort="ultra"`. Use the session's Fast setting. From another
client, substitute the selected Codex ID in the examples below, and send the
request from a [review copy](#review-copy) of the candidate.

```sh
rtk proxy codex exec -m "<model>" -c model_reasoning_effort=ultra \
  --sandbox workspace-write --ephemeral -C "<copy>" - < "<packet-dir>/request.md"
```

Pass the role-specific request from the [stage contract](../SKILL.md#independent-check).
Require the actual command or steps, candidate identifier, expected and
observed output, and blockers. For non-Git experiments, run from an
authorized checkout with access to the permitted inputs. Use an isolated
copy and scratch data when execution needs writes, within existing permissions.
A read-only sandbox can refuse the temporary directories that tests create.
Never grant a reviewer implementation or publication authority.

## Review copy

Give each B or D reviewer and each verifier its own disposable worktree at the
reviewed head, and remove it after the review. For an uncommitted candidate,
copy its changed and new files into the worktree and delete the files it removes.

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
