#!/bin/bash
DOTFILES_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WHO=$(whoami)
BACKUP_TIMESTAMP="$(date +%Y%m%d_%H%M%S)"

# shellcheck source=symlink-manifest.sh
source "$DOTFILES_DIR/symlink-manifest.sh"
# shellcheck source=scripts/codex-sync/python-runtime.sh
source "$DOTFILES_DIR/scripts/codex-sync/python-runtime.sh"

echo ""
echo " ---------------"
echo "| Hello ${WHO}! |"
echo " ---------------"

installApp() {
  local manager=$1
  local app=$2

  echo "----------------------------------------------"
  echo "install ${app}"
  echo "----------------------------------------------"
  command -v "$app" || ${manager} install -y "$app"
}

installApps() {
  local manager=$1

  # locales-all should be installed first. See https://qiita.com/suzuki-navi/items/b5f066db181092543854
  local apps=(
    locales-all
    build-essential
    curl
    file
    git
    less
    procps
    psmisc
    tar
    tmux
    unzip
    vim
    zip
    zsh
  )

  for app in "${apps[@]}"; do
    installApp "$manager" "$app"
  done
}

installAppsNeedsBrew() {
  local apps=(
    bat
    gh
    ghq
    lsd
    oh-my-posh
    ripgrep
  )

  for app in "${apps[@]}"; do
    echo "----------------------------------------------"
    echo "install ${app}"
    echo "----------------------------------------------"
    installApp brew "$app"
  done
}

