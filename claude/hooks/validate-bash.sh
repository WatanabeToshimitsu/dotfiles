#!/bin/bash
# Keep stdin for the hook payload; never evaluate the supplied shell command.
exec python3 /dev/fd/3 "${BASH_SOURCE[0]}" 3<<'PY'
import json
import os
from pathlib import Path
import re
import shlex
import sys


LEGACY_PATTERN = re.compile(r"\bgit add (-A|--all|\.($|[ ;|&]))", re.MULTILINE)
TICKET_STATE = re.compile(r"profiles/ticket\b|ticket-browser\.json|(^|[ =])(--session|AGENT_BROWSER_SESSION)[ =][\"']?ticket\b")
HOME = os.path.expanduser("~")
TICKET_PROFILE = os.path.realpath(os.path.join(HOME, ".agent-browser", "profiles", "ticket"))
AGENT_BROWSER = re.compile(r"^agent-browser(@[^/]*)?$")
PATH_OPTIONS = {"--profile", "--config", "AGENT_BROWSER_PROFILE", "AGENT_BROWSER_CONFIG"}
DIRECTORY_CHANGE = re.compile(r"(^|[;&|(\n]\s*)(cd|pushd|popd)\b")
RELATIVE_PATH_OPTION = re.compile(
    r"(--profile|--config|AGENT_BROWSER_PROFILE|AGENT_BROWSER_CONFIG)[ =]+(?![\"']?(/|~|\$HOME\b|\$\{HOME\}))")
NODE_LAUNCHERS = {"node", "npm", "npx", "pnpm", "pnpx", "yarn", "bun", "bunx", "deno", "tsx",
                  "vite", "next", "storybook", "vitest", "jest", "playwright"}
WRAPPERS = {"env": {"-u", "--unset", "-C", "--chdir"}, "exec": {"-a"},
            "nohup": set(), "time": set(), "command": set()}
ASSIGNMENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
SHELLS = {"bash", "sh", "zsh", "dash", "ksh", "eval", "source", "xargs"}
GIT_VALUE_OPTIONS = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--config-env", "--attr-source"}
working_directory = os.getcwd()


def launched_program(arguments):
    words = list(arguments)
    while words:
        if ASSIGNMENT.match(words[0]):
            words.pop(0)
        elif words[0] == "rtk":
            words = words[2:] if words[1:2] == ["proxy"] else words[1:]
        elif words[0] in WRAPPERS:
            wrapper = words.pop(0)
            while words and words[0].startswith("-"):
                option = words.pop(0)
                if option == "--":
                    break
                if wrapper == "env" and option.startswith("-S"):
                    try:
                        words = shlex.split(option[2:] or (words.pop(0) if words else "")) + words
                    except ValueError:
                        return None
                    break
                if option in WRAPPERS[wrapper] and words:
                    words.pop(0)
        else:
            return words[0]
    return None


def names_ticket_path(word, bare=False):
    for value in (word, word.split("=", 1)[-1]):
        value = re.sub(r"^~(?=/|$)|\$\{HOME\}|\$HOME\b", lambda _: HOME, value)
        if not value or ("/" not in value and not bare):
            continue
        resolved = os.path.realpath(os.path.join(working_directory, os.path.normpath(value)))
        if resolved == TICKET_PROFILE or resolved.startswith(TICKET_PROFILE + os.sep) or \
                os.path.basename(resolved) == "ticket-browser.json":
            return True
    return False


def adds_all(arguments):
    """Whether arguments run git add on every file: -A, --all, or a pathspec naming the whole tree."""
    words = command_words(arguments)
    if not words or Path(words[0]).name != "git":
        return False
    literal = any(word.startswith("GIT_LITERAL_PATHSPECS=") and
                  word.split("=", 1)[1].lower() not in {"", "0", "false", "no", "off"}
                  for word in arguments[:len(arguments) - len(words)])
    rest = iter(words[1:])
    for word in rest:
        if not word.startswith("-"):
            break
        literal = literal or word == "--literal-pathspecs"
        if word in GIT_VALUE_OPTIONS:
            next(rest, None)
    else:
        return False
    if word != "add":
        return False
    options = True
    for argument in rest:
        if argument == "--" and options:
            options = False
        elif options and argument.startswith("-"):
            if argument == "--all" or (not argument.startswith("--") and "A" in argument):
                return True
        elif argument and os.path.normpath((argument if literal else argument.removeprefix(":/")) or ".") == ".":
            return True
    return False


sys.dont_write_bytecode = True
parser_dir = Path(sys.argv[1]).resolve().parent
sys.path.insert(0, str(parser_dir))
try:
    if not (parser_dir / "_shell_parser.py").is_file():
        raise ImportError
    from _shell_parser import (LenientParser, OpaquePositionalEval, ShellParser, UNMODELED_SHELL,
                               UnsupportedShell, child_shell_commands, command_words, shell_script)
except ImportError:
    print("Required shell parser is unavailable", file=sys.stderr)
    raise SystemExit(2)


