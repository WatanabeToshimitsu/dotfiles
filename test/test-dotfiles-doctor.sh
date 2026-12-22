#!/usr/bin/env bash
set -euo pipefail

TEST_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="$(cd "$TEST_DIR/.." && pwd)"
# shellcheck source=../.shell-utils/dotfiles-doctor.sh
source "$REPO_DIR/.shell-utils/dotfiles-doctor.sh"

TEST_OUTPUT_DIR=$(mktemp -d)
trap 'rm -rf "$TEST_OUTPUT_DIR"' EXIT

fail() {
  printf 'FAIL: %s\n' "$*" >&2
  exit 1
}

assert_contains() {
  local expected="$1" file="$2"
  grep -Fq "$expected" "$file" || fail "missing output: $expected"
}

assert_not_contains() {
  local unexpected="$1" file="$2"
  if grep -Fq "$unexpected" "$file"; then
    fail "unexpected output: $unexpected"
  fi
}

set +e
run_with_timeout 0.1 bash -c 'sleep 2'
timeout_status=$?
set -e
[ "$timeout_status" -eq 124 ] || fail "run_with_timeout returned $timeout_status, expected 124"

has_command() {
  return 0
}

headroom_deployment_configured() {
  return 0
}

run_headroom_status() {
  printf 'Status: running\nHealthy: yes\n'
}

run_brew_leaves() {
  printf '%s\n' \
    'daipeihust/tap/im-select' \
    'oh-my-posh' \
    'example/tap/untracked-formula'
}

brew_output="$TEST_OUTPUT_DIR/brew"
cat > "$TEST_OUTPUT_DIR/Brewfile" <<'BREW'
brew "im-select"
brew "jandedobbeleer/oh-my-posh/oh-my-posh"
BREW
WARNINGS=0
DOTFILES_DIR="$TEST_OUTPUT_DIR" check_brew_drift > "$brew_output"
[ "$WARNINGS" -eq 1 ] || fail "brew fixture produced $WARNINGS warning(s), expected 1"
assert_contains "installed but untracked: untracked-formula" "$brew_output"
assert_not_contains "installed but untracked: im-select" "$brew_output"
assert_not_contains "installed but untracked: oh-my-posh" "$brew_output"

run_headroom_savings() {
  printf 'No shaped requests recorded yet.\n'
}

run_claude_mcp_list() {
  printf 'context7: command - ✓ Connected\nserena: command - ✓ Connected\n'
}

run_claude_version() {
  printf '2.1.241 (Claude Code)\n'
}

run_claude_latest_version() {
  printf '2.1.241\n'
}

run_headroom_runtime_flags() {
  printf '%s\n' 'HEADROOM_OUTPUT_SHAPER=1' 'HEADROOM_OUTPUT_HOLDOUT='
}

healthy_output="$TEST_OUTPUT_DIR/healthy"
WARNINGS=0
check_agent_harness > "$healthy_output"
[ "$WARNINGS" -eq 0 ] || fail "healthy harness produced $WARNINGS warning(s)"
assert_contains "2 MCP server(s) connected" "$healthy_output"
assert_contains "installed 2.1.241; latest stable 2.1.241" "$healthy_output"
assert_contains "output shaper flag reached the proxy" "$healthy_output"
assert_contains "no output holdout" "$healthy_output"

run_claude_mcp_list() {
  return 124
}

mcp_timeout_output="$TEST_OUTPUT_DIR/mcp-timeout"
WARNINGS=0
check_agent_harness > "$mcp_timeout_output"
[ "$WARNINGS" -eq 0 ] || fail "MCP timeout produced $WARNINGS warning(s), expected 0"
assert_contains "MCP status check timed out after 8s" "$mcp_timeout_output"
assert_contains "installed 2.1.241; latest stable 2.1.241" "$mcp_timeout_output"
osascript() { fail "temporary outage sent a notification"; }
NOTIFY=1 finish > "$TEST_OUTPUT_DIR/mcp-timeout-summary"
assert_contains "unverified" "$TEST_OUTPUT_DIR/mcp-timeout-summary"
assert_not_contains "all clear" "$TEST_OUTPUT_DIR/mcp-timeout-summary"
check_mcp_servers > "$TEST_OUTPUT_DIR/mcp-timeout-section"
assert_not_contains "[HEALTHY]" "$TEST_OUTPUT_DIR/mcp-timeout-section"

run_claude_mcp_list() {
  printf 'broken: missing-command - ✗ Failed: command not found\n'
}

mcp_invalid_output="$TEST_OUTPUT_DIR/mcp-invalid"
WARNINGS=0
check_mcp_servers > "$mcp_invalid_output"
[ "$WARNINGS" -eq 1 ] || fail "invalid MCP config produced $WARNINGS warning(s), expected 1"
assert_contains "MCP server 'broken' has a configuration error" "$mcp_invalid_output"

# Unused claude.ai connectors wait for authentication on every run; that is not drift.
run_claude_mcp_list() {
  printf '%s\n' \
    'context7: command - ✔ Connected' \
    'claude.ai Google Calendar: https://calendar.example/mcp - ! Needs authentication' \
    'claude.ai Asana: https://asana.example/sse - ! Needs authentication'
}