backup_if_real_path() {
  local target=$1
  [ -e "$target" ] && [ ! -L "$target" ] || return 0

  local rel_path=${target#"$HOME/"}
  local dest="$HOME/.dotfiles-backup/$BACKUP_TIMESTAMP/$rel_path"
  mkdir -p "$(dirname "$dest")"
  mv "$target" "$dest"
  echo "  backed up: $rel_path -> ~/.dotfiles-backup/$BACKUP_TIMESTAMP/$rel_path"
}

setup_npmrc() {
  local dotfiles_dir="$1"
  local target="$HOME/.npmrc"
  local retired_target="$dotfiles_dir/.npmrc"
  local template="$dotfiles_dir/.npmrc.example"

  if [ -L "$target" ]; then
    if [ "$(readlink "$target")" != "$retired_target" ]; then
      echo "  exists: .npmrc (foreign symlink left unmanaged)"
      return 0
    fi
    rm "$target"
    echo "  removed retired link: .npmrc"
  elif [ -e "$target" ]; then
    echo "  exists: .npmrc (machine-local file left unchanged)"
    return 0
  fi

  if [ -f "$template" ]; then
    cp "$template" "$target"
    chmod 600 "$target"
    echo "  bootstrapped: .npmrc (machine-local)"
  fi
}

# .gitconfig is no longer tracked (#74). An existing symlink has to become a real
# file before the repository copy goes away, or the next clone leaves the machine
# with no Git identity at all.
setup_gitconfig() {
  local dotfiles_dir="$1"
  local target="$HOME/.gitconfig"
  local retired_target="$dotfiles_dir/.gitconfig"

  [ -L "$target" ] || return 0
  if [ "$(readlink "$target")" != "$retired_target" ]; then
    echo "  exists: .gitconfig (foreign symlink left unmanaged)"
    return 0
  fi

  rm "$target"
  if [ -f "$retired_target" ]; then
    cp "$retired_target" "$target"
    echo "  detached: .gitconfig (now a machine-local file)"
  else
    echo "  removed dangling link: .gitconfig"
  fi
}

setup_symlinks() {
  local dotfiles_dir="${1:-$DOTFILES_DIR}"

  echo "----------------------------------------------"
  echo "Setting up symlinks..."
  echo "----------------------------------------------"

  for file in "${MANIFEST_FILES[@]}"; do
    if [ -f "$dotfiles_dir/$file" ]; then
      backup_if_real_path "$HOME/$file"
      ln -fs "$dotfiles_dir/$file" "$HOME/$file"
      echo "  linked: $file"
    fi
  done

  local retired_file retired_target
  for retired_file in "${MANIFEST_OBSOLETE_FILES[@]}"; do
    retired_target="$HOME/$retired_file"
    if [ -L "$retired_target" ] && [ "$(readlink "$retired_target")" = "$dotfiles_dir/$retired_file" ]; then
      rm "$retired_target"
      echo "  removed obsolete link: $retired_file"
    fi
  done

  setup_npmrc "$dotfiles_dir"
  setup_gitconfig "$dotfiles_dir"

  for file in "${MANIFEST_CONFIG_FILES[@]}"; do
    if [ -f "$dotfiles_dir/$file" ]; then
      mkdir -p "$HOME/$(dirname "$file")"
      backup_if_real_path "$HOME/$file"
      ln -fs "$dotfiles_dir/$file" "$HOME/$file"
      echo "  linked: $file"
    fi
  done

  for file in "${MANIFEST_CLAUDE_FILES[@]}"; do
    if [ -f "$dotfiles_dir/claude/$file" ]; then
      mkdir -p "$HOME/.claude/$(dirname "$file")"
      backup_if_real_path "$HOME/.claude/$file"
      ln -fs "$dotfiles_dir/claude/$file" "$HOME/.claude/$file"
      echo "  linked: .claude/$file"
    fi
  done

  local rule_target
  for file in "${MANIFEST_CODEX_RULE_FILES[@]}"; do
    rule_target="$HOME/.codex/rules/$file"
    if [ ! -L "$rule_target" ] && cmp -s "$dotfiles_dir/codex/rules/$file" "$rule_target"; then
      continue
    fi
    mkdir -p "$HOME/.codex/rules"
    backup_if_real_path "$rule_target"
    rm -f "$rule_target"
    cp "$dotfiles_dir/codex/rules/$file" "$rule_target"
    echo "  copied: .codex/rules/$file"
  done

  local obsolete_file obsolete_target
  for obsolete_file in "${MANIFEST_CLAUDE_OBSOLETE_FILES[@]}"; do
    obsolete_target="$HOME/.claude/$obsolete_file"
    if [ -L "$obsolete_target" ] && [ "$(readlink "$obsolete_target")" = "$dotfiles_dir/claude/$obsolete_file" ]; then
      rm "$obsolete_target"
      echo "  removed obsolete link: .claude/$obsolete_file"
    fi
  done

  local dir
  for dir in "${MANIFEST_DIRS[@]}"; do
    mkdir -p "$HOME/$(dirname "$dir")"
    backup_if_real_path "$HOME/$dir"
    # -n so an existing symlink is replaced rather than followed into the
    # directory it points at
    ln -fsn "$dotfiles_dir/$dir" "$HOME/$dir"
    echo "  linked: $dir/"
  done

  if [ -d "$HOME/.dotfiles-backup/$BACKUP_TIMESTAMP" ]; then
    echo "  restore a backup with: mv ~/.dotfiles-backup/$BACKUP_TIMESTAMP/<path> ~/<path>"
  fi
}

# Restore Neovim plugins pinned by lazy-lock.json (first run also clones lazy.nvim)
bootstrap_neovim() {
  command -v nvim > /dev/null 2>&1 || return 0
  echo "----------------------------------------------"
  echo "Bootstrapping Neovim plugins (lazy.nvim restore)..."
  echo "----------------------------------------------"
  nvim --headless "+Lazy! restore" +qa
}

install_fzf() {
  if ! command -v fzf > /dev/null 2>&1; then
    echo "----------------------------------------------"
    echo "install fzf"
    echo "----------------------------------------------"
    if command -v brew > /dev/null 2>&1; then
      brew install fzf
    else
      git clone --depth 1 https://github.com/junegunn/fzf.git ~/.fzf
      ~/.fzf/install --all
    fi
  fi
}

install_ghq() {
  if ! command -v ghq > /dev/null 2>&1; then
    echo "----------------------------------------------"
    echo "install ghq"
    echo "----------------------------------------------"
    if command -v brew > /dev/null 2>&1; then
      brew install ghq
    else
      GO_BIN_DIR=~/go/bin
      GHQ_BUILD_DIR=~/.ghq-build
      GHQ_VERSION=1.10.1
      GHQ_SHA256=32e380aa8ac76fdd58758cc06174d9ee5db7270bd0cbcc18138b5d36def91b6b
      GHQ_ARCHIVE=ghq_linux_amd64.zip
      mkdir -p "$GHQ_BUILD_DIR"
      cd "$GHQ_BUILD_DIR" || exit
      curl --fail --location --silent --show-error \
        "https://github.com/x-motemen/ghq/releases/download/v${GHQ_VERSION}/${GHQ_ARCHIVE}" \
        --output "$GHQ_ARCHIVE"
      printf '%s  %s\n' "$GHQ_SHA256" "$GHQ_ARCHIVE" | sha256sum --check --strict -
      unzip "$GHQ_ARCHIVE"
      mkdir -p "$GO_BIN_DIR"
      mv "${GHQ_BUILD_DIR}/ghq_linux_amd64/ghq" "$GO_BIN_DIR"
      rm -fr "$GHQ_BUILD_DIR"
      cd ~ || exit
    fi
  fi
}

install_gh_cli() {
  if ! command -v gh > /dev/null 2>&1; then
    echo "----------------------------------------------"
    echo "install github cli"
    echo "----------------------------------------------"
    if command -v apt-get > /dev/null 2>&1; then
      apt-get install -y software-properties-common
      curl -fsSL https://cli.github.com/packages/githubcli-archive-keyring.gpg | sudo dd of=/usr/share/keyrings/githubcli-archive-keyring.gpg
      sudo chmod go+r /usr/share/keyrings/githubcli-archive-keyring.gpg
      echo "deb [arch=$(dpkg --print-architecture) signed-by=/usr/share/keyrings/githubcli-archive-keyring.gpg] https://cli.github.com/packages stable main" | sudo tee /etc/apt/sources.list.d/github-cli.list > /dev/null
      apt-get update
      apt-get install -y gh
    elif command -v dnf > /dev/null 2>&1; then
      dnf config-manager --add-repo https://cli.github.com/packages/rpm/gh-cli.repo
      dnf install -y gh
    fi
  fi
}

# Weekly dotfiles-doctor drift check; notifies only when warnings are found.
# The plist is generated here (not stored in the repo) so $HOME is baked in.

setup_launchd() {
  [ "$(uname -s)" = "Darwin" ] || return 0

  local label="com.kz86n.dotfiles-doctor"
  local plist="$HOME/Library/LaunchAgents/$label.plist"

  mkdir -p "$HOME/Library/LaunchAgents"
  cat > "$plist" << EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>$label</string>
  <key>ProgramArguments</key>
  <array>
    <string>/bin/bash</string>
    <string>$HOME/.shell-utils/dotfiles-doctor.sh</string>
    <string>--notify</string>
  </array>
  <key>EnvironmentVariables</key>
  <dict>
    <key>PATH</key><string>$HOME/.local/bin:$HOME/.volta/bin:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin</string>
  </dict>
  <key>StartCalendarInterval</key>
  <dict>
    <key>Weekday</key><integer>1</integer>
    <key>Hour</key><integer>10</integer>
    <key>Minute</key><integer>0</integer>
  </dict>
  <key>StandardOutPath</key><string>$HOME/Library/Logs/dotfiles-doctor.log</string>
  <key>StandardErrorPath</key><string>$HOME/Library/Logs/dotfiles-doctor.log</string>
</dict>
</plist>
EOF

  launchctl bootout "gui/$(id -u)/$label" 2> /dev/null || :
  if launchctl bootstrap "gui/$(id -u)" "$plist"; then
    echo "  loaded: $label (weekly Mon 10:00)"
  else
    echo "  failed: launchctl bootstrap $label"
  fi

  setup_worktree_gc_agent
}

# Daily worktree-gc, because agent sessions are usually closed right after
# the PR merges and never clean up their worktrees.
setup_worktree_gc_agent() {
  local label="com.kz86n.worktree-gc"
  local plist="$HOME/Library/LaunchAgents/$label.plist"

  cat > "$plist" << EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>$label</string>
  <key>ProgramArguments</key>
  <array>
    <string>/bin/bash</string>
    <string>$HOME/.shell-utils/worktree-gc</string>
    <string>--apply</string>
  </array>
  <key>EnvironmentVariables</key>
  <dict>
    <key>PATH</key><string>$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin</string>
  </dict>
  <key>StartCalendarInterval</key>
  <dict>
    <key>Hour</key><integer>10</integer>
    <key>Minute</key><integer>15</integer>
  </dict>
  <key>StandardOutPath</key><string>$HOME/Library/Logs/worktree-gc.log</string>
  <key>StandardErrorPath</key><string>$HOME/Library/Logs/worktree-gc.log</string>
</dict>
</plist>
EOF

  launchctl bootout "gui/$(id -u)/$label" 2> /dev/null || :
  if launchctl bootstrap "gui/$(id -u)" "$plist"; then
    echo "  loaded: $label (daily 10:15)"
  else
    echo "  failed: launchctl bootstrap $label"
  fi
}

setup_cli_tools() {
  echo "----------------------------------------------"
  echo "Installing CLI tool inventories..."
  echo "----------------------------------------------"

  if command -v gh > /dev/null 2>&1 && gh auth status > /dev/null 2>&1; then
    local ext
    for ext in seachicken/gh-poi github/gh-stack; do
      if gh extension list 2>/dev/null | grep -q "$ext"; then
        echo "  exists: gh extension $ext"
      else
        gh extension install "$ext" || echo "  failed: gh extension $ext"
      fi
    done
  else
    echo "  skipped gh extensions (gh missing or unauthenticated)"
  fi

  if command -v pipx > /dev/null 2>&1; then
    local tool
    for tool in aws-sam-cli cfn-lint poetry; do
      if pipx list --short 2>/dev/null | grep -q "^$tool "; then
        echo "  exists: pipx $tool"
      else
        pipx install "$tool" || echo "  failed: pipx $tool"
      fi
    done
  else
    echo "  skipped pipx tools (pipx not found)"
  fi

  if command -v volta > /dev/null 2>&1; then
    if volta which node > /dev/null 2>&1; then
      echo "  exists: volta node toolchain"
    else
      volta install node || echo "  failed: volta install node"
    fi

    local node_tool binary
    for node_tool in typescript typescript-language-server; do
      case "$node_tool" in
        typescript) binary=tsc ;;
        *) binary="$node_tool" ;;
      esac

      if command -v "$binary" > /dev/null 2>&1; then
        echo "  exists: volta $node_tool"
      else
        volta install "$node_tool" || echo "  failed: volta install $node_tool"
      fi
    done
  fi

  # A first Volta install can create npx before the shell has loaded its PATH.
  PATH="$PATH:${VOLTA_HOME:-$HOME/.volta}/bin" setup_agent_skills

  if command -v uv > /dev/null 2>&1; then
    if command -v headroom > /dev/null 2>&1 \
      && headroom --version 2>/dev/null | grep -q 'version 0\.36\.5$'; then
      echo "  exists: uv tool headroom-ai 0.36.5"
    else
      uv tool install --force "headroom-ai==0.36.5" || echo "  failed: uv tool headroom-ai"
    fi
  else
    echo "  skipped headroom-ai (uv not found)"
  fi
}

