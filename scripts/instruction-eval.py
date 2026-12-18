#!/usr/bin/env python3
"""Run each instruction eval case with today's instructions and with the case's instruction removed.

A case supplies prompt.md and graders/*.md in test/instruction-evals/<case>/.
Its ablation.json names the instruction file, the exact text to remove, and
any tools to grant. `claude plugin eval` loads no CLAUDE.md or user settings, so
each run gets a generated plugin: its skills are the working copies of tracked
files in claude/skills (stage new skill files before evaluating them), the
case prompt opens with both CLAUDE.md files in a system reminder as a real
session's first turn does, and the system prompt gets the language setting.
"""

import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]
CASES = ROOT / "test" / "instruction-evals"
INSTRUCTION_FILES = {
    "claude/CLAUDE.md": "{plugin}/CLAUDE.md (user's private global instructions for all projects)",
    "CLAUDE.md": "dotfiles/CLAUDE.md (project instructions, checked into the codebase)",
}
HEADER = ("As you answer the user's questions, you can use the following context:\n# claudeMd\n"
          "Codebase and user instructions are shown below. Be sure to adhere to these instructions. "
          "IMPORTANT: These instructions OVERRIDE any default behavior and you MUST follow them exactly as written.")
LANGUAGE = ("# Language\nAlways respond in {0}. Use {0} for all explanations, comments, and communications "
            "with the user. Technical terms and code identifiers should remain in their original form.")


def remove_once(text, needle):
    count = text.count(needle)
    if count != 1:
        raise SystemExit(f"text to remove appears {count} times, expected once: {needle[:60]!r}")
    return text.replace(needle, "", 1)


def skill_files(root):
    root = root.resolve()
    paths = subprocess.check_output(["git", "ls-files", "-z", "--", "claude/skills"], cwd=root)
    files = {}
    for name in filter(None, paths.decode().split("\0")):
        path = root / name
        if path.name != "reference.md" and path.is_file() and path.resolve() == path:
            files[name] = path
    return files


def build_plugin(root, case, target, ablate, skills):
    """A plugin that shows the instructions, optionally without the case's removed text, and holds the case.

    The global CLAUDE.md is shown at the plugin root, beside skills/, as ~/.claude
    holds it, so its relative skill links resolve.
    """
    ablation = json.loads((case / "ablation.json").read_text())
    removals = ablation["remove"] if isinstance(ablation["remove"], list) else [ablation["remove"]]
    target.mkdir(parents=True)
    staged = target / "evals" / case.name
    base = case.resolve()
    graders = list((base / "graders").glob("*.md"))
    if not graders:
        raise SystemExit(f"{case.name}: missing graders")
    (staged / "graders").mkdir(parents=True)
    for source in [base / "prompt.md", *graders]:
        if source.resolve() != source or not source.is_file():
            raise SystemExit(f"{case.name}: expected a regular file: {source.name}")
        shutil.copy2(source, staged / source.relative_to(base))
    for name, source in skills.items():
        dest = target / Path(name).relative_to("claude")
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, dest)
    texts = {path: (root / path).read_text() for path in INSTRUCTION_FILES}
    if ablate:
        if not removals or not all(removals):
            raise SystemExit(f"{case.name}: no text to remove")
        path = ablation["file"]
        if path in texts:
            for removal in removals:
                texts[path] = remove_once(texts[path], removal)
        elif path in skills:
            skill = target / Path(path).relative_to("claude")
            for removal in removals:
                skill.write_text(remove_once(skill.read_text(), removal))
        else:
            raise SystemExit(f"{case.name}: cannot ablate {path}")
    sections = [f"Contents of {label.format(plugin=target)}:\n\n{texts[path]}"
                for path, label in INSTRUCTION_FILES.items()]
    reminder = "<system-reminder>\n" + HEADER + "\n\n" + "\n\n".join(sections) + "\n</system-reminder>\n\n"
    language = json.loads((root / "claude" / "settings.json").read_text())["language"]
    prompt = staged / "prompt.md"
    front, body = prompt.read_text().split("\n---\n", 1)
    system = json.dumps(LANGUAGE.format(language), ensure_ascii=False)
    prompt.write_text(f"{front}\nappend_system_prompt: {system}\n---\n\n{reminder}{body.lstrip()}")
    (target / ".claude-plugin").mkdir()
    (target / ".claude-plugin" / "plugin.json").write_text(json.dumps(
        {"name": "harness", "version": "0.0.0", "description": "dotfiles instructions under test"}))
    return target, ablation.get("allow_tools", [])


