"""Serve a read-only review of a pinned Git range with local evidence."""
import argparse
import base64
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import time


def git(*args):
    return subprocess.check_output(["git", *args])


def commit(ref):
    return git("rev-parse", "--verify", "--end-of-options", ref + "^{commit}").decode().strip()


DIFF = ("-c", "diff.suppressBlankEmpty=false", "--literal-pathspecs", "diff",
        "--no-ext-diff", "--no-textconv", "--no-renames",
        "--no-color", "--no-relative", "--ignore-submodules=none", "--submodule=short",
        "--inter-hunk-context=0")


def changes(base, head):
    paths = git(*DIFF, "--name-only", "-z", base, head, "--").split(b"\0")[:-1]
    patch = git(*DIFF, "-U3", base, head, "--")
    # A type change emits two consecutive patches with the same Git header.
    # Keep Git's NUL-delimited names rather than parsing quoted display paths.
    sections = {}
    for chunk in re.split(rb"(?=^diff --git )", patch, flags=re.M):
        if chunk:
            sections.setdefault(chunk.partition(b"\n")[0], []).append(chunk)
    if len(sections) != len(paths):
        raise ValueError("cannot match Git patches to changed files")
    return [os.fsdecode(p) for p in paths], [b"".join(s).decode(errors="replace") for s in sections.values()]


def text(entry, name):
    value = entry[name]
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"expected text in {name}")
    return value


def display_path(path):
    # Keep control characters in a file name from adding lines to the review report.
    return path if path.isprintable() else repr(path)


def highlight(source, path, start, lines):
    plain = [[(line, "")] for line in lines]
    if "\x1b" in source:
        return plain
    # Feed bat the entire blob for multiline syntax, but only return the excerpt.
    try:
        output = subprocess.check_output(
            ["bat", "--no-config", "-pp", "--color=always", "--theme=Catppuccin Mocha", "--tabs=0",
             f"--file-name={path}", "--line-range", f"{start}:{start + len(lines) - 1}"],
            input=source.encode(), stderr=subprocess.DEVNULL, timeout=3,
            env=dict(os.environ, COLORTERM="truecolor")).decode()
    except (OSError, subprocess.SubprocessError, UnicodeError):
        return plain
    result = []
    for line in output.removesuffix("\n").split("\n"):
        parts = re.split(r"\x1b\[([0-9;]*)m", line)
        tokens = [(parts[0], "")] if parts[0] else []
        for code, value in zip(parts[1::2], parts[2::2]):
            if value:
                rgb = re.fullmatch(r"38;2;(\d{1,3};\d{1,3};\d{1,3})", code)
                tokens.append((value, "rgb(" + rgb[1].replace(";", ",") + ")" if rgb else ""))
        result.append(tokens)
    if ["".join(value for value, _ in row) for row in result] != lines:
        return plain
    return result


def excerpt(step, base, head, files):
    path = str(Path(text(step, "path")))
    if ".." in path.split("/") or path.startswith(("/", ":")):
        raise ValueError("use a repository-relative file name")
    side = step.get("side", "head")
    sha = {"base": base, "head": head}[side]
    start, end = step["start"], step["end"]
    blob = f"{sha}:{path}"
    if int(git("cat-file", "-s", blob)) > 2_000_000:
        raise ValueError("select a smaller source file")
    source = git("cat-file", "blob", blob).decode()
    lines = source.removesuffix("\n").split("\n") if source else []
    if ("\0" in source or type(start) is not int or type(end) is not int or
            not 1 <= start <= end <= len(lines) or end - start >= 80):
        raise ValueError(f"invalid excerpt for {path}")
    changed = []
    if path in files:
        diff = git(*DIFF, "-U0", base, head, "--", path)
        for match in re.finditer(rb"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@", diff, re.M):
            pos = 1 if side == "base" else 3
            first = int(match[pos])
            count = int(match[pos+1] or b"1")
            changed.extend(range(max(start, first), min(end+1, first+count)))
    return dict(label=text(step, "label"), note=text(step, "note"), path=display_path(path),
                side=side, start=start, lines=highlight(source, path, start, lines[start-1:end]),
                changed=changed)