# Runs the proxy as a supervised native process (launchd on macOS, systemd on
# Linux) so it starts at login and is restarted when it dies. The Docker preset
# needs a running Docker daemon, tracks the :latest image instead of the pinned
# version installed above, and cannot restart itself from inside the container.
# Target selection is left to auto detection, so the deployment covers every
# installed tool and the target list is not treated as drift.
# Not the default coding profile's lossy compression and cross-turn dedup: they
# replaced tool output with markers the model could not resolve (issue #304).

setup_headroom() {
  if ! command -v headroom > /dev/null 2>&1; then
    echo "  skipped Headroom deployment (headroom not found)"
    return 0
  fi

  local manifest="$HOME/.headroom/deploy/default/manifest.json"
  local preset=persistent-service
  local runtime=python

  if [ -f "$manifest" ] \
    && jq -e --arg preset "$preset" --arg runtime "$runtime" \
      '.provider_mode == "auto"
       and .preset == $preset
       and .runtime_kind == $runtime
       and .base_env.HEADROOM_ROLLOUT_CHANNEL == "beta"
       and .base_env.HEADROOM_OUTPUT_SHAPER == "1"
       and .base_env.HEADROOM_OUTPUT_HOLDOUT == "0.1"
       and .base_env.HEADROOM_LOSSLESS == "1"
       and .base_env.HEADROOM_DEDUPE == "0"' \
      "$manifest" > /dev/null 2>&1; then
    echo "  exists: Headroom persistent proxy ($preset)"
    if ! headroom install status --profile default 2>/dev/null | grep -q '^Status:.*running'; then
      headroom install start --profile default || echo "  failed: start Headroom deployment"
    fi
    return 0
  fi

  echo "----------------------------------------------"
  echo "Installing Headroom persistent Claude proxy..."
  echo "----------------------------------------------"
  headroom install apply \
    --preset "$preset" \
    --runtime "$runtime" \
    --scope user \
    --providers auto \
    --profile default \
    --port 8787 \
    --backend anthropic \
    --mode cache \
    --no-telemetry \
    --env HEADROOM_ROLLOUT_CHANNEL=beta \
    --env HEADROOM_OUTPUT_SHAPER=1 \
    --env HEADROOM_OUTPUT_HOLDOUT=0.1 \
    --env HEADROOM_LOSSLESS=1 \
    --env HEADROOM_DEDUPE=0 \
    || echo "  failed: Headroom persistent Claude deployment"
}