mcp_auth_output="$TEST_OUTPUT_DIR/mcp-needs-auth"
WARNINGS=0
unverified_before=$UNVERIFIED
check_mcp_servers > "$mcp_auth_output"
[ "$WARNINGS" -eq 0 ] || fail "MCP servers awaiting authentication produced $WARNINGS warning(s), expected 0"
[ "$UNVERIFIED" -eq "$unverified_before" ] || fail "MCP servers awaiting authentication were counted as unverified"
[ "$(grep -c "awaiting authentication" "$mcp_auth_output")" -eq 1 ] || fail "expected one summary line for MCP servers awaiting authentication"
assert_contains "2 MCP server(s) awaiting authentication (not counted): claude.ai Google Calendar, claude.ai Asana" "$mcp_auth_output"
assert_contains "1 MCP server(s) connected" "$mcp_auth_output"
assert_not_contains "unrecognized status" "$mcp_auth_output"

# A server the user added still warns when its authentication lapses.
run_claude_mcp_list() {
  printf 'atlassian-http: https://mcp.atlassian.example/v1/mcp (HTTP) - ! Needs authentication\n'
}

mcp_user_auth_output="$TEST_OUTPUT_DIR/mcp-user-needs-auth"
WARNINGS=0
check_mcp_servers > "$mcp_user_auth_output"
[ "$WARNINGS" -eq 1 ] || fail "user MCP server awaiting authentication produced $WARNINGS warning(s), expected 1"
assert_not_contains "awaiting authentication (not counted)" "$mcp_user_auth_output"

run_claude_mcp_list() {
  printf 'odd: command - ? Pending\n'
}

mcp_unknown_output="$TEST_OUTPUT_DIR/mcp-unknown"
WARNINGS=0
check_mcp_servers > "$mcp_unknown_output"
[ "$WARNINGS" -eq 1 ] || fail "unknown MCP status produced $WARNINGS warning(s), expected 1"
assert_contains "MCP server 'odd' returned an unrecognized status" "$mcp_unknown_output"

run_claude_mcp_list() {
  printf 'context7: command - ✓ Connected\nserena: command - ✓ Connected\n'
}

run_headroom_savings() {
  printf '%s\n' \
    '  Method:    ESTIMATED (synthetic control)' \
    '  Requests:  1,950 shaped' \
    '  Saved:     1,402,159 output tokens' \
    '  Reduction: 63.5%   (95% CI 12.9% … 114.2%)'
}

estimated_output="$TEST_OUTPUT_DIR/estimated-savings"
WARNINGS=0
check_headroom > "$estimated_output"
[ "$WARNINGS" -eq 0 ] || fail "estimated savings produced $WARNINGS warning(s)"
assert_contains "output shaper: ESTIMATED; 1,950 shaped; 1,402,159 output tokens; 63.5%" "$estimated_output"

run_headroom_savings() {
  printf '%s\n' \
    '  Method:    MEASURED' \
    '  Requests:  1,950 shaped' \
    '  Saved:     1,402,159 output tokens' \
    '  Reduction: 63.5%'
}

measured_output="$TEST_OUTPUT_DIR/measured-savings"
WARNINGS=0
check_headroom > "$measured_output"
[ "$WARNINGS" -eq 0 ] || fail "measured savings produced $WARNINGS warning(s)"
assert_contains "output shaper: MEASURED; 1,950 shaped" "$measured_output"

run_headroom_savings() {
  printf 'No shaped requests recorded yet.\n'
}

# A reachable proxy that is not shaping is the failure this check exists for.
run_headroom_runtime_flags() {
  printf '%s\n' 'HEADROOM_OUTPUT_SHAPER=' 'HEADROOM_OUTPUT_HOLDOUT='
}

shaper_off_output="$TEST_OUTPUT_DIR/shaper-off"
WARNINGS=0
check_headroom > "$shaper_off_output"
[ "$WARNINGS" -eq 1 ] || fail "shaper off produced $WARNINGS warning(s), expected 1"
assert_contains "output shaper is off" "$shaper_off_output"
assert_contains "install.sh --headroom-only" "$shaper_off_output"

# A configured holdout is what turns the reported savings into a measurement.
run_headroom_runtime_flags() {
  printf '%s\n' 'HEADROOM_OUTPUT_SHAPER=1' 'HEADROOM_OUTPUT_HOLDOUT=0.1'
}

holdout_output="$TEST_OUTPUT_DIR/holdout"
WARNINGS=0
check_headroom > "$holdout_output"
[ "$WARNINGS" -eq 0 ] || fail "configured holdout produced $WARNINGS warning(s)"
assert_contains "output holdout: 0.1" "$holdout_output"

# An unreadable /health must warn rather than claim the shaper is off.
run_headroom_runtime_flags() {
  return 1
}

flags_failed_output="$TEST_OUTPUT_DIR/flags-failed"
WARNINGS=0
check_headroom > "$flags_failed_output"
[ "$WARNINGS" -eq 1 ] || fail "unreadable flags produced $WARNINGS warning(s), expected 1"
assert_contains "runtime flags could not be read" "$flags_failed_output"
assert_not_contains "output shaper is off" "$flags_failed_output"

