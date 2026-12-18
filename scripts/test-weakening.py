#!/usr/bin/env python3
"""Flag test weakening in a git range: removed tests or assertions, added skips, tests CI stops running.

Prints one line per finding; with --github, as workflow warning annotations.
Exits 0 either way: a finding asks a reader to look, it does not prove harm.
"""

import argparse
import re
import subprocess
import sys

TEST_PATH = re.compile(r"(^|/)(tests?/|test_[^/]*\.py$|[^/]*_test\.[^/]*$|[^/]*\.test\.[^/]*$)")
ASSERTION = re.compile(r"\bassert\w*\b|\.fail\(|\bfail\b|\bexpect\(")
TEST_NAME = re.compile(r"^\s*(?:async\s+)?def\s+(test\w*)\s*\(")
CASE_LINE = re.compile(r"^\s*(run_case|expect_\w+|assert_\w+|check_\w+)\s")
SKIP = re.compile(r"@unittest\.skip|\bskip(Test|If|Unless)\b|expectedFailure|pytest\.mark\.(skip|xfail)"
                  r"|\b(it|test|describe)\.skip\(|\bx(it|describe)\(")
CI_TEST_FILE = re.compile(r"\btest[_-][\w*.-]*\.(?:py|sh|zsh)\b")
WORKFLOWS = ".github/workflows/"


def git(*args):
    return subprocess.run(["git", *args], capture_output=True, text=True, check=True).stdout


def show(rev, path):
    shown = subprocess.run(["git", "show", f"{rev}:{path}"], capture_output=True, text=True)
    return shown.stdout if shown.returncode == 0 else ""


def count(pattern, text):
    return sum(1 for line in text.splitlines() if pattern.search(line))


def matches(pattern, text):
    return {match.group(1) for line in text.splitlines() if (match := pattern.search(line))}


def case_lines(text):
    return {" ".join(line.split()).rstrip(" \\") for line in text.splitlines() if CASE_LINE.search(line)}


def ci_test_files(rev, paths):
    return {name for path in paths for name in CI_TEST_FILE.findall(show(rev, path))}


def findings(base, head):
    changes = [line.split("\t", 1) for line in git("diff", "--name-status", "--no-renames", base, head).splitlines()]
    workflows = [path for _, path in changes if path.startswith(WORKFLOWS)]
    for name in sorted(ci_test_files(base, workflows) - ci_test_files(head, workflows)):
        yield WORKFLOWS, f"CI no longer runs {name}"
    for change, path in changes:
        if not TEST_PATH.search(path):
            continue
        if change == "D":
            yield path, "test file deleted"
            continue
        before, after = show(base, path), show(head, path)
        old, new = count(ASSERTION, before), count(ASSERTION, after)
        if new < old:
            yield path, f"assertion lines {old} -> {new}"
        for name in sorted(matches(TEST_NAME, before) - matches(TEST_NAME, after)):
            yield path, f"test removed: {name}"
        gone = case_lines(before) - case_lines(after)
        if gone:
            yield path, f"{len(gone)} case line(s) removed, e.g. {min(gone)[:80]}"
        added = count(SKIP, after) - count(SKIP, before)
        if added > 0:
            yield path, f"skip markers +{added}"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base")
    parser.add_argument("head", nargs="?", default="HEAD")
    parser.add_argument("--github", action="store_true", help="print GitHub Actions warning annotations")
    args = parser.parse_args()
    base = git("merge-base", args.base, args.head).strip()
    for path, message in findings(base, args.head):
        print(f"::warning file={path}::test weakening: {message}" if args.github else f"{path}: {message}")


if __name__ == "__main__":
    sys.exit(main())