run_codex_sync() {
  local python
  python=$(codex_sync_python) || return $?
  "$python" "$DOTFILES_DIR/$MANIFEST_CODEX_SYNC_INSTALLER" "$@" --root "$DOTFILES_DIR"
}

setup_profile() {
  local mode=skip
  # Check before replacing links or letting Herdr rewrite the native hook file.
  if [ -f "$HOME/.codex/dotfiles-sync/state.json" ] ||
    { [ "$1" = full ] && { command -v herdr >/dev/null || command -v codex >/dev/null; }; }; then
    mode=$(run_codex_sync preflight) || return 1
  fi
  setup_symlinks "$DOTFILES_DIR" || return 1
  if [ "$1" = full ]; then
    CODEX_HOME="$HOME/.codex" setup_herdr "$mode" || return 1
  fi
  if [ -f "$DOTFILES_DIR/gemini/antigravity-hooks.json" ] &&
    command -v agy >/dev/null && command -v herdr >/dev/null; then
    python3 -I "$DOTFILES_DIR/scripts/install-handoff.py" || return 1
  fi
  # Herdr adds its own SessionStart group. Append ours afterward.
  if [ "$mode" != skip ]; then
    run_codex_sync apply || return 1
  fi
}

setup_herdr() {
  if ! command -v herdr > /dev/null 2>&1; then
    echo "  skipped herdr setup (herdr not found)"
    return 0
  fi

  echo "----------------------------------------------"
  echo "Setting up herdr integrations and plugins..."
  echo "----------------------------------------------"

  local integration
  for integration in claude codex; do
    if [ "$integration" = codex ] && [ "$1" != enabled ]; then
      echo "  skipped Codex integration (hooks disabled)"
      continue
    fi
    if herdr integration status 2>/dev/null | grep -q "^${integration}: not installed"; then
      herdr integration install "$integration" || echo "  failed: integration $integration"
    else
      echo "  exists: integration $integration"
    fi
  done

  # repo:plugin_id pairs (id is what `herdr plugin list` reports)
  local plugins=(
    "paulbkim-dev/vim-herdr-navigation:vim-herdr-navigation"
    "persiyanov/herdr-reviewr:persiyanov.reviewr"
    "nikok6/herdr-mirror:mirror"
  )
  local installed entry repo id
  installed=$(herdr plugin list 2>/dev/null)
  for entry in "${plugins[@]}"; do
    repo="${entry%%:*}"
    id="${entry##*:}"
    if printf '%s' "$installed" | grep -q "^- ${id} "; then
      echo "  exists: plugin $id"
    else
      herdr plugin install "$repo" --yes || echo "  failed: plugin $repo"
    fi
  done

  if printf '%s' "$installed" | grep -q "^- kz86n.worktree-setup "; then
    echo "  exists: plugin kz86n.worktree-setup"
  else
    herdr plugin link "$DOTFILES_DIR/herdr-plugins/worktree-setup" ||
      echo "  failed: link worktree-setup"
  fi
}

