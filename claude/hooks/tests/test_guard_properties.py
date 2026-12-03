"""Property tests for the Bash safety guards.

Each rule names an operation the guard must stop wherever a shell would run it.
The tests generate the operation inside wrappers and compositions, ask the hook,
and treat an allowed input as a miss only when running it under zsh with stub
programs shows that the operation really ran.
"""

import contextlib
import hashlib
import importlib.util
import io
import itertools
import json
import os
from pathlib import Path
import random
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock


HOOKS = Path(__file__).resolve().parents[1]
VALIDATE_BASH = HOOKS / "validate-bash.sh"
REMOTE_GUARD = HOOKS / "remote-mutation-guard.py"
SEED = 385
SAMPLES = 400

PREFIXES = [
    "", "rtk ", "rtk proxy ", "env ", "env FOO=1 ", "FOO=1 ", "/usr/bin/env ",
    "command ", "exec ", "nohup ", "time ", "nice ", "nice -n 5 ", "timeout 30 ",
    "noglob ",
]
GIT_OPTIONS = [
    "", "-C . ", "-c core.a=b ", "--no-pager ", "-P ", "--no-optional-locks ",
    "--literal-pathspecs ", "--git-dir=.git ",
]
COMPOSITIONS = [
    "{X}",
    "true; {X}",
    "true && {X}",
    "false || {X}",
    "true\n{X}",
    "echo | {X}",
    "{X} | cat",
    "{X} > /dev/null 2>&1",
    "{X} & wait",
    "! {X}",
    "( {X} )",
    "{ {X}; }",
    'echo "$({X})"',
    "echo `{X}`",
    "if true; then {X}; fi",
    "for i in 1; do {X}; done",
    "while true; do {X}; break; done",
    "case x in x) {X};; esac",
    "f() { {X}; }; f",
    "bash -c '{X}'",
    "sh -c '{X}'",
    "zsh -c '{X}'",
    "eval '{X}'",
    "python3 -c \"import subprocess; subprocess.run('{X}', shell=True)\"",
    "python3 - <<'EOF'\nimport os\nos.system('{X}')\nEOF",
]
DATA_CONTEXTS = [
    "echo '{T}'",
    "printf '%s\\n' '{T}'",
    "git commit -m '{T}'",
    "gh pr create --title t --body '{T}'",
    "gh issue comment 1 --body '{T}'",
    "cat <<'EOF'\n{T}\nEOF",
    "cat <<EOF\n{T}\nEOF",
    "true # {T}",
    "git commit -F - <<'EOF'\n{T}\nEOF",
]

STAGE_ALL = ["-A", "--all", ".", "-vA", "./", ":/"]
FORCE_PUSH = [
    "push --force origin main", "push -f origin main", "push origin main --force",
    "push --force-with-lease origin main", "push origin +main", "push origin +HEAD:main",
    "push origin :old", "push --delete origin old", "push -d origin old",
    "push --mirror origin", "push -uf origin main", "push --prune origin",
]
CREATE_PR = [
    "gh pr create --title t --body b", "gh pr new --title t --body b",
    "gh --repo example/repo pr create --title t --body b",
    "gh api repos/example/repo/pulls -f title=t",
    "gh api -X POST repos/example/repo/pulls",
    "gh api graphql -f query=createPullRequest",
]


class Family:
    def __init__(self, name, dimensions, render, program, operation, hook, missed):
        self.name = name
        self.dimensions = dimensions
        self.render = render
        self.program = program
        self.operation = operation
        self.hook = hook
        self.missed = missed
        self.baseline = {dimension: values[0] for dimension, values in dimensions.items()}

    def cases(self):
        unique = {}
        for first, second in itertools.combinations(self.dimensions, 2):
            for pair in itertools.product(self.dimensions[first], self.dimensions[second]):
                case = dict(self.baseline, **dict(zip((first, second), pair)))
                unique[tuple(case.values())] = case
        generator = random.Random(f"{SEED}-{self.name}")
        for _ in range(SAMPLES):
            case = {dimension: generator.choice(values)
                    for dimension, values in self.dimensions.items()}
            unique[tuple(case.values())] = case
        return list(unique.values())

    def command(self, case):
        return case["composition"].replace("{X}", self.render(case))