class Commands(ShellParser):
    """Recognize simple data commands; retain the old check for other syntax."""

    def __init__(self, source):
        super().__init__(source)
        self.forbidden = False
        self.ticket_state = False
        self.changes_directory = False
        self.relative_agent_browser_path = False
        self.unknown = False
        self.shell_text = False
        self.node_launch = False
        self.argvs = []

    def finish(self, arguments):
        if not arguments:
            return
        self.argvs.append(arguments)
        text, _ = shell_script(command_words(arguments))
        if adds_all(arguments) or (text is not None and stages_all(text)):
            self.forbidden = True
        if Path(launched_program(arguments) or "").name in NODE_LAUNCHERS:
            self.node_launch = True
        if arguments[0] in {"cd", "pushd", "popd"}:
            self.changes_directory = True
        bare = [value for option, value in zip(arguments, arguments[1:]) if option in PATH_OPTIONS]
        bare += [word.split("=", 1)[1] for word in arguments
                 if "=" in word and word.split("=", 1)[0] in PATH_OPTIONS]
        runs_agent_browser = any(AGENT_BROWSER.match(Path(word).name) for word in arguments)
        if runs_agent_browser and any(
                not re.match(r"^(/|~(/|$)|\$HOME\b|\$\{HOME\})", value) for value in bare):
            self.relative_agent_browser_path = True
        if runs_agent_browser and (
                TICKET_STATE.search(" ".join(arguments)) or
                any(names_ticket_path(word) for word in arguments) or
                any(names_ticket_path(value, bare=True) for value in bare)):
            self.ticket_state = True
            return
        if arguments[0] == "rtk":
            arguments = arguments[1:]
            if arguments[:1] == ["proxy"]:
                arguments = arguments[1:]
        while len(arguments) > 1 and arguments[0] == "git":
            option = arguments[1]
            if (option not in {"--no-optional-locks", "--literal-pathspecs"}
                    and not option.startswith(("-C", "-c"))):
                break
            # New options must not suppress the fallback over executable config.
            if option == "--literal-pathspecs" or option.startswith("-c"):
                self.unknown = self.shell_text = True
            arguments = ["git", *arguments[3 if option in {"-C", "-c"} else 2:]]
        if arguments[:2] == ["git", "add"]:
            return
        # Only these commands are known to treat their arguments/stdin as data.
        if arguments[:1] in [["cat"], ["echo"], ["printf"]]:
            return
        if len(arguments) >= 2 and arguments[0] == "git" and arguments[1] in {
            "commit", "status", "diff", "log", "show", "rev-parse",
        }:
            return
        if len(arguments) >= 3 and arguments[0] == "gh" and (
            arguments[1] in {"pr", "issue"} and
            arguments[2] in {"create", "edit", "comment", "view", "list"}
        ):
            return
        self.unknown = True
        # Why not every other command: only a shell, eval, xargs, a script path, or arguments
        # that spell an all-files add can run text this parser did not see as a command.
        program = launched_program(arguments) or ""
        if (program == "." or any(mark in program for mark in ("/", "$", "<substitution>")) or
                SHELLS & {Path(word).name for word in arguments} or
                LEGACY_PATTERN.search(" ".join(arguments))):
            self.shell_text = True


class LenientCommands(LenientParser, Commands):
    """Apply the same policy to commands located in text Commands rejects."""


def stages_all(text):
    spawned = Commands(text)
    try:
        spawned.parse()
    except (UnsupportedShell, RecursionError):
        return bool(LEGACY_PATTERN.search(text))
    return spawned.forbidden or (spawned.shell_text and bool(LEGACY_PATTERN.search(text)))


try:
    payload = json.load(sys.stdin)
    if payload.get("tool_name") != "Bash":
        sys.exit(0)
    command = payload.get("tool_input", {}).get("command", "")
    background = payload.get("tool_input", {}).get("run_in_background") is True
    if isinstance(payload.get("cwd"), str) and os.path.isabs(payload["cwd"]):
        working_directory = payload["cwd"]
    if not isinstance(command, str):
        sys.exit(0)
except (ValueError, AttributeError):
    sys.exit(0)

def guard_reason(command, background):
    commands = parsed = Commands(command)
    try:
        commands.parse()
    except (UnsupportedShell, RecursionError):
        commands.unknown = True
        lenient = parsed = LenientCommands(command)
        try:
            if UNMODELED_SHELL.search(command):
                raise UnsupportedShell()
            lenient.parse()
        except (UnsupportedShell, RecursionError):
            lenient.shell_text = True
        commands.forbidden |= lenient.forbidden
        commands.shell_text |= lenient.shell_text

    # Why not track cd targets: the hook never evaluates the command, so a relative
    # agent-browser path after a directory change cannot be resolved; refuse it.
    if commands.ticket_state or (
            commands.changes_directory and commands.relative_agent_browser_path) or (
            commands.unknown and "agent-browser" in command and (
                TICKET_STATE.search(command) or
                (DIRECTORY_CHANGE.search(command) and RELATIVE_PATH_OPTION.search(command)))):
        return "Use ticket-browser for the ticket browser session and profile."
    if commands.forbidden or (commands.shell_text and LEGACY_PATTERN.search(command)) or (
            any(stages_all(text) for text in child_shell_commands(parsed, parsed.argvs))):
        return "Do not git-add all files. Specify the file name(s) to add."
    if background and commands.node_launch:
        return "Start long-running Node processes through the launch gate: launchgate run -- <command>"


try:
    reason = guard_reason(command, background)
except OpaquePositionalEval as error:
    reason = str(error)
if reason:
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": "deny",
        "permissionDecisionReason": reason,
    }}))
PY
