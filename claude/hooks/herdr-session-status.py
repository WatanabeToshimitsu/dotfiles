#!/usr/bin/env python3
"""Publish session and turn events from agent hooks to Herdr Spaces."""

from contextlib import suppress
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import subprocess
import sys
import time
import unicodedata

# Keep the original source so any agent can clear the previous session in its pane.
SOURCE = "claude:session-status"
# Each hook runs in its own process. Leave headroom under the clients' ten-second limit.
HERDR_DEADLINE = time.monotonic() + 8
GOAL = re.compile(r"^目的[:：]\s*(.+?)\s+[─—–-]\s+いま[:：]\s*(.+)$")
TASK = re.compile(r"^ユーザーのタスク[:：]\s*(.+)$")
# A Spaces status row holds this many columns at the sidebar width .config/herdr/config.toml pins.
ROW_COLUMNS = 26
EMPTY = dict(task="", task2="", task3="", now="", done="", goal="")
FOOTER_HINT = """Unless a specific output format is required, end the final reply with:
目的: <short stable goal> ─ いま: <current step>
ユーザーのタスク: <action the user needs to take>
Use なし for no action. Start the step with 完了 only when the goal is complete."""


def herdr(*args):
    remaining = HERDR_DEADLINE - time.monotonic()
    if remaining <= 0:
        raise TimeoutError
    result = subprocess.run(
        [os.environ.get("HERDR_BIN_PATH", "herdr"), *args],
        capture_output=True,
        text=True,
        timeout=min(3, remaining),
        check=True,
    )
    return json.loads(result.stdout)["result"] if result.stdout.strip() else {}


def report(kind, target, tokens):
    # An empty value clears the token, and herdr drops a sidebar row that has no value.
    args = [arg for name, value in tokens.items() for arg in ("--token", f"{name}={value}")]
    herdr(kind, "report-metadata", target, "--source", SOURCE, *args)


def codex_pane(panes, session):
    # The shared daemon can register the right session on the wrong pane.
    if not session or not re.fullmatch(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}", session):
        return None
    # Codex 0.179 truncates thread-id to 32 characters including the dots.
    titles = (session, session[:29] + "...")
    matches = [p for p in panes if p.get("agent") == "codex"
               and (p.get("terminal_title") or "").rsplit(" ", 1)[-1] in titles]
    return matches[0] if len(matches) == 1 else None


def target_pane(inherited, session, codex):
    panes = herdr("pane", "list")["panes"]
    if codex:
        return codex_pane(panes, session)
    if session:
        matches = [p for p in panes if (p.get("agent_session") or {}).get("value") == session]
        if matches:
            return matches[0] if len(matches) == 1 else None
    pane = next((p for p in panes if p["pane_id"] == inherited), None)
    if not pane:
        # Only Herdr can resolve the caller's old ID after a pane move.
        pane = herdr("pane", "current", "--current")["pane"]
    if session and (pane.get("agent_session") or {}).get("value") not in (None, session):
        return None
    return pane


def project(cwd):
    """The repository's name, also from one of its worktrees; the directory name outside git."""
    command = ["git", "-C", cwd, "rev-parse", "--path-format=absolute", "--git-common-dir"]
    try:
        common = subprocess.run(command, capture_output=True, text=True, timeout=1).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return os.path.basename(cwd)
    # A worktree's own directory is named after its branch, so the shared .git locates the repo.
    # shortcut: a submodule or a bare repository's worktree shows its directory name, read --show-toplevel if they come up
    return os.path.basename(os.path.dirname(common) if os.path.basename(common) == ".git" else cwd)


def sidebar_rows(text):
    """Wrap to three sidebar rows; the last keeps the rest, which herdr truncates."""
    rows, start, columns = [], 0, 0
    for index, char in enumerate(text):
        # shortcut: an emoji joined by ZWJ can split across rows, upgrade to grapheme clusters if tasks carry them
        wide = unicodedata.east_asian_width(char) in "WF"
        width = 0 if unicodedata.combining(char) else 2 if wide else 1
        if columns + width > ROW_COLUMNS and len(rows) < 2:
            rows.append(text[start:index])
            start, columns = index, 0
        columns += width
    rows.append(text[start:])
    return rows + [""] * (3 - len(rows))


def reply_text(data):
    reply = (data.get("last_assistant_message") or data.get("prompt_response") or "").strip()
    if reply.endswith("</oai-mem-citation>"):
        reply = reply.rpartition("\n<oai-mem-citation>")[0].rstrip()
    return reply


def can_retry(reply):
    # A status suffix would break a machine-readable answer.
    with suppress(json.JSONDecodeError):
        json.loads(reply)
        return False

    # Request a correction only for prose outside fenced code.
    fence = ""
    for line in reply.splitlines():
        line = line.strip()
        if fence:
            if line.startswith(fence) and not line.strip(fence[0]):
                fence = ""
        elif line:
            opening = re.match(r"`{3,}|~{3,}", line)
            if not opening:
                return True
            fence = opening[0]
    return False


