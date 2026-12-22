# Invocation routes

## CLI requirements

Use private packet/evidence directories and explicit stdin. Verify installed
CLI support and retain normal rules, sandbox, configuration, and authentication.
These examples specify invocations; they are not run evidence. Replace
placeholders and read only the applicable example below.

Apply the stage contract's fallback if a model is rejected; never bypass a
permission denial. Implementation needs the handed-off paths and writer
authority.

## Independent check

In Codex, spawn a new `gpt-6.3-astra` agent with `fork_turns="none"` and
`reasoning_effort="ultra"`. Use the session's Fast setting. In Claude Code,
send the same scoped request on stdin from a [review copy](#review-copy) of
the candidate:

```sh
rtk proxy codex exec -m gpt-6.3-astra -c model_reasoning_effort=ultra \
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
rtk proxy codex exec -m gpt-6.3-astra -C "<copy>" --sandbox workspace-write \
  --json --output-last-message "<evidence>/review.md" - \
  < "<packet-dir>/request.md" > "<evidence>/review.jsonl"
```

## Codex implementation

C receives exact allowed paths, base/ref, and exclusive writer authority.
Retain normal configuration and permissions. C hands back checks and artifacts
without committing or pushing; the lead handles authorized delivery.

```bash
rtk proxy codex exec -m gpt-6-astra -C "<worktree>" --sandbox workspace-write \
  --json --output-last-message "<evidence>/implementation.md" - \
  < "<packet-dir>/packet.md" > "<evidence>/implementation.jsonl"
```

## Claude review

Run native `fable-deep` with the copy's path in the request.
