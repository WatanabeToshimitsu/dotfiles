---
name: difit-guided-review
description: Open a change in difit with a Japanese reading guide and preloaded explanation comments, so the user can review it. Use when the user wants to look at or review a change in difit, such as 「レビューしたい」, 「difit 起動して」, 「difit で見せて」, 「PR の差分を見たい」, or a PR URL with a request to review it. Prefer this over the generic difit and difit-review skills for this flow.
---

# difit guided review

Open the full diff with Japanese explanation comments. Run `difit --help`
first and use only the flags it lists.

## Steps

1. **Find the target.** Run `git fetch origin`. For a PR use the two SHAs from
   `gh pr view <n> --json baseRefOid,headRefOid`. Prefer the worktree at that
   head (`git worktree list`). For a local branch or worktree, compare its
   commit against `refs/remotes/origin/<default-branch>`.
2. **Read the full diff** and relevant callers. From the target repo root run
   `python3 <skill-dir>/scripts/changes.py <base> <head>`. Read
   `git diff --find-renames --ignore-submodules=none <full>` using the returned
   `merge-base..head` range. Keep that range in the session. Paths in one
   group have identical edits. Explain the edit once but check each use.
   Treat `renames` as hints. Show old → new paths together and check edits
   and callers. Similarity alone cannot prove a move or mark it reviewed.
   If the helper is unavailable, use the full PR diff from the verified
   merge base. Never guess a missing revision.

   On repeat visits add `--reviewed <previous-full>` only if the person
   confirmed reading that entire range. If `since` is set, lead with unresolved
   threads and `git diff --find-renames --ignore-submodules=none <since> <head>`, including
   reversions. Otherwise explain why the full review is needed. Never infer
   progress from a push.
3. **Launch difit** on the two SHAs in `full`, head first, even on re-review.
   If the full diff is empty, report that and stop before launching.

   ```bash
   launchgate run -- <difit-command> <head> <merge-base> --background --no-open \
     --comment '<json>' --comment '<json>'
   ```

   `<difit-command>` is `difit` if `command -v difit` succeeds, else
   `npx difit`. `--background` prints JSON with the URL; open it with
   `open <url>`. Never post anything to GitHub.
4. **Comments.** Each is
   `{"type":"thread","filePath":"...","position":{"side":"new","line":N},"body":"..."}`;
   use `{"start":a,"end":b}` for a range. Write bodies in Japanese. Attach:
   - to each test case or table-driven test row: what it verifies, why it
     exists, and a Japanese translation of its description string;
   - to each code comment and JSDoc block in the added lines: its Japanese
     translation.

   When one action has multiple outcomes, prefix its existing test
   explanations with short outcome labels, e.g. `[409]`.
   Review findings stay out of difit unless the user asks; put them in chat.
   Never copy secrets, tokens, or credentials into a body or any argument.
5. **Guide the reader in Japanese.** Link to difit. Within the scope above,
   put the highest-impact behavior and any open decision first. Give each
   behavior one short entry, even when several share a file:
   - Before → after, followed immediately by the relevant run or video. Label
     mocks, inferences and untested paths. A test in the diff is not a run.
   - Trace caller → implementation → test with file and line references.

   Only for branching behavior, show the shared entry once at its current
   path, then each outcome, evidence and test in a compact text tree.
   Reuse any test labels and point to them in difit's comments
   list (`Shift+L`, select, `Enter` where supported). Keep line references.
   Account for remaining files briefly. Say if no comments were attached.
   Checking the launched page is not required.
