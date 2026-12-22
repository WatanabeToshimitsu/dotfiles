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

    # The raw header includes both modes and full object IDs. Keep every path.
    raw = subprocess.check_output(["git", "diff", "--raw", "-z", "--no-abbrev", "--no-renames", "--no-relative",
                                   "--ignore-submodules=none", since or base, head, "--"])
    records = iter(raw.split(b"\0")[:-1])
    groups = {}
    for header in records:
        groups.setdefault(header, []).append(os.fsdecode(next(records)))
    print(json.dumps({"full": f"{base}..{head}", "since": since, "groups": list(groups.values())}))


if __name__ == "__main__":
    main()