def verdict(current, ablated):
    """Today's version passes every run; the ablated version fails most runs."""
    return all(score == 1 for score in current) and 2 * sum(score < 1 for score in ablated) > len(ablated)


def run_arm(name, arm, plugin, allow_tools, args):
    result = plugin.parent / "result.json"
    command = ["claude", "plugin", "eval", str(plugin), "--case", name, "--ablation", "none",
               "--no-publish", "--trust-plugin", "--threshold", "0", "--runs", str(args.runs),
               "--model", args.model, "--judge-model", args.judge_model, "-j", str(args.concurrency),
               "--output-dir", str(plugin.parent / "results")]
    command += ["--allow-tools", f"Read(/{plugin}/**)", *allow_tools, "--json", str(result)]
    process = subprocess.run(command, stdout=subprocess.DEVNULL, check=False)
    if process.returncode:
        raise SystemExit(f"{name} {arm}: eval exited with status {process.returncode}")
    if not result.is_file():
        raise SystemExit(f"{name} {arm}: missing {result}")
    data = json.loads(result.read_text())
    if len(data["cases"]) != 1 or data["cases"][0]["name"] != name:
        raise SystemExit(f"{name} {arm}: unexpected case in {result}")
    runs = data["cases"][0]["arms"]["with"]
    if len(runs) != args.runs:
        raise SystemExit(f"{name} {arm}: expected {args.runs} runs, got {len(runs)} in {result}")
    scores = []
    for run in runs:
        score = run["score"]
        if run["error"] or type(score) not in (int, float) or not 0 <= score <= 1:
            raise SystemExit(f"{name} {arm}: failed run or invalid score in {result}")
        scores.append(score)
    return scores, data["costUsd"]


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("cases", nargs="*", help="case directory names; default: all")
    parser.add_argument("--arm", choices=["both", "current", "ablated"], default="both")
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--model", default="opus")
    parser.add_argument("--judge-model", default="sonnet")
    parser.add_argument("-j", "--concurrency", type=int, default=3)
    parser.add_argument("--out", type=Path, help="where plugins and results go; default: a new temp directory")
    args = parser.parse_args()
    if args.runs < 1:
        parser.error("--runs must be positive")
    out = args.out or Path(tempfile.mkdtemp(prefix="instruction-eval-"))
    cases = [CASES / name for name in args.cases] or sorted(
        path for path in CASES.iterdir() if (path / "ablation.json").is_file())
    arms = ["current", "ablated"] if args.arm == "both" else [args.arm]
    print(f"results: {out}")
    # Prepare every comparison before spending model runs on any of them.
    skills = skill_files(ROOT)
    plugins = {}
    for case in cases:
        for arm in arms:
            target = out / case.name / arm
            if (target / "result.json").exists():
                parser.error(f"{case.name} {arm}: result already exists in {target}")
            plugins[case.name, arm] = build_plugin(ROOT, case, target / "plugin", arm == "ablated", skills)

    ok = True
    for case in cases:
        name = case.name
        scores, cost = {}, 0.0
        for arm in arms:
            plugin, allow_tools = plugins[name, arm]
            scores[arm], arm_cost = run_arm(name, arm, plugin, allow_tools, args)
            cost += arm_cost
        line = "  ".join(f"{arm}={scores[arm]}" for arm in arms)
        if args.arm == "both":
            passed = verdict(scores["current"], scores["ablated"])
            ok &= passed
            line += "  " + ("PASS" if passed else "FAIL")
        print(f"{name}  {line}  cost=${cost:.2f}", flush=True)
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
