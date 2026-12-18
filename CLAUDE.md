# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Overview

This is a personal dotfiles repository that manages shell configurations, editor settings, and development environment setup. It targets both macOS (primary, via Homebrew) and Linux (apt/yum/dnf) environments, with WSL2 support.

## Key Design Decisions

- **Node.js version manager**: Volta (not nvm in zsh; nvm is only in `.bashrc`)
- **Claude Code config**: Stored in `claude/` (not `.claude/`) to avoid project-level config conflict. File-level symlinks to `~/.claude/`
- **Symlink strategy**: `install.sh` and `uninstall.sh` share the explicit file list in `symlink-manifest.sh` (not a `.*` glob) to avoid linking `.git`, `.claude`, etc.

## Commands

```bash
# Install dotfiles to a new environment (macOS or Linux)
bash install.sh

# Apply dotfile changes (re-symlink)
bash install.sh --symlinks-only
```

## Conventions

- Shell utility scripts go in `.shell-utils/` and are added to PATH via `.zshrc`
- Homebrew dependencies are tracked in `Brewfile`
- Environment-specific configs (private PC, work) are kept at the bottom of `.zshrc` under "Depend on Env" section
- All tool-dependent aliases use `command -v` guards so `.zshrc` loads safely without those tools installed
- PR and issue bodies are written in Japanese, because they are read for review. Commit messages, titles, code, and comments stay in English
- Use [dotfiles-pr](.claude/skills/dotfiles-pr/SKILL.md) whenever drafting, opening, or updating a pull request in this repository, including drafts
- `README.md` is a short Japanese overview. When a change alters what it describes, such as setup, the listed commands or the troubleshooting table, update it in the same change. `test/test-readme-size.sh` caps its lines and bytes, so replace or remove text instead of adding

## Agent harness changes

Adopt a new or restored agent instruction or harness mechanism only if adding
it improves a predefined, observable outcome. Run the same task with and
without it, holding the model or runtime, tools and other instructions fixed.
Record both outcomes in the issue or PR. For prompts, see the
[instruction evals](claude/skills/delivery-workflow/references/improvement-loop.md#instruction-changes).

## Parallel Agents

More than one agent (Claude Code and Codex/GPT) works these issues at the same
time. Before starting an issue, confirm nobody else is on it, then claim it.

The `agent:*` labels only help once the other agent cooperates, so check the
observable traces first:

```bash
gh issue view <N> --json state,labels,assignees,comments
gh pr list --state all --search "<N>"
git fetch --prune && git branch -r --list "*<N>*"
git log --oneline origin/main -15
```

If any of those show work already in progress, stop and ask rather than starting
a second implementation.

Claim the issue before touching any file:

```bash
gh issue edit <N> --add-label "agent:claude"   # or agent:codex
```

Leave a comment naming the agent, the branch, and the date. Remove the label with
`--remove-label` if the work is abandoned; a merged PR closes the issue, so the
label can stay in that case.

### Delegated stages

Both Claude and Codex must read and follow the
[delivery stage contract](claude/skills/delivery-workflow/SKILL.md#stage-contract)
and [review instructions](claude/skills/code-review/SKILL.md). The user-facing
frontier model may lead design and implementation from either client. The
contract decides which changes need a review. Reviewers are independent of the
artifact author, with cross-family frontier review preferred and automatic
fallback defined by the contract.

The label holder may delegate a bounded stage under its existing claim, branch,
and worktree. Explicitly invited delegates do not claim a rival label or branch;
this is the sole exception to stopping on another owner. List the allowed paths
and base/ref in the handoff, and follow the contract's exclusive writer rule.
Uninvited sessions still stop. Stop a delegate on out-of-scope requests, a moved
base/ref, or unlisted changes. Public handoff records use sanitized repo-relative
paths; absolute worktree and evidence paths stay private.

### Worktrees

The worktree isolation guard is not a permission gate. It refuses git writes
outright with no confirmation window, and `dangerouslyDisableSandbox: true` does
not lift it. Create the worktree and drive it by absolute path instead of
entering isolation mode:

```bash
git worktree add /private/tmp/dotfiles-issue-<N> -b <branch>
git -C /private/tmp/dotfiles-issue-<N> commit -m "..."
git -C /private/tmp/dotfiles-issue-<N> push -u origin <branch>
```

Remove the worktree once its branch is merged. A branch checked out in a
worktree cannot be deleted, so the worktree has to go first:

```bash
git worktree list
git worktree remove <path>
git branch -d <branch>
```

The main checkout, `<main>` below, backs `~/.claude` through symlinks, so it is
often dirty with CLI-written settings or edits a merged PR already carries. Sync
it after a merge with this chain instead of discarding files or asking the user
to; for this checkout only, it replaces the delivery-workflow rule against
stashing a dirty default branch. The chain merges only after a dry run of the
autostash merges cleanly and leaves a JSON object. If any step fails, stop and
report instead of trying another route.

```bash
git -C <main> fetch origin &&
o=$(git -C <main> rev-parse origin/main) &&
git -C <main> diff --cached --quiet &&
git -C <main> diff --quiet --diff-filter=DT &&
s=$(git -C <main> stash create) &&
t=$(git -C <main> merge-tree --write-tree --merge-base=HEAD "$o" "${s:-HEAD}") &&
git -C <main> cat-file -p "${t}:claude/settings.json" | jq -se 'length == 1 and (.[0] | type == "object")' >/dev/null &&
git -C <main> merge --ff-only --autostash --no-overwrite-ignore "$o"
```
