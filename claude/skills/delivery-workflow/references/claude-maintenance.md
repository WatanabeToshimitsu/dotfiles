# Claude configuration and feedback

## Configuration scope

- Default Claude Code skills, commands, settings, hooks, and permission rules to
  user scope unless the user explicitly requests project or local scope.
  In dotfiles, keep managed sources under `claude/` for the existing installation
  flow to distribute to `~/.claude/`.
- Before proposing an allowlist entry, read the effective user/project/local
  permission rules in `~/.claude/settings.json`, `.claude/settings.json`, and
  `.claude/settings.local.json` or `/permissions`. Do not add an entry already
  covered by an existing wildcard.
- Scope determines placement. Follow the request and existing approval procedures
  when editing permissions or applying changes to the user profile.

## Claude auto memory

When recording `feedback`, set `metadata.promoted` to the repository-relative
destination, or `none` if you deliberately keep it in Claude memory. Other
agents see the feedback only after promotion.

Promote feedback to `CLAUDE.md`, `claude/CLAUDE.md`, `claude/rules/`,
`claude/skills/`, or a test or hook that enforces it (`test/`, `claude/hooks/`).
If the same feedback occurs at least twice and a test or hook can prevent it,
prefer that over prose. `dotfiles-doctor.sh` reports unpromoted candidates.

When a memory records a state that will change, such as a PR awaiting merge
or a check left for a later session, set `metadata.review_by` to the date to
recheck it, as `YYYY-MM-DD`. `dotfiles-doctor.sh` reports memories on or past
that date.