run_headroom_runtime_flags() {
  printf '%s\n' 'HEADROOM_OUTPUT_SHAPER=1' 'HEADROOM_OUTPUT_HOLDOUT='
}

run_headroom_status() {
  printf 'Status: stopped\nHealthy: yes\n'
}

temporary_proxy_output="$TEST_OUTPUT_DIR/temporary-proxy"
WARNINGS=0
check_headroom > "$temporary_proxy_output"
[ "$WARNINGS" -eq 1 ] || fail "temporary proxy conflict produced $WARNINGS warning(s), expected 1"
assert_contains "temporary proxy is reachable" "$temporary_proxy_output"
assert_contains "close headroom wrap sessions" "$temporary_proxy_output"

run_headroom_status() {
  printf 'Status: stopped\nHealthy: no\n'
}

run_claude_mcp_list() {
  printf '%s\n' \
    'context7: command - ✓ Connected' \
    'serena: command credential-do-not-log - ✗ Failed'
}

run_claude_version() {
  printf '2.1.231 (Claude Code)\n'
}

unhealthy_output="$TEST_OUTPUT_DIR/unhealthy"
WARNINGS=0
check_agent_harness > "$unhealthy_output"
[ "$WARNINGS" -eq 2 ] || fail "unhealthy harness produced $WARNINGS warning(s), expected 2"
assert_contains "run install.sh --headroom-only" "$unhealthy_output"
assert_contains "MCP server 'serena' is not connected (possibly temporary)" "$unhealthy_output"
assert_contains "Claude Code installed 2.1.231; latest stable 2.1.241" "$unhealthy_output"
assert_not_contains "credential-do-not-log" "$unhealthy_output"

run_claude_latest_version() { return 124; }
WARNINGS=0
UNVERIFIED=0
check_claude_version > "$TEST_OUTPUT_DIR/version-timeout"
[ "$WARNINGS" -eq 0 ] || fail "latest version timeout produced a warning"
[ "$UNVERIFIED" -eq 1 ] || fail "latest version timeout was not classified as unverified"
assert_contains "[UNVERIFIED]" "$TEST_OUTPUT_DIR/version-timeout"
assert_not_contains "[HEALTHY]" "$TEST_OUTPUT_DIR/version-timeout"

repo="$(cd -P "$TEST_OUTPUT_DIR" && pwd)/dot.files"
git init -q "$repo"
git -C "$repo" worktree add -q --orphan "$TEST_OUTPUT_DIR/linked"
main_memory=$(DOTFILES_DIR="$repo" agent_memory_dir)
linked_memory=$(DOTFILES_DIR="$TEST_OUTPUT_DIR/linked" agent_memory_dir)
[ "$linked_memory" = "$main_memory" ] || fail "linked worktree missed the shared memory directory"

MEMORY_FIXTURE="$TEST_OUTPUT_DIR/memory"
mkdir -p "$MEMORY_FIXTURE"

agent_memory_dir() {
  printf '%s\n' "$MEMORY_FIXTURE"
}

write_memory() {
  local name="$1" body="$2"
  {
    printf -- '---\n'
    printf 'name: %s\n' "$name"
    printf 'metadata:\n'
    printf '%s' "$body"
    printf -- '---\n\n'
    printf 'A recorded correction.\n'
  } > "$MEMORY_FIXTURE/$name.md"
}

write_memory linked-feedback '  type: feedback
  promoted: CLAUDE.md
'
write_memory orphan-feedback '  type: feedback
'
write_memory declined-feedback '  type: feedback
  promoted: none
'
write_memory stale-feedback '  type: feedback
  promoted: claude/rules/common/deleted-rule.md
'
write_memory project-note '  type: project
'

memory_output="$TEST_OUTPUT_DIR/memory-promotion"
WARNINGS=0
check_memory_promotion > "$memory_output"
[ "$WARNINGS" -eq 2 ] || fail "memory fixture produced $WARNINGS warning(s), expected 2"
assert_contains "feedback not promoted: orphan-feedback" "$memory_output"
assert_contains "promotion target is missing: stale-feedback" "$memory_output"
assert_not_contains "linked-feedback" "$memory_output"
assert_not_contains "declined-feedback" "$memory_output"
assert_not_contains "project-note" "$memory_output"

# A body that quotes the frontmatter keys must not be read as frontmatter.
printf -- '---\nname: quoting-body\nmetadata:\n  type: reference\n---\n\n  type: feedback\n' \
  > "$MEMORY_FIXTURE/quoting-body.md"
quoting_output="$TEST_OUTPUT_DIR/memory-quoting"
WARNINGS=0
check_memory_promotion > "$quoting_output"
[ "$WARNINGS" -eq 2 ] || fail "quoted keys produced $WARNINGS warning(s), expected 2"
assert_not_contains "quoting-body" "$quoting_output"
rm "$MEMORY_FIXTURE/quoting-body.md"

# A memory is due for review on its review_by date and after it.
memory_today() {
  printf '2026-12-03\n'
}
write_memory overdue-state '  type: project
  review_by: 2026-11-30
'
write_memory due-state '  type: project
  review_by: 2026-12-03
