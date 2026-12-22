"""Guard one single-output experiment step on a local filesystem."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import sys


def digest(value):
    return hashlib.sha256(json.dumps(value).encode()).hexdigest()


def file_hash(stream):
    result = hashlib.sha256()
    for block in iter(lambda: stream.read(1024 * 1024), b""):
        result.update(block)
    return result.hexdigest()


def input_hash(path):
    try:
        target = path.resolve(strict=True)
        if not path.is_file():
            raise ValueError("missing or non-regular input")
        with path.open("rb") as stream:
            contents = file_hash(stream)
    except (OSError, RuntimeError):
        raise ValueError("cannot resolve or read input") from None
    return digest([str(path), str(target), contents])


def signature(args):
    return {
        "inputs": [input_hash(path) for path in args.input],
        "command": digest([os.getcwd(), args.command]),
        "parameters": digest(args.param),
    }


def output_hash(name, opener):
    with open(name, "rb", opener=opener) as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or not info.st_size:
            raise ValueError("expected a nonempty regular output")
        return file_hash(stream)


def run(args):
    # Pin the directory across link changes without requiring permission to list it.
    access = getattr(os, "O_SEARCH", getattr(os, "O_PATH", os.O_RDONLY))
    directory = os.open(args.output.parent, access | os.O_DIRECTORY)
    try:
        run_step(args, directory)
    finally:
        os.close(directory)


def run_step(args, directory):
    output = args.output

    def open_here(name, flags):
        return os.open(name, flags | os.O_NOFOLLOW | os.O_NONBLOCK, 0o666, dir_fd=directory)

    def exists(name):
        try:
            os.stat(name, dir_fd=directory, follow_symlinks=False)
            return True
        except FileNotFoundError:
            return False

    def check_directory():
        if not os.path.samefile(output.parent, directory):
            raise ValueError("output directory changed during the step")

    receipt = output.name + ".ml-run.json"
    if exists(receipt):
        with open(receipt, "rb", opener=open_here) as record:
            if not stat.S_ISREG(os.fstat(record.fileno()).st_mode):
                raise ValueError("invalid receipt")
            try:
                saved = json.load(record)
            except ValueError:
                raise ValueError("step in progress or incomplete receipt") from None
        current = {**signature(args), "output": output_hash(output.name, open_here)}
        if saved != current:
            if not isinstance(saved, dict) or saved.keys() != current.keys():
                raise ValueError("invalid receipt")
            changed = [key for key in current if current[key] != saved[key]]
            raise ValueError("changed: " + ", ".join(changed))
        check_directory()
        print("reuse: matching step and output")
        return

    # Exclusive creation reserves this output even before the child writes it.
    with open(receipt, "x", opener=open_here) as record:
        try:
            if exists(output.name):
                raise ValueError("existing output has no verified receipt")
            before = signature(args)
            check_directory()
            if subprocess.run(args.command).returncode:
                raise ValueError("step failed")
            result = output_hash(output.name, open_here)
            if signature(args) != before:
                raise ValueError("inputs changed during the step")
            check_directory()
            json.dump({**before, "output": result}, record)
            record.flush()
        except BaseException:
            os.unlink(receipt, dir_fd=directory)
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
