---
name: delivery-workflow
description: Implement, test, commit, push, or prepare a pull request for a repository change. Use when the user asks to build, fix, refactor, deliver code, or plan scheduled or repeated repository work.
---

# Delivery Workflow

Scale the process to the change's uncertainty and risk. Review does not
authorize commits, publication, or any other action outside the request.
Every lead turn re-reads the whole conversation, so turns cost more as it
grows. Combine independent read-only git checks into one call. Reuse a check
result only while its inputs are unchanged; required HEAD and CI rechecks
still run.

1. Inspect repository guidance, code, tests, branch, and unrelated dirty files.
2. Define the smallest coherent change and its acceptance checks.
   Inspect open PRs for overlapping behavior or files before implementation.
   Report overlapping work and leave it out of the change.
3. Follow the stage contract. Use RED, GREEN, REFACTOR for behavior changes;
   keep refactoring separate from feature behavior.
4. Run focused checks, fix their cause, and rerun affected checks.
   When two fixes that rest on one premise fail the same check, write the
   premise down and test it directly before another fix.
5. Before the PR and any review, name the one or two facts the change's safety
   rests on and prove each: run a script or test that calls the real code when
   the behavior is executable, otherwise give the most direct check available.
   Put the commands and output in the PR body. Use `code-review` for
   independent code reviews, with the scope and timing below.
