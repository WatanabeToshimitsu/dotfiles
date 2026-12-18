---
name: dotfiles-pr
description: Draft, open, or update a pull request in this dotfiles repository using its shared template.
---

# Dotfiles pull requests

Base the description on the complete change against the intended base.
For a stack, describe only the delta from the parent and link it if known.
When updating a PR, preserve reviewer notes and replace stale claims.

Use a short English `type(scope): summary` title matching the final change.
Read `.github/pull_request_template.md` from the repository root and fill
its sections in Japanese, even when supplying the body directly to an API.
Keep the headings, omit the comments, and keep chat notes out of the body.
Distinguish checks on the final change from earlier runs and simulations.

For publication, follow [delivery-workflow](../../../claude/skills/delivery-workflow/SKILL.md)
for inspection, authorization, and verification. A draft request alone
does not authorize a push or publication.
