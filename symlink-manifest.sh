# Shared manifest of dotfiles symlinked by install.sh and removed by uninstall.sh.
# Sourced only — keep in sync with the actual repo layout.

# shellcheck disable=SC2034  # consumed by install.sh / uninstall.sh via source
MANIFEST_FILES=(
  .zshrc .bashrc .bash_profile .bash_logout
  .profile .zprofile .zshenv .shell-common
  .vimrc .tmux.conf
)

# Files retired from this repository. install.sh removes only symlinks that
# still point at these former dotfiles paths.
# shellcheck disable=SC2034  # consumed by install.sh
MANIFEST_OBSOLETE_FILES=(
  .huskyrc
)

# .config/ subdirectory files
# shellcheck disable=SC2034  # consumed by install.sh / uninstall.sh via source
MANIFEST_CONFIG_FILES=(
  .config/git/ignore
  .config/gh/config.yml
  .config/ghostty/config
  .config/herdr/config.toml
  .config/husky/init.sh
  .config/yazi/yazi.toml
)

# Directories linked whole, at the same relative path under ~/
# shellcheck disable=SC2034  # consumed by install.sh / uninstall.sh via source
MANIFEST_DIRS=(
  .shell-utils
  oh-my-posh-theme
  .config/nvim
)

# Claude Code global settings (claude/ → ~/.claude/)
# shellcheck disable=SC2034  # consumed by install.sh / uninstall.sh via source
MANIFEST_CLAUDE_FILES=(
  CLAUDE.md
  loop.md
  settings.json
  claude-powerline.json
  hooks/notification.sh
  hooks/post-ts-lint.sh
  hooks/compact-tool-output.py
  hooks/validate-bash.sh
  hooks/_shell_parser.py
  hooks/remote-mutation-guard.py
  hooks/agent-model-guard.py
  hooks/japanese-guard.py
  hooks/unchecked-report-guard.py
  hooks/herdr-session-status.py
  hooks/agent-handoff.py
  hooks/plan-budget.py
  rules/common/github-actions.md
  rules/common/hooks.md
  rules/common/source-edits.md
  rules/common/security.md
  rules/common/ui.md
  agents/fable-deep.md
  agents/sonnet-worker.md
  skills/code-review/SKILL.md
  skills/delivery-workflow/SKILL.md
  skills/delivery-workflow/scripts/route.py
  skills/delivery-workflow/references/claude-maintenance.md
  skills/delivery-workflow/references/recovery.md
  skills/delivery-workflow/references/invocation.md
  skills/delivery-workflow/references/scheduled-work.md
  skills/delivery-workflow/references/goals.md
  skills/delivery-workflow/references/improvement-loop.md
  skills/difit-guided-review/SKILL.md
  skills/evidence-video/SKILL.md
  skills/evidence-video/references/recording.md
  skills/evidence-video/scripts/trim_idle.py
  skills/expand-tool-output/SKILL.md
  skills/kintai/SKILL.md
  skills/kintai/reference.example.md
  skills/kintai/scripts/gh_activity.py
  skills/kintai/scripts/notion_timeline.js
  skills/kintai/scripts/teamspirit.js
  skills/publish-workspace-document/SKILL.md
  skills/repository-audit/SKILL.md
  skills/review-ml-results/SKILL.md
  skills/review-ml-results/references/resume.md
  skills/review-ml-results/scripts/resume.py
  skills/review-ping/SKILL.md
  skills/review-workspace/SKILL.md
  skills/review-workspace/scripts/review.html
  skills/review-workspace/scripts/workspace.py
  skills/ticket/SKILL.md
  skills/ticket/reference.example.md
  rules/golang/go.md
  rules/typescript/type-safety.md
  rules/web/browser-login.md
  rules/web/manual-api-failure-checks.md
  rules/web/security.md
)

# Claude files retired from this repository. install.sh removes only symlinks
# that still point at these former dotfiles paths.
# shellcheck disable=SC2034  # consumed by install.sh
MANIFEST_CLAUDE_OBSOLETE_FILES=(
  hooks/deny-check.sh
  hooks/link-worktree-memory.sh
  rules/common/agents.md
  rules/common/code-review.md
  rules/common/development-workflow.md
  rules/common/git-workflow.md
  rules/common/patterns.md
  rules/common/performance.md
  rules/golang/patterns.md
  rules/python/fastapi.md
  rules/python/patterns.md
  rules/typescript/patterns.md
  rules/typescript/documentation.md
  rules/testing/vitest.md
  rules/typescript/security.md
  rules/web/ui.md
  rules/common/coding-style.md
  rules/common/testing.md
  rules/golang/security.md
  rules/python/coding-style.md
  rules/python/security.md
  rules/python/testing.md
  rules/typescript/coding-style.md
  rules/typescript/testing.md
  skills/difit-guided-review/scripts/changes.py
  skills/eli5/SKILL.md
  skills/eli15/SKILL.md
  skills/prepare-compaction/SKILL.md
  hooks/require-subagent-model.sh
  rules/golang/coding-style.md
  rules/golang/hooks.md
  rules/golang/testing.md
  rules/python/hooks.md
  rules/typescript/hooks.md
)

# Codex exec rules (codex/rules/ → ~/.codex/rules/). install.sh copies them:
# Codex skips symlinks when it loads ~/.codex/rules/*.rules.
# shellcheck disable=SC2034  # consumed by install.sh / uninstall.sh via source
MANIFEST_CODEX_RULE_FILES=(
  claude-parity.rules
)

# Codex has dynamic skill ownership and an AGENTS.md managed block. The installer
# records exact links in ~/.codex/dotfiles-sync/state.json, not a glob to delete.
# shellcheck disable=SC2034  # consumed by install.sh / uninstall.sh
MANIFEST_CODEX_SYNC_INSTALLER="scripts/codex-sync/install.py"