6. Self-review the complete final diff for scope and accidental changes.
   As lead, automatically run the [independent check](#independent-check)
   after local checks and before delivery, even without a PR.
   Keep related out-of-scope work as proposals instead of implementing it.
   Do not add intermediate variables, conversions, or test cases beyond what
   the requested behavior requires.
7. After C handback, stage explicit files, commit logical units, and push
   normally. For every `git push`, pass the literal absolute repository path,
   even with a working directory set, e.g. `rtk proxy git -C /absolute/repo push origin topic`.
   Codex shell hooks may see only the command and session working directory.
   Delegated C implementers do not commit or push.
   After each authorized push, identify CI runs/checks for the repository,
   branch, and exact pushed HEAD. Set a finite watch deadline before starting.
   When a background helper with an explicit smaller model is available, such
   as `general-purpose` with `model: sonnet` in Claude Code, hand it
   `gh pr checks --watch` or `gh run watch <run-id> --exit-status`. It reports
   once on success, failure, timeout, or cancellation, with conclusions, links,
   and failing log excerpts; the lead does not poll it. Otherwise use an
   available background or nonblocking watch; if neither is available, use
   bounded status snapshots.
   Keep the conversation responsive and honor cancellation and Loop stops.
   Recheck the HEAD before reporting, after each new push,
   and after PR creation for PR-triggered CI. Skip monitoring only when CI
   is not configured; an empty check list is not proof of absent CI.
   Report actual conclusions and links without waiting for another request;
   unfinished or unavailable checks remain pending or unknown. Investigate
   failures and report their cause; fixes and re-pushes stay within the
   existing task and delivery authority.
8. When the change alters what a reviewer can see or do in a running web UI,
   run the `evidence-video` skill before drafting the PR, whichever skill
   creates it, and put its Evidence note in the body. Skip docs-only and
   backend-only changes without UI effect;
   when it cannot run, ask the user in the session, not in the body.
   Before each PR, including a Draft, prepare its target, title, body, and full
   outgoing commit range. Unless a PR template or PR skill sets the body, state
   in it what else the change could affect and why that is safe, and the
   alternatives a reviewer would ask about. Inspect them for secrets, personal and confidential
   information, and content outside the requested task; report findings and
   uninspected parts. Pattern scans alone do not establish safety. In Claude
   Code, create the PR without separate confirmation when the task includes
   delivery, the inspection is complete, and it finds nothing; ask first when
   findings, uninspected scope, or out-of-scope content remain. In Codex, reuse
   explicit continuing authorization within its stated scope and limits after
   inspection; ask only for missing authorization or remaining inspection concerns.
   When creating a PR with `gh` in Codex, use an absolute `--body-file` path.
   One-PR consent never becomes continuing consent. Stop on unresolved sensitive
   findings or runtime rejection, and never evade native checks. Follow the
   [publication guidance](https://github.com/WatanabeToshimitsu/dotfiles/blob/main/docs/pr-approval.md).
   Create a Draft only when needed. Once the PR exists, attach approved
   evidence videos as `evidence-video` describes. After creating a PR, run
   the `ticket` skill's evidence workflow when that skill is available.
   For comments, PRs, and replies, draft directly from the evidence.
   Compare only observed outcomes. Leave out hypothetical benefits entirely,
   including notes about checking them later. If a gap matters to the decision,
   run the check now within scope. If blocked, name the affected decision,
   the blocker, and the smallest action needed to resolve it.
   Judge completion against the whole request. If the next step needs the
   user's review, decision, or merge, name the action and expected response
   on the user task line. A green Draft PR can still be waiting on the user.
   Use `なし` only if they can walk away without stalling the work.
9. After live confirmation that this task's PR is merged, clean up only its
   local worktree and branch without asking; the user authorized it in advance.
   Verify their HEAD still matches the merged PR HEAD. Keep checkouts with
   dirty, untracked, or ignored files, active writers, shared use, another
   owner, or unknown ownership or activity; report why.
   Use existing cleanup tools only when they preserve these checks, through
   supported managed-worktree archival or non-forced removal. Delete a local
   branch only after it is no longer checked out and `git branch -d` accepts
   it; keep refused branches, including squash/rebase cases.
   Fetch origin and fast-forward only a clean, inactive default-branch
   checkout. Keep missing, dirty, active, or diverged checkouts and report
   why; do not switch, stash, reset, or overwrite them.
   Never delete remote branches. Briefly report removed and retained items.

Preserve unrelated changes and repository conventions. Never report unrun
checks as passing. Ask about consequential product,
architecture, data, compatibility, security, or data-loss choices unresolved
by existing evidence.

## Scheduled repository work

For scheduled or repeated work, read [scheduled-work](references/scheduled-work.md).
Build the technical plan from repository evidence; ask only for unresolved
intent, scope, limits, and preferences. Planning authorizes neither activation
nor writes.

When the user asks to fix a recurring harness friction on evidence, follow
[improvement-loop](references/improvement-loop.md).

## Stage contract

| Stage | Exit evidence |
| --- | --- |
| A: design | Acceptance criteria |
| B: design review | Findings |
| C: implementation | Artifact, and the commands run with their output |
| D: implementation review | Findings |

Run B when designs compete and resolve blockers before implementation.
D is an additional review of the pushed PR for changes to `claude/hooks/`,
permission and auto mode rules in `settings.json`, sandbox settings and
launchers, and code that publishes or handles secrets. Include the run
evidence and keep the PR a Draft until D ends. Otherwise report D as
`not run`. Neither B nor D replaces the independent check.

### Independent check

Before handing off an implementation or relying on an experiment, the lead
automatically [dispatches](references/invocation.md#independent-check) fresh
non-authors. Only the lead dispatches. Reviewers and verifiers return
evidence without editing the candidate or delegating. Check once per result, not per edit.

Give both roles the request with agreed changes, constraints, acceptance
criteria and exact candidate (commit or snapshot including new and uncommitted
files). Preserve access to the relevant sources. Withhold the conversation,
author's verdict and previous reviews until each records its own observations.
Share only authorized inputs, never secrets, personal data or raw logs.

- **Verifier:** Give the starting state, environment, public entry point and
  permitted effects. Independently run the final user journey through the
  real UI, CLI or API. Check the observable result and a relevant failure
  path. For a fix, reproduce the failure on the old version where available.
  For experiments, independently recompute from the eligible source records
  and check exclusions and denominators. Exercise agent instructions with a
  real task. For prose alone, follow the steps or inspect the rendered artifact.
- **Reviewer:** Give the base, full scoped diff and relevant callers, or the
  experimental design, method and inputs. Follow `code-review` for code.
  Test a counterexample or alternative explanation. Compare with the
  author's evidence after forming an independent assessment.

Use separate workers for risky or multi-component changes. For one low-risk, narrow
change, one non-author can do both, recording the end-to-end result before
reading the diff or the proposed conclusion.

The lead matches each run to the final artifact and records who ran what,
expected versus observed results and gaps. A clean review, unit tests, a mock or old evidence cannot
replace the final run. On failure, missing evidence, a version mismatch or an
unavailable role or environment, report the blocker and withhold completion,
Ready status and dependent decisions. Never bypass a denial.

Verify findings. The implementer fixes confirmed defects and reruns affected
tests. Repeat invalidated checks, including independent end-to-end execution
on the corrected candidate. Carry evidence and counts across handoffs. Stop
with unresolved findings after two rechecks per role (including B and D),
earlier for a tighter limit or no progress. Report what remains blocked.

### Reviewers

Use [worker selection](references/invocation.md#worker-selection) for substantial
delegation, including verification. For B and D prefer a non-author from
another family. Disclose a same-family fallback. Supply criteria, evidence and range.
Only findings demonstrated by a run block as defects. Ask about the rest.
On unavailability or timeout try the next authorized non-author frontier
model. With none left, report `not run`.

### Records and handoff

End the PR body with one line, `検証: <who ran what, and the result>`, or
`検証: なし` when nothing was run. When a PR template or PR skill sets the
body, follow it instead, without this line or step 5's commands and output.
A shared worktree has one writer. Public records use repo-relative paths;
review transcripts and absolute paths stay private.

### Invocation routes

Each review gets 600 seconds unless a longer limit is declared first. Read
[invocation](references/invocation.md) for routes and
[recovery](references/recovery.md) for a stopped writer.

## Codex portability

Preserve the source workflow and publication confirmation. Use native Codex tool names; source tool permissions are not Codex grants. Do not publish or change approval settings merely because this skill is loaded.
