# Claude to Codex configuration sync

`claude/` remains the source for common instructions, scoped rules and repository
skills. `adaptations.md` records the differences between the two hosts;
`skill-adaptations.json` contains optional skill notes and local references.
Edit those inputs and regenerate; do not hand-edit `generated/`.

Python 3.11 or newer and Git are required. Native discovery tests additionally
require the Codex CLI. macOS and Linux are supported. The 2026-09-11
[validation record](https://github.com/WatanabeToshimitsu/dotfiles/blob/bcda0b67ea38ae5513147daf9cadaf2d1be61c20/codex/verification.md)
keeps the versions and evidence tested then; the checks and limits below are current.

## Edit and verify

```sh
# New source files must be explicitly tracked before they can be exported.
git add claude/rules/new-rule.md
python3 scripts/codex-sync/generate.py --dry-run
python3 scripts/codex-sync/generate.py
python3 scripts/codex-sync/generate.py --check
python3 -B -m unittest discover -s test -p test_codex_sync.py
python3 scripts/codex-sync/probe.py
```

The generator reads only tracked, regular UTF-8 files. Binary resources, input
symlinks and rule frontmatter outside the paths-list format need an explicit
compatibility change. Unsupported skill metadata, tracked private references
and known credential patterns fail validation. The JSON
manifest records source/output hashes and executable flags. Generated resource
scripts keep their Git executable flag; local snapshots restrict access to the
current user. Untracked files are never copied. Only `language` is read from
Claude settings. Other settings, hooks and agent definitions are excluded as
categories; adding or removing them does not require a registration update.

A changed, deleted or unowned generated file blocks regeneration. Reconcile the
edit with the source before trying again. `--check` and `--dry-run` do not modify
files. The manifest detects accidental edits and missing output; it is not a
signed attestation against someone deliberately rewriting both content and
hashes. Pattern scanning supplements the repository's publication review and
does not guarantee that text is safe.

The shared instructions retain the original common text. The rule list in
`AGENTS.md` preserves all patterns and their order without a separate JSON index
or a custom glob matcher. Codex is instructed to read each
matching rule; this is a prompt convention, not Claude's native conditional
loading. Rule files remain byte-identical. Optional skill notes are appended to
the original body; new skills need no annotation entry, and entries for removed
skills are ignored. Changes, additions, deletions and renames propagate through
the generated manifest. Unsupported metadata fails instead of being ignored.

## Apply merged changes on the Mac

After merging the initial implementation and updating the main checkout:

```sh
bash install.sh --codex-only --dry-run
bash install.sh --codex-only

# Future updates fetch main, fast-forward and apply the merged snapshot.
dotfiles-update

# After using plain git pull, apply explicitly.
bash install.sh --codex-only
python3 scripts/codex-sync/install.py check
```

The installer targets the default `~/.codex` profile. `--home` is available for
disposable fixtures; arbitrary `CODEX_HOME` profiles are not synchronized.
Apply requires `main` at the last fetched `origin/main`. It reads the shared
configuration from committed Git objects and discovers machine-local skills
separately. `dotfiles-update` preserves existing Git hooks and stops if the
merge conflicts. It installs no watcher or scheduled job.
`install.sh --symlinks-only` refreshes an existing Codex sync installation.

Commits that leave the managed configuration unchanged need no reapplication:
`check` succeeds, and `apply` leaves the installed state and backups untouched.
The state records the last commit actually applied. Configuration changes or
repairs still require application and record the current merged commit.

The installer creates a private snapshot under `~/.codex/dotfiles-sync/`, then
updates its stable `current` link and owned skill links in `~/.agents/skills/`.
Switching the repository to an implementation branch cannot change the active
snapshot. A managed block is prepended to `~/.codex/AGENTS.md`; existing local
text stays at the end. A nonempty `AGENTS.override.md`, foreign symlink,
same-name skill, edited snapshot or concurrent local edit stops application.
Native disabled skills are not enabled or overwritten. Ambiguous disabled-skill
renames require reconciliation before new names can be enabled.

The ticket skill needs the local `~/.claude/skills/ticket/reference.md`. Its
content is never exported. It is the only local reference the generator
accepts; any other skill's local reference fails generation until the
generator is extended for it. The installed snapshot links to that local reference;
without it, the skill is reported as unavailable. Project, admin and plugin
skill namespaces remain under the native host's control; duplicate-name checks
cover the two user directories, not every remote plugin catalog.

After applying, check whether your client has reloaded the updated instructions.
If reloading is not confirmed, start a new Codex task. A successful installer
check verifies files on disk, not the instructions loaded by a running task.
`probe.py` checks native skill discovery, the instruction sources of a new
ephemeral thread and untrusted hook status in a disposable fixture. It makes
no model turns and does not prove that a model will obey every converted
instruction. It does not apply to the real Mac profile or establish that a real
GitHub merge has completed.

## Machine-local skills

With Codex installed, run `bash install.sh` on main and start a new Codex
session. Rerun it, `bash install.sh --codex-only` or `dotfiles-update` after
adding, updating or removing skills. No per-skill registration is needed.

The installer looks for `skills/<name>/SKILL.md` in three places:

- Your `~/.claude` directory.
- Local plugin directories in a literal `alias claude='claude --plugin-dir ~/…'`
  in `~/.zshrc.local`. Repeat the flag for multiple directories. It accepts
  absolute paths, `~/` and `$HOME/`, including a folder of plugins with manifests.
  It never runs the shell file. An enabled inline plugin takes precedence over
  a same-named installed copy, following [Claude's loading order](https://code.claude.com/docs/en/plugins/loading#name-conflicts).
- User installations in Claude's v2 plugin registry explicitly enabled in
  user settings. Plugins configured in Codex stay native, including disabled ones.

Only use trusted sources. These are user skills, visible across projects.
The private snapshot stores entry points with the original names and descriptions.
They direct Codex to read the original instructions, references and agent files
in place. Body edits are live. Removing the source makes the entry unusable
until the next sync removes it. Keep local settings, snapshots and backups private.
No local metadata enters `codex/generated/`.

Codex uses its own tools and permissions. The entry points explain how to follow
agent instructions and adapt author credits while keeping reviewer identities
and approval steps. They do not install runtimes or grant access to missing tools.
Local imports skip conflicting names, disabled or invocation-restricted skills,
and unsupported metadata. Use lowercase letters, digits and hyphens in names
and a plain or folded description. The installer skips dynamic shell expressions,
archives, custom layouts, account caches and project settings.

## Restore and uninstall

```sh
python3 scripts/codex-sync/install.py restore --dry-run
python3 scripts/codex-sync/install.py restore
python3 scripts/codex-sync/install.py uninstall --dry-run
python3 scripts/codex-sync/install.py uninstall
# The repository-wide uninstall also calls the ownership-aware Codex uninstaller.
bash uninstall.sh --dry-run
```

Each mutation writes a private transaction backup. Restore reverses the most
recent transaction and refuses to overwrite later local edits. Uninstall removes
only unchanged owned links and the unchanged shared block; it preserves local
instructions, foreign links, references, snapshots and backups. If instructions
were edited inside the shared block, reconcile them before uninstalling. Retained
backups can contain private local instructions; never commit or upload them.

## PR generation and verification

Generate locally in an isolated issue branch and include the reviewed output in
the same change as its source:

```sh
python3 -B scripts/codex-sync/generate.py
python3 -B scripts/codex-sync/generate.py --check
git diff -- codex/generated
```

The generator reads tracked repository inputs from the working tree, including
intended source edits. It does not read the installed Claude/Codex profile.
Explicitly add new public input files to Git before generation. Keep unrelated
local preferences and private ticket references out of this branch. Review both
the source and generated difference, commit only the intended files, and use
the ordinary authorized push workflow.

The read-only preview workflow generates a diff artifact for every PR, including
forks and Dependabot. It does not commit or push changes. The required
`validate-configs` job runs `generate.py --check` against committed output and
fails if a source change has not been regenerated. The artifact helps inspect
the difference; it is not the merge gate. There is no automatic generation
commit or publisher-specific CI dispatch to repair missing output.

Inspect the final PR head and its ordinary CI checks before merging. Keep the
required job names `lint`, `validate-configs` and `install-ubuntu`; inspect the
current repository ruleset rather than assuming its requirements are unchanged.
Retry failed checks through the ordinary workflow run, and check their commit
before merging. The preview and CI retain `contents: read`; repository token
settings, branch protection, user Git hooks and merge policy are unchanged.

After an approved merge, run the local update/apply steps and confirm instruction
reloading as described above. Applying and restoring the real profile remain
separate acceptance work; disposable fixtures do not prove model obedience or
refresh an existing task.

## Deliberately native settings

Only the response language becomes a generated instruction. Authentication,
approval rules (apart from the permission parity file below), sandbox settings,
models, reasoning effort, runtime environment,
marketplaces, connectors, plugins and host UI preferences remain native. Claude
hooks and agent definitions are not installed into Codex. Local skills may
refer to agent instructions on disk.
Hook trust hashes are never generated or registered. Existing native hook trust
and skill disable settings remain untouched. Apart from the plugin and MCP
server decisions below, no per-setting, per-hook or per-agent exclusion
inventory is maintained.

References: [instruction discovery](https://learn.chatgpt.com/docs/agent-configuration/agents-md),
[skill discovery](https://learn.chatgpt.com/docs/build-skills),
[native hook trust](https://learn.chatgpt.com/docs/hooks),
[app-server discovery](https://learn.chatgpt.com/docs/app-server).

## Herdr Spaces status for Codex CLI

Run `bash install.sh` from a fresh main clone. When Herdr or Codex is available,
the full installer sets up shared instructions and skills on the first run.
It links the Herdr status and [quota handoff](../docs/herdr.md#automatic-quota-handoff)
scripts and runs Herdr's own integration before Codex sync. After updating
main, run `bash install.sh --symlinks-only` before `bash install.sh --codex-only`
to pick up new scripts.

Sync appends missing groups from [herdr-hooks.json](herdr-hooks.json) to
`~/.codex/hooks.json` when both scripts are linked to this checkout. It preserves
existing hooks and records only its own additions for uninstall. Resolve a
symlink, invalid JSON or conflicting Herdr command before retrying. Backups
may include private hook commands. Keep them local.

The shared daemon can register several sessions on the same pane. In
`~/.codex/config.toml`, append `"thread-id"` to the terminal title under the
existing `[tui]` section. With the default items, use this line:

```toml
terminal_title = ["activity", "project-name", "thread-id"]
```

An explicit `[features] hooks = false` skips Codex hook setup. Inspect both
linked scripts. In `/hooks`, review and trust the three status commands ending
in `--codex` (SessionStart, UserPromptSubmit and Stop) and the asynchronous
`agent-handoff.py` command under UserPromptSubmit. Review changed commands
after upgrading and Herdr's own SessionStart command if it is new.
The installer never grants trust or edits the title. Restart the Codex CLI
in each pane. Check that `herdr pane list` shows the thread ID at the end
of each Codex terminal title. Codex 0.179 shows 29 characters and `...`.
If zero or multiple Codex panes match, the hook skips the update.

SessionStart and UserPromptSubmit clear stale status. Stop reads the final
status lines and names a single-pane workspace, preserving custom names.
Herdr's own integration tracks agent state.

## Permission parity with Claude Code

Exec rules are the exception to native approval rules.
`codex/rules/claude-parity.rules` allows the browser CLIs and ports the subset
of `claude/settings.json` `permissions.deny` that prefix rules can express; the
owner accepted the gaps listed below. Every rule is also registered behind
`rtk` and `rtk proxy`, because Codex types commands that way and prefix rules
match the literal argv. Allowed browser commands run outside the sandbox with
neither a user prompt nor auto-review; only `ticket-browser allow`, which widens
the browser's page allowlist, still asks.

Coverage is not exact. Prefix rules match whole tokens, so Claude patterns that
end inside a token, such as `git clean -f*`, `git gc --prune*` and
`git restore .*`, cover only the forms listed in the file: `git clean -ffx`,
`git gc --prune=yesterday` and `git restore ./src` are not blocked. Deny entries
with an inner wildcard, such as `git push * --force*` and `psql -c *DROP*`, and
the `Read`/`Edit` path denies are not ported. Codex-only rules such as the
`gh pr create` prompt stay in the native `default.rules`, where Codex itself
appends "always allow" choices.

`install.sh` and `install.sh --symlinks-only` copy the file to
`~/.codex/rules/`, because Codex skips symlinks when it loads `*.rules`.
`dotfiles-update` does not refresh it; run `install.sh --symlinks-only` after a
change. Edit the repository copy and keep it in step with
`claude/settings.json`. A copy in `~/.codex/rules/` that differs from the
repository, whether edited locally or left from an older version, is backed up
and replaced on the next install, and `uninstall.sh` keeps it and prints its
path.

The reviewer stays native in `~/.codex/config.toml`, which the Codex app also
writes: set `approvals_reviewer = "auto_review"` above the first table. It is
Codex's counterpart to Claude Code's auto mode. It does not create approvals;
it changes who answers the ones that arise, such as sandbox escalations and
`prompt` rules, from the user to a reviewer model. Unlike Claude's `ask` rules,
Codex documents no way to keep a human prompt for specific commands under
auto-review, so an `ssh`, `scp`, `rsync`, `op` or PR-creation call that needs
approval goes to the reviewer.

References: [rules](https://learn.chatgpt.com/docs/agent-configuration/rules.md),
[auto-review](https://learn.chatgpt.com/docs/sandboxing/auto-review),
[config reference](https://learn.chatgpt.com/docs/config-file/config-reference.md),
[rules loader](https://github.com/openai/codex/blob/main/codex-rs/core/src/exec_policy.rs).

## Plugins and MCP servers

Plugins and MCP servers stay native: the owner installs, enables and
authenticates them in each client, and the sync never writes them. This table
records the owner's decision for each entry enabled in either client, plus
entries removed during a review so their reasons stay recorded. It states
intent, not observed state;
[#278](https://github.com/WatanabeToshimitsu/dotfiles/issues/278) tracks the
native and repository changes that apply it. Last reviewed on 2026-10-20;
update the date with the table whenever either client gains or loses an entry.

Claude Code is the baseline: a tool used there is shared unless it cannot run
in Codex or has no use there, and a tool found only in Codex is removed unless
OpenAI bundles it with Codex. Account connectors, such as those of claude.ai,
and project-scoped servers are outside this table.

| Name | Kind | Decision | Reason |
| --- | --- | --- | --- |
| `ponytail` | plugin | Share | Same simplicity guidance and plugin hooks in both |
| `co-mlops-context` | plugin | Share | Co-MLOps repository context in both |
| `scene-tag` | plugin with MCP | Share | Used in Claude Code; ships a Codex plugin definition |
| `discernment-nudge` | plugin, moving to skill | Share through `agent-skills.txt` | Used in Claude Code; has no Codex plugin, so it ships as a skill |
| `atlassian-http` | MCP | Share | Jira access for the synced `ticket` skill in both |
| `context7` | plugin | Remove | Enabled only in Claude Code; never authenticated or used |
| `serena` | MCP in Claude Code, plugin in Codex | Remove | Unused since 2026-09; removed from Claude Code during the review and already disabled in Codex |
| `experiment-planner`, `japanese-proofreader`, `report-instructor`, `code-simplifier` | plugin | Remove | Enabled only in Codex |
| `codex` | plugin | Claude Code only | Calls Codex from Claude Code |
| `headroom` | MCP | Claude Code only | Retrieves content the local proxy compressed; the proxy compresses only Claude Code traffic and passes Codex requests through |
| `openai-bundled` marketplace plugins (`browser`, `chrome`, `code-review`, `codex-app-tools`, `computer-use`, `unified-computer-use`, `visualize`) and the `node_repl` MCP server | plugin, MCP | Codex only | Bundled by OpenAI with Codex |