'
write_memory later-state '  type: project
  review_by: 2026-12-20
'
write_memory quoted-future "  review_by: '2026-12-20' # later
"
write_memory commented-today '  review_by: 2026-12-03  # today
'
write_memory timestamp '  review_by: 2026-12-03 18:00:00 +09:00
'
printf -- '---\r\nmetadata:\r\n  review_by: "2026-12-02"\r\n---\r\n' > "$MEMORY_FIXTURE/quoted-crlf.md"
write_memory unrelated '  plan:
    review_by: 2026-11-01
other:
  review_by: 2026-11-01
'
printf 'metadata:\n  review_by: 2026-11-01\n' >> "$MEMORY_FIXTURE/project-note.md"
review_output="$TEST_OUTPUT_DIR/memory-review"
WARNINGS=0
check_memory_review > "$review_output"
[ "$WARNINGS" -eq 4 ] || fail "review dates produced $WARNINGS warning(s), expected 4"
assert_contains "memory past its review date: overdue-state (2026-11-30)" "$review_output"
assert_contains "memory past its review date: due-state (2026-12-03)" "$review_output"
assert_contains "commented-today (2026-12-03)" "$review_output"
assert_contains "quoted-crlf (2026-12-02)" "$review_output"
assert_not_contains "quoted-future" "$review_output"
assert_not_contains "timestamp" "$review_output"
assert_not_contains "unrelated" "$review_output"
assert_not_contains "project-note" "$review_output"
assert_not_contains "later-state" "$review_output"
assert_not_contains "linked-feedback" "$review_output"
rm "$MEMORY_FIXTURE/overdue-state.md" "$MEMORY_FIXTURE/due-state.md" "$MEMORY_FIXTURE/later-state.md"

# Claude Code owns the memory path, so a missing directory must not warn.
agent_memory_dir() {
  printf '%s\n' "$TEST_OUTPUT_DIR/absent-memory"
}

absent_output="$TEST_OUTPUT_DIR/memory-absent"
WARNINGS=0
check_memory_promotion > "$absent_output"
[ "$WARNINGS" -eq 0 ] || fail "absent memory directory produced $WARNINGS warning(s), expected 0"
assert_contains "no agent memory directory for this repository" "$absent_output"

DRIFT_HOME="$TEST_OUTPUT_DIR/drift-home"
mkdir -p "$DRIFT_HOME/.agents/skills/local" "$DRIFT_HOME/.claude/skills/local"
printf 'Local skill fixture\n' > "$DRIFT_HOME/.agents/skills/local/SKILL.md"
printf 'Local skill fixture\n' > "$DRIFT_HOME/.claude/skills/local/SKILL.md"
for state in clean broken; do
  expected_exit=0
  if [ "$state" = broken ]; then
    ln -s missing "$DRIFT_HOME/.agents/skills/broken"
    ln -s missing "$DRIFT_HOME/.claude/skills/broken"
    expected_exit=1
  fi
  drift_before=$(find "$DRIFT_HOME" -print -type f -exec cksum {} \;)
  fixture_exit=0
  env -i HOME="$DRIFT_HOME" PATH=/usr/bin:/bin /bin/bash -c '
    source "$1"
    git() { :; }
    check_brew_drift() { :; }
    check_memory_promotion() { :; }
    check_local_drift
    finish
  ' bash "$REPO_DIR/.shell-utils/dotfiles-doctor.sh" \
    > "$TEST_OUTPUT_DIR/drift-$state" 2>&1 || fixture_exit=$?
  [ "$fixture_exit" -eq "$expected_exit" ] \
    || fail "drift-$state returned $fixture_exit, expected $expected_exit"
  [ "$drift_before" = "$(find "$DRIFT_HOME" -print -type f -exec cksum {} \;)" ] \
    || fail "drift-$state changed the fixture HOME"
done
assert_contains 'all clear within the checked scope' "$TEST_OUTPUT_DIR/drift-clean"
assert_contains 'doctor: 2 warning(s)' "$TEST_OUTPUT_DIR/drift-broken"
assert_contains "broken symlink: $DRIFT_HOME/.agents/skills/broken" "$TEST_OUTPUT_DIR/drift-broken"
assert_contains "broken symlink: $DRIFT_HOME/.claude/skills/broken" "$TEST_OUTPUT_DIR/drift-broken"

SYNC_HOME="$TEST_OUTPUT_DIR/sync-home"
SYNC_REPO="$TEST_OUTPUT_DIR/sync-repo"
SYNC_BIN="$TEST_OUTPUT_DIR/sync-bin"
SUPPORTED_PYTHON=""
for candidate in python3 python3.13 python3.11; do
  if "$candidate" -c 'import sys, tomllib; sys.exit(sys.version_info < (3, 11))' > /dev/null 2>&1; then
    SUPPORTED_PYTHON=$(command -v "$candidate")
    break
  fi
done
[ -n "$SUPPORTED_PYTHON" ] || fail "doctor tests require Python 3.11+"
mkdir -p "$SYNC_HOME/.codex/dotfiles-sync" "$SYNC_REPO/scripts/codex-sync" "$SYNC_BIN"
: > "$SYNC_HOME/.codex/dotfiles-sync/state.json"
ln -s "$SUPPORTED_PYTHON" "$SYNC_BIN/python3"

