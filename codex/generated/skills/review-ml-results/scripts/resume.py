"""Guard one single-output experiment step on a local filesystem."""

import argparse
from functools import partial
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys


def digest(value):
    return hashlib.sha256(json.dumps(value).encode()).hexdigest()


def file_hash(path):
    if not path.is_file():
        raise ValueError("missing or non-regular input or output")
    result = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(block)
    return result.hexdigest()


def input_hash(path):
    try:
        target = path.resolve(strict=True)
        contents = file_hash(path)
    except (OSError, RuntimeError):
        raise ValueError("cannot resolve or read input") from None
    return digest([str(path), str(target), contents])


def signature(args):
    return {
        "inputs": [input_hash(path) for path in args.input],
        "command": digest([os.getcwd(), args.command]),
        "parameters": digest(args.param),
    }


def output_hash(path):
    if path.is_symlink() or not path.is_file() or not path.stat().st_size:
        raise ValueError("expected a nonempty regular output")
    return file_hash(path)


def run(args):
    # Keep reservation and cleanup in the same directory across renames and link changes.
    # Opening a known file only needs search access to its parent.
    access = getattr(os, "O_SEARCH", getattr(os, "O_PATH", os.O_RDONLY))
    directory = os.open(args.output.parent, access | os.O_DIRECTORY)
    try:
        run_step(args, directory)
    finally:
        os.close(directory)


def run_step(args, directory):
    output = args.output

    def check_directory():
        if not os.path.samefile(output.parent, directory):
            raise ValueError("output directory changed during the step")

    receipt = output.with_name(output.name + ".ml-run.json")
    if os.path.lexists(receipt):
        if receipt.is_symlink() or not receipt.is_file():
            raise ValueError("invalid receipt")
        try:
            saved = json.loads(receipt.read_bytes())
        except ValueError:
            raise ValueError("step in progress or incomplete receipt") from None
        current = {**signature(args), "output": output_hash(output)}
        if saved != current:
            if not isinstance(saved, dict) or saved.keys() != current.keys():
                raise ValueError("invalid receipt")
            changed = [key for key in current if current[key] != saved[key]]
            raise ValueError("changed: " + ", ".join(changed))
        check_directory()
        print("reuse: matching step and output")
        return

    # Exclusive creation reserves this output even before the child writes it.
    with open(receipt.name, "x", opener=partial(os.open, dir_fd=directory)) as record:
        try:
            if os.path.lexists(output):
                raise ValueError("existing output has no verified receipt")
            before = signature(args)
            check_directory()
            if subprocess.run(args.command).returncode:
                raise ValueError("step failed")
            result = output_hash(output)
            if signature(args) != before:
                raise ValueError("inputs changed during the step")
            check_directory()
            json.dump({**before, "output": result}, record)
            record.flush()
        except BaseException:
            os.unlink(receipt.name, dir_fd=directory)
            raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--input", required=True, type=Path, action="append")
    parser.add_argument("--param", action="append", default=[])
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    if len(args.command) < 2 or args.command.pop(0) != "--":
        parser.error("expected -- followed by the step command")
    try:
        run(args)
    except (OSError, ValueError) as error:
        sys.exit(f"stop: {error}")


if __name__ == "__main__":
    main()