def status_fields(reply):
    # Some clients append one short closing note after a separately fenced footer.
    body, _, note = reply.rpartition("\n\n")
    if body.endswith("\n```") and "\n" not in note and len(note) <= 160:
        intro, _, block = body.rpartition("\n\n")
        context = intro.rpartition("\n")[-1] + "\n" + note
        example = re.search(r"(?:例|サンプル|\bexample)(?:です)?[。.:：]?$", context, re.I | re.M)
        if block.startswith("```") and block.count("\n") == 3 and not example:
            reply = body
    lines = [line.strip() for line in reply.splitlines()]
    if lines and lines[-1].startswith("```"):
        lines.pop()
    goal, task = (GOAL.match(lines[-2]), TASK.match(lines[-1])) if len(lines) > 1 else (None, None)
    if not (goal and task) or goal[1].startswith("<"):
        return None
    return goal.group(1).strip(), goal.group(2).strip(), task.group(1).strip()


def footer(reply):
    fields = status_fields(reply)
    if not fields:
        return dict(EMPTY, now="応答済み")
    name, step, task = fields

    if task.rstrip("。") == "なし":
        # Not 完了 anywhere in いま: "#1 完了、#2 は未着手" is partial; claude/CLAUDE.md leads with 完了 only when done.
        done = "✓" if step.startswith("完了") else ""
        return dict(EMPTY, goal=name, now=step, done=done)
    first, second, third = sidebar_rows(task)
    return dict(EMPTY, goal=name, task=first, task2=second, task3=third)


def digest(*parts):
    return hashlib.sha256("\0".join(parts).encode()).hexdigest()


def publish(pane, cwd, tokens, state):
    workspace = pane["workspace_id"]
    # A pane error must not suppress Spaces for a verified destination.
    with suppress(subprocess.SubprocessError):
        report("pane", pane["pane_id"], tokens)
    info = herdr("workspace", "get", workspace)["workspace"]
    if info["pane_count"] > 1:
        # A pending action in another pane takes precedence over a new turn or completion.
        panes = herdr("pane", "list", "--workspace", workspace)["panes"]
        for other in panes:
            if other["workspace_id"] != workspace:
                continue
            status = tokens if other["pane_id"] == pane["pane_id"] else other.get("tokens") or {}
            if status.get("task"):
                tokens = {key: status.get(key, "") for key in tokens}
                break

    label, old = info["label"], info.get("tokens") or {}
    name = tokens["goal"]
    # A cold restart keeps the label but drops Herdr tokens. Persist only a fingerprint.
    own = label in (os.path.basename(cwd), old.get("autoname"), old.get("autoname_prev"))
    if state and not own:
        state.seek(0)
        own = state.read() == digest(cwd, label)
    rename = name and name != label and info["pane_count"] == 1 and own
    # Keep both names until the next successful rename in case this one fails.
    if rename:
        tokens.update(autoname=name, autoname_prev=label)
    report("workspace", workspace, dict(tokens, goal="" if rename or name == label else name))
    if rename:
        herdr("workspace", "rename", workspace, name)
        if state:
            state.seek(0)
            state.truncate()
            state.write(digest(cwd, name))


def main():
    data = json.load(sys.stdin)
    codex = sys.argv[1:] == ["--codex"]
    inherited = os.environ.get("HERDR_PANE_ID")
    if data.get("agent_id") or (not codex and (os.environ.get("HERDR_ENV") != "1" or not inherited)):
        return
    event = data.get("hook_event_name")
    if event not in ("SessionStart", "UserPromptSubmit", "BeforeAgent", "Stop", "AfterAgent"):
        return
    session = data.get("session_id")
    pane = target_pane(inherited, session, codex)
    if not pane and event == "SessionStart":
        # The terminal title or native session registration may still be pending.
        time.sleep(0.25)
        pane = target_pane(inherited, session, codex)
    if not pane:
        return
    tokens = EMPTY.copy()
    if event in ("Stop", "AfterAgent"):
        reply = reply_text(data)
        tokens = footer(reply)
        # Only a runtime that explicitly identifies the first stop can bound a retry.
        if not tokens["goal"] and data.get("stop_hook_active") is False and can_retry(reply):
            if event == "AfterAgent":
                decision, action = "deny", "Keep the original answer and fix only its status footer."
            else:
                decision, action = "block", "Reply with only the two missing status lines."
            reason = f"Do not use tools or redo the work. {action}\n{FOOTER_HINT}"
            print(json.dumps({"decision": decision, "reason": reason}))
            return
    elif event == "BeforeAgent":
        print(json.dumps({"hookSpecificOutput": {"hookEventName": event, "additionalContext": FOOTER_HINT}}))
    elif event == "UserPromptSubmit" and pane.get("agent") in ("claude", "codex"):
        # A missing handoff helper must not prevent the normal sidebar update.
        with suppress(Exception):
            helper = runpy.run_path(str(Path(__file__).resolve().with_name("agent-handoff.py")))
            hint = helper["handoff_hint"](pane["agent"], data)
            if hint:
                print(json.dumps({"hookSpecificOutput": {"hookEventName": event, "additionalContext": hint}}))
    cwd = data.get("cwd") or pane.get("cwd") or ""
    tokens["project"] = project(cwd)
    directory = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state") / "herdr-session-status"
    key = digest(os.environ.get("HERDR_SOCKET_PATH", ""), pane["workspace_id"])
    try:
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        state = (directory / key).open("a+")
    except OSError:
        publish(pane, cwd, tokens, None)
        return
    with state:
        # Serialize the pane update and Spaces selection across concurrent hooks.
        fcntl.flock(state, fcntl.LOCK_EX)
        publish(pane, cwd, tokens, state)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        # Not re-raised: a sidebar label must never block or fail a turn.
        pass
