"""List paths with identical changes and optionally focus on a reviewed range."""
import argparse
import json
import os
import re
import subprocess


def commit(ref):
    return subprocess.check_output(
        ["git", "rev-parse", "--verify", "--end-of-options", ref + "^{commit}"],
        text=True).strip()


def ancestor(older, newer):
    return subprocess.run(["git", "merge-base", "--is-ancestor", older, newer],
                          stderr=subprocess.PIPE).returncode == 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base")
    parser.add_argument("head")
    parser.add_argument("--reviewed", help="full range previously read by the reviewer")
    args = parser.parse_args()
    head = commit(args.head)
    bases = subprocess.check_output(
        ["git", "merge-base", "--all", commit(args.base), head], text=True).splitlines()
    if len(bases) != 1:
        parser.error("ambiguous merge base")
    base = bases[0]
    since = None
    if args.reviewed:
        old_base, _, old_head = args.reviewed.partition("..")
        if (old_base == base and len(old_head) == len(head) and re.fullmatch("[0-9a-f]+", old_head)
                and ancestor(base, old_head) and ancestor(old_head, head)):
            since = old_head

    def records(*options):
        raw = subprocess.check_output(["git", "diff", "-z", "--no-relative", "--ignore-submodules=none",
                                       *options, since or base, head, "--"])
        return iter(raw.split(b"\0")[:-1])

    # Keep exact groups independent of Git's heuristic pairing of similar files.
    changes = records("--raw", "--no-abbrev", "--no-renames")
    groups = {}
    for header in changes:
        groups.setdefault(header, []).append(os.fsdecode(next(changes)))

    moves = records("--name-status", "--find-renames", "--diff-filter=R")
    renames = []
    for status in moves:
        renames.append({"from": os.fsdecode(next(moves)), "to": os.fsdecode(next(moves)),
                        "similarity": int(status[1:])})
    print(json.dumps({"full": f"{base}..{head}", "since": since,
                      "groups": list(groups.values()), "renames": renames}))


if __name__ == "__main__":
    main()