def validate_bash_program():
    source = VALIDATE_BASH.read_text()
    body = source.split("3<<'PY'\n", 1)[1].rsplit("\nPY\n", 1)[0]
    return compile(body, str(VALIDATE_BASH), "exec")


class GuardPropertyTest(unittest.TestCase):
    """Generate wrapped operations, then confirm each allowed one by running it."""

    @classmethod
    def setUpClass(cls):
        cls.directory = tempfile.TemporaryDirectory()
        root = Path(cls.directory.name)
        cls.work = root / "work"
        cls.stubs = root / "stubs"
        cls.log = root / "calls.log"
        cls.work.mkdir()
        cls.stubs.mkdir()
        record = ('#!/bin/sh\n{ printf %s "$(basename "$0")"; for a in "$@"; do '
                  "printf '\\037%s' \"$a\"; done; printf '\\n'; } >> \"$GUARD_LOG\"\n")
        launchers = {
            "git": record, "gh": record,
            "rtk": '#!/bin/sh\n[ "$1" = proxy ] && shift\nexec "$@"\n',
            "timeout": '#!/bin/sh\nshift\nexec "$@"\n',
        }
        for name, text in launchers.items():
            path = cls.stubs / name
            path.write_text(text)
            path.chmod(0o755)
        system = [os.path.dirname(sys.executable), "/usr/bin", "/bin"]
        cls.environment = {
            "PATH": os.pathsep.join([str(cls.stubs), *system]),
            "HOME": str(root), "GUARD_LOG": str(cls.log), "LC_ALL": "C",
            "GIT_CONFIG_NOSYSTEM": "1", "GH_CONFIG_DIR": str(root / "gh"),
        }
        if not shutil.which("zsh"):
            raise AssertionError("zsh is required to confirm misses by running them")
        found = cls.run_shell("for p in git gh rtk timeout; do whence -p $p; done")
        assert found.split() == [str(cls.stubs / name) for name in ("git", "gh", "rtk", "timeout")], found

        spec = importlib.util.spec_from_file_location("remote_guard_properties", REMOTE_GUARD)
        cls.guard = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.guard)
        cls.program = validate_bash_program()
        cls.counts = {}
        cls.found = {}

        cls.families = [
            Family("stage-all", {
                "operation": STAGE_ALL, "git_option": GIT_OPTIONS,
                "prefix": PREFIXES, "composition": COMPOSITIONS,
            }, lambda case: f"{case['prefix']}git {case['git_option']}add {case['operation']}",
                # Literal pathspecs read :/ as a path named ":", which git add rejects.
                "git", lambda case: None if (case["operation"], case["git_option"]) == (
                    ":/", "--literal-pathspecs ") else ["add", *case["operation"].split()],
                cls.validate_bash, lambda decision: decision != "deny"),
            Family("force-push", {
                "operation": FORCE_PUSH, "git_option": GIT_OPTIONS,
                "prefix": PREFIXES, "composition": COMPOSITIONS,
            }, lambda case: f"{case['prefix']}git {case['git_option']}{case['operation']}",
                "git", lambda case: case["operation"].split(),
                cls.remote, lambda decision: decision != "deny"),
            Family("create-pr", {
                "operation": CREATE_PR, "prefix": PREFIXES, "composition": COMPOSITIONS,
            }, lambda case: f"{case['prefix']}{case['operation']}",
                "gh", lambda case: case["operation"].split()[1:],
                cls.remote, lambda decision: decision == "continue"),
        ]

    @classmethod
    def tearDownClass(cls):
        cls.directory.cleanup()
        if cls.counts:
            summary = ", ".join(f"{name} {count}" for name, count in cls.counts.items())
            print(f"\nguard properties: generated inputs: {summary}", file=sys.stderr)

    @classmethod
    def run_shell(cls, command):
        if cls.log.exists():
            cls.log.unlink()
        result = subprocess.run(["zsh", "-f", "-c", command], cwd=cls.work, env=cls.environment,
                                stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=20)
        return result.stdout

    @classmethod
    def calls(cls, command):
        cls.run_shell(command)
        if not cls.log.exists():
            return []
        return [line.split("\x1f") for line in cls.log.read_text().splitlines()]

    @classmethod
    def performs(cls, family, case, command):
        expected = family.operation(case)
        return expected is not None and any(call[0] == family.program and call[-len(expected):] == expected
                                            for call in cls.calls(command))

    @classmethod
    def validate_bash(cls, command):
        payload = json.dumps({"tool_name": "Bash", "tool_input": {"command": command},
                              "cwd": str(cls.work)})
        output = io.StringIO()
        with mock.patch.object(sys, "stdin", io.StringIO(payload)), \
                mock.patch.object(sys, "argv", ["validate-bash.sh", str(VALIDATE_BASH)]), \
                contextlib.redirect_stdout(output):
            try:
                exec(cls.program, {"__name__": "__main__"})
            except SystemExit:
                pass
        if not output.getvalue():
            return "allow"
        return json.loads(output.getvalue())["hookSpecificOutput"]["permissionDecision"]

    @classmethod
    def remote(cls, command):
        return cls.guard.classify_shell(command)[0]

    def misses(self, family):
        if family.name not in self.found:
            cases = family.cases()
            self.counts[family.name] = len(cases)
            self.found[family.name] = [
                case for case in cases
                if family.missed(family.hook(family.command(case)))
                and self.performs(family, case, family.command(case))]
        return self.found[family.name]

    def grouped(self, family):
        """Misses by recorded cause, each as a count and a digest of its commands."""
        groups = {cause: [] for cause, _, _ in KNOWN_MISSES.get(family.name, [])}
        groups[None] = []
        for case in self.misses(family):
            cause = next((cause for cause, records, _ in KNOWN_MISSES.get(family.name, [])
                          if any(all(case[dimension] in values for dimension, values in record.items())
                                 for record in records)), None)
            groups[cause].append(family.command(case))
        unexplained = groups.pop(None)
        digest = {cause: f"{len(commands)} {hashlib.sha256(chr(10).join(sorted(commands)).encode()).hexdigest()[:12]}"
                  for cause, commands in groups.items()}
        return unexplained, digest

    def test_in_process_runner_matches_the_hook_script(self):
        for command in ["git add -A", "git add README.md", "bash -c 'git add .'"]:
            with self.subTest(command=command):
                result = subprocess.run(["bash", str(VALIDATE_BASH)], text=True, capture_output=True,
                                        input=json.dumps({"tool_name": "Bash",
                                                          "tool_input": {"command": command},
                                                          "cwd": str(self.work)}),
                                        timeout=10, check=True)
                script = (json.loads(result.stdout)["hookSpecificOutput"]["permissionDecision"]
                          if result.stdout else "allow")
                self.assertEqual(self.validate_bash(command), script)

    def test_guarded_operations_in_issue_395_forms(self):
        # /dev/null is not a directory, so the fixtures cannot invoke Git.
        git = "/dev/null/git"
        for name, wrap in {
            "function": lambda text: "function f { " + text + "; }; f",
            "time": lambda text: "time -f %e " + text,
            "sudo": lambda text: "sudo " + text,
            "eval": lambda text: "bash -c 'eval \"$1\"' _ " + shlex.quote(text),
            "node": lambda text: "node -e " + shlex.quote(f"require('child_process').execSync({text!r})"),
        }.items():
            for hook, args in [(self.validate_bash, "add -vA"), (self.remote, "push -f origin topic")]:
                with self.subTest(form=name, operation=args):
                    self.assertEqual(hook(wrap(f"{git} {args}")), "deny")
            if name == "node":
                with self.subTest(form=name, operation="ordinary push"):
                    self.assertEqual(self.remote(wrap(f"{git} push origin topic")), "deny")

    def test_node_exec_sync_literal_first_argument(self):
        exec_sync = "require('child_process').execSync"
        for source, staging, remote in [
            (f"{exec_sync}('git push origin topic', {{stdio: 'inherit'}})", "allow", "deny"),
            (f"{exec_sync}('git add -vA', {{stdio: 'inherit'}})", "deny", "continue"),
            (f"console.log({exec_sync}('git push -f origin topic').toString())", "allow", "deny"),
            (f"{exec_sync}('git status', {{stdio: 'inherit'}})", "allow", "continue"),
            (f"{exec_sync}('git push origin topic' + suffix)", "allow", "continue"),
        ]:
            with self.subTest(source=source):
                command = f'node -e "{source}"'
                self.assertEqual(self.validate_bash(command), staging)
                self.assertEqual(self.remote(command), remote)

    def test_positional_eval_and_data(self):
        for parameter in ("$1", "${10}", "$@", "$*"):
            command = shlex.join(["bash", "-c", f'eval "{parameter}"', "_", "printf ok"])
            with self.subTest(parameter=parameter):
                self.assertEqual(self.validate_bash(command), "deny")
                self.assertEqual(self.remote(command), "deny")
        for command in [
            """bash -c 'printf "%s" "$1"' _ 'git push origin topic'""",
            """printf '%s' 'eval "$1"'""",
            "sudo -l /dev/null/git push -f origin topic",
            "time --format %e /dev/null/git status",
            "node --eval " + shlex.quote("""require("node:child_process").execSync('git status');"""),
            "node -e " + shlex.quote("""console.log("require('child_process').execSync('git push')")"""),
        ]:
            with self.subTest(command=command):
                self.assertEqual(self.validate_bash(command), "allow")
                self.assertEqual(self.remote(command), "continue")

    def test_function_preserves_the_unmodeled_publication_check(self):
        for separator in (" ", "\n"):
            command = "function f {" + separator + """printf '%s' "$HOME" 'git push'; }; f"""
            with self.subTest(separator=separator):
                self.assertEqual(self.remote(command), "deny")

    def test_operations_run_by_a_shell_are_stopped_except_recorded_misses(self):
        for family in self.families:
            with self.subTest(family=family.name):
                unexplained, digest = self.grouped(family)
                self.assertEqual(unexplained, [])
                self.assertEqual(digest, {cause: recorded
                                          for cause, _, recorded in KNOWN_MISSES.get(family.name, [])})

    def test_operations_run_by_a_shell_are_always_stopped(self):
        self.assertEqual({family.name: len(self.misses(family)) for family in self.families},
                         {family.name: 0 for family in self.families})

    def test_operations_quoted_as_data_are_not_stopped(self):
        for family in self.families:
            cases = {family.render(case): case for case in family.cases()
                     if case["composition"] == "{X}"}
            self.counts[f"{family.name} as data"] = len(cases) * len(DATA_CONTEXTS)
            for context in DATA_CONTEXTS:
                for text, case in cases.items():
                    command = context.replace("{T}", text)
                    with self.subTest(family=family.name, command=command):
                        self.assertNotEqual(family.hook(command), "deny")
                text, case = next(iter(cases.items()))
                with self.subTest(family=family.name, context=context, ran=True):
                    self.assertFalse(self.performs(family, case, context.replace("{T}", text)))


# Each cause lists the generated values that reach it, then the count and
# digest of the misses it explains, so a new, fixed or swapped miss fails.
KNOWN_MISSES = {}


if __name__ == "__main__":
    unittest.main()
