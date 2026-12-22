"""Install the optional Antigravity hook alongside existing user hooks."""

import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]
HOME = Path.home()
CONFIG = HOME / ".gemini/config"
HOOKS = CONFIG / "hooks.json"
OWNED = CONFIG / ".dotfiles-agent-handoff.json"
KEY = "agent-handoff"


def unique(pairs):
    if len(dict(pairs)) != len(pairs):
        raise ValueError("duplicate JSON key")
    return dict(pairs)


def read(path):
    if path.exists() and not path.is_file():
        raise ValueError("expected a regular file")
    value = json.loads(path.read_bytes(), object_pairs_hook=unique) if path.exists() else {}
    if not isinstance(value, dict):
        raise ValueError("expected a JSON object")
    json.dumps(value, allow_nan=False)
    return value


def write(path, value):
    with tempfile.NamedTemporaryFile(dir=CONFIG, delete=False) as tmp:
        tmp.write((json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode())
    os.replace(tmp.name, path)


def install(remove, dry_run):
    if not remove:
        # Upgrade an existing managed checkout without relinking unrelated dotfiles.
        status = HOME / ".claude/hooks/herdr-session-status.py"
        if not status.is_symlink() or status.resolve() != ROOT / "claude/hooks/herdr-session-status.py":
            return
        link = status.with_name("agent-handoff.py")
        script = ROOT / "claude/hooks/agent-handoff.py"
        if not link.exists() and not link.is_symlink():
            link.symlink_to(script)
        if not link.is_file() or link.resolve() != script:
            raise ValueError("conflicting handoff script")
        if not shutil.which("agy") or not shutil.which("herdr"):
            return

    if any(p.is_symlink() for p in (CONFIG.parent, CONFIG, HOOKS, OWNED)):
        raise ValueError("refusing a symlink in Antigravity configuration")
    doc, owned = read(HOOKS), read(OWNED)
    if remove:
        if not owned or (KEY in doc and doc[KEY] != owned):
            raise ValueError("review edited Antigravity handoff before uninstall")
        if not dry_run:
            if KEY in doc:
                del doc[KEY]
                write(HOOKS, doc)
            OWNED.unlink()
        return

    group = read(ROOT / "gemini/antigravity-hooks.json")[KEY]
    if KEY in doc and doc[KEY] != group and (not owned or doc[KEY] != owned):
        raise ValueError("conflicting Antigravity handoff")
    helper = CONFIG / "hooks/herdr-agent-state.sh"
    if helper.parent.is_symlink() or helper.is_symlink():
        raise ValueError("refusing a symlink in Antigravity integration")
    if "herdr" not in doc and not helper.exists():
        CONFIG.mkdir(mode=0o700, parents=True, exist_ok=True)
        subprocess.run(["herdr", "integration", "install", "antigravity-cli"], check=True, capture_output=True)
        doc = read(HOOKS)
    native = doc.get("herdr")
    commands = native.get("PreInvocation") if isinstance(native, dict) else None
    if (not helper.is_file() or not helper.stat().st_size or not isinstance(commands, list) or not any(
            isinstance(item, dict) and item.get("type") == "command" and isinstance(item.get("command"), str)
            and shlex.split(item["command"]) == ["bash", str(helper), "session"] for item in commands)):
        raise ValueError("review existing Antigravity hooks and repair the Herdr integration")
    if doc.get(KEY) != group:
        doc[KEY] = group
        write(HOOKS, doc)
        write(OWNED, group)


if __name__ == "__main__":
    try:
        install("uninstall" in sys.argv, "--dry-run" in sys.argv)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        sys.exit(f"Agent handoff setup failed: {error}")
