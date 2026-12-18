# Scheduled repository work

A run's contract is its approved goal or task prompt. Past runs:
[a read-only Desktop scheduled task](https://github.com/WatanabeToshimitsu/dotfiles/issues/60)
and [one unattended `/goal` run to a PR](https://github.com/WatanabeToshimitsu/dotfiles/issues/428).

## Select an available runner

Use the client's native scheduling tools when available and follow their current
instructions. Confirm the runner's actual capabilities before proposing it.

Cloud and CI work must not depend on local uncommitted state. Each scheduled
local write run uses an isolated worktree. Do not change providers, permissions,
authentication, or spending to make a proposed runner available.

## Preserve approval and stop boundaries

Creating a plan does not activate a schedule. Use existing explicit authorization
where it covers the proposed action; otherwise obtain approval of the concrete
contract and schedule before activation. Repository writes require a project
contract approved for that scope. Without one, or while it is draft, stay
read-only within the existing discovery authority and hand off candidates.
Do not create a schedule merely because the user asks about its status.

The shared read-only default permits one bounded maintenance check, then a
handoff and stop. It does not permit edits, Git/GitHub mutations, external writes,
new initiatives, or scheduling the next run. Follow any narrower project rules.

Apply the delivery stage contract to authorized changes, including ownership,
independent review, one writer, and verification. A contract does not grant
auto-merge, production operations, secret changes, or permanent PR-creation
approval. Follow the
[publication guidance](https://github.com/WatanabeToshimitsu/dotfiles/blob/main/docs/pr-approval.md)
for each PR's preparation, inspection, and approval rules. Interactive PR approval
or automatic creation alone does not authorize scheduled or unattended publication: the
approved project contract must explicitly cover that execution, publication, and
its limits. Preserve all native permission checks.

Stop at the first exhausted budget, missing authority, changed ownership,
contract stop condition, or unresolved consequential decision. Repair failed
checks only within the contract's allowed scope and repair budget. Record the result, actual
checks, intervention count, stop reason, and next resumption point in the
approved Issue, PR, or file. Report unknown state as unknown. Do not silently
retry, broaden scope, or schedule another run outside the approved contract.