run_sync_fixture() {
  local fixture_name="$1" expected_exit="$2"
  local fixture_exit=0
  env -i HOME="$SYNC_HOME" PATH=/usr/bin:/bin /bin/bash -c '
    source "$1"
    DOTFILES_DIR="$2"
    PATH="$3"
    check_codex_sync
    finish
  ' bash "$REPO_DIR/.shell-utils/dotfiles-doctor.sh" "$SYNC_REPO" "$SYNC_BIN" \
    > "$TEST_OUTPUT_DIR/$fixture_name" 2>&1 || fixture_exit=$?
  [ "$fixture_exit" -eq "$expected_exit" ] \
    || fail "$fixture_name returned $fixture_exit, expected $expected_exit"
}

cat > "$SYNC_REPO/scripts/codex-sync/install.py" <<'PY'
import tomllib
print("sync fixture drift")
raise SystemExit(1)
PY
run_sync_fixture sync-drift 1
assert_contains 'Codex sync needs attention: sync fixture drift' "$TEST_OUTPUT_DIR/sync-drift"

fixture_exit=0
env -i HOME="$SYNC_HOME" PATH=/usr/bin:/bin /bin/bash -c '
  source "$1"
  PATH="$2"
  check_agent_harness
  finish
' bash "$REPO_DIR/.shell-utils/dotfiles-doctor.sh" "$SYNC_BIN" \
  > "$TEST_OUTPUT_DIR/cli-missing" 2>&1 || fixture_exit=$?
[ "$fixture_exit" -eq 1 ] || fail "missing CLI returned $fixture_exit, expected 1"
assert_contains 'Headroom is not installed' "$TEST_OUTPUT_DIR/cli-missing"
assert_contains 'Claude Code is not installed' "$TEST_OUTPUT_DIR/cli-missing"

COMPACT_HOME="$TEST_OUTPUT_DIR/compact-home"
COMPACT_BIN="$TEST_OUTPUT_DIR/compact-bin"
COMPACT_TMP="$TEST_OUTPUT_DIR/compact-tmp"
mkdir -p "$COMPACT_HOME/.claude/hooks" "$COMPACT_BIN" "$COMPACT_TMP"
ln -s "$SUPPORTED_PYTHON" "$COMPACT_BIN/python3"
ln -s .claude "$COMPACT_HOME/claude"
printf 'raise RuntimeError("doctor must not execute the hook")\n' > "$COMPACT_HOME/.claude/hooks/compact-tool-output.py"

write_compaction_settings() {
  cat > "$COMPACT_HOME/.claude/settings.json" <<'JSON'
{"env":{"SECRET_TOKEN":"credential-do-not-log"},"hooks":{"PostToolUse":[{"matcher":"Read|Grep|WebFetch|mcp__.*","hooks":[{"type":"command","command":"python3 \"$HOME/.claude/hooks/compact-tool-output.py\"","timeout":10}]}]}}
JSON
}

run_compaction_fixture() {
  local fixture_name="$1" expected_exit="$2" fixture_exit=0
  env -i HOME="$COMPACT_HOME" PATH="$COMPACT_BIN:/usr/bin:/bin" TMPDIR="$COMPACT_TMP" \
    CLAUDE_TOOL_OUTPUT_CACHE_DIR="$COMPACT_HOME/real-cache" SECRET_TOKEN=credential-do-not-log \
    /bin/bash -c '
      source "$1"
      DOTFILES_DIR="$2"
      EXTERNAL_CHECK_TIMEOUT_SECONDS="$3"
      check_output_compaction
      finish
    ' bash "$REPO_DIR/.shell-utils/dotfiles-doctor.sh" "$COMPACT_HOME" "${3:-8}" \
    > "$TEST_OUTPUT_DIR/$fixture_name" 2>&1 || fixture_exit=$?
  [ "$fixture_exit" -eq "$expected_exit" ] \
    || fail "$fixture_name returned $fixture_exit, expected $expected_exit"
  assert_not_contains credential-do-not-log "$TEST_OUTPUT_DIR/$fixture_name"
  assert_not_contains "all clear" "$TEST_OUTPUT_DIR/$fixture_name"
  [ -z "$(ls -A "$COMPACT_TMP")" ] || fail "$fixture_name created temporary files"
}

cp "$REPO_DIR/claude/settings.json" "$COMPACT_HOME/.claude/settings.json"
run_compaction_fixture compact-repo-settings 0
assert_contains "[HEALTHY] user compaction registration and script file (static only)" "$TEST_OUTPUT_DIR/compact-repo-settings"