# keybindings.json is symlinked (never auto-modified by VS Code).
# settings.json is copied only when absent: VS Code rewrites it with
# machine-local state (SSH host maps etc.), so a symlink would leak
# that state back into this public repo.

setup_vscode() {
  local user_dir="$HOME/Library/Application Support/Code/User"
  [ -d "$user_dir" ] || return 0

  backup_if_real_path "$user_dir/keybindings.json"
  ln -fs "$DOTFILES_DIR/vscode/keybindings.json" "$user_dir/keybindings.json"
  echo "  linked: vscode keybindings.json"

  if [ ! -f "$user_dir/settings.json" ]; then
    cp "$DOTFILES_DIR/vscode/settings.json" "$user_dir/settings.json"
    echo "  copied: vscode settings.json (bootstrap)"
  fi
}

# Keep agent-skills.txt in sync when adding skills with `npx skills add`.

setup_agent_skills() {
  if ! command -v npx > /dev/null 2>&1; then
    echo "  skipped agent skills (npx not found)"
    return 0
  fi

  echo "----------------------------------------------"
  echo "Installing agent skills..."
  echo "----------------------------------------------"

  # The skills CLI keeps the copy Codex reads in ~/.agents/skills and links
  # ~/.claude/skills to it. A path occupied on only one side is left for manual
  # recovery: rerunning the CLI there would wipe or replace that directory,
  # including local files such as reports.
  local entry repo skill codex_dir claude_dir
  while IFS= read -r entry || [ -n "$entry" ]; do
    entry="${entry%$'\r'}"
    if [[ ! "$entry" =~ ^[^:[:space:]]+:[a-z0-9-]+$ ]]; then
      echo "  invalid agent-skills.txt entry" >&2
      return 1
    fi
    repo="${entry%%:*}"
    skill="${entry##*:}"
    codex_dir="$HOME/.agents/skills/$skill"
    claude_dir="$HOME/.claude/skills/$skill"
    if [ -e "$codex_dir" ] && [ -e "$claude_dir" ]; then
      echo "  exists: $skill"
      continue
    fi
    if [ -e "$codex_dir" ] || [ -L "$codex_dir" ] || [ -e "$claude_dir" ] || [ -L "$claude_dir" ]; then
      echo "  partial: $skill is not installed for both Claude Code and Codex; move ~/.claude/skills/$skill and ~/.agents/skills/$skill aside and rerun" >&2
      continue
    fi
    npx -y skills add "$repo" -g -y -s "$skill" -a claude-code -a codex </dev/null || echo "  failed: $entry"
  done < "$DOTFILES_DIR/agent-skills.txt"
}

