---
name: code-review
description: Review a design, code change, branch, commit, or pull request for correctness, regressions, security, and maintainability. Use for design review, when asked to review code, or before delivering any change.
---

# Code Review

Review the coherent final diff after relevant verification has run.

## Review request and target

Treat every review request as fresh. Read the current target and recompute
findings; do not reuse a previous verdict as the result of a new request.
Use the explicit target in the request or arguments, including a local diff
without a PR. Otherwise, resolve the PR for the current branch using the
available GitHub integration or CLI.
Do not ask when current repository state identifies the target. Ask only when
it remains ambiguous, cannot be determined, or no current-branch PR exists.

## Reviewer by author

For every review task, first read and follow the
[delivery stage contract](../delivery-workflow/SKILL.md#stage-contract).
It defines when independent design and implementation review is required,
reviewer selection, fallback, invocation, and handoffs.

Scale depth by risk; high-risk changes receive adversarial focus and a specialist
only when the domain requires one. Self-checks never replace a required
independent review.

Return findings to the lead without starting a nested review. If also
assigned end-to-end verification, run it and record observations before
reading the diff. Report any missing verification separately from defects.

## Review order

1. Read repository guidance and the full scoped diff.
2. Check changed behavior against the user's request and existing tests.
3. Look for correctness failures, regressions, unsafe input or output handling, concurrency issues, compatibility breaks, and data loss.
4. Verify error handling, secret handling, and boundary validation where relevant.
5. Confirm the reported test and static-check results.
6. Report findings in severity order with precise file locations and consequences.

Each finding needs a violated requirement and reproduction, a counterexample,
or other checkable evidence. Label hypotheses and missing evidence.

Treat authentication, authorization, payments, privacy, destructive migrations, cryptography, and externally visible compatibility as high risk.

The request and its acceptance criteria are the whole bar. Block only on a
finding a run shows, such as a failing test or reproduction script at the
reviewed head; in a design review, a throwaway experiment counts as a run. Ask
other findings as one-line questions without blocking, and likewise problems
the base already has unless the change exposes or worsens them.

Do not report style preferences as defects. If no actionable issue remains, say
so and state what was verified and what was not.

## Codex portability

Claude model names require an actual Claude route. Select independent reviewers by artifact author and follow the source workflow's automatic fallback through locally available, authorized tools. A fresh Codex frontier review can be a recorded same-family fallback; never label it a Claude review.