def evidence(entry, folder):
    kind = entry["kind"]
    if kind not in ("run", "mock", "reference", "unverified"):
        raise ValueError("unknown evidence kind")
    result = dict(label=text(entry, "label"), kind=kind, result=text(entry, "result"))
    if "image" in entry:
        name = text(entry, "image")
        path = folder / name
        if (Path(name).name != name or path.is_symlink() or not path.is_file()
                or path.stat().st_size > 5_000_000):
            raise ValueError("expected a local PNG next to the guide (max 5 MB)")
        data = path.read_bytes()
        if not data.startswith(b"\x89PNG\r\n\x1a\n"):
            raise ValueError("expected PNG evidence")
        result["image"] = "data:image/png;base64," + base64.b64encode(data).decode()
        if "focus" in entry:
            focus = entry["focus"]
            if (len(focus) != 3 or not all(type(v) is int and 0 <= v <= 100 for v in focus)
                    or focus[2] < 10):
                raise ValueError("expected x, y and visible width (10–100%)")
            result["focus"] = focus
    return result


def render(full, path):
    guide = json.loads(path.read_text(encoding="utf-8"))
    base, head = full.split("..")
    if (guide["full"] != full or commit(base) != base or commit(head) != head or
            git("merge-base", base, head).decode().strip() != base):
        raise ValueError("regenerate the guide for the exact merge-base..head")
    files, patches = changes(base, head)
    items = []
    for item in guide["items"]:
        steps = [excerpt(s, base, head, files) for s in item["steps"]]
        if not steps:
            raise ValueError("each item needs a code location")
        preview = item.get("preview", "")
        if preview:
            local = re.fullmatch(r"http://127\.0\.0\.1:([1-9][0-9]{0,4})/[\w./-]*", preview)
            if not local or int(local[1]) > 65535:
                raise ValueError("expected a local preview on 127.0.0.1")
        items.append(dict(title=text(item, "title"), summary=text(item, "summary"), steps=steps,
                          preview=preview,
                          question=text(item, "question") if "question" in item else "",
                          request=text(item, "request") if "request" in item else "",
                          evidence=[evidence(e, path.parent) for e in item.get("evidence", [])]))
    if not files or not any(i["question"] for i in items):
        raise ValueError("expected a nonempty diff and a decision")
    payload = json.dumps(dict(title=text(guide, "title"), full=full, files=[display_path(p) for p in files],
                              patches=patches, items=items)).replace("<", r"\u003c")
    template = Path(__file__).with_name("review.html").read_text(encoding="utf-8")
    return template.replace("<!--DATA-->", payload).encode()


def serve(page):
    route = "/" + secrets.token_urlsafe(24)

    class Page(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            if self.headers.get("Host") != f"127.0.0.1:{self.server.server_port}":
                return self.send_error(403)
            if self.path != route:
                return self.send_error(404)
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(page)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Cross-Origin-Resource-Policy", "same-origin")
            self.send_header("Content-Security-Policy",
                             "default-src 'none'; img-src data:; style-src 'unsafe-inline'; "
                             "script-src 'unsafe-inline'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'")
            self.end_headers()
            self.wfile.write(page)

    with ThreadingHTTPServer(("127.0.0.1", 0), Page) as server:
        print(f"http://127.0.0.1:{server.server_port}{route}", flush=True)
        server.timeout = 30
        deadline = time.monotonic() + 4 * 3600
        while time.monotonic() < deadline:
            server.handle_request()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("full", help="merge-base..head as two full commit IDs")
    parser.add_argument("guide", type=Path)
    args = parser.parse_args()
    try:
        serve(render(args.full, args.guide))
    except KeyboardInterrupt:
        pass
    except (KeyError, TypeError, ValueError, OSError, subprocess.CalledProcessError) as e:
        parser.error(str(e))