setup_macos() {
  echo "=========================================="
  echo "Setting up macOS environment"
  echo "=========================================="

  if ! command -v brew > /dev/null 2>&1; then
    echo "----------------------------------------------"
    echo "Installing Homebrew..."
    echo "----------------------------------------------"
    export NONINTERACTIVE=1
    /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
    eval "$(/opt/homebrew/bin/brew shellenv)"
  fi

  echo "----------------------------------------------"
  echo "Running brew bundle..."
  echo "----------------------------------------------"
  brew bundle --file="$DOTFILES_DIR/Brewfile"

  setup_profile full || return 1
  bootstrap_neovim
  setup_vscode
  setup_cli_tools
  setup_headroom
  setup_launchd
}

setup_linux() {
  echo "=========================================="
  echo "Setting up Linux environment"
  echo "=========================================="

  echo "----------------------------------------------"
  echo "Run apt/yum update..."
  echo "----------------------------------------------"
  apt-get update -y || yum update -y || dnf update -y
  # Only needed when a previous apt run was interrupted.
  [ -f /var/lib/dpkg/lock ] && sudo rm -f /var/lib/dpkg/lock
  [ -f /var/lib/dpkg/lock-frontend ] && sudo rm -f /var/lib/dpkg/lock-frontend
  [ -f /var/cache/apt/archives/lock ] && sudo rm -f /var/cache/apt/archives/lock

  if [ "$WHO" != "root" ]; then
    echo "----------------------------------------------"
    echo "Before installing brew,"
    echo "Install library to install brew requirements"
    echo "----------------------------------------------"
    command -v brew || sudo apt-get install -y build-essential curl file git || sudo yum groupinstall -y 'Development Tools'
    sudo yum install -y curl file git 2>/dev/null
    sudo yum install -y libxcrypt-compat 2>/dev/null
    echo "----------------------------------------------"
    echo "Now, start installing brew"
    echo "----------------------------------------------"
    export NONINTERACTIVE=1
    command -v brew || /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
  fi

  TEST_BREW=$(command -v brew 2>/dev/null)
  TEST_APT=$(command -v apt-get 2>/dev/null)
  TEST_DNF=$(command -v dnf 2>/dev/null)
  TEST_YUM=$(command -v yum 2>/dev/null)

  if [ "$TEST_BREW" ] && [ "$WHO" != "root" ]; then
    echo "----------------------------------------------"
    echo "Brew was installed!!"
    echo "----------------------------------------------"
    eval "$(/home/linuxbrew/.linuxbrew/bin/brew shellenv)"

    echo "----------------------------------------------"
    echo "Run brew doctor..."
    echo "----------------------------------------------"
    brew doctor

    echo "----------------------------------------------"
    echo "Run brew update..."
    echo "----------------------------------------------"
    brew update

    installApps brew
    installAppsNeedsBrew

  elif [ "$TEST_APT" ]; then
    installApps apt-get

  elif [ "$TEST_DNF" ]; then
    installApps dnf

  elif [ "$TEST_YUM" ]; then
    installApps yum
  fi

  setup_profile full || return 1
  setup_cli_tools
  setup_headroom

  install_fzf
  install_ghq
  install_gh_cli

  # for devcontainer
  if [ -e ~/.ssh-hostmachine ]; then
    cp -r ~/.ssh-hostmachine/* ~/.ssh
  fi

  if [ -e ~/.npmrc-hostmachine ]; then
    cp ~/.npmrc-hostmachine ~/.npmrc
  fi
}

if [[ "${BASH_SOURCE[0]}" != "$0" ]]; then
  return 0
fi

if [ "${1:-}" = "--codex-only" ]; then
  shift
  run_codex_sync apply "$@"
  exit $?
fi

if [ "${1:-}" = "--symlinks-only" ]; then
  setup_profile links || exit $?
  echo ""
  echo "=========================================="
  echo "Symlink setup complete!"
  echo "=========================================="
  exit 0
fi

if [ "${1:-}" = "--headroom-only" ]; then
  setup_headroom
  echo ""
  echo "=========================================="
  echo "Headroom setup complete!"
  echo "=========================================="
  exit 0
fi

OS="$(uname -s)"
case "$OS" in
  Darwin) setup_macos || exit 1 ;;
  Linux)  setup_linux || exit 1 ;;
  *)      echo "Unsupported OS: $OS"; exit 1 ;;
esac

echo ""
echo "=========================================="
echo "Setup complete!"
echo "=========================================="