write_compaction_settings
cp "$COMPACT_HOME/.claude/settings.json" "$TEST_OUTPUT_DIR/settings-original"
mkdir "$COMPACT_HOME/real-cache"
printf 'existing private archive\n' > "$COMPACT_HOME/real-cache/sentinel.json"
run_compaction_fixture compact-static 0
assert_contains "[HEALTHY] user compaction registration and script file (static only)" "$TEST_OUTPUT_DIR/compact-static"
assert_contains "[UNVERIFIED] compaction behavior and effective Claude hook invocation" "$TEST_OUTPUT_DIR/compact-static"
assert_contains "test_compact_tool_output.py" "$TEST_OUTPUT_DIR/compact-static"
assert_not_contains "synthetic" "$TEST_OUTPUT_DIR/compact-static"
cmp "$COMPACT_HOME/.claude/settings.json" "$TEST_OUTPUT_DIR/settings-original" || fail "inspection changed user settings"
assert_contains "existing private archive" "$COMPACT_HOME/real-cache/sentinel.json"
[ "$(ls -A "$COMPACT_HOME/real-cache")" = sentinel.json ] || fail "inspection wrote to the real cache"

rm "$COMPACT_HOME/.claude/settings.json"
run_compaction_fixture compact-unused 0
assert_contains "[NOT APPLICABLE] no user compaction registration" "$TEST_OUTPUT_DIR/compact-unused"

printf '{"secret":"credential-do-not-log"\n' > "$COMPACT_HOME/.claude/settings.json"
run_compaction_fixture compact-invalid-settings 1
assert_contains "[ABNORMAL] WARN: user hook settings are invalid" "$TEST_OUTPUT_DIR/compact-invalid-settings"

printf '{"hooks":{"PostToolUse":[{"hooks":{}}]}}\n' > "$COMPACT_HOME/.claude/settings.json"
run_compaction_fixture compact-invalid-schema 1
assert_contains "user hook settings are invalid" "$TEST_OUTPUT_DIR/compact-invalid-schema"

rm "$COMPACT_HOME/.claude/settings.json"
mkdir "$COMPACT_HOME/.claude/settings.json"
run_compaction_fixture compact-unreadable-settings 0
assert_contains "[UNVERIFIED] user hook settings could not be read" "$TEST_OUTPUT_DIR/compact-unreadable-settings"
rmdir "$COMPACT_HOME/.claude/settings.json"

mkfifo "$COMPACT_HOME/.claude/settings.json"
run_compaction_fixture compact-read-timeout 0 0.1
assert_contains "[UNVERIFIED] compaction inspection could not run" "$TEST_OUTPUT_DIR/compact-read-timeout"
rm "$COMPACT_HOME/.claude/settings.json"

printf '{"disableAllHooks":true,"hooks":{}}\n' > "$COMPACT_HOME/.claude/settings.json"
run_compaction_fixture compact-disabled 0
assert_contains "[NOT APPLICABLE] user hooks are disabled" "$TEST_OUTPUT_DIR/compact-disabled"

cat > "$COMPACT_HOME/.claude/settings.json" <<'JSON'
{"hooks":{"PostToolUse":[{"hooks":[{"type":"command","command":"python3 \"$HOME/.claude/hooks/compact-tool-output.py\"; touch \"$HOME/unexpected-execution\""}]}]}}
JSON
run_compaction_fixture compact-custom-command 0
assert_contains "[UNVERIFIED] custom compaction registration" "$TEST_OUTPUT_DIR/compact-custom-command"
[ ! -e "$COMPACT_HOME/unexpected-execution" ] || fail "doctor executed a custom command"

write_compaction_settings
rm "$COMPACT_HOME/.claude/hooks/compact-tool-output.py"
run_compaction_fixture compact-missing 1
assert_contains "[ABNORMAL] WARN: registered compaction script is missing" "$TEST_OUTPUT_DIR/compact-missing"
assert_not_contains "[HEALTHY]" "$TEST_OUTPUT_DIR/compact-missing"

HARNESS_HOME="$TEST_OUTPUT_DIR/harness-home"
HARNESS_REPO="$TEST_OUTPUT_DIR/harness repo"
mkdir -p "$HARNESS_HOME/.claude/skills/demo" "$HARNESS_HOME/.codex" "$HARNESS_REPO/claude/skills/demo" "$HARNESS_REPO/claude/hooks"

fixture_snapshot() {
  find "$1" -print \( -type l -exec readlink {} \; -o -type f -exec cksum {} \; \)
}

run_harness_fixture() {
  local fixture_name="$1" check="$2" expected_exit="$3" fixture_exit=0 before
  before=$(fixture_snapshot "$HARNESS_HOME")
  env -i HOME="$HARNESS_HOME" PATH="$SYNC_BIN:/usr/bin:/bin" /bin/bash -c '
    source "$1"
    DOTFILES_DIR="$2"
    EXTERNAL_CHECK_TIMEOUT_SECONDS="$4"
    "$3"
    finish
  ' bash "$REPO_DIR/.shell-utils/dotfiles-doctor.sh" "$HARNESS_REPO" "$check" "${4:-8}" \
    > "$TEST_OUTPUT_DIR/$fixture_name" 2>&1 || fixture_exit=$?
  [ "$fixture_exit" -eq "$expected_exit" ] \
    || fail "$fixture_name returned $fixture_exit, expected $expected_exit"
  [ "$before" = "$(fixture_snapshot "$HARNESS_HOME")" ] \
    || fail "$fixture_name changed the fixture HOME"
}

printf 'MANIFEST_CLAUDE_FILES=(\n  CLAUDE.md\n  skills/demo/SKILL.md\n  rules/demo.md\n  hooks/absent.sh\n)\n' > "$HARNESS_REPO/symlink-manifest.sh"
mkdir -p "$HARNESS_REPO/claude/rules" "$HARNESS_HOME/.claude/rules" "$TEST_OUTPUT_DIR/other-checkout/claude/skills/demo"
printf 'Fixture instructions\n' > "$HARNESS_REPO/claude/CLAUDE.md"
printf 'Fixture skill\n' > "$HARNESS_REPO/claude/skills/demo/SKILL.md"
printf 'Fixture skill\n' > "$TEST_OUTPUT_DIR/other-checkout/claude/skills/demo/SKILL.md"
printf 'Fixture rule\n' > "$HARNESS_REPO/claude/rules/demo.md"
ln -s "../../harness repo/claude/CLAUDE.md" "$HARNESS_HOME/.claude/CLAUDE.md"
ln -s "$HARNESS_REPO/claude/skills/demo/SKILL.md" "$HARNESS_HOME/.claude/skills/demo/SKILL.md"
ln -s "$HARNESS_REPO/claude/rules/demo.md" "$HARNESS_HOME/.claude/rules/demo.md"
run_harness_fixture manifest-clean check_claude_manifest_links 0
assert_contains '[HEALTHY] checked scope passed' "$TEST_OUTPUT_DIR/manifest-clean"

rm "$HARNESS_HOME/.claude/CLAUDE.md" "$HARNESS_HOME/.claude/skills/demo/SKILL.md" "$HARNESS_HOME/.claude/rules/demo.md"
ln -s "$TEST_OUTPUT_DIR/other-checkout/claude/skills/demo/SKILL.md" "$HARNESS_HOME/.claude/skills/demo/SKILL.md"
cp "$HARNESS_REPO/claude/rules/demo.md" "$HARNESS_HOME/.claude/rules/demo.md"
run_harness_fixture manifest-drift check_claude_manifest_links 1
assert_contains 'doctor: 3 warning(s)' "$TEST_OUTPUT_DIR/manifest-drift"
for file in CLAUDE.md skills/demo/SKILL.md rules/demo.md; do
  assert_contains "Claude file is not linked to this checkout: $HARNESS_HOME/.claude/$file; next: bash " "$TEST_OUTPUT_DIR/manifest-drift"
done
manifest_hint=$(sed -n 's/.*CLAUDE.md; next: //p' "$TEST_OUTPUT_DIR/manifest-drift")
eval "set -- $manifest_hint"
[ "$#" -eq 3 ] && [ "$1" = bash ] && [ "$2" = "$HARNESS_REPO/install.sh" ] && [ "$3" = --symlinks-only ] \
  || fail "manifest hint does not survive shell word splitting: $manifest_hint"
assert_not_contains 'hooks/absent.sh' "$TEST_OUTPUT_DIR/manifest-drift"

printf 'example/skills:linked\nexample/skills:copied\nexample/skills:claude-only\r\nexample/skills:codex-only\nexample/skills:differs\nexample/skills:absent\n' > "$HARNESS_REPO/agent-skills.txt"
mkdir -p "$HARNESS_HOME/.agents/skills/linked" "$HARNESS_HOME/.agents/skills/copied" "$HARNESS_HOME/.claude/skills/copied"
printf 'Linked skill\n' > "$HARNESS_HOME/.agents/skills/linked/SKILL.md"
ln -s ../../.agents/skills/linked "$HARNESS_HOME/.claude/skills/linked"
printf 'Copied skill\n' > "$HARNESS_HOME/.agents/skills/copied/SKILL.md"
printf 'Copied skill\n' > "$HARNESS_HOME/.claude/skills/copied/SKILL.md"
printf 'Local report\n' > "$HARNESS_HOME/.agents/skills/copied/report.md"
run_harness_fixture skills-clean check_external_skills 0
assert_contains '[HEALTHY] checked scope passed' "$TEST_OUTPUT_DIR/skills-clean"

mkdir -p "$HARNESS_HOME/.claude/skills/claude-only" "$HARNESS_HOME/.agents/skills/codex-only" \
  "$HARNESS_HOME/.claude/skills/differs" "$HARNESS_HOME/.agents/skills/differs"
printf 'Claude only\n' > "$HARNESS_HOME/.claude/skills/claude-only/SKILL.md"
printf 'Codex only\n' > "$HARNESS_HOME/.agents/skills/codex-only/SKILL.md"
printf 'Original\n' > "$HARNESS_HOME/.agents/skills/differs/SKILL.md"
printf 'Rewritten\n' > "$HARNESS_HOME/.claude/skills/differs/SKILL.md"
run_harness_fixture skills-drift check_external_skills 1
assert_contains 'doctor: 3 warning(s)' "$TEST_OUTPUT_DIR/skills-drift"
assert_contains 'external skill installed for one client only: claude-only;' "$TEST_OUTPUT_DIR/skills-drift"
assert_contains 'external skill installed for one client only: codex-only;' "$TEST_OUTPUT_DIR/skills-drift"
assert_contains 'external skill differs between Claude Code and Codex: differs;' "$TEST_OUTPUT_DIR/skills-drift"

run_harness_fixture hooks-absent check_codex_hook_scripts 0
assert_contains '[NOT APPLICABLE] no Codex user hooks file' "$TEST_OUTPUT_DIR/hooks-absent"

printf 'import os\nopen(os.path.expanduser("~/hook-executed"), "w")\n' > "$HARNESS_REPO/claude/hooks/guard.py"
printf 'touch "$HOME/hook-executed"\n' > "$HARNESS_HOME/hook.sh"
cat > "$HARNESS_HOME/.codex/hooks.json" <<JSON
{"hooks":{
  "PreToolUse":[{"matcher":"Bash","hooks":[{"type":"command","command":"python3 \"$HARNESS_REPO/claude/hooks/guard.py\""}]}],
  "PostToolUse":[{"hooks":[
    {"type":"command","command":"'$HARNESS_HOME/hook.sh'"},
    {"type":"command","command":"/bin/bash '$HARNESS_HOME/hook.sh'"}]}],
  "SessionStart":[{"hooks":[{"type":"command","command":"bash '$HARNESS_HOME/hook.sh' session"}]}]
}}
JSON
run_harness_fixture hooks-clean check_codex_hook_scripts 0
assert_contains '[HEALTHY] checked scope passed' "$TEST_OUTPUT_DIR/hooks-clean"

cat > "$HARNESS_HOME/.codex/hooks.json" <<JSON
{"hooks":{
  "PreToolUse":[{"matcher":"Bash","hooks":[{"type":"command","command":"python3 \"$HARNESS_REPO/claude/hooks/guard.py\""}]}],
  "PostToolUse":[{"hooks":[
    {"type":"command","command":"'$HARNESS_HOME/missing.sh'"},
    {"type":"command","command":"/bin/bash $HARNESS_HOME/missing-abs.sh"},
    {"type":"command","command":"python3 \"$HARNESS_HOME/missing-py.py\""},
    {"type":"command","command":"/usr/bin/env bash $HARNESS_HOME/missing-env.sh"}]}],
  "Stop":[{"hooks":[
    {"type":"command","command":"printf ok > $HARNESS_HOME/new.log"},
    {"type":"command","command":"node -e \"require(1)\""},
    {"type":"command","command":"herdr notify"},
    {"type":"command","command":"bash \"\$HOME/hook.sh\""},
    {"type":"command","command":"bash '\$HOME/hook.sh'"},
    {"type":"command","command":"bash \"~/hook.sh\""},
    {"type":"command","command":"bash $HARNESS_HOME/hook*.sh"},
    {"type":"command","command":"bash $HARNESS_HOME/hook.sh\n$HARNESS_HOME/missing-newline.sh"},
    {"type":"command","command":"$HARNESS_HOME/hook.sh session"},
    {"type":"command","command":"/usr/bin/ruby $HARNESS_HOME/missing.rb"},
    {"type":"command","command":"bash $HARNESS_HOME/hook.sh#old"},
    {"type":"command","command":"/usr/bin/python3.11 $HARNESS_HOME/missing-versioned.py"},
    {"type":"command","command":"bash $HARNESS_HOME/missing-empty-arg.sh \"\" '|'"}]}]
}}
JSON
run_harness_fixture hooks-drift check_codex_hook_scripts 1
assert_contains 'doctor: 7 warning(s)' "$TEST_OUTPUT_DIR/hooks-drift"
for missing in missing.sh missing-abs.sh missing-py.py missing-env.sh hook.sh#old missing-versioned.py missing-empty-arg.sh; do
  assert_contains "Codex hook runs a missing script: $HARNESS_HOME/$missing;" "$TEST_OUTPUT_DIR/hooks-drift"
done
[ "$(grep -c 'Codex hook command not checked' "$TEST_OUTPUT_DIR/hooks-drift")" -eq 10 ] \
  || fail "hooks-drift did not report ten unresolved commands"
assert_not_contains 'missing-newline.sh' "$TEST_OUTPUT_DIR/hooks-drift"
assert_not_contains 'missing.rb' "$TEST_OUTPUT_DIR/hooks-drift"
assert_not_contains 'guard.py' "$TEST_OUTPUT_DIR/hooks-drift"

for malformed in '{"hooks":' '{"hooks":{"Stop":{}}}'; do
  printf '%s' "$malformed" > "$HARNESS_HOME/.codex/hooks.json"
  run_harness_fixture hooks-malformed check_codex_hook_scripts 1
  assert_contains '[UNVERIFIED] Codex user hooks are invalid' "$TEST_OUTPUT_DIR/hooks-malformed"
  assert_contains 'doctor: 1 warning(s)' "$TEST_OUTPUT_DIR/hooks-malformed"
done

rm "$HARNESS_HOME/.codex/hooks.json"
mkfifo "$HARNESS_HOME/.codex/hooks.json"
run_harness_fixture hooks-read-timeout check_codex_hook_scripts 0 0.1
assert_contains '[UNVERIFIED] Codex hook inspection could not run' "$TEST_OUTPUT_DIR/hooks-read-timeout"

printf 'dotfiles-doctor tests: ok\n'
